"""
Learn new L2 rules automatically from textbook originals (docs/L2_AUTO_RULES.md).

    python scripts/l2_auto/learn_rules.py select --n 50 --seed 7398 --batch batch-1
    python scripts/l2_auto/learn_rules.py run --batch batch-1
    python scripts/l2_auto/learn_rules.py status

select  draws N rule-pool circuits that no earlier step has used (not the 24 pilot circuits, not in the
        ledger) and whose netlist draws the same circuit as the figure (rule_pair_compare.comparable),
        stratified by book, and marks them in the ledger datasets/rule_pool/auto_rules_ledger.json.
        A circuit in the ledger is never drawn again.
run     for each selected circuit, in order, a feedback loop of at most 3 iterations:
          1. draw it with code (rule mode). Iteration 1 draws the L1 output (--no-l2): the baseline.
             Later iterations draw L1 + L2 with the current rules (base + learned).
          2. a vision Claude agent (agents/llm/claude_cli.py; it only sees picture1 = the textbook
             original and picture2 = our drawing, plus the rule texts) lists the differences, rates
             the similarity and proposes rule edits: add / modify / confirm / remove learned rules.
          3. the edits are validated and written to agents/rubric/l2_auto_rules.yaml (the base rules
             are never edited), so the next iteration and every later circuit use them.
        The loop stops early when the agent finds nothing more to learn. If a rule edit makes the
        circuit undeliverable, the edit is reverted. The circuit is then marked learned.
        Each iteration is logged to results/runs/l2_auto_rules_2026-12-08/<batch>/log.jsonl and the rule file is
        snapshotted to results/runs/l2_auto_rules_2026-12-08/<batch>/rules/; drawings and textbook figures stay
        in the local work folder (gitignored).
status  ledger counts and the current learned rules.

Only rule-pool circuits are used; the split guard refuses test ids in every prompt.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(PROJECT / "scripts" / "datasets"))

POOL = PROJECT / "datasets" / "rule_pool"
SPLIT = PROJECT / "datasets" / "subsets" / "l2_rule_split.json"
LEDGER = POOL / "auto_rules_ledger.json"
RUNS = PROJECT / "results" / "runs" / "l2_auto_rules_2026-12-08"   # batch-1..3; --runs for a new folder
DELIVER = PROJECT / "scripts" / "delivery" / "deliver_schematic.py"
MAX_ITERS = 3
MAX_EDITS = 3

SYSTEM = """You are an expert in analog circuit schematics as drawn in textbooks (Razavi, Gray-Meyer, \
Johns-Martin, Allen-Holberg). You help a program learn drawing rules. The program draws schematics \
with code; you never draw. You compare a textbook figure with the program's drawing of the same \
netlist, explain how they differ, and write general drawing rules that would make the program's \
drawings of ANY circuit look more like publication-quality textbook figures. Answer only through \
the requested JSON."""


# ----------------------------------------------------------------------------- ledger

def load_ledger() -> dict:
    if LEDGER.exists():
        return json.loads(LEDGER.read_text(encoding="utf-8"))
    return {"note": "Rule-pool circuits used by the learned-rule loop (docs/L2_AUTO_RULES.md). "
                    "A circuit listed here is never selected again.", "batches": {}, "samples": {}}


def save_ledger(led: dict) -> None:
    tmp = LEDGER.with_name(LEDGER.name + ".tmp")
    tmp.write_text(json.dumps(led, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, LEDGER)                    # never a half-written ledger


def select(n: int, seed: int, batch: str) -> list[str]:
    import rule_pair_compare as rpc
    led = load_ledger()
    if batch in led["batches"]:
        raise SystemExit(f"batch {batch!r} exists")
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    pool = {r["id"]: r for r in split["rule_pool"]}
    test = {r["id"] for r in split["test"]}
    cand = {r["id"]: r for r in csv.DictReader(open(POOL / "candidates.csv", encoding="utf-8"))}
    pilot = {r["id"] for r in csv.DictReader(open(POOL / "pilot.csv", encoding="utf-8"))}
    free = sorted((i for i in pool if i in cand and rpc.comparable(cand[i]) and i not in pilot
                   and i not in led["samples"] and i not in test and (POOL / "figures" / f"{i}.png").exists()),
                  key=lambda i: int(i.split("-")[1]))
    rng = random.Random(seed)
    by_book: dict[str, list[str]] = {}
    for i in free:
        by_book.setdefault(pool[i]["book"], []).append(i)
    for v in by_book.values():
        rng.shuffle(v)
    # proportional allocation (largest remainder), at least one per book when possible
    total = len(free)
    quota = {b: n * len(v) / total for b, v in by_book.items()}
    take = {b: min(len(by_book[b]), max(1, int(q))) for b, q in quota.items()}
    for b in sorted(quota, key=lambda b: -(quota[b] - int(quota[b]))):
        if sum(take.values()) >= n:
            break
        if take[b] < len(by_book[b]):
            take[b] += 1
    while sum(take.values()) > n:
        b = max(take, key=lambda b: take[b])
        take[b] -= 1
    chosen = [i for b, v in by_book.items() for i in v[:take[b]]]
    rng.shuffle(chosen)
    led["batches"][batch] = {"seed": seed, "n": n, "selected": chosen, "date": time.strftime("%Y-%m-%d"),
                             "free_before": total}
    for i in chosen:
        led["samples"][i] = {"batch": batch, "status": "selected", "book": pool[i]["book"], "page": pool[i]["page"]}
    save_ledger(led)
    print(f"{batch}: {len(chosen)} of {total} free comparable rule-pool circuits: {take}")
    return chosen


# ----------------------------------------------------------------------------- drawing

def spice(cid: str) -> str:
    import to_spice
    nl = PROJECT / "datasets" / "sources" / "netlists"
    return to_spice.to_spice(cid, to_spice.read_analoggenie((nl / f"{cid}.cir").read_text(encoding="utf-8")),
                             (nl / f"{cid}.ports").read_text(encoding="utf-8").split(), [f"* {cid} (rule pool)"])


def deliver(sp: Path, out: Path, l2: bool) -> dict:
    """Draw with code in rule mode, with the project's learned rule file (the one run() pins)."""
    from agents.rubric.l2_auto_rules import AUTO_RULES_FILE
    if out.exists():
        shutil.rmtree(out)
    env = {**os.environ, "PYTHONHASHSEED": "0", "TEAM4_L2_AUTO_RULES": str(AUTO_RULES_FILE)}
    flags = ["--optimize", "--recover-congestion"] + ([] if l2 else ["--no-l2"])
    try:
        p = subprocess.run([sys.executable, str(DELIVER), str(sp), "--out", str(out), *flags],
                           cwd=PROJECT, env=env, capture_output=True, text=True, timeout=1800)
    except subprocess.TimeoutExpired:
        return {"_exit": None, "_stderr": "delivery timed out"}
    rep_file = out / "delivery.json"
    rep = json.loads(rep_file.read_text(encoding="utf-8")) if rep_file.exists() else {}
    rep["_exit"] = p.returncode
    if not rep.get("drawing"):
        rep["_stderr"] = (p.stderr or p.stdout)[-800:]
    return rep


