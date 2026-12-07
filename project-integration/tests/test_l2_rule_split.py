"""The frozen L2 rule split (datasets/subsets/l2_rule_split.json) and the prompt guard that keeps
its test set out of every model call (agents/llm/split_guard.py)."""
import json

import pytest

from agents.llm import split_guard
from agents.llm.claude_cli import ClaudeCLI
from agents.llm.split_guard import SPLIT_FILE, TestSetLeak

SPLIT = json.loads(SPLIT_FILE.read_text(encoding="utf-8"))
TEST = [t["id"] for t in SPLIT["test"]]


def test_roles_are_disjoint_and_counted():
    dev, test, pool = set(SPLIT["development"]), set(TEST), {r["id"] for r in SPLIT["rule_pool"]}
    assert not dev & test and not dev & pool and not test & pool
    assert set(SPLIT["proto20"]) <= dev
    assert SPLIT["counts"] == {"development": len(dev), "proto20": len(SPLIT["proto20"]),
                               "test": len(test), "rule_pool": len(pool)}
    assert len(dev) == 189 and len(test) == 56


def test_test_set_leaves_out_camenzind_and_source_as_resistor():
    assert all(not t["book"].startswith("Camenzind") for t in SPLIT["test"])
    assert all(not r["book"].startswith("Camenzind") for r in SPLIT["rule_pool"])
    assert all("[source-as-resistor]" not in t["check"] for t in SPLIT["test"])


def test_guard_finds_test_ids_in_both_spellings():
    tid = TEST[0]
    n = tid.split("-")[1]
    assert split_guard.leaked(f"Circuit: ag_{n}") == [tid]
    assert split_guard.leaked(f"see {tid}.png") == [tid]
    assert split_guard.leaked(f"xag-{n} ag-{n}x", frozenset({tid})) == [tid]   # boundary before only
    assert split_guard.leaked(f"ag-{n}7", frozenset({tid})) == []               # a longer number is another id
    assert split_guard.leaked("Circuit: " + SPLIT["development"][0]) == []


def test_ask_refuses_a_test_circuit_before_the_cache(tmp_path):
    llm = ClaudeCLI(cache_dir=tmp_path, offline=True)
    with pytest.raises(TestSetLeak):
        llm.ask(f"Circuit: {TEST[0].replace('-', '_')}", {"type": "object"})
    img = tmp_path / f"{TEST[0]}.png"
    img.write_bytes(b"x")
    with pytest.raises(TestSetLeak):
        llm.ask("Open picture1.png", {"type": "object"}, images=[img])


def test_ask_lets_development_circuits_through(tmp_path):
    from agents.llm.claude_cli import LLMError
    llm = ClaudeCLI(cache_dir=tmp_path, offline=True)
    with pytest.raises(LLMError):                       # offline cache miss, not a leak
        llm.ask("Circuit: ag_" + SPLIT["development"][0].split("-")[1], {"type": "object"})


def test_final_evaluation_switch_needs_a_matching_freeze(tmp_path, monkeypatch):
    """D5: test ids reach a prompt only with TEAM4_FINAL_EVAL naming a freeze record whose rule-file
    hashes still match; each allowed prompt is logged."""
    import json
    freeze, log = tmp_path / "freeze.json", tmp_path / "prompts.jsonl"
    freeze.write_text(json.dumps({"t1": {"files": split_guard.file_hashes(), "log": str(log)}}))
    monkeypatch.setattr(split_guard, "FREEZE_FILE", freeze)
    prompt = f"Circuit: {TEST[0].replace('-', '_')}"
    monkeypatch.delenv("TEAM4_FINAL_EVAL", raising=False)
    with pytest.raises(TestSetLeak):
        split_guard.check(prompt)                                   # off: refused as before
    monkeypatch.setenv("TEAM4_FINAL_EVAL", "other")
    with pytest.raises(TestSetLeak):
        split_guard.check(prompt)                                   # no such record
    monkeypatch.setenv("TEAM4_FINAL_EVAL", "t1")
    split_guard.check(prompt)                                       # allowed and logged
    rows = log.read_text().splitlines()
    assert len(rows) == 1 and json.loads(rows[0])["ids"] == [TEST[0]]
    stale = {"t1": {"files": {f: "0" * 64 for f in split_guard.FROZEN_FILES}, "log": str(log)}}
    freeze.write_text(json.dumps(stale))
    with pytest.raises(TestSetLeak):
        split_guard.check(prompt)                                   # rule files changed since the freeze
