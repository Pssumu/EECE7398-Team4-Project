"""
Known-answer test for the pairwise judge (plan steps 5-6, contribution C4). A dataset circuit's gallery
layout and a copy broken in one known way (perturb.py) are routed and drawn by the same renderer, and
the judge should prefer the original. Controls: the same picture twice, where the right answer is no
difference (it shows whether the judge invents differences or favours a position).

Drawing a gallery layout with our renderer is allowed here only as a test drawing (Alessio,
2026-11-30): both pictures of a pair must come from one renderer, or the judge could pick by style.
The datasets keep the site's pictures.

    pairs = known_answer_pairs(per_rule=2)        # [{circuit, rule, netlist, structure, original, broken}]
    summary = summarize(records)                  # records: one per pair, see scripts/check_judge.py
"""
from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

from agents.eval.gallery_adapter import load_gallery
from agents.eval.perturb import L2_BREAKS
from agents.loop.mocks import MockEnv
from agents.rubric.l2_rules import l2_checks
from agents.rubric.structural import ALL_CHECKS
from agents.rubric.structure_lite import analyze

ROOT = Path(__file__).resolve().parents[2]
# R12 is left out: the stand-in router redraws every wire, so the added stub does not survive routing.
JUDGE_BREAKS = [r for r in L2_BREAKS if r != "R12"]


def dataset_circuits(ids: list[str] | None = None) -> list[tuple[str, Path]]:
    out = []
    for index in sorted((ROOT / "datasets").glob("*/index.json")):
        for rec in json.loads(index.read_text(encoding="utf-8"))["circuits"]:
            if ids is None or rec["id"] in ids:
                out.append((rec["id"], ROOT / "datasets" / rec["gallery_entry"]))
    return sorted(set(out))


def known_answer_pairs(per_rule: int = 2, seed: int = 0, ids: list[str] | None = None,
                       env=None, rules: list[str] = JUDGE_BREAKS) -> list[dict]:
    """For each rule, `per_rule` circuits (random order, fixed seed; circuits used least so far first)
    whose original passes the rule's check, whose broken copy fails it, and where both copies route
    with every connection made. Checks and breaks are Level 2's (R14: clocks filled)."""
    env = env or MockEnv()
    checks = {**ALL_CHECKS, **l2_checks()}      # the judge serves Level 2: its R14 (clocks filled)
    order = dataset_circuits(ids)
    random.Random(seed).shuffle(order)
    loaded: dict[str, tuple] = {}
    used: Counter = Counter()
    pairs = []
    for rule in rules:
        k = 0
        for cid, path in sorted(order, key=lambda c: used[c[0]]):       # stable: keeps the shuffle
            if cid not in loaded:
                n, layout, _ = load_gallery(path)
                loaded[cid] = (n, layout, analyze(n))
            n, layout, s = loaded[cid]
            check = checks[rule]
            if check(n, layout, s).score != 1:
                continue
            broken = L2_BREAKS[rule](n, layout, s)
            if broken is None or check(n, broken, s).score == 1:
                continue
            a, b = env.route(n, layout), env.route(n, broken)
            if not (env.verify(n, a).ok and env.verify(n, b).ok):
                continue
            pairs.append({"circuit": cid, "rule": rule, "netlist": n, "structure": s, "original": a, "broken": b})
            used[cid] += 1
            k += 1
            if k == per_rule:
                break
    return pairs


def changed_items(p: dict) -> dict:
    """What a pair's break changed. whole: the whole drawing (R3 mirrored, R13 spread); devices:
    {id: ["moved +dx, +dy" | "flipped" | "body shown/hidden"]}; ports: {net: (old style, new style)};
    removed: nets whose label or port was removed; rails: supply/ground nets moved (R1).
    Port moves are left out: the router keeps ports attached to the device that moved."""
    from agents.rubric.structure_lite import rails
    o, b = p["original"], p["broken"]
    out = {"whole": p["rule"] in ("R3", "R13"), "devices": {}, "ports": {}, "removed": [], "rails": []}
    pb = {x.device: x for x in b.placements}
    for x in o.placements:
        y = pb.get(x.device)
        if y is None or x == y:
            continue
        bits = []
        if (x.x, x.y) != (y.x, y.y):
            bits.append(f"moved {y.x - x.x:+d}, {y.y - x.y:+d}")
        if (x.rotation, x.mirror) != (y.rotation, y.mirror):
            bits.append("flipped")
        if x.show_body != y.show_body:
            bits.append("body " + ("shown" if y.show_body else "hidden"))
        out["devices"][x.device] = bits
    po = {x.net: x for x in o.ports}
    for x in b.ports:
        if x.net in po and po[x.net].style != x.style:
            out["ports"][x.net] = (po[x.net].style.value, x.style.value)
    gone = ({lb.net for lb in o.labels} - {lb.net for lb in b.labels}) | (set(po) - {x.net for x in b.ports})
    out["removed"] = sorted(gone)
    if p["rule"] == "R1":
        supply, ground = rails(p["netlist"])
        out["rails"] = sorted(supply | ground)
    return out