def to_png(svg: Path, png: Path) -> None:
    import resvg_py
    png.write_bytes(resvg_py.svg_to_bytes(svg_path=str(svg), background="#ffffff", height=1400))


# ----------------------------------------------------------------------------- prompt

def circuit_facts(sp: Path, layout_path: Path) -> tuple[str, dict]:
    from agents.ir import Layout, load_json
    from agents.rubric.checks import port_roles
    from agents.rubric.l2_rules import l2_score_all
    from agents.rubric.structure_lite import analyze
    from agents.spice import read_spice
    n = read_spice(sp)
    s = analyze(n)
    roles = port_roles(n, s)
    lines = ["Devices (pin=net):"]
    lines += [f"  {d.id} {d.type.value}: " + " ".join(f"{p}={v}" for p, v in d.pins.items()) for d in n.devices]
    lines.append("Ports: " + ", ".join(f"{p} ({roles[p].value if p in roles else 'unknown'})" for p in n.ports))
    if s.blocks:
        lines.append("Blocks found by the program: " + "; ".join(
            f"{b.kind.value} {'/'.join(b.devices)}" for b in s.blocks))
    if s.symmetry:
        lines.append("Symmetric pairs: " + "; ".join(" ".join(f"{a}|{b}" for a, b in g.pairs) for g in s.symmetry))
    layout = load_json(Layout, layout_path)
    res, total = l2_score_all(n, layout, s)
    scores = {k: (round(v.score, 3) if v.score is not None else None) for k, v in res.items()}
    return "\n".join(lines), {"total": round(total, 4) if total is not None else None, "rules": scores}


