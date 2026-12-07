"""
Keeps the held-out test set out of every model prompt (docs/DEVELOPMENT_PLAN.md, "Requirement:
learning rules from the originals": no picture, netlist or result of a test circuit reaches a
prompt; the code that builds prompts refuses test-set ids).

    check(prompt, system, images)   # raises TestSetLeak if a test id appears

The test ids come from datasets/subsets/l2_rule_split.json ("test"). They are matched in the prompt,
the system prompt and the image file names, written as ag-N or ag_N (the netlist name of a circuit
read from its SPICE file is ag_N). ClaudeCLI.ask calls this before the cache lookup, so a cached
answer cannot be replayed for a test circuit either. There is no switch to turn it off: running a
model on the test set would be a change to this file, visible in review.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

SPLIT_FILE = Path(__file__).resolve().parents[2] / "datasets" / "subsets" / "l2_rule_split.json"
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


def check(prompt: str, system: str = "", images=(), ids: frozenset[str] | None = None) -> None:
    hits = leaked("\n".join([prompt, system, *(Path(p).name for p in images)]), ids)
    if hits:
        raise TestSetLeak(f"held-out test circuit(s) {', '.join(hits)} in a model prompt "
                          "(datasets/subsets/l2_rule_split.json); use the development set")
