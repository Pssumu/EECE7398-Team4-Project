"""
Keeps the held-out test set out of every model prompt (docs/DEVELOPMENT_PLAN.md, "Requirement:
learning rules from the originals": no picture, netlist or result of a test circuit reaches a
prompt; the code that builds prompts refuses test-set ids).

    check(prompt, system, images)   # raises TestSetLeak if a test id appears

The test ids come from datasets/subsets/l2_rule_split.json ("test"). They are matched in the prompt,
the system prompt and the image file names, written as ag-N or ag_N (the netlist name of a circuit
read from its SPICE file is ag_N). ClaudeCLI.ask calls this before the cache lookup, so a cached
answer cannot be replayed for a test circuit either.

Final evaluation (docs/L2_RULES_DISCUSSION_CN.md 10.9, decision D5) is the one exception, and it is
explicit: TEAM4_FINAL_EVAL must name the freeze record in datasets/subsets/final_eval_freeze.json,
and the rule files must still match the hashes recorded there (frozen rules). Then a prompt naming
test ids is allowed, and each such prompt is logged (ids, time, prompt hash) to the record's log
file. Anything else - the variable unset, another value, a changed rule file - refuses as before.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPLIT_FILE = ROOT / "datasets" / "subsets" / "l2_rule_split.json"
FREEZE_FILE = ROOT / "datasets" / "subsets" / "final_eval_freeze.json"
FROZEN_FILES = ("agents/rubric/l2_rules.yaml", "agents/rubric/rubric.yaml", "agents/rubric/l2_auto_rules.yaml")
AUTO_RULES_FILE = "agents/rubric/l2_auto_rules.yaml"
ID = re.compile(r"(?<![A-Za-z0-9])ag[-_](\d+)(?![0-9])", re.IGNORECASE)


class TestSetLeak(RuntimeError):
    """A held-out test circuit was about to reach a model prompt."""


@lru_cache(maxsize=None)
def test_ids(path: Path = SPLIT_FILE) -> frozenset[str]:
    if not path.exists():
        return frozenset()
    return frozenset(t["id"] for t in json.loads(path.read_text(encoding="utf-8"))["test"])


def leaked(text: str, ids: frozenset[str] | None = None) -> list[str]:
    ids = test_ids() if ids is None else ids
    return sorted({f"ag-{m.group(1)}" for m in ID.finditer(text)} & ids)


def file_hashes() -> dict[str, str]:
    return {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FROZEN_FILES}


def final_eval() -> dict | None:
    """The freeze record if final evaluation is switched on, else None. Raises when the switch names a
    record that does not exist or the rule files changed since the freeze."""
    name = os.environ.get("TEAM4_FINAL_EVAL")
    if not name:
        return None
    freeze = FREEZE_FILE
    records = json.loads(freeze.read_text(encoding="utf-8")) if freeze.exists() else {}
    rec = records.get(name)
    if rec is None:
        raise TestSetLeak(f"TEAM4_FINAL_EVAL={name!r} names no freeze record in {freeze.name}")
    now = file_hashes()
    # a record made before the learned rules existed (docs/L2_AUTO_RULES.md) froze the base rules
    # only: it then holds only while the learned rules are switched off
    if AUTO_RULES_FILE not in rec["files"]:
        from agents.rubric.l2_auto_rules import auto_rules_enabled
        if auto_rules_enabled():
            raise TestSetLeak(f"final evaluation {name!r} predates the learned rules: set TEAM4_L2_AUTO_RULES=off")
        now.pop(AUTO_RULES_FILE, None)
    if now != rec["files"]:
        changed = sorted(f for f in now if now[f] != rec["files"].get(f))
        raise TestSetLeak(f"final evaluation {name!r}: rule files changed since the freeze: {changed}")
    return {"name": name, **rec}


def check(prompt: str, system: str = "", images=(), ids: frozenset[str] | None = None) -> None:
    hits = leaked("\n".join([prompt, system, *(Path(p).name for p in images)]), ids)
    if hits and (rec := final_eval()) is not None:
        log = Path(rec["log"]) if Path(rec["log"]).is_absolute() else ROOT / rec["log"]
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "ids": hits,
                                "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()}) + "\n")
        return
    if hits:
        raise TestSetLeak(f"held-out test circuit(s) {', '.join(hits)} in a model prompt "
                          "(datasets/subsets/l2_rule_split.json); use the development set")