def l2_outcomes(out: Path, sp: Path, delivered_from: str | None) -> dict[str, str]:
    """Per learned rule: its score on the L1 output and on the delivered drawing, and which gate
    steps refused its edits, so the vision agent sees whether the rule acted on picture2."""
    from agents.ir import Layout, load_json
    from agents.rubric.l2_auto_rules import load_auto_rules
    from agents.rubric.l2_rules import l2_score_all
    from agents.rubric.structure_lite import analyze
    from agents.spice import read_spice
    log = out / "l2.jsonl"
    if not log.exists() or not (out / "stages" / "l1.json").exists():
        return {r["id"]: f"L2 did not run on picture2 (delivered from {delivered_from})" for r in load_auto_rules()
                if r.get("check")}
    n = read_spice(sp)
    s = analyze(n)
    before = l2_score_all(n, load_json(Layout, out / "stages" / "l1.json"), s)[0]
    after = l2_score_all(n, load_json(Layout, out / "layout.json"), s)[0]
    acc: dict[str, dict] = {}
    for line in log.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        rule = (r.get("critique") or {}).get("rule", "")
        if not rule.startswith("A"):
            continue
        a = acc.setdefault(rule, {"tried": 0, "fixed": 0, "why": {}})
        if r["event"] == "attempt":
            a["tried"] += 1
            if not str(r.get("decision", "")).startswith("accepted"):
                why = str(r.get("decision", "")).splitlines()[0]
                why = why.split(":")[0] + (": " + why.split(":")[1].split("->")[0].strip() if ":" in why else "")
                a["why"][why] = a["why"].get(why, 0) + 1
        elif r["event"] == "chosen":
            a["fixed"] += 1
    fmt = lambda r: "n/a" if r is None or r.score is None else f"{r.score:.2f}"
    res = {}
    for k, v in acc.items():
        b, a = before.get(k), after.get(k)
        improved = b is not None and a is not None and b.score is not None and a.score is not None and a.score > b.score
        text = (f"score {fmt(b)} on the L1 output -> {fmt(a)} on picture2"
                + ("" if improved else "; L2 could not improve it")
                + (f"; refused edits: {', '.join(f'{w} x{c}' for w, c in v['why'].items())}" if v["why"] else ""))
        if delivered_from not in ("final", "last_ok"):
            text += f"; picture2 was delivered from {delivered_from}, not the L2 result"
        res[k] = text
    return res


def rules_block(scores: dict, outcomes: dict | None = None) -> tuple[str, str]:
    from agents.rubric.l2_auto_rules import load_auto_rules, params_of
    from agents.rubric.l2_rules import load_l2_rules
    from agents.rubric.structural import DEFINITIONS, KIND
    from agents.rubric.l2_auto_rules import scored_base_ids
    scored = scored_base_ids()
    base = [f"  {k} ({KIND[k]}): {v}" for k, v in DEFINITIONS.items()]
    for r in load_l2_rules():
        if r["id"].startswith("A"):
            continue
        tag = (f" [L2 weight {float(r.get('weight', 1.0)):g}; score on picture2: {scores.get(r['id'])}]"
               if r["id"] in scored else " [no code check: prompts only]")
        base.append(f"  {r['id']}{tag}: {r.get('definition') or r['name']}")
    learned = []
    for r in load_auto_rules():
        if r["id"].startswith("W"):
            continue
        sc = scores.get(r["id"])
        how = (f"check {r['check']}({', '.join(f'{k}={v}' for k, v in params_of(r).items())})"
               if r.get("check") else "text only")
        did = (outcomes or {}).get(r["id"])
        learned.append(f"  {r['id']} [{how}; weight {r.get('weight', 1.0):g}; support {int(r.get('support', 1))}; "
                       f"score on picture2: {sc if sc is not None else 'n/a'}"
                       f"{'; ' + did if did else ''}] {r['name']}: {r['definition']}")
    return "\n".join(base), "\n".join(learned) or "  (none yet)"


