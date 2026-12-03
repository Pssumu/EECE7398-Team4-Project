"""
Stage 6 as the proposal describes it, a stand-in until Zhaoting's verifier arrives (same interface:
a netlist and a routed layout in, a verdict with located issues out).

    v = verify(netlist, layout)                       # -> Verification
    v.ok          connectivity holds: no net in pieces, every device drawn (shorts are counted apart)
    v.exact       the netlist read back from the drawing is the original circuit, by typed, pin-aware
                  graph matching (match.py), so no name is trusted
    v.shorts      nets drawn as one
    v.feedback    the issues grouped by the stage that should change: {"placement": [...],
                  "routing": [...], "names": [...]}; the active agent stage (5 or 7) gets them
    compare(metrics, baseline, previous)   which Level 1 metrics got worse than the baseline or the
                  previous iteration (the gates use the same comparison to accept or refuse)

    fb = Fallback(limit=3)                            # the pipeline's policy after repeated failures
    layout = fb.choose(stage_output, verified, baseline)

Two parts, each a classical method:
  1. read-back (extract.py): union-find over the drawing's geometry, then a pin-by-pin comparison that
     locates each short, open or missing device and says which stage to change;
  2. typed match (match.py): VF2 graph isomorphism on device-net graphs, device types and terminal
     roles kept - the independent check that the read-back and the original are the same circuit.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from agents.ir import Layout, Netlist
from agents.verify.extract import DrawingReport, Mismatch, verify_drawing
from agents.verify.match import MatchResult, typed_match

HARD = ("device_overlaps", "through_symbols", "net_contacts", "label_clashes", "crossings", "text_clashes")
SOFT = ("wire_length", "bends", "area")


@dataclass
class Verification:
    ok: bool
    exact: bool
    shorts: int
    mismatches: list[Mismatch]
    match: MatchResult
    report: DrawingReport
    feedback: dict[str, list[str]] = field(default_factory=dict)

    def summary(self) -> str:
        if self.exact:
            return "the drawing's netlist is the original circuit"
        c = self.report.counts()
        parts = [f"{v} {k}{'s' if v > 1 else ''}" for k, v in c.items() if v]
        return f"differs from the original: {', '.join(parts) or self.match.reason}"


def verify(n: Netlist, layout: Layout) -> Verification:
    rep = verify_drawing(n, layout)
    m = typed_match(n, rep.drawn) if rep.drawn is not None else MatchResult(False, reason="nothing drawn")
    feedback: dict[str, list[str]] = {}
    for x in rep.mismatches:
        feedback.setdefault(x.stage, []).append(x.text())
    shorts = sum(1 for x in rep.mismatches if x.kind == "short")
    ok = not any(x.kind in ("open", "missing") for x in rep.mismatches)
    # the two parts must agree: a clean read-back is the original circuit, and only then
    exact = m.same and not rep.mismatches
    if m.same != (not rep.mismatches):
        feedback.setdefault("names", []).append(
            f"read-back and typed match disagree ({'match' if m.same else m.reason}); check the read-back")
    return Verification(ok, exact, shorts, list(rep.mismatches), m, rep, feedback)


def compare(metrics: dict, baseline: dict, previous: dict | None = None, soft_tolerance: float = 0.10) -> list[str]:
    """Level 1 metrics worse than the baseline (any hard metric up, a soft one more than the
    tolerance up) or, when given, worse than the previous iteration (any hard metric up)."""
    worse = []
    for k in HARD:
        if metrics.get(k, 0) > baseline.get(k, 0) + 1e-9:
            worse.append(f"{k} {baseline.get(k, 0):g} at the baseline -> {metrics.get(k, 0):g}")
        elif previous is not None and metrics.get(k, 0) > previous.get(k, 0) + 1e-9:
            worse.append(f"{k} {previous.get(k, 0):g} in the previous iteration -> {metrics.get(k, 0):g}")
    for k in SOFT:
        b = baseline.get(k, 0)
        if metrics.get(k, 0) > b * (1 + soft_tolerance) + 1e-9:
            worse.append(f"{k} {b:g} at the baseline -> {metrics.get(k, 0):g} (over {soft_tolerance:.0%})")
    return worse


@dataclass
class Fallback:
    """The proposal's fallback: a stage output that fails verification goes back to the stage (its
    feedback); after `limit` failures in a row the pipeline returns the baseline instead.

    A stage output fails when connectivity breaks or it shorts more nets than the drawing it started
    from. The gates already refuse such candidates, so in practice this only catches a stage that
    bypasses its gate; `fallbacks` counts how often it happened (the proposal's fallback rate)."""
    limit: int = 3
    failures: int = 0
    fallbacks: int = 0
    log: list[str] = field(default_factory=list)

    def passes(self, v: Verification, start: Verification) -> bool:
        return v.ok and v.shorts <= start.shorts

    def choose(self, stage: str, out: Layout, v: Verification, start_layout: Layout, start: Verification,
               baseline: Layout) -> Layout:
        if self.passes(v, start):
            self.failures = 0
            return out
        self.failures += 1
        self.log.append(f"{stage}: {v.summary()}")
        if self.failures >= self.limit:
            self.fallbacks += 1
            self.log.append(f"{stage}: {self.failures} failures in a row, back to the baseline")
            return baseline
        self.fallbacks += 1
        self.log.append(f"{stage}: kept its input instead")
        return start_layout
