"""
The vision-language critic (plan step 5): the picture of the drawing plus the code checks' findings go
to Claude, which confirms or rejects each finding against the picture and adds the problems only a
picture shows (feedback paths R8, the overall textbook look R10, the labelling halves of R7 and R9).

    critic = VisionCritic(render=lambda n, l: env.render(n, l, "cur.png"))     # in the loop
    critic = VisionCritic(picture=lambda n, l: "datasets/verified93/png/ag-142.png")  # a gallery picture
    critiques = critic.critique(netlist, layout, structure)       # -> list[Critique], same as RuleCritic

Output contract (CRITIQUE_SCHEMA): critiques [{rule, targets, message, severity, source, code_ref}] and
rejected_code_findings [{ref, why}]. A confirmed code finding keeps the code check's own targets and
message (the refiner reads them); a picture-only critique keeps the model's. Symmetry and grouping
(SYM, GRP) are correctness, so they sort first, as in RuleCritic. Names the netlist does not have are
dropped later by the loop's grounding filter (contribution C2).
"""
from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from agents.ir import Layout, Netlist, Structure
from agents.llm.claude_cli import ClaudeCLI, LLMResult
from agents.loop.interfaces import Critique
from agents.loop.rule_agents import RuleCritic
from agents.rubric.checks import port_roles
from agents.rubric.l2_rules import load_l2_rules
from agents.rubric.structural import DEFINITIONS, KIND

SYSTEM = (Path(__file__).with_name("prompts") / "critic_system.md").read_text(encoding="utf-8")
RULE_IDS = ["SYM", "GRP"] + [r["id"] for r in load_l2_rules()]   # R1-R15 and any new L2 rule (read at import)
SEVERITY = {"high": 1.0, "medium": 0.6, "low": 0.3}
MAX_CRITIQUES = 15

CRITIQUE_SCHEMA = {
    "type": "object",
    "properties": {
        "critiques": {
            "type": "array", "maxItems": MAX_CRITIQUES,
            "items": {
                "type": "object",
                "properties": {
                    "rule": {"type": "string", "enum": RULE_IDS},
                    "targets": {"type": "array", "items": {"type": "string"}},
                    "message": {"type": "string"},
                    "severity": {"type": "string", "enum": list(SEVERITY)},
                    "source": {"type": "string", "enum": ["code_check", "picture"]},
                    "code_ref": {"type": "integer", "minimum": 0},
                },
                "required": ["rule", "targets", "message", "severity", "source", "code_ref"],
                "additionalProperties": False,
            },
        },
        "rejected_code_findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"ref": {"type": "integer", "minimum": 1}, "why": {"type": "string"}},
                "required": ["ref", "why"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["critiques", "rejected_code_findings"],
    "additionalProperties": False,
}

def circuit_text(n: Netlist, s: Structure | None) -> str:
    lines = ["Devices (name, type, pin=net):"]
    for d in n.devices:
        lines.append(f"  {d.id} {d.type.value} " + " ".join(f"{p}={net}" for p, net in d.pins.items()))
    roles = port_roles(n, s)
    lines.append("Ports: " + ", ".join(f"{p} ({roles[p].value})" if p in roles else p for p in n.ports))
    if s is not None:
        for st in sorted(s.stages, key=lambda st: st.order):
            lines.append(f"Stage {st.order + 1} ({st.role.value}): {', '.join(st.devices)}")
        for g in s.symmetry:
            pairs = "; ".join(f"{a}/{b}" for a, b in g.pairs)
            lines.append(f"Matched pairs (first is the differential pair): {pairs}; on the axis: {', '.join(g.on_axis)}")
        if s.bias_devices:
            lines.append(f"Bias / auxiliary devices: {', '.join(s.bias_devices)}")
        lines.append("(Structure from an automatic recogniser; it can be wrong. Trust the netlist.)")
    return "\n".join(lines)


def rules_text() -> str:
    """SYM, GRP and the L2 rules with their full definitions (rubric.yaml with agents/rubric/l2_rules.yaml
    on top), textbook exceptions included. Used by the critic, refiner and judge prompts."""
    lines = [f"  {k} ({KIND[k]}): {v}" for k, v in DEFINITIONS.items()]
    lines += [f"  {r['id']}: {r.get('definition') or r['name']}" for r in load_l2_rules()]
    return "\n".join(lines)


def build_prompt(n: Netlist, s: Structure | None, code: list[Critique] | None) -> str:
    """code None: the picture-only test (no code findings given, and the prompt says so)."""
    if code is None:
        findings = "  (not given for this picture: find the problems from the picture alone)"
    else:
        findings = "\n".join(f"  [{k}] {c.rule}: {c.message} (involves {', '.join(c.targets) or 'the whole drawing'})"
                             for k, c in enumerate(code, 1)) or "  (none)"
    return (
        "The schematic picture is the file picture1.png in the current folder. Open it with the Read tool.\n\n"
        f"Circuit: {n.name}\n{circuit_text(n, s)}\n\n"
        "Drawing conventions (SYM and GRP are correctness; R1-R15 are textbook conventions):\n"
        f"{rules_text()}\n\n"
        f"Code-check findings:\n{findings}\n\n"
        "Return the critiques (at most 15, most important first) and the rejected code findings."
    )


def to_critiques(output: dict, code: list[Critique]) -> list[Critique]:
    out = []
    for c in output["critiques"]:
        sev = SEVERITY[c["severity"]] + (2.0 if c["rule"] in KIND else 0.0)   # correctness first
        ref = c["code_ref"]
        if c["source"] == "code_check" and 1 <= ref <= len(code):
            base = code[ref - 1]
            out.append(Critique(base.rule, list(base.targets), base.message, sev))
        else:
            out.append(Critique(c["rule"], list(c["targets"]), c["message"], sev))
    return sorted(out, key=lambda c: -c.severity)


@dataclass
class VisionCritic:
    llm: ClaudeCLI = field(default_factory=ClaudeCLI)
    render: Callable[[Netlist, Layout], str] | None = None      # our renderer, for the agent's own layouts
    picture: Callable[[Netlist, Layout], str] | None = None     # or a given picture (gallery PNG)
    base: RuleCritic = field(default_factory=RuleCritic)        # the code findings it checks
    code_findings: bool = True                                  # False: picture only (the critic's own test)
    last: LLMResult | None = None                               # raw answer of the latest call

    def critique(self, n: Netlist, layout: Layout, s: Structure | None) -> list[Critique]:
        code = self.base.critique(n, layout, s) if self.code_findings else None
        if self.picture:
            png = self.picture(n, layout)
        elif self.render:
            png = self.render(n, layout)
        else:
            raise ValueError("VisionCritic needs `render` or `picture`")
        self.last = self.llm.ask(build_prompt(n, s, code), CRITIQUE_SCHEMA, system=SYSTEM, images=[Path(png)])
        return to_critiques(self.last.output, code or [])


def default_render(env) -> Callable[[Netlist, Layout], str]:
    """Render with the Env into a temporary PNG (the agent's own layouts only; gallery circuits use
    the site's picture, never a re-render)."""
    tmp = Path(tempfile.gettempdir()) / "nsv-critic"
    tmp.mkdir(exist_ok=True)
    return lambda n, layout: env.render(n, layout, str(tmp / f"{n.name}.png"))