def build_prompt(cid_book: str, facts: str, scores: dict, history: list[dict], iteration: int,
                 outcomes: dict | None = None) -> str:
    from agents.loop.gate import GateConfig
    from agents.rubric.l2_auto_rules import (AUTO_SOFT_TOLERANCE, MAX_REWEIGHTS, MAX_RULES, REWEIGHT_RANGE,
                                             REWEIGHT_STEP, catalogue_text)
    rw, step, maxrw = REWEIGHT_RANGE, REWEIGHT_STEP, MAX_REWEIGHTS
    tol_base, tol_auto = round(GateConfig().soft_tolerance * 100), round(AUTO_SOFT_TOLERANCE * 100)
    base, learned = rules_block(scores["rules"], outcomes)
    hist = "\n".join(
        f"  iteration {h['iteration']}: similarity {h['similarity']}/10; edits applied: "
        f"{', '.join(h['applied']) or 'none'}{h.get('note', '')}" for h in history) or "  (this is the first look at this circuit)"
    what = ("the program's Level 1 output (layout clean-up only, no style rules applied yet)" if iteration == 1
            else "the program's output with the current rules (base + learned) applied")
    return f"""picture1.png: a figure from {cid_book}.
picture2.png: {what}, drawn from the same netlist. Device and net names may differ from the figure.

Circuit facts (from the netlist):
{facts}

The program's rules. Base rules, already implemented (do NOT re-learn or restate them; they stay as they are):
{base}

Learned rules so far (you may add, modify, confirm or remove these; at most {MAX_RULES} in total):
{learned}

A learned rule changes the program's drawings only if it uses a check primitive. Primitives (choose one and \
give every parameter; grid units: a transistor symbol is 4 units wide and tall):
{catalogue_text()}
A rule without a check is text only: it only guides the program's language models, so use it only for a \
convention no primitive can express.

Earlier iterations on this circuit:
{hist}

Task (iteration {iteration} of at most {MAX_ITERS}):
1. List the most important visible differences between picture2 and picture1 (layout, orientation, \
placement of ports and parts, spacing, labels, symbols); for each say whether a primitive can express the \
convention behind it.
2. Rate how close picture2 is to picture1 as a publication-quality drawing of the circuit (1-10).
3. Propose at most {MAX_EDITS} rule edits that would make picture2 closer to picture1 AND are general \
textbook conventions, true for most circuits of this kind - not facts about this figure. Never name a \
device or net of this circuit in a rule. Prefer modifying or confirming a learned rule over adding a near \
duplicate; "confirm" when this figure supports an existing learned rule; "remove" a learned rule only \
when this figure shows it is wrong in general (its score on picture2 helps). Do not contradict a base rule.
The program's L2 stage fixes a violated rule only with edits that keep connectivity, symmetry and the \
Level 1 metrics: no new crossings, overlaps or wires through symbols; wire length, bends and area may grow \
by at most {tol_auto} % over the L1 output for a learned rule's edit ({tol_base} % for a base rule's). If a \
learned rule "could not improve it", confirming it again changes nothing: change its parameters or \
primitive, lower its weight, or express the convention with another primitive that can act.
L2 scoring: you may also "reweight" a base rule's weight in the L2 score (only rules showing an L2 weight; \
range {rw[0]:g}-{rw[1]:g}, at most {step:g} per edit, at most {maxrw} base rules adjusted in total). Use it rarely: \
only when this figure shows that a base rule's score pulls the drawing away from the textbook look (lower it) \
or matters more than its weight says (raise it). The base rule's text and check stay as they are.
4. converged = true when no further rule would make picture2 noticeably closer to picture1.
Fields: for "add" leave id empty; for modify/confirm/remove give the learned id; for reweight give the base \
id (e.g. R13) and the new weight (name, definition, check empty, params {{}}). check is "" for text only; \
params holds the primitive's parameters ({{}} for text only)."""


SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["differences", "similarity", "edits", "converged"],
    "properties": {
        "differences": {"type": "array", "maxItems": 10, "items": {
            "type": "object", "additionalProperties": False, "required": ["description", "expressible"],
            "properties": {"description": {"type": "string"},
                           "expressible": {"type": "string", "enum": ["primitive", "text_only", "not_a_rule"]}}}},
        "similarity": {"type": "integer", "minimum": 1, "maximum": 10},
        "edits": {"type": "array", "maxItems": MAX_EDITS, "items": {
            "type": "object", "additionalProperties": False,
            "required": ["action", "id", "name", "definition", "check", "params", "weight", "reason"],
            "properties": {
                "action": {"type": "string", "enum": ["add", "modify", "confirm", "remove", "reweight"]},
                "id": {"type": "string"}, "name": {"type": "string"}, "definition": {"type": "string"},
                "check": {"type": "string"},
                "params": {"type": "object", "additionalProperties": {"type": ["string", "number"]}},
                "weight": {"type": "number", "minimum": 0.1, "maximum": 3},
                "reason": {"type": "string"}}}},
        "converged": {"type": "boolean"}}}


