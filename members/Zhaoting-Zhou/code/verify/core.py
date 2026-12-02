"""verify(netlist, layout, svg=None) -> report  (work plan M1-C, IR layer).

Report (report_version "0.1"):
  ir_status     pass | fail | unverifiable   drawing vs. netlist truth
  svg_status    unverifiable until the SVG layer exists (needs M1-B)
  exact_match   true iff ir_status == pass
  nets_total, nets_matched, net_match_rate   per-net exact match
  errors        [{type, message, instance?, pin?, net?, expected?, actual?, at?}]
  warnings      drawing issues that do not change connectivity
  summary       short text an agent can read as feedback
"""
from __future__ import annotations

from ir import check as ir_check

from .compare import check_devices, compare
from .geometry import rebuild
from .layout import LayoutError, load

REPORT_VERSION = "0.1"


def _report(ir_status, errors=(), warnings=(), stats=None, reason=None):
    stats = stats or {"nets_total": None, "nets_matched": None, "net_match_rate": None}
    rep = {
        "report_version": REPORT_VERSION,
        "ir_status": ir_status,
        "svg_status": "unverifiable",
        "svg_reason": "SVG layer not implemented yet (needs geometry conventions, M1-B)",
        "exact_match": ir_status == "pass",
        **stats,
        "errors": list(errors),
        "warnings": list(warnings),
    }
    if reason:
        rep["reason"] = reason
    rep["summary"] = summarize(rep)
    return rep


def verify(netlist: dict, layout: dict, svg=None) -> dict:
    problems = ir_check(netlist)
    if problems:
        return _report("unverifiable", reason="netlist is not valid IR: " + "; ".join(problems[:5]))
    try:
        lay = load(layout)
    except LayoutError as e:
        return _report("unverifiable", reason=f"layout cannot be read: {e}")

    errors = check_devices(netlist, lay.devices)
    groups, geo_errors, warnings = rebuild(lay)
    errors += geo_errors
    cmp_errors, stats = compare(netlist, groups)
    errors += cmp_errors
    return _report("fail" if errors else "pass", errors, warnings, stats)


def summarize(rep: dict) -> str:
    if rep["ir_status"] == "unverifiable":
        return f"UNVERIFIABLE: {rep.get('reason', '')}"
    head = (f"{rep['ir_status'].upper()}: {rep['nets_matched']}/{rep['nets_total']} nets match exactly"
            f", {len(rep['errors'])} error(s), {len(rep['warnings'])} warning(s).")
    lines = [head] + [f"- {e['type']}: {e['message']}" + (f" at {tuple(e['at'])}" if "at" in e else "")
                      for e in rep["errors"][:20]]
    if len(rep["errors"]) > 20:
        lines.append(f"- ... {len(rep['errors']) - 20} more")
    return "\n".join(lines)
