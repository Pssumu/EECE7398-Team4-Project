"""
The L1 layout optimisation agent on a language model (proposal stage 5): Claude gets the picture of
the current drawing, the netlist and structure, the exact placement, the readability metrics, the
evaluation's recommendations and the candidates refused last time with their reasons, and returns
up to three candidate edit batches in the geometric part of the edit language. The L1 loop
(agents/l1/loop.py) applies, routes, verifies and gates them. A drop-in for RuleL1Agent.

    agent = ModelL1Agent(render=lambda n, l: env.render(n, l, "cur.png"))
    result = run_l1(netlist, layout, structure, env, agent)

Every edit is checked by agents.dsl.edits.parse_edit (strict); a candidate with an invalid edit is
dropped and recorded in `invalid`. Answers are cached (agents/llm/claude_cli.py), so a rerun replays.
"""
from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from agents.critic.vision_critic import circuit_text
from agents.dsl.edits import GEOMETRIC, EditError, describe_ops, edit_schema, edit_to_dict, parse_edit
from agents.place.order import scopes
from agents.ir import Layout, Netlist, Structure
from agents.l1.loop import HARD_WEIGHT, L1View
from agents.llm.claude_cli import ClaudeCLI, LLMResult
from agents.refiner.llm_refiner import drawing_text

SYSTEM = (Path(__file__).with_name("prompts") / "l1_system.md").read_text(encoding="utf-8")
MAX_CANDIDATES = 3
MAX_RECOMMENDATIONS = 25
MAX_REFUSED = 6

SCHEMA = {
    "type": "object",
    "properties": {
        "candidates": {
            "type": "array", "maxItems": MAX_CANDIDATES,
            "items": {
                "type": "object",
                "properties": {"why": {"type": "string"},
                               "edits": {"type": "array", "minItems": 1, "maxItems": 8, "items": edit_schema(GEOMETRIC)}},
                "required": ["why", "edits"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["candidates"],
    "additionalProperties": False,
}

NAMES = {"device_overlaps": "parts overlapping", "through_symbols": "wires through parts",
         "net_contacts": "wires of two nets touching", "label_clashes": "name tags on another net's pin",
         "crossings": "crossings", "text_clashes": "names in the way",
         "wire_length": "wire length", "bends": "bends", "area": "drawing area"}


def build_prompt(n: Netlist, layout: Layout, s: Structure | None, view: L1View) -> str:
    m = view.metrics
    metrics = ", ".join(f"{NAMES[k]} {m.get(k, 0):g}" for k in [*HARD_WEIGHT, "wire_length", "bends", "area"])
    recs = view.recommendations[:MAX_RECOMMENDATIONS]
    lines = [f"  [{k}] {c.message}" for k, c in enumerate(recs, 1)]
    if len(view.recommendations) > len(recs):
        lines.append(f"  ... and {len(view.recommendations) - len(recs)} smaller ones")
    refused = "\n".join(f"  {r['edits']}: {r['why']}" for r in view.refused[:MAX_REFUSED]) or "  (none)"
    return (
        "The picture of the current drawing is the file picture1.png in the current folder. Open it with the Read tool.\n\n"
        f"Circuit: {n.name}\n{circuit_text(n, s)}\n\n"
        f"Current drawing:\n{drawing_text(n, layout)}\n\n"
        f"Readability now: {metrics}.\n\n"
        f"Problems found (most severe first):\n" + "\n".join(lines) + "\n\n"
        f"Refused last time:\n{refused}\n\n"
        "Edit operators (JSON objects with an \"op\" field and these fields):\n"
        f"{describe_ops(GEOMETRIC)}\n"
        f"REORDER scopes in this drawing: {', '.join(f'{k} ({c} columns)' for k, c in scopes(n, layout, s)) or 'none'}.\n"
        "MOVE offsets at most 60; pitch 2..30; gap 1..20.\n\n"
        "Return up to 3 candidate edit batches, best first."
    )


def default_render(env) -> Callable[[Netlist, Layout], str]:
    tmp = Path(tempfile.gettempdir()) / "nsv-l1"
    tmp.mkdir(exist_ok=True)
    return lambda n, layout: env.render(n, layout, str(tmp / f"{n.name}.png"))


@dataclass
class ModelL1Agent:
    render: Callable[[Netlist, Layout], str]
    llm: ClaudeCLI = field(default_factory=ClaudeCLI)
    last: LLMResult | None = None
    invalid: list = field(default_factory=list)          # (iteration, candidate, parse error)
    calls: list = field(default_factory=list)            # (iteration, cached, why per candidate)

    def propose(self, n: Netlist, layout: Layout, s: Structure | None, view: L1View) -> list[list[dict]]:
        png = self.render(n, layout)
        self.last = self.llm.ask(build_prompt(n, layout, s, view), SCHEMA, system=SYSTEM, images=[Path(png)])
        self.calls.append((view.iteration, self.last.cached, [c["why"] for c in self.last.output["candidates"]]))
        out = []
        for cand in self.last.output["candidates"]:
            try:
                out.append([edit_to_dict(parse_edit(e)) for e in cand["edits"]])
            except EditError as err:
                self.invalid.append((view.iteration, cand, str(err)))
        return out