# ----------------------------------------------------------------------------- applying edits

def apply_edits(rules: list[dict], edits: list[dict], cid: str,
                supported: set[str] | None = None,
                opposed: set[str] | None = None) -> tuple[list[dict], list[str], list[str]]:
    """The new rule list, the edits applied (as text) and the ones refused (with why). `supported` /
    `opposed`: the rules this circuit already voted for / against. One circuit is one vote: it adds
    at most 1 to a rule's support and removes or weakens a rule at most once."""
    supported = supported if supported is not None else set()
    opposed = opposed if opposed is not None else set()

    def support(r: dict) -> bool:
        if r["id"] in supported:
            return False
        supported.add(r["id"])
        r["support"] = int(r.get("support", 1)) + 1
        return True
    from agents.rubric.l2_auto_rules import (MAX_REWEIGHTS, MAX_RULES, PRIMITIVES, REWEIGHT_RANGE, REWEIGHT_STEP,
                                             WID, coerce_params, scored_base_ids, validate)
    rules = [dict(r) for r in rules]
    byid = {r["id"]: r for r in rules}
    applied, refused = [], []
    next_id = max([int(r["id"][1:]) for r in rules if r["id"].startswith("A")] + [0]) + 1
    for e in edits[:MAX_EDITS]:
        act, rid = e["action"], e.get("id", "").strip()
        check = (e.get("check") or "").strip()
        m = re.fullmatch(r"(\w+)\((.*)\)", check)          # "port_side(role=input, side=left)"
        if m:
            check = m.group(1)
            e = {**e, "params": {**{k.strip(): v.strip() for k, v in
                                    (kv.split("=", 1) for kv in m.group(2).split(",") if "=" in kv)},
                                 **(e.get("params") or {})}}
        try:
            if act == "reweight":
                target = rid[1:] if WID.match(rid) else rid
                if target not in scored_base_ids():
                    raise ValueError(f"{target or '?'} is not a base rule with a code check")
                key = f"W{target}"
                if key in supported or key in opposed:
                    raise ValueError(f"{cid} already reweighted {target}")
                cur = next((float(r["weight"]) for r in rules if r["id"] == key), 1.0)
                want = float(e.get("weight", cur))
                new_w = round(min(max(want, cur - REWEIGHT_STEP, REWEIGHT_RANGE[0]), cur + REWEIGHT_STEP,
                                  REWEIGHT_RANGE[1]), 2)
                if new_w == cur:
                    raise ValueError(f"{target} weight stays {cur:g}")
                old = byid.get(key)
                if old is None and sum(1 for r in rules if WID.match(r["id"])) >= MAX_REWEIGHTS:
                    raise ValueError(f"already {MAX_REWEIGHTS} base rules reweighted")
                (supported if new_w > cur else opposed).add(key)
                r = {"id": key, "name": f"L2 weight of {target}", "weight": new_w,
                     "support": int(old.get("support", 0)) + 1 if old else 1,
                     "learned_from": old.get("learned_from", cid) if old else cid, "updated_by": cid}
                if old is None:
                    rules.append(r)
                else:
                    rules[rules.index(old)] = r
                byid[key] = r
                applied.append(f"reweight {target} {cur:g}->{new_w:g}")
            elif act == "add":
                if len([r for r in rules if r["id"].startswith("A")]) >= MAX_RULES:
                    raise ValueError(f"already {MAX_RULES} learned rules")
                params = {}
                if check:
                    if check not in PRIMITIVES:
                        raise ValueError(f"unknown check {check!r}")
                    params, errs = coerce_params(check, e.get("params") or {})
                    if errs:
                        raise ValueError("; ".join(errs))
                    dup = next((r for r in rules if r.get("check") == check and
                                coerce_params(check, {k: v for k, v in r.items() if k in PRIMITIVES[check].params})[0]
                                == params), None)
                    if dup:                                  # same check, same parameters: support it
                        if support(dup):
                            applied.append(f"confirm {dup['id']} (duplicate add)")
                        else:
                            refused.append(f"add: same as {dup['id']}, already supported by {cid}")
                        continue
                r = {"id": f"A{next_id}", "name": e["name"], "definition": e["definition"],
                     **({"check": check} if check else {}), **params, "weight": float(e.get("weight", 1.0)),
                     "support": 1, "learned_from": cid}
                errs = validate(r)
                if errs:
                    raise ValueError("; ".join(errs))
                next_id += 1
                supported.add(r["id"])
                rules.append(r)
                byid[r["id"]] = r
                applied.append(f"add {r['id']}")
            elif rid not in byid:
                raise ValueError(f"no learned rule {rid!r}")
            elif act == "confirm":
                if not support(byid[rid]):
                    raise ValueError(f"already supported by {cid}: confirming again changes nothing")
                applied.append(f"confirm {rid}")
            elif act == "remove":
                r = byid[rid]
                if rid in opposed:
                    raise ValueError(f"{cid} already voted against {rid}")
                opposed.add(rid)
                if int(r.get("support", 1)) >= 3:            # well supported: one figure only weakens it
                    r["support"] = int(r["support"]) - 1
                    r["weight"] = max(0.2, round(float(r.get("weight", 1.0)) - 0.25, 2))
                    r["updated_by"] = cid
                    applied.append(f"weaken {rid}")
                else:
                    rules.remove(r)
                    del byid[rid]
                    applied.append(f"remove {rid}")
            else:                                            # modify
                old = byid[rid]
                new = {"id": rid, "name": e["name"] or old["name"], "definition": e["definition"] or old["definition"],
                       "weight": float(e.get("weight", old.get("weight", 1.0))),
                       "support": int(old.get("support", 1)), "learned_from": old.get("learned_from", cid),
                       "updated_by": cid}
                if check:
                    if check not in PRIMITIVES:
                        raise ValueError(f"unknown check {check!r}")
                    params, errs = coerce_params(check, e.get("params") or {})
                    if errs:
                        raise ValueError("; ".join(errs))
                    new.update(check=check, **params)
                errs = validate(new)
                if errs:
                    raise ValueError("; ".join(errs))
                rules[rules.index(old)] = new
                byid[rid] = new
                applied.append(f"modify {rid}")
        except (ValueError, KeyError, TypeError) as exc:
            refused.append(f"{act} {rid or e.get('name', '')}: {exc}")
    return rules, applied, refused


