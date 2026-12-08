"""
Delivery chain (Zhaoting's Z4): which drawing of a circuit is handed in.

    final -> last_ok -> baseline -> none

A drawing is delivered only if it was actually written, read back, and passes BOTH layers of the
final acceptance (acceptance.convert.verify_layout against the ORIGINAL 0.2 truth). This rule is
fixed in code, not in a config file (work split Z4; Codex review 2026-12-03 round 2, finding 3).
An IR-only reading (`ir_only_from`) is reported next to it for development, and is never a delivery.

Two steps, so a stage that crashes or times out does not lose the candidates made before it:

  1 run_stages(path, outdir, ...)   the stages of agents/pipeline.run_pipeline in the same order, with
                                    the same gates and Fallback. As soon as a stage's output exists,
                                    one file stages/<origin>.json is committed atomically: its layout,
                                    where its input came from, and whether the pipeline kept it.
                                    Metrics are added afterwards in stages/<origin>.metrics.json, so a
                                    kill while measuring never loses a committed layout.
  2 finalize(outdir)                reads the committed stage files. Each kept candidate is exported
                                    (agents/export.py), drawn and accepted on its own: an error in one
                                    candidate is recorded in that candidate and does not stop the
                                    others; each candidate's record is written as soon as it is done
                                    (candidates/<name>.json). assemble() then picks the delivered one
                                    from those records; it needs no drawing code, so it also works
                                    after finalize itself failed.

A drawing is accepted only if it was made by this finalize (the old file is deleted first) and is
delivered only if the file still has the accepted content (sha256 in the record).

Candidates are the drawings the pipeline kept, not every attempt inside a stage:
  baseline  stage 3 output (placed and routed)
  last_ok   the L1 stage output, only if the pipeline kept it (Fallback did not replace it)
  final     the L2 stage output, only if the pipeline kept it
"kept" is the gate decision itself (Fallback.passes), not an object-identity guess. Two candidates
whose exported layouts are identical share one drawing and one report (`same_as`), each keeping
its own origin. The gates and Fallback (Alessio's) are not changed: they still steer the
optimisation; their rejection count is the diagnostic `fallback_internal`.

Stage metrics (L1 problem count, rubric score, Level 1 metrics) are measured on each stage's raw
layout, before export (the export step splits polylines and changes `bends`; Codex round 1, finding 3).

CLI (used by scripts/delivery/run_batch.py, one subprocess per step):
    python -m agents.delivery stages   <netlist.sp> <outdir> [--agents rule|none] [--top NAME]
    python -m agents.delivery finalize <outdir> [--config acceptance.yaml]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import traceback
from pathlib import Path

from agents.ir import SCHEMA_VERSION, IRFormatError, Layout, from_dict, to_dict

CONFIG_FILE = Path(__file__).resolve().parents[1] / "acceptance" / "acceptance.yaml"
CHAIN = ("final", "last_ok", "baseline")
ORIGIN = {"final": "l2", "last_ok": "l1", "baseline": "baseline"}
RESULT_VERSION = "0.2"


def load_config(path: str | Path | None = None) -> dict:
    """acceptance.yaml is written in JSON syntax (valid YAML 1.2), so no YAML library is needed."""
    return json.loads(Path(path or CONFIG_FILE).read_text(encoding="utf-8"))


def _write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=str), encoding="utf-8")
    tmp.replace(path)                                  # a file is either whole or absent


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _state(outdir: Path) -> dict:
    return _read(outdir / "state.json") or {}


def _update(outdir: Path, **kw) -> None:
    st = _state(outdir)
    st.update(kw)
    _write(outdir / "state.json", st)


def layout_doc(layout: Layout) -> dict:
    """A Layout as agents/ir.py save_json writes it (with schema_version)."""
    return {"schema_version": SCHEMA_VERSION, **to_dict(layout)}


def layout_from(doc: dict) -> Layout:
    """The reverse of layout_doc, refusing another schema_version, as agents/ir.py load_json does."""
    doc = dict(doc)
    version = doc.pop("schema_version", None)
    if version != SCHEMA_VERSION:
        raise IRFormatError(f"layout schema_version {version!r}, this reader knows {SCHEMA_VERSION!r}")
    return from_dict(Layout, doc)


def _commit_stage(outdir: Path, origin: str, layout: Layout, kept: bool, input_origin: str | None,
                  handed_on: str, extra: dict | None = None) -> None:
    """input: the origin of the layout the stage started from; handed_on: the origin of the layout it
    passed on (itself if kept, else its input, or the baseline after Fallback's limit)."""
    _write(outdir / "stages" / f"{origin}.json",
           {"origin": origin, "kept": kept, "input": input_origin, "handed_on": handed_on,
            "layout": layout_doc(layout),
            **(extra or {})})


def _measure(outdir: Path, origin: str, layout: Layout, env, n, s) -> None:
    """L1 problem count (L1's objective, lower is better) and rubric scores (higher is better), on
    the raw stage layout: `rubric` the shared rubric (agents/rubric/checks.py score_all: history and
    L1 comparison), `l2_rubric` the score the L2 gate uses (agents/rubric/l2_rules.py l2_score_all)."""
    from agents.l1.loop import problems
    from agents.rubric.checks import score_all
    from agents.rubric.l2_rules import l2_score_all
    m = env.metrics(n, layout)
    _write(outdir / "stages" / f"{origin}.metrics.json",
           {"metrics": m, "problems": problems(m), "rubric": score_all(n, layout, s)[1],
            "l2_rubric": l2_score_all(n, layout, s)[1]})


def make_env():
    """The router/renderer used for a batch. Yaohui's SchemdrawEnv replaces this once Y3 passes."""
    from agents.loop.mocks import MockEnv
    return MockEnv()


def make_agents(kind: str):
    """(l1_agent, l2) for the batch. "rule": the code-only agents (deterministic, no model calls)."""
    if kind == "none":
        return None, None
    if kind == "rule":
        from agents.l1.rule_agent import RuleL1Agent
        from agents.loop.rule_agents import RuleCritic, RuleRefiner
        return RuleL1Agent(), (RuleCritic(), RuleRefiner())
    raise ValueError(f"unknown agents kind {kind!r} (rule | none)")


def run_stages(path: str | Path, outdir: str | Path, agents: str = "rule", top: str | None = None,
               env=None) -> dict:
    """Stages 1-7 of agents/pipeline.run_pipeline, same order and the same verify calls, with each
    stage committed as soon as it exists. Returns the state dict (also outdir/state.json)."""
    from agents.l1.loop import L1Config, run_l1
    from agents.loop.loop import LoopConfig, run
    from agents.place import place
    from agents.rubric.structure_lite import analyze
    from agents.verify.verifier import Fallback, verify
    from netlist_ir import parse_file
    from netlist_ir.adapter import to_netlist

    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    env = env or make_env()
    l1_agent, l2 = make_agents(agents)
    _update(outdir, source=str(path), agents=agents, stage="parse", started=time.time())

    truth = parse_file(path, top=top)                  # ParseError: refused, nothing to draw
    _write(outdir / "netlist.json", truth)
    n = to_netlist(truth)                              # AdapterError: outside v1, nothing to draw
    _write(outdir / "netlist.ir.json", to_dict(n))

    _update(outdir, stage="layout")
    s = analyze(n)
    placed = env.route(n, place(n, s))
    placed_v = verify(n, placed)                       # as run_pipeline: checked before L1 runs
    _commit_stage(outdir, "baseline", placed, True, None, "baseline")
    _measure(outdir, "baseline", placed, env, n, s)

    fb = Fallback()
    cur, cur_origin = placed, "baseline"
    if l1_agent is not None:
        _update(outdir, stage="l1")
        r1 = run_l1(n, cur, s, env, l1_agent, L1Config())
        v1 = verify(n, r1.layout)
        keep = fb.passes(v1, placed_v)                 # the decision choose() takes, read before it
        chosen = fb.choose("L1", r1.layout, v1, cur, placed_v, placed)
        cur, cur_origin = chosen, ("l1" if keep else "baseline")   # rejected: input or baseline, both placed
        _commit_stage(outdir, "l1", r1.layout, keep, "baseline", cur_origin,
                      {"stop": r1.stop, "attempts": r1.attempts})
        _measure(outdir, "l1", r1.layout, env, n, s)
    if l2 is not None:
        _update(outdir, stage="l2", fallback_internal=fb.fallbacks, fallback_log=fb.log)
        critic, refiner = l2
        start, start_v = cur, verify(n, cur)
        r2 = run(n, cur, s, env, critic, refiner, LoopConfig())
        v2 = verify(n, r2.layout)
        keep = fb.passes(v2, start_v)
        fb.choose("L2", r2.layout, v2, start, start_v, placed)
        l2_input = cur_origin
        if keep:
            cur_origin = "l2"
        elif fb.failures >= fb.limit:                  # Fallback's own "back to the baseline" branch
            cur_origin = "baseline"
        _commit_stage(outdir, "l2", r2.layout, keep, l2_input, cur_origin,
                      {"stop": r2.stop, "attempts": r2.attempts})
        _measure(outdir, "l2", r2.layout, env, n, s)
    _update(outdir, stage="done", final_origin=cur_origin, fallback_internal=fb.fallbacks,
            fallback_log=fb.log, finished=time.time())
    return _state(outdir)


def candidates(outdir: Path) -> list[tuple[str, str]]:
    """[(chain name, origin)] in chain order: committed stages the pipeline kept."""
    out = []
    for name in CHAIN:
        st = _read(outdir / "stages" / f"{ORIGIN[name]}.json")
        if st and st.get("kept"):
            out.append((name, ORIGIN[name]))
    return out


def _layout_key(layout: Layout) -> str:
    d = to_dict(layout)
    d.pop("produced_by", None)
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()


def _complete(rec: dict | None) -> bool:
    """A record whose drawing and acceptance both finished (only such a record is shared)."""
    return bool(rec) and rec.get("error") is None and rec.get("ir_status") is not None \
        and rec.get("svg_status") is not None and rec.get("same_as") is None


def _file_sha(p: Path) -> str | None:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def _evaluate(outdir: Path, name: str, origin: str, truth: dict, n, env) -> dict:
    """One candidate: export, draw, read back, accept. Every failure is recorded here, not raised.
    A candidate whose exported layout equals an earlier candidate's COMPLETED record shares it."""
    from acceptance.convert import verify_layout
    from agents.export import merge_overlaps
    rec = {"name": name, "origin": origin, "error": None, "ir_status": None, "svg_status": None,
           "ir_reason": None, "svg_reason": None, "errors": [], "nets": None, "svg": None, "svg_sha256": None,
           "same_as": None, "layout_key": None}
    metrics = _read(outdir / "stages" / f"{origin}.metrics.json") or {}
    rec.update({k: metrics.get(k) for k in ("problems", "rubric", "l2_rubric")})
    try:
        lay = layout_from(_read(outdir / "stages" / f"{origin}.json")["layout"])
        exported, merged = merge_overlaps(lay)
        rec["overlaps_merged"] = merged
    except Exception as e:                             # noqa: BLE001
        rec["error"] = f"layout_error: {e!r}"[:300]
        return rec
    key = rec["layout_key"] = _layout_key(exported)
    for earlier in CHAIN[:CHAIN.index(name)]:
        first = _read(outdir / "candidates" / f"{earlier}.json")
        intact = _complete(first) and (not first.get("svg") or
                                       _file_sha(outdir / first["svg"]) == first.get("svg_sha256"))
        if intact and first["layout_key"] == key:
            rec.update({k: first[k] for k in ("ir_status", "svg_status", "ir_reason", "svg_reason", "errors",
                                              "nets", "svg", "svg_sha256")})
            rec["same_as"] = earlier
            return rec
    _write(outdir / "candidates" / f"{name}.layout.json", layout_doc(exported))
    svg_path = outdir / "candidates" / f"{name}.svg"
    svg_path.unlink(missing_ok=True)                   # only a drawing made now can be accepted
    (outdir / "candidates" / f"{name}.report.json").unlink(missing_ok=True)
    svg_text = ""                                      # requested; "" = missing (acceptance reports it)
    try:
        env.render(n, exported, str(svg_path))
    except Exception as e:                             # noqa: BLE001
        rec["error"] = f"render_error: {e!r}"[:300]
    if svg_path.exists():
        try:
            raw = svg_path.read_bytes()
            svg_text = raw.decode("utf-8")
            rec["svg"] = str(svg_path.relative_to(outdir))
            rec["svg_sha256"] = hashlib.sha256(raw).hexdigest()
        except (OSError, UnicodeDecodeError) as e:
            rec["error"] = rec["error"] or f"svg_read_error: {e!r}"[:300]
    elif rec["error"] is None:
        rec["error"] = "svg_missing: the renderer wrote no file"
    try:
        rep = verify_layout(truth, exported, svg=svg_text, n=n)
    except Exception as e:                             # noqa: BLE001
        rec["error"] = f"acceptance_error: {e!r}"[:300]
        return rec
    _write(outdir / "candidates" / f"{name}.report.json", rep)
    rec.update({"ir_status": rep["ir_status"], "svg_status": rep["svg_status"], "ir_reason": rep["ir_reason"],
                "svg_reason": rep["svg_reason"], "nets": rep["metrics"]["ir"],
                "errors": sorted({f"{d['layer']}:{d['kind']}" for d in rep["diffs"] if d["severity"] == "error"})})
    return rec


def deliverable(rec: dict, outdir: Path | None = None) -> bool:
    """The fixed delivery rule: a drawing written and read back, both layers pass, no error; with
    outdir, the file must still be there with the content that was accepted."""
    ok = bool(rec.get("svg")) and rec.get("ir_status") == "pass" and rec.get("svg_status") == "pass" \
        and rec.get("error") is None and bool(rec.get("svg_sha256"))
    if ok and outdir is not None:
        ok = _file_sha(outdir / rec["svg"]) == rec["svg_sha256"]
    return ok


def _fail_reason(result: dict) -> str:
    st = result["run_status"]
    if st in ("refused", "error", "timeout") and not result["candidates"]:
        return f"{st}:{result.get('stage_reached')}"
    c = [result["candidates"][k] for k in CHAIN if k in result["candidates"]]
    if not c:
        return "no_candidate"
    first = c[0]
    if first.get("error") and first.get("ir_status") is None:
        return first["error"].split(":")[0]
    if first.get("error") and first.get("ir_status") == "pass":
        return first["error"].split(":")[0]
    if first["ir_status"] != "pass":
        return f"ir_{first['ir_status']}:" + (first["ir_reason"] or ",".join(e.split(":")[1] for e in first["errors"]
                                                                                if e.startswith("ir:"))[:120])
    if first.get("error"):
        return first["error"].split(":")[0]
    if first["svg_status"] == "pass" and first["ir_status"] == "pass":
        return "artifact_unavailable"                 # accepted, but the drawing is gone or changed
    if first["svg_status"] == "fail":
        return "svg_fail:" + ",".join(e.split(":")[1] for e in first["errors"] if e.startswith("svg:"))[:120]
    return f"svg_{first['svg_status']}:{first['svg_reason']}"


def assemble(outdir: str | Path, run_status: str | None = None) -> dict:
    """The result from the candidate records written so far. No drawing code: safe after any failure."""
    outdir = Path(outdir)
    st = _state(outdir)
    result = {"result_version": RESULT_VERSION, "source": st.get("source"), "agents": st.get("agents"),
              "stage_reached": st.get("stage"), "run_status": run_status or st.get("run_status", "ok"),
              "error": st.get("error"), "final_origin": st.get("final_origin"),
              "fallback_internal": st.get("fallback_internal"), "candidates": {}, "stages": {},
              "delivered_from": "none", "delivered_file": None, "ir_only_from": "none", "fail_reason": None}
    for name, _ in candidates(outdir):
        rec = _read(outdir / "candidates" / f"{name}.json")
        if rec is not None:
            result["candidates"][name] = rec
    for p in sorted((outdir / "stages").glob("*.json")) if (outdir / "stages").exists() else []:
        if p.name.endswith(".metrics.json"):
            continue
        stg = _read(p)
        m = _read(outdir / "stages" / f"{stg['origin']}.metrics.json") or {}
        result["stages"][stg["origin"]] = {"kept": stg.get("kept"), "input": stg.get("input"),
                                           "handed_on": stg.get("handed_on"),
                                           "problems": m.get("problems"), "rubric": m.get("rubric"),
                                           "l2_rubric": m.get("l2_rubric")}
    for name in CHAIN:
        rec = result["candidates"].get(name)
        if rec is None:
            continue
        if result["ir_only_from"] == "none" and rec.get("ir_status") == "pass":
            result["ir_only_from"] = name               # development reading only
        if result["delivered_from"] == "none" and deliverable(rec, outdir):
            result["delivered_from"], result["delivered_file"] = name, rec["svg"]
    if result["delivered_from"] == "none":
        result["fail_reason"] = _fail_reason(result)
    _write(outdir / "result.json", result)
    return result


def finalize(outdir: str | Path, env=None, config: str | Path | None = None, only: str | None = None) -> dict:
    """Accept every kept candidate (each on its own; `only`: just that one, as scripts/delivery/run_batch.py
    does, one subprocess per candidate) and assemble the result. Works on whatever stage files were
    committed (also after a timeout or a crash)."""
    from netlist_ir.adapter import AdapterError, to_netlist
    outdir = Path(outdir)
    load_config(config)                                # the locked config must at least be readable
    env = env or make_env()
    truth = _read(outdir / "netlist.json")
    if truth is not None:
        try:
            n = to_netlist(truth)
        except AdapterError:                           # refused by the adapter: nothing was drawn
            n = None
        if n is not None:
            for name, origin in candidates(outdir):
                if only is not None and name != only:
                    continue
                (outdir / "candidates" / f"{name}.json").unlink(missing_ok=True)
                rec = _evaluate(outdir, name, origin, truth, n, env)
                _write(outdir / "candidates" / f"{name}.json", rec)
    return assemble(outdir)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m agents.delivery")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("stages")
    a1.add_argument("netlist")
    a1.add_argument("outdir")
    a1.add_argument("--agents", default="rule", choices=["rule", "none"])
    a1.add_argument("--top")
    a2 = sub.add_parser("finalize")
    a2.add_argument("outdir")
    a2.add_argument("--config")
    a2.add_argument("--only", choices=list(CHAIN))
    a = ap.parse_args(argv)
    if a.cmd == "stages":
        from netlist_ir import ParseError
        from netlist_ir.adapter import AdapterError
        try:
            run_stages(a.netlist, a.outdir, agents=a.agents, top=a.top)
        except (ParseError, AdapterError) as e:
            _update(Path(a.outdir), run_status="refused", error=f"{type(e).__name__}: {e}"[:500])
            return 0                                     # a refusal is a result, not a crash
        except Exception as e:                           # noqa: BLE001
            _update(Path(a.outdir), run_status="error", error=f"{type(e).__name__}: {e}"[:500],
                    traceback=traceback.format_exc()[-3000:])
            return 1
        return 0
    finalize(a.outdir, config=a.config, only=a.only)
    return 0


if __name__ == "__main__":
    sys.exit(main())
