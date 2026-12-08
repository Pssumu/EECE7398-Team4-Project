"""
The L2 rule file (docs/L2_RULES_DISCUSSION_CN.md): agents/rubric/l2_rules.yaml changes or adds
rubric entries for Level 2 only. Level 1 keeps reading rubric.yaml alone (its rubric guard and
`--objective score` stay as they were).

    rules = load_l2_rules()                     # rubric.yaml, then l2_rules.yaml on top, by id
    results, total = l2_score_all(n, layout, s) # the L2 score: same checks, L2 weights

How an entry in l2_rules.yaml acts:
  - an id that rubric.yaml has: the fields it gives (definition, name, weight, ...) replace those
    of rubric.yaml; the fields it leaves out are kept. A definition reaches the prompts of the
    vision critic, the refiner and the judge; a weight reaches the L2 score (gate) and the
    severity order of the rule critic.
  - a new id: added after the others. It reaches the prompts and the critic's rule list; the L2
    score counts it only if it has a code check (CHECKS or L2_CHECK_ADDITIONS below); without one
    the rule guides the model and cannot by itself get an edit accepted.

L2's check registry (l2_checks): the shared agents/rubric/checks.py CHECKS, with
  - L2_CHECK_OVERRIDES: an L2-only check in place of a shared one, by id (R14: clocks filled, the
    Razavi house style, decided 2026-12-06), and
  - L2_CHECK_ADDITIONS: checks only L2 has (none yet; N1 may come), counted only when the L2 rules
    have an entry with that id, so a rule file that leaves one out does not score it.
CHECKS itself is never changed: it is also Level 1's rubric guard.

TEAM4_L2_RULES=<path> points to another L2 rule file (experiments); unset, the default is used.

Learned rules (agents/rubric/l2_auto_rules.yaml, docs/L2_AUTO_RULES.md) are a peer of this file:
load_l2_rules() appends them after the base rules (their ids A1, A2, ... never touch a base id) and
l2_checks() adds their primitive checks, so the critic, refiner, judge and L2 score see both sets
the same way. W<id> entries of that file change a base rule's weight in the L2 score only (Level 1
scores with rubric.yaml alone). TEAM4_L2_AUTO_RULES=off leaves all of it out (the base implementation alone).
"""
from __future__ import annotations

import os
from pathlib import Path

from agents.ir import Layout, NetRole, Netlist, PortStyle, Structure
from agents.rubric.checks import CHECKS, CheckResult, load_rubric, port_style_check, score_all

L2_RULES_FILE = Path(__file__).with_name("l2_rules.yaml")
ENV = "TEAM4_L2_RULES"


def l2_rules_path() -> Path:
    return Path(os.environ.get(ENV) or L2_RULES_FILE)


def load_l2_rules(path: Path | str | None = None) -> list[dict]:
    """rubric.yaml with the L2 rule file applied on top, by id (rubric.yaml order, new ids last)."""
    merged = {r["id"]: dict(r) for r in load_rubric()}
    for r in load_rubric(Path(path) if path is not None else l2_rules_path()):
        rid = r.get("id")
        if not rid:
            raise ValueError(f"L2 rule without an id: {r}")
        if "weight" in r and not isinstance(r["weight"], float):
            raise ValueError(f"L2 rule {rid}: weight must be a number, got {r['weight']!r}")
        merged.setdefault(rid, {}).update(r)
    from agents.rubric.l2_auto_rules import WID, load_auto_rules
    for r in load_auto_rules():
        if (m := WID.match(r["id"])):                 # an L2 weight adjustment of a base rule
            if m.group(1) not in merged:
                raise ValueError(f"{r['id']}: no base rule {m.group(1)}")
            merged[m.group(1)]["weight"] = float(r["weight"])
            continue
        if r["id"] in merged:
            raise ValueError(f"learned rule {r['id']} reuses an id of the base rules")
        merged[r["id"]] = dict(r)
    return list(merged.values())


# R14's target style per port role in Level 2: the Razavi house style (signal ports open, bias and
# clocks filled). The L2 R14 check and RuleRefiner._r14 both read it.
L2_PORT_STYLE = {NetRole.INPUT: PortStyle.OPEN, NetRole.OUTPUT: PortStyle.OPEN,
                 NetRole.CLOCK: PortStyle.FILLED, NetRole.BIAS: PortStyle.FILLED}


def l2_r14_port_styles(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """Signal inputs and outputs as open circles; bias inputs and clocks as filled dots (Razavi)."""
    return port_style_check(n, layout, s, L2_PORT_STYLE)


L2_CHECK_OVERRIDES = {"R14": l2_r14_port_styles}
L2_CHECK_ADDITIONS: dict = {}


def l2_checks(rules: list[dict] | None = None) -> dict:
    """The checks the L2 score runs: CHECKS with L2's overrides, plus the L2-only checks whose id
    the L2 rules list. A copy: CHECKS is left as it is."""
    ids = {r["id"] for r in (rules if rules is not None else load_l2_rules())}
    checks = {**CHECKS, **L2_CHECK_OVERRIDES}
    checks.update({cid: fn for cid, fn in L2_CHECK_ADDITIONS.items() if cid in ids})
    from agents.rubric.l2_auto_rules import auto_checks
    rules = rules if rules is not None else load_l2_rules()
    checks.update(auto_checks(rules))
    return checks


def l2_score_all(n: Netlist, layout: Layout, s: Structure | None = None,
                 rules: list[dict] | None = None) -> tuple[dict[str, CheckResult], float | None]:
    """The score the L2 gate compares: L2's checks (l2_checks) with the L2 rules' weights."""
    rules = rules or load_l2_rules()
    return score_all(n, layout, s, rubric=rules, checks=l2_checks(rules))