# ----------------------------------------------------------------------------- the loop

def learn_one(cid: str, batch: str, llm, log) -> dict:
    from agents.rubric.l2_auto_rules import AUTO_RULES_FILE, dump_auto_rules, load_auto_rules
    check_sample(cid)
    led = load_ledger()
    info = led["samples"][cid]
    work = RUNS / batch / "work" / cid
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    snaps = RUNS / batch / "rules"
    snaps.mkdir(parents=True, exist_ok=True)
    # resume point: the rule file as it was before this circuit (restored if a run stopped mid-way)
    start_snap = snaps / f"start_{cid}.yaml"
    if info.get("started") and start_snap.exists():
        shutil.copyfile(start_snap, AUTO_RULES_FILE)
        log.write(json.dumps({"id": cid, "event": "restarted", "why": "interrupted run: rules restored"}) + "\n")
    else:
        shutil.copyfile(AUTO_RULES_FILE, start_snap)
    led["samples"][cid]["started"] = time.strftime("%Y-%m-%dT%H:%M")
    save_ledger(led)
    sp = work / f"{cid}.sp"
    sp.write_text(spice(cid), encoding="ascii")
    figure = POOL / "figures" / f"{cid}.png"
    history: list[dict] = []
    supported: set[str] = set()
    opposed: set[str] = set()
    status = "learned"
    pending = None                 # (rules before, iteration) of edits not yet checked by a drawing

    def revert(it, why):
        dump_auto_rules(pending[0], note=f"reverted after {cid}: its iteration {pending[1]} edits made it undeliverable")
        log.write(json.dumps({"id": cid, "iteration": it, "event": "reverted", "why": why[-300:]}) + "\n")

    for it in range(1, MAX_ITERS + 1):
        out = work / f"iter{it}"
        rep = deliver(sp, out, l2=it > 1)
        if not rep.get("drawing"):
            if pending:
                revert(it, rep.get("_stderr", ""))
            elif it == 1:
                status = "skipped: no drawing"
            pending = None
            break
        drawn_with, pending = pending, None     # this drawing used the edits: they are checked
        png = work / f"iter{it}.png"
        to_png(out / rep["drawing"], png)
        facts, scores = circuit_facts(sp, out / "layout.json")
        outcomes = l2_outcomes(out, sp, rep.get("delivered_from")) if it > 1 else {}
        prompt = build_prompt(f"{info['book']}, page {info['page']}", facts, scores, history, it, outcomes)
        try:
            r = llm.ask(prompt, SCHEMA, system=SYSTEM, images=[figure, png])
        except Exception as exc:                            # noqa: BLE001 (the batch must go on)
            log.write(json.dumps({"id": cid, "iteration": it, "event": "llm_error", "error": str(exc)[:500]}) + "\n")
            if "limit" in str(exc).lower():
                raise
            status = f"error: {str(exc)[:200]}"
            break
        o = r.output
        harm = None
        if drawn_with and history and o["similarity"] < history[-1]["similarity"]:
            # the edits of the previous iteration made the drawing less like the figure: undo them
            # (batch-2 lost similarity on 11 circuits and gained on 3; every change was one step)
            dump_auto_rules(drawn_with[0], note=f"reverted after {cid}: iteration {drawn_with[1]} edits "
                                                f"lowered the similarity")
            harm = {"reverted_iteration": drawn_with[1], "similarity": [history[-1]["similarity"], o["similarity"]]}
            log.write(json.dumps({"id": cid, "iteration": it, "event": "harm_reverted", **harm}) + "\n")
            history[-1]["note"] = " (these edits lowered the similarity and were undone)"
        rules = load_auto_rules()
        new, applied, refused = apply_edits(rules, o["edits"], cid, supported, opposed)
        changed = [a for a in applied if not a.startswith("confirm")]
        if applied:
            dump_auto_rules(new, note=f"last update: {cid} iteration {it}")
            if changed:
                pending = (rules, it)
        version = len(list(snaps.glob("v*.yaml"))) + 1
        shutil.copyfile(AUTO_RULES_FILE, snaps / f"v{version:03d}_{cid}_it{it}.yaml")
        rec = {"id": cid, "iteration": it, "baseline": "L1" if it == 1 else "L1+L2",
               "delivered_from": rep.get("delivered_from"), "similarity": o["similarity"],
               "converged": o["converged"], "differences": o["differences"], "edits": o["edits"],
               "applied": applied, "refused": refused, "harm_reverted": harm, "l2_score": scores["total"], "l2_outcomes": outcomes,
               "rules_after": sum(1 for x in new if x["id"].startswith("A")),
               "reweights": {x["id"][1:]: x["weight"] for x in new if x["id"].startswith("W")}, "cached": r.cached,
               "meta": {k: r.meta.get(k) for k in ("wall_s", "cost_estimate_usd")}}
        log.write(json.dumps(rec, ensure_ascii=False) + "\n")
        log.flush()
        history.append({"iteration": it, "similarity": o["similarity"], "applied": applied})
        print(f"  {cid} it{it}: sim {o['similarity']}/10, applied {applied}, refused {len(refused)}, "
              f"rules {sum(1 for x in new if x['id'].startswith('A'))}", flush=True)
        if o["converged"] or not changed:            # confirmations alone do not change the drawing
            break
    if pending:
        # edits no drawing has used yet (the last iteration, or converged with edits): check them
        rep = deliver(sp, work / "check", l2=True)
        if not rep.get("drawing"):
            revert(pending[1], rep.get("_stderr", ""))
    led = load_ledger()
    led["samples"][cid].update(status=status, iterations=len(history), finished=time.strftime("%Y-%m-%dT%H:%M"),
                               similarity=[h["similarity"] for h in history])
    save_ledger(led)
    return led["samples"][cid]


