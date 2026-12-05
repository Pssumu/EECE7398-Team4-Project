"""
The language-model refiner (plan step 5): one critique plus the current placement (exact pin
coordinates) and the operator list go to Claude, which returns up to three candidate edit batches in
the edit language. Every edit is checked by agents.dsl.edits.parse_edit (strict); a candidate with
an invalid edit is dropped and recorded. A drop-in for RuleRefiner (same `propose()` interface);
the gate decides which candidate, if any, is accepted.

    refiner = LLMRefiner()
    batches = refiner.propose(critique, netlist, layout, structure)    # -> [[{"op": ...}, ...], ...]

The refiner gets no picture: placements and pin coordinates are what an edit needs.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from agents.critic.vision_critic import circuit_text, rules_text
from agents.dsl.edits import EditError, describe_ops, edit_schema, edit_to_dict, parse_edit
from agents.ir import SYMBOLS, Layout, Netlist, Structure, pin_position
from agents.llm.claude_cli import ClaudeCLI, LLMResult
from agents.loop.interfaces import Critique

SYSTEM = (Path(__file__).with_name("prompts") / "refiner_system.md").read_text(encoding="utf-8")
MAX_CANDIDATES = 3
MAX_FEEDBACK = 6

REFINER_SCHEMA = {
    "type": "object",
    "properties": {
        "candidates": {
            "type": "array", "maxItems": MAX_CANDIDATES,
            "items": {
                "type": "object",
                "properties": {"why": {"type": "string"},
                               "edits": {"type": "array", "minItems": 1, "maxItems": 8, "items": edit_schema()}},
                "required": ["why", "edits"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["candidates"],
    "additionalProperties": False,
}


def drawing_text(n: Netlist, layout: Layout) -> str:
    types = {d.id: d.type for d in n.devices}
    lines = ["Parts (name type at (x, y), rotation, mirror; absolute pin positions):"]
    for p in layout.placements:
        t = types.get(p.device)
        if t is None or t not in SYMBOLS:
            continue
        pins = " ".join(f"{pin}=({x},{y})" for pin in SYMBOLS[t].pins for x, y in [pin_position(p, t, pin)])
        body = "" if p.show_body is None else f", body {'drawn' if p.show_body else 'hidden'}"
        lines.append(f"  {p.device} {t.value} at ({p.x},{p.y}), rot {p.rotation}, mirror "
                     f"{p.mirror.value if hasattr(p.mirror, 'value') else p.mirror}{body}; {pins}")
    if layout.ports:
        lines.append("Ports: " + "; ".join(f"{q.net} at ({q.x},{q.y}) {q.style.value if q.style else ''}".strip()
                                         for q in layout.ports))
    if layout.labels:
        lines.append("Name labels: " + "; ".join(f"{lb.net} at ({lb.x},{lb.y})" for lb in layout.labels))
    if layout.rails:
        lines.append("Rails: " + "; ".join(f"{r.net} at y={r.y}, x {r.x_min}..{r.x_max}" for r in layout.rails))
    return "\n".join(lines)


def build_prompt(c: Critique, n: Netlist, layout: Layout, s: Structure | None,
                 feedback: list[dict] | None = None) -> str:
    placed = {p.device for p in layout.placements}
    aux = [i for i in s.bias_devices if i in placed] if s is not None else []
    core = [i for st in s.stages for i in st.devices if i in placed] if s is not None else []
    bias_hint = ('PLACE_BIAS is unavailable: the structure has no placed auxiliary devices or no '
                 'placed signal-stage devices. Use other applicable edits, or return no candidates.'
                 if not aux or not core else
                 'PLACE_BIAS can only move the auxiliary devices identified in the supplied structure.')
    refused = ''
    if feedback:
        lines = [f"  {json.dumps(x['edits'], ensure_ascii=False)}: {x['reason']}"
                 for x in feedback[-MAX_FEEDBACK:]]
        refused = ('\nPreviously rejected candidates for this critique on this layout:\n' +
                   '\n'.join(lines) + '\nUse the reasons to propose materially different candidates.\n')
    return (
        f"Critique to fix: {c.rule}: {c.message} (involves {', '.join(c.targets) or 'the whole drawing'})\n\n"
        f"Circuit: {n.name}\n{circuit_text(n, s)}\n\n"
        f"Current drawing:\n{drawing_text(n, layout)}\n\n"
        "Drawing conventions (SYM and GRP are correctness; R1-R15 are textbook conventions):\n"
        f"{rules_text()}\n\n"
        "Edit operators (JSON objects with an \"op\" field and these fields):\n"
        f"{describe_ops()}\n"
        "MOVE items may be device names or 'label:NET', 'port:NET', 'rail:NET'. MOVE offsets at most 60; "
        "pitch 2..30; gap 1..20.\n\n"
        f"{bias_hint}\n"
        f"{refused}\n"
        "Return up to 3 candidate edit batches, best first."
    )


@dataclass
class LLMRefiner:
    llm: ClaudeCLI = field(default_factory=ClaudeCLI)
    last: LLMResult | None = None
    invalid: list = field(default_factory=list)          # (critique rule, candidate, parse error)

    def propose(self, c: Critique, n: Netlist, layout: Layout, s: Structure | None) -> list[list[dict]]:
        return self.propose_with_feedback(c, n, layout, s, [])

    def propose_with_feedback(self, c: Critique, n: Netlist, layout: Layout, s: Structure | None,
                              feedback: list[dict]) -> list[list[dict]]:
        self.last = self.llm.ask(build_prompt(c, n, layout, s, feedback), REFINER_SCHEMA, system=SYSTEM)
        out = []
        for cand in self.last.output["candidates"]:
            try:
                out.append([edit_to_dict(parse_edit(e)) for e in cand["edits"]])
            except EditError as err:
                self.invalid.append((c.rule, cand, str(err)))
        return out