def changed_names(ch: dict) -> set[str]:
    """Device and net names a critique of this break would name."""
    return set(ch["devices"]) | set(ch["ports"]) | set(ch["removed"]) | set(ch["rails"])


def summarize(records: list[dict]) -> dict:
    """records: {kind: known_answer|control, rule, winner: original|broken|tie|same picture..., votes,
    strong, answers}. Vote "A" is the original (or the first copy of a control)."""
    pairs = [r for r in records if r["kind"] == "known_answer" and "error" not in r]
    controls = [r for r in records if r["kind"] == "control" and "error" not in r]
    answers = [a for r in pairs for a in r["answers"]]
    picks = Counter(a["winner"] for a in answers)
    sided = picks["picture1"] + picks["picture2"]

    def tally(rs):
        return {"pairs": len(rs),
                "original": sum(r["winner"] == "A" for r in rs),
                "original_both_orders": sum(r["winner"] == "A" and r["strong"] for r in rs),
                "broken": sum(r["winner"] == "B" for r in rs),
                "tie": sum(r["winner"] == "tie" for r in rs),
                "order_consistent": sum(r["votes"][0] == r["votes"][1] for r in rs),
                "names_the_broken_rule": sum(r["names_rule"] for r in rs)}
    return {
        "known_answer": tally(pairs),
        "per_rule": {rule: tally([r for r in pairs if r["rule"] == rule]) for rule in dict.fromkeys(r["rule"] for r in pairs)},
        "position": {"answers": len(answers), "picture1": picks["picture1"], "picture2": picks["picture2"],
                     "no_difference": picks["no_difference"],
                     "picture1_share_of_sided": round(picks["picture1"] / sided, 3) if sided else None},
        "controls": {"pairs": len(controls),
                     "no_difference_both_orders": sum(r["votes"] == ["tie", "tie"] for r in controls)},
        "errors": sum("error" in r for r in records),
    }


# rules that describe the same break under another name: a differential pair turned around is both
# R4 and SYM (ag-1053 in the first calibration, docs/PROGRESS.md)
SAME_BREAK = {"R4": {"R4", "SYM"}, "SYM": {"SYM", "R4", "R11"}, "R11": {"R11", "SYM"}}


def names_rule(rule: str, answers: list[dict]) -> bool:
    """Does any answer list a difference under the broken rule (or a rule naming the same break)?"""
    want = SAME_BREAK.get(rule, {rule})
    return any(d.get("rule") in want for a in answers for d in a.get("differences", []))


# what the judge must show before the formal delivery uses it (decision D3)
THRESHOLDS = {"original_both_orders": 0.85, "broken": 0, "controls_no_difference": 0.75,
              "picture1_share": (0.35, 0.65), "min_pairs": 16, "min_rules": 8, "min_controls": 4}


def passes(summary: dict, t: dict = THRESHOLDS) -> bool:
    """At least 16 scored pairs over at least 8 rules and 4 controls (Codex review: a pass needs a
    sample); the original preferred in both orders on at least 85 % of the pairs, never the broken
    copy, "no difference" in both orders on at least 75 % of the controls, no position habit, no errors."""
    ka, c, pos = summary["known_answer"], summary["controls"], summary["position"]
    share = pos["picture1_share_of_sided"]
    return (ka["pairs"] >= t["min_pairs"] and len(summary["per_rule"]) >= t["min_rules"]
            and c["pairs"] >= t["min_controls"]
            and ka["original_both_orders"] >= t["original_both_orders"] * ka["pairs"]
            and ka["broken"] <= t["broken"]
            and c["pairs"] > 0 and c["no_difference_both_orders"] >= t["controls_no_difference"] * c["pairs"]
            and share is not None and t["picture1_share"][0] <= share <= t["picture1_share"][1]
            and summary["errors"] == 0)
