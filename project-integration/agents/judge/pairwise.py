"""
The pairwise vision judge (plan step 5; rule R10, contribution C4): two pictures of the same circuit go
to Claude, which says which one reads more like a textbook figure. It needs no reference picture: it
compares two drawings with each other against the conventions, not with a target. Three uses:
  - in the loop: the current layout vs a candidate edit (an optional signal for the gate, gate.py);
  - evaluation: our drawing vs a baseline's, for the same netlist (plan step 6);
  - its own check: a layout vs a copy broken on purpose, where the unbroken one should win
    (agents/eval/judge_calibration.py).

    judge = PairwiseJudge(render=env.render)
    v = judge.compare(netlist, structure, layout_a, layout_b)          # our renderer draws both
    v = judge.compare_pictures(netlist, structure, "a.png", "b.png")
    v.winner      # "A", "B" or "tie"
    v.votes       # each order's answer as "A" / "B" / "tie": [A shown first, B shown first]

Each comparison is asked twice, once in each order, so a habit of picking the first (or second)
picture cancels out. A side wins with both votes, or with one vote and a tie; votes for different
sides make a tie. `strong` means both orders chose the same side, which is what the gate requires.
Both pictures of a pair must come from the same renderer, or the judge could pick by drawing style.
"""
from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from agents.critic.vision_critic import RULE_IDS, circuit_text, rules_text
from agents.ir import Layout, Netlist, Structure
from agents.llm.claude_cli import ClaudeCLI

SYSTEM = (Path(__file__).with_name("prompts") / "judge_system.md").read_text(encoding="utf-8")
PICTURES = ["picture1", "picture2"]

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "differences": {                      # first, so the decision follows from them
            "type": "array", "maxItems": 6,
            "items": {
                "type": "object",
                "properties": {
                    "rule": {"type": "string", "enum": RULE_IDS + ["other"]},
                    "what": {"type": "string"},
                    "better": {"type": "string", "enum": PICTURES + ["neither"]},
                },
                "required": ["rule", "what", "better"],
                "additionalProperties": False,
            },
        },
        "winner": {"type": "string", "enum": PICTURES + ["no_difference"]},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        "reason": {"type": "string"},
    },
    "required": ["differences", "winner", "confidence", "reason"],
    "additionalProperties": False,
}


def build_prompt(n: Netlist, s: Structure | None) -> str:
    """The same text for both orders: only the order of the two pictures changes."""
    return (
        "The two drawings are the files picture1.png and picture2.png in the current folder. "
        "Open both with the Read tool.\n\n"
        f"Circuit: {n.name}\n{circuit_text(n, s)}\n\n"
        "Drawing conventions (SYM and GRP are correctness; R1-R15 are textbook conventions):\n"
        f"{rules_text()}\n\n"
        "Which drawing reads more like a textbook figure of this circuit? "
        "List the differences that matter, then decide."
    )


def vote(answer: str, first: str) -> str:
    """One order's answer as a side: `first` is the side ("A" or "B") shown as picture1."""
    if answer == "no_difference":
        return "tie"
    second = "B" if first == "A" else "A"
    return first if answer == "picture1" else second


def combine(votes: list[str]) -> str:
    total = sum(+1 if v == "A" else -1 if v == "B" else 0 for v in votes)
    return "A" if total > 0 else "B" if total < 0 else "tie"


@dataclass
class Verdict:
    winner: str                    # "A", "B" or "tie"
    votes: list[str]               # [A shown first, B shown first]
    answers: list[dict]            # the model's two answers (differences, winner, confidence, reason)
    keys: list[str]                # cache keys of the two calls
    cached: list[bool]

    @property
    def consistent(self) -> bool:   # both orders gave the same side (or both no difference)
        return self.votes[0] == self.votes[1]

    @property
    def strong(self) -> bool:       # both orders chose the same side
        return self.consistent and self.votes[0] != "tie"

    def summary(self) -> dict:
        return {"winner": self.winner, "votes": self.votes, "strong": self.strong,
                "reasons": [a["reason"] for a in self.answers], "keys": self.keys}


@dataclass
class PairwiseJudge:
    llm: ClaudeCLI = field(default_factory=ClaudeCLI)
    render: Callable[[Netlist, Layout, str], str] | None = None   # e.g. env.render(n, layout, path)
    last: Verdict | None = None

    def compare_pictures(self, n: Netlist, s: Structure | None, a: str | Path, b: str | Path) -> Verdict:
        prompt = build_prompt(n, s)
        r1 = self.llm.ask(prompt, JUDGE_SCHEMA, system=SYSTEM, images=[Path(a), Path(b)])   # A first
        r2 = self.llm.ask(prompt, JUDGE_SCHEMA, system=SYSTEM, images=[Path(b), Path(a)])   # B first
        votes = [vote(r1.output["winner"], "A"), vote(r2.output["winner"], "B")]
        self.last = Verdict(combine(votes), votes, [r1.output, r2.output], [r1.key, r2.key], [r1.cached, r2.cached])
        return self.last

    def compare(self, n: Netlist, s: Structure | None, a: Layout, b: Layout) -> Verdict:
        """Draw both layouts (already routed) with the same renderer, then compare the pictures."""
        if self.render is None:
            raise ValueError("PairwiseJudge.compare needs `render`")
        tmp = Path(tempfile.mkdtemp(prefix="nsv-judge-"))
        try:
            pa = self.render(n, a, str(tmp / "a.png"))
            pb = self.render(n, b, str(tmp / "b.png"))
            return self.compare_pictures(n, s, pa, pb)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def prefers(self, n: Netlist, s: Structure | None, candidate: Layout, current: Layout) -> bool:
        """The gate's question: does the judge prefer the candidate in both orders?"""
        v = self.compare(n, s, candidate, current)
        return v.strong and v.winner == "A"
