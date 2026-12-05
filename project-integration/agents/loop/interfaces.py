"""
What the agent loop needs from the rest of the pipeline, and from its own agents (plan step 4).

    Env       the teammates' modules: route (Yaohui), metrics (Yaohui), verify (Zhaoting), render (Yaohui)
    Critic    finds what breaks the conventions        (rule-based now; vision-language model in step 5)
    Refiner   turns a critique into candidate edits    (rule-based now; language model in step 5)

Stand-ins for Env live in mocks.py; the rule-based critic and refiner in rule_agents.py. Swapping in the
real modules means implementing these protocols, nothing else.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from agents.ir import Layout, Netlist, Structure


@dataclass
class VerifyResult:
    """ok: no net drawn in pieces and every device drawn (the drawing may still short nets:
    `shorts` counts them, and the gates allow no more than the drawing they improve on).
    mismatches: agents.verify.Mismatch items of the netlist read back from the drawing.
    exact: the read-back is the original circuit by typed, pin-aware graph matching (agents/verify/match.py)."""
    ok: bool
    differences: list[str] = field(default_factory=list)
    shorts: int = 0
    mismatches: list = field(default_factory=list)
    exact: bool | None = None


@dataclass
class Critique:
    """One problem with the drawing, grounded in netlist ids (contribution C2)."""
    rule: str                      # rubric id, e.g. "R2"
    targets: list[str]             # device ids and / or net names involved
    message: str                   # human-readable, e.g. "M3 not drawn upright"
    severity: float = 1.0          # how much fixing it should help (rule weight x share of the rule's items)


class Env(Protocol):
    def route(self, n: Netlist, layout: Layout) -> Layout:
        """Return the layout with wires (only the router writes wires)."""

    def metrics(self, n: Netlist, layout: Layout) -> dict[str, float]:
        """Level 1 readability metrics of a routed layout (crossings, overlaps, ...): lower is better."""

    def verify(self, n: Netlist, layout: Layout) -> VerifyResult:
        """Does the routed drawing connect exactly what the netlist connects?"""

    def render(self, n: Netlist, layout: Layout, path: str) -> str:
        """Draw the layout to an image file; return its path."""


class Critic(Protocol):
    def critique(self, n: Netlist, layout: Layout, s: Structure | None) -> list[Critique]: ...


class Refiner(Protocol):
    def propose(self, c: Critique, n: Netlist, layout: Layout, s: Structure | None) -> list[list[dict]]:
        """Candidate edit batches (JSON edits) for one critique, best first."""