def prune(since: str, apply: bool) -> list[str]:
    """Drop learned rules that a whole batch never confirmed: present when batch `since` started and
    still at support 1 after it. Keeps the file to fewer, better-supported rules and frees room under
    MAX_RULES. Weight entries (W...) are not touched."""
    from agents.rubric.l2_auto_rules import dump_auto_rules, load_auto_rules
    led = load_ledger()
    first = led["batches"][since]["selected"][0]
    snap = RUNS / since / "rules" / f"start_{first}.yaml"
    if not snap.exists():
        raise SystemExit(f"{snap} missing: batch {since} has not started")
    old = {r["id"] for r in load_auto_rules(snap)}
    rules = load_auto_rules()
    drop = [r["id"] for r in rules
            if r["id"].startswith("A") and r["id"] in old and int(r.get("support", 1)) <= 1]
    print(("pruning" if apply else "would prune"), drop)
    if apply and drop:
        dump_auto_rules([r for r in rules if r["id"] not in drop],
                        note=f"pruned after {since}: {', '.join(drop)} (support 1 for a whole batch)")
    return drop


def check_sample(cid: str) -> None:
    """A rule-pool circuit, never a test circuit (checked again at run time, not only at selection)."""
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    if cid in {r["id"] for r in split["test"]} or cid not in {r["id"] for r in split["rule_pool"]}:
        raise SystemExit(f"{cid} is not a rule-pool circuit: refusing to learn from it")


