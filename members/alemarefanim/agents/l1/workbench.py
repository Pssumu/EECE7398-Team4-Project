"""
The L1 workbench (proposal stage 5, Claude as the agent): the state of one circuit and the tools
Claude calls to improve its drawing. Claude decides what to try, what to keep and when to stop;
the code only measures, and vetoes what would make the drawing wrong:

  correctness (the only veto, decided 2026-12-02):
    1. connectivity, from the netlist read back from the drawing (agents/verify): no net drawn in
       pieces, no device missing, and no more nets shorted together than at the start;
    2. symmetry and grouping faults (SYM, GRP) never more than at the start;
    3. geometric edits only (names, port styles and bodies are the L2 stage's).
  Everything else (crossings against bends, the grid, edge ports, the rubric) is Claude's call, and
  every tool reports it so the decision is informed.

Tools (agents/l1/mcp_server.py serves them to Claude; plain Python here, so they are testable):
  look()                     the circuit, the structure, the current drawing, its numbers and problems
  picture(candidate="")      the picture of the current drawing or of a candidate (PNG path)
  try_edits(edits, base="")  apply a batch on a copy of the current drawing (or of a candidate),
                             re-route, verify and measure; returns a candidate id and its report
  keep(candidate)            make a candidate the current drawing (refused if it is not correct)
  revert(step)               go back to an earlier kept drawing (0 = the placement)
  netlist(candidate="")      the netlist read back from the drawing (SPICE), and every difference
                             from the original with where it is and what to change
  finish(summary)            the drawing is done

Every kept drawing is recorded as the chain of edit batches from the placement, in `session` (JSON),
so the result can be replayed exactly: replay(n, placed, s, env, chain).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from agents.critic.vision_critic import circuit_text
from agents.dsl import apply
from agents.dsl.edits import GEOMETRIC, EditError, edit_to_dict, parse_edit
from agents.ir import Layout, Netlist, Structure
from agents.l1.loop import HARD_WEIGHT, crowding, grid_kept, grid_of, problems
from agents.loop.evaluate import heuristics
from agents.loop.mocks import SOFT
from agents.loop.recommend import recommend
from agents.place.order import scopes
from agents.refiner.llm_refiner import drawing_text
from agents.rubric.checks import score_all
from agents.rubric.structural import faults as structural_faults

NAMES = {"device_overlaps": "parts overlapping", "through_symbols": "wires through parts",
         "net_contacts": "wires of two nets touching", "label_clashes": "name tags on another net's pin",
         "crossings": "crossings", "text_clashes": "names in the way",
         "wire_length": "wire length", "bends": "bends", "area": "area"}
RULE_NAMES = {"R1": "supply top, ground bottom", "R2": "MOS orientation", "R3": "signal left to right",
              "R4": "symmetry", "R5": "stages grouped", "R6": "branches stacked", "R7": "bias grouped",
              "R9": "labels", "R11": "bias rows", "R12": "wiring conventions", "R13": "compactness",
              "R14": "port styles", "R15": "bodies"}
MAX_PROBLEMS = 30
MAX_HINTS = 15


@dataclass
class Snapshot:
    layout: Layout
    metrics: dict
    rubric: float | None
    rules: dict
    faults: dict
    verify_ok: bool
    verify_why: str
    shorts: int = 0
    mismatches: list = field(default_factory=list)
    chain: list = field(default_factory=list)        # edit batches from the placement


def replay(n: Netlist, placed: Layout, s: Structure | None, env, chain: list) -> Layout:
    """The drawing a chain of edit batches gives, from the placement (each batch, then routing)."""
    cur = env.route(n, placed)
    for batch in chain:
        cur = env.route(n, apply(batch, n, cur, s).layout)
    return cur


class Workbench:
    def __init__(self, n: Netlist, placed: Layout, s: Structure | None, env, pics: Path,
                 max_tries: int = 80, session: Path | None = None):
        self.n, self.s, self.env = n, s, env
        self.placed = placed
        self.pics = Path(pics)
        self.pics.mkdir(parents=True, exist_ok=True)
        self.max_tries, self.tries = max_tries, 0
        self.session = Path(session) if session else None
        self.start = self._measure(env.route(n, placed), [])
        self.grid = grid_of(n, self.start.layout)
        self.kept = [self.start]                     # step 0 = the placement
        self.cur = self.start
        self.cands: dict[str, Snapshot] = {}
        self.finished: str | None = None
        self.events: list[dict] = []
        self._save()

    # ------------------------------------------------------------------ measuring
    def _measure(self, layout: Layout, chain: list) -> Snapshot:
        m = self.env.metrics(self.n, layout)
        res, total = score_all(self.n, layout, self.s)
        rules = {k: r.score for k, r in res.items() if r.score is not None}
        v = self.env.verify(self.n, layout)
        return Snapshot(layout, m, total, rules, structural_faults(self.n, layout, self.s), v.ok,
                        "" if v.ok else str(v.differences[0]), chain=chain, shorts=v.shorts, mismatches=list(v.mismatches))

    def _veto(self, snap: Snapshot) -> str | None:
        if not snap.verify_ok:
            return f"connectivity broken: {snap.verify_why}"
        if snap.shorts > self.start.shorts:
            return f"shorts {self.start.shorts} at the start -> {snap.shorts}: " +                 next((m.text() for m in snap.mismatches if m.kind == "short"), "")
        worse = [k for k in ("SYM", "GRP") if snap.faults.get(k, 0) > self.start.faults.get(k, 0)]
        if worse:
            k = worse[0]
            return f"{k} faults {self.start.faults.get(k, 0)} at the start -> {snap.faults[k]}"
        return None

    def _numbers(self, snap: Snapshot, ref: Snapshot | None = None) -> str:
        def fmt(k):
            v = snap.metrics.get(k, 0)
            if ref is None:
                return f"{NAMES[k]} {v:g}"
            d = v - ref.metrics.get(k, 0)
            return f"{NAMES[k]} {v:g}" + (f" ({d:+g})" if d else "")
        p = problems(snap.metrics)
        head = f"weighted problems {p:g}" + (f" ({p - problems(ref.metrics):+g})" if ref and p != problems(ref.metrics) else "")
        lines = [head + "; " + ", ".join(fmt(k) for k in HARD_WEIGHT),
                 ", ".join(fmt(k) for k in SOFT)]
        r = f"rubric {snap.rubric:.3f}" if snap.rubric is not None else "rubric n/a"
        if ref is not None and snap.rubric is not None and ref.rubric is not None and abs(snap.rubric - ref.rubric) >= 5e-4:
            r += f" ({snap.rubric - ref.rubric:+.3f})"
        changed = [f"{k} {RULE_NAMES.get(k, k)} {ref.rules[k]:.2f}->{v:.2f}" for k, v in sorted(snap.rules.items())
                   if ref is not None and k in ref.rules and abs(v - ref.rules[k]) > 0.005]
        low = [f"{k} {RULE_NAMES.get(k, k)} {v:.2f}" for k, v in sorted(snap.rules.items()) if v < 0.995]
        lines.append(r + ("; changed: " + ", ".join(changed) if changed else "") +
                     ("; below 1: " + ", ".join(low) if low and ref is None else ""))
        lines.append(f"symmetry/grouping faults SYM {snap.faults.get('SYM', 0)}, GRP {snap.faults.get('GRP', 0)}")
        # stage 4's crowding measures (not counted in the weighted problems; lower is better)
        cw = crowding(self.n, snap.layout)
        cw0 = crowding(self.n, ref.layout) if ref is not None else None
        lines.append("crowding (stage 4): congested tiles " + f"{cw['congested_tiles']:g}" +
                     (f" ({cw['congested_tiles'] - cw0['congested_tiles']:+g})"
                      if cw0 and cw['congested_tiles'] != cw0['congested_tiles'] else "") +
                     f", detour ratio {cw['detour_ratio']:.3f}" +
                     (f" ({cw['detour_ratio'] - cw0['detour_ratio']:+.3f})"
                      if cw0 and abs(cw['detour_ratio'] - cw0['detour_ratio']) >= 5e-4 else ""))
        lines.append("netlist read back from the drawing: " + ("matches the original" if not snap.mismatches else
                     f"{len(snap.mismatches)} difference(s): " + "; ".join(m.text() for m in snap.mismatches[:3])
                     + (" ..." if len(snap.mismatches) > 3 else "")))
        g = grid_kept(self.n, snap.layout, self.grid)
        lines.append("grid of the placement: " + ("kept (rows, columns, edge ports)" if g is None else g))
        return "\n".join(lines)

    def _log(self, tool: str, args: dict, result: str) -> None:
        self.events.append({"tool": tool, "args": args, "result": result})
        self._save()

    def _save(self) -> None:
        if self.session:
            self.session.write_text(json.dumps({
                "start": {"problems": problems(self.start.metrics), "metrics": self.start.metrics,
                          "rubric": self.start.rubric, "faults": self.start.faults},
                "current": {"problems": problems(self.cur.metrics), "metrics": self.cur.metrics,
                            "rubric": self.cur.rubric, "faults": self.cur.faults, "chain": self.cur.chain},
                "kept_steps": len(self.kept) - 1, "tries": self.tries, "finished": self.finished,
                "events": self.events}, indent=1, default=str), encoding="utf-8")

    # ------------------------------------------------------------------ tools
    def look(self) -> str:
        shorts = [m for m in self.cur.mismatches if m.kind == "short"]
        recs = recommend(self.n, self.cur.layout, self.s)
        hints = heuristics(self.n, self.cur.layout, self.s)[1]
        lines = [f"  [{k}] {c.message}" for k, c in enumerate(recs[:MAX_PROBLEMS], 1)]
        if len(recs) > MAX_PROBLEMS:
            lines.append(f"  ... and {len(recs) - MAX_PROBLEMS} more")
        hint_lines = [f"  [{c.rule.split('.', 1)[1]}] {c.message}" for c in hints[:MAX_HINTS]]
        if len(hints) > MAX_HINTS:
            hint_lines.append(f"  ... and {len(hints) - MAX_HINTS} more")
        sc = scopes(self.n, self.cur.layout, self.s)
        out = (f"Circuit {self.n.name}\n{circuit_text(self.n, self.s)}\n\n"
               f"Current drawing (step {len(self.kept) - 1}; 0 is the placement):\n{drawing_text(self.n, self.cur.layout)}\n\n"
               f"Numbers now:\n{self._numbers(self.cur)}\n\n"
               + (f"Shorts in the drawing (fix these first; the verifier says where and how):\n"
                  + "\n".join(f"  [short] {m.text()}" for m in shorts) + "\n\n" if shorts else "")
               + f"Problems found (most severe first):\n" + ("\n".join(lines) or "  none") + "\n\n"
               f"Hints (stage 4's placement and routing heuristics; not counted in the weighted problems, they "
               f"point at where the drawing could be better):\n" + ("\n".join(hint_lines) or "  none") + "\n\n"
               f"REORDER scopes: {', '.join(f'{k} ({c} columns)' for k, c in sc) or 'none'}\n"
               f"Tries used {self.tries} of {self.max_tries}.")
        self._log("look", {}, f"{len(shorts)} shorts, {len(recs)} problems, {len(hints)} hints")
        return out

    def picture(self, candidate: str = "") -> str:
        snap = self._snap(candidate)
        name = candidate or f"step{len(self.kept) - 1}"
        path = self.pics / f"{name}.png"
        self.env.render(self.n, snap.layout, str(path))
        self._log("picture", {"candidate": candidate}, str(path))
        return str(path)

    def _snap(self, candidate: str) -> Snapshot:
        if not candidate or candidate == "current":
            return self.cur
        if candidate not in self.cands:
            raise ValueError(f"no candidate {candidate!r} (known: {', '.join(self.cands) or 'none'})")
        return self.cands[candidate]

    def try_edits(self, edits: list, base: str = "") -> str:
        if self.finished:
            return "finished already"
        if self.tries >= self.max_tries:
            return f"no tries left ({self.max_tries}); keep the best candidate or finish"
        base_snap = self._snap(base)
        self.tries += 1
        parsed, problems_ = [], []
        for e in edits:
            try:
                pe = parse_edit(e)
            except EditError as err:
                problems_.append(f"{json.dumps(e)}: {err}")
                continue
            op = edit_to_dict(pe)["op"]
            if op not in GEOMETRIC:
                problems_.append(f"{op}: not an L1 edit (names, port styles and bodies are the L2 stage's)")
                continue
            parsed.append(edit_to_dict(pe))
        if not parsed:
            out = "nothing applied:\n" + "\n".join(problems_)
            self._log("try_edits", {"edits": edits, "base": base}, out)
            return out
        res = apply(parsed, self.n, base_snap.layout, self.s)
        rejected = [f"{why}" for _, why in res.rejected]
        if not res.applied:
            out = "nothing applied:\n" + "\n".join(problems_ + rejected)
            self._log("try_edits", {"edits": edits, "base": base}, out)
            return out
        batch = [edit_to_dict(e) for e in res.applied]
        snap = self._measure(self.env.route(self.n, res.layout), base_snap.chain + [batch])
        cid = f"c{self.tries}"
        self.cands[cid] = snap
        veto = self._veto(snap)
        out = (f"candidate {cid} (from {'the current drawing' if not base else base}; {len(batch)} edit(s) applied"
               + (f", skipped: {'; '.join(problems_ + rejected)}" if problems_ or rejected else "") + ")\n"
               f"{self._numbers(snap, self.cur)}\n"
               + (f"CANNOT BE KEPT: {veto}" if veto else "correct: can be kept"))
        self._log("try_edits", {"edits": edits, "base": base}, out)
        return out

    def keep(self, candidate: str) -> str:
        snap = self._snap(candidate)
        veto = self._veto(snap)
        if veto:
            out = f"refused: {veto}"
        else:
            self.cur = snap
            self.kept.append(snap)
            self.cands.clear()                       # candidates were measured against the old drawing
            out = f"kept {candidate} as step {len(self.kept) - 1}\n{self._numbers(snap, self.start)}"
        self._log("keep", {"candidate": candidate}, out)
        return out

    def revert(self, step: int) -> str:
        if not 0 <= step < len(self.kept):
            return f"no step {step} (0 to {len(self.kept) - 1})"
        self.cur = self.kept[step]
        self.kept = self.kept[:step + 1]
        self.cands.clear()
        out = f"back to step {step}\n{self._numbers(self.cur, self.start)}"
        self._log("revert", {"step": step}, out)
        return out

    def netlist(self, candidate: str = "") -> str:
        from agents.verify import to_spice, verify_drawing
        snap = self._snap(candidate)
        rep = verify_drawing(self.n, snap.layout)
        head = ("The netlist read back from the drawing matches the original." if rep.ok else
                f"{len(rep.mismatches)} difference(s) from the original:\n" +
                "\n".join(f"  - {m.text()}" for m in rep.mismatches))
        out = f"{head}\n\nAs drawn:\n{to_spice(rep.drawn)}"
        self._log("netlist", {"candidate": candidate}, head)
        return out

    def finish(self, summary: str) -> str:
        self.finished = summary or "done"
        out = f"finished at step {len(self.kept) - 1}\n{self._numbers(self.cur, self.start)}"
        self._log("finish", {"summary": summary}, out)
        return out