def run(batch: str, limit: int | None = None) -> None:
    from agents.llm.claude_cli import ClaudeCLI
    if os.environ.get("TEAM4_FINAL_EVAL"):
        raise SystemExit("unset TEAM4_FINAL_EVAL: the learning loop never runs with the test-set switch")
    lock = RUNS / batch / ".lock"
    (RUNS / batch).mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
    except FileExistsError:
        raise SystemExit(f"{lock} exists: another run of this batch is going (delete it if not)")
    try:
        _run(batch, limit, ClaudeCLI)
    finally:
        lock.unlink(missing_ok=True)


def _run(batch: str, limit: int | None, ClaudeCLI) -> None:
    led = load_ledger()
    todo = [i for i in led["batches"][batch]["selected"] if led["samples"][i]["status"] == "selected"][:limit]
    llm = ClaudeCLI(timeout_s=900)
    (RUNS / batch).mkdir(parents=True, exist_ok=True)
    with open(RUNS / batch / "log.jsonl", "a", encoding="utf-8") as log:
        for k, cid in enumerate(todo, 1):
            print(f"[{k}/{len(todo)}] {cid}", flush=True)
            learn_one(cid, batch, llm, log)
    print("done", llm.stats)


def status() -> None:
    from agents.rubric.l2_auto_rules import load_auto_rules
    led = load_ledger()
    from collections import Counter
    print(Counter(v["status"].split(":")[0] for v in led["samples"].values()))
    for r in load_auto_rules():
        print(r["id"], r.get("check", "text"), int(r.get("support", 1)), r["name"])


def main(argv=None) -> int:
    global RUNS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("select")
    s.add_argument("--n", type=int, default=50)
    s.add_argument("--seed", type=int, default=7398)
    s.add_argument("--batch", required=True)
    r = sub.add_parser("run")
    r.add_argument("--batch", required=True)
    r.add_argument("--limit", type=int, default=None, help="process at most this many circuits")
    sub.add_parser("status")
    pr = sub.add_parser("prune", help="drop rules a whole batch never confirmed")
    pr.add_argument("--since", required=True, help="the finished batch the rules had to be confirmed in")
    pr.add_argument("--apply", action="store_true")
    ap.add_argument("--runs", type=Path, default=None, help=f"results folder (default {RUNS.relative_to(PROJECT)})")
    a = ap.parse_args(argv)
    if a.runs is not None:
        RUNS = a.runs.resolve()
    # every subcommand works on the learned-rule experiment, whatever the default (the baseline) is
    from agents.rubric.l2_auto_rules import AUTO_RULES_FILE, ENV, ON
    v = (os.environ.get(ENV) or "").strip()
    if v and v.lower() not in ON and Path(v).resolve() != AUTO_RULES_FILE.resolve():
        raise SystemExit(f"unset {ENV}: the loop reads, writes and draws with {AUTO_RULES_FILE} only")
    os.environ[ENV] = str(AUTO_RULES_FILE)      # one rule file for reading, scoring, drawing and writing
    if a.cmd == "select":
        select(a.n, a.seed, a.batch)
    elif a.cmd == "run":
        run(a.batch, a.limit)
    elif a.cmd == "prune":
        prune(a.since, a.apply)
    else:
        status()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
