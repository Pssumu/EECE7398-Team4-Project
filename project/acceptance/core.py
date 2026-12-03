"""verify(netlist, layout, svg=None) -> report: the final acceptance check, IR layer + SVG layer.

Copied from members/Zhaoting-Zhou/code/verify/core.py; 2026-12-03 the SVG layer (svg.py, Z3) was
added. Only for final acceptance (shared fixtures, the real end-to-end run, batch runs); the agent
feedback loop and the router's candidate gate keep agents/verify (item 5(a) decision 8).


Report (report_version "0.2", agreed 2026-12-03, notes/SHARED_WORK_CN.md item 5(a)):
  ir_status, svg_status   pass | fail | unverifiable   (each layer judged on its own)
  ir_reason, svg_reason   machine-readable code when unverifiable, else null
  metrics                 {"ir": {nets_total, nets_matched, net_match_rate} | null}
  diffs                   [{kind, layer, severity, stage, message, hint?,
                            at?, points?, net?, nets?, pins?, device?, label?, wires?,
                            element_ids?, expected?, actual?}]
                          a layer fails iff it has a diff with severity "error"
  summary                 short text for an agent or a person

Internally the checks (compare.py, geometry.py) still emit {"type": ..., "instance": ...};
_to_diff() turns them into report diffs, so only this module knows the report format.
"""
from __future__ import annotations

from netlist_ir.check import check as ir_check

from .compare import check_devices, compare, implied_bodies, missing_crossing_dots
from .geometry import plain_crossings, rebuild
from .layout import LAYOUT_VERSION, LayoutError, load
from .svg import SVGError, svg_layer

REPORT_VERSION = "0.2"

# Primary stage that should change for each kind (parse / layout / route / render / unknown).
# Placing devices, ports and name tags is the layout stage; wires and dots are the router's.
STAGE = {
    "missing_device": "layout", "extra_device": "layout", "type_mismatch": "layout",
    "missing_pin": "layout", "extra_pin": "layout", "wrong_pin": "layout",
    "label_mismatch": "layout", "unknown_label": "layout", "missing_port_label": "layout",
    "port_not_connected": "route", "label_conflict": "layout",
    "floating_label": "layout", "label_at_crossing": "layout",
    "body_must_be_drawn": "layout", "body_not_on_rail": "layout",
    "open": "route", "short": "route", "zero_length_wire": "route", "overlap_wire": "route",
    "floating_wire": "route", "dangling_wire_end": "route", "floating_junction": "route",
    "redundant_junction": "route", "ambiguous_t": "route", "ambiguous_point": "route",
    "pin_at_crossing": "route", "missing_junction": "route",
}

# Reason codes for an unverifiable layer.
REASONS = ("not_requested", "missing_svg", "svg_unreadable", "svg_unsupported", "font_unmeasurable",
           "invalid_netlist", "layout_unreadable", "unsupported_version")

# SVG-layer diffs: the drawing differs from a layout that may itself be right -> render, except
# the body rule, which is decided when placing (Placement.show_body)
SVG_STAGE = {"body_must_be_drawn": "layout", "body_not_on_rail": "layout"}
# SVG-layer kinds that are not IR-layer kinds (docs; every one is stage "render")
SVG_KINDS = ("missing_id", "duplicate_id", "off_grid", "pin_misaligned", "pin_detached", "pin_unreadable",
             "label_unreadable", "label_detached", "leader_touches_net", "missing_junction", "extra_junction",
             "viewbox_clip", "viewbox_margin", "grid_mismatch", "font_assumed")


def _pin(dev: str, pin: str) -> dict:
    return {"device": dev, "pin": pin}


def _to_diff(e: dict, severity: str, layer: str = "ir") -> dict:
    """Internal check result -> report diff (flat location fields, pins as {device, pin})."""
    e = dict(e)
    kind = e.pop("type")
    stage = SVG_STAGE.get(kind, "render") if layer == "svg" else STAGE.get(kind, "unknown")
    d = {"kind": kind, "layer": layer, "severity": severity, "stage": stage}
    dev = e.pop("instance", None)
    if "pin" in e:                                   # missing_pin / extra_pin: one pin of `dev`
        d["pins"] = [_pin(dev, e.pop("pin"))]
    elif "pins" in e:
        pins = e.pop("pins")
        # wrong_pin gives pin names of `dev`; pin_at_crossing gives [dev, pin] pairs
        d["pins"] = [_pin(dev, p) if dev is not None else _pin(*p) for p in pins]
    if dev is not None:
        d["device"] = dev
    if kind == "open":                               # actual: the pieces, each a list of [dev, pin]
        pieces = [[_pin(*p) for p in piece] for piece in e.pop("actual")]
        d["pins"] = [p for piece in pieces for p in piece]
        d["actual"] = pieces
    wires = [w for k in ("wire", "other") if (w := e.pop(k, None)) is not None] + e.pop("wires", [])
    if wires:
        d["wires"] = wires
    d.update(e)                                      # message, at, net, nets, label, expected, actual
    return d


def _report(ir_status, diffs=(), metrics=None, ir_reason=None, detail=None,
            svg_status="unverifiable", svg_reason="not_requested", svg_metrics=None):
    rep = {
        "report_version": REPORT_VERSION,
        "ir_status": ir_status,
        "svg_status": svg_status,
        "ir_reason": ir_reason,
        "svg_reason": svg_reason,
        "metrics": {"ir": metrics, "svg": svg_metrics},
        "diffs": list(diffs),
    }
    rep["summary"] = summarize(rep, detail)
    return rep


def verify(netlist: dict, layout: dict, svg=None) -> dict:
    """Both layers, each judged on its own. svg=None: SVG layer not requested; svg="": requested
    but missing. layout: the verifier's layout input (layout.py; acceptance.convert makes it from
    an agents/ir.py Layout)."""
    problems = ir_check(netlist)
    if problems:
        # without a valid truth neither layer can be judged
        return _report("unverifiable", ir_reason="invalid_netlist",
                       svg_reason="not_requested" if svg is None else "invalid_netlist",
                       detail="netlist is not valid IR: " + "; ".join(problems[:5]))
    try:
        lay = load(layout)
    except LayoutError as e:
        version = isinstance(layout, dict) and layout.get("layout_version") != LAYOUT_VERSION
        reason = "unsupported_version" if version else "layout_unreadable"
        # SVG pin positions come from the layout's placements, so SVG cannot be judged either
        return _report("unverifiable", ir_reason=reason,
                       svg_reason="not_requested" if svg is None else "layout_unreadable",
                       detail=f"layout cannot be read: {e}")

    errors = check_devices(netlist, lay.devices)
    groups, geo_errors, warnings = rebuild(lay)
    errors += geo_errors
    errors += missing_crossing_dots(netlist, plain_crossings(lay), groups)
    errors += implied_bodies(netlist, lay.devices, groups)
    cmp_errors, stats = compare(netlist, groups)
    errors += cmp_errors
    diffs = [_to_diff(e, "error") for e in errors] + [_to_diff(w, "warning") for w in warnings]
    ir_status = "fail" if errors else "pass"
    if svg is None:
        return _report(ir_status, diffs, stats, svg_reason="not_requested")
    if not svg:
        return _report(ir_status, diffs, stats, svg_reason="missing_svg")
    try:
        s_err, s_warn, s_stats = svg_layer(netlist, lay, svg)
    except SVGError as e:
        return _report(ir_status, diffs, stats, svg_reason=e.reason, detail=f"SVG cannot be judged: {e}")
    except (ArithmeticError, RecursionError) as e:
        # numbers the reader cannot handle (overflow, a scale near 0): unreadable, not a crash
        return _report(ir_status, diffs, stats, svg_reason="svg_unreadable", detail=f"SVG cannot be judged: {e!r}")
    diffs += [_to_diff(e, "error", "svg") for e in s_err] + [_to_diff(w, "warning", "svg") for w in s_warn]
    return _report(ir_status, diffs, stats, svg_status="fail" if s_err else "pass", svg_reason=None,
                   svg_metrics=s_stats)


def input_error(which: str, detail: str, svg_requested: bool, reason: str | None = None) -> dict:
    """Report for an input file that cannot be read at all (bad JSON, wrong version, wrong fields):
    the affected layers are unverifiable, not a verifier crash (Codex review 2026-12-03, finding 11)."""
    if which == "netlist":
        return _report("unverifiable", ir_reason="invalid_netlist",
                       svg_reason="invalid_netlist" if svg_requested else "not_requested",
                       detail=f"netlist cannot be read: {detail}")
    reason = reason or "layout_unreadable"
    return _report("unverifiable", ir_reason=reason,
                   svg_reason="layout_unreadable" if svg_requested else "not_requested",
                   detail=f"layout cannot be read: {detail}")


def svg_unreadable(rep: dict, detail: str) -> dict:
    """An IR-only report (svg=None) turned into one whose requested SVG layer could not be read."""
    out = _report(rep["ir_status"], rep["diffs"], rep["metrics"]["ir"], ir_reason=rep["ir_reason"],
                  svg_reason="svg_unreadable", detail=f"SVG cannot be judged: {detail}")
    return out


def exit_code(rep: dict, svg_requested: bool = False) -> int:
    """0 requested layers all pass, 1 a layer fails, 2 none fails but one is unverifiable.
    (3 = the verifier itself crashed; set by the CLI.)"""
    statuses = [rep["ir_status"]] + ([rep["svg_status"]] if svg_requested else [])
    if "fail" in statuses:
        return 1
    if "unverifiable" in statuses:
        return 2
    return 0


def summarize(rep: dict, detail: str | None = None) -> str:
    if rep["ir_status"] == "unverifiable":
        return f"UNVERIFIABLE ({rep['ir_reason']}): {detail or ''}".rstrip(": ")
    m = rep["metrics"]["ir"]
    errs = [d for d in rep["diffs"] if d["severity"] == "error"]
    warns = len(rep["diffs"]) - len(errs)
    sm = rep["metrics"].get("svg")
    svg_part = f"SVG {rep['svg_status'].upper()}" + (f" ({rep['svg_reason']})" if rep["svg_reason"] else "") + \
        (f", {sm['nets_matched']}/{sm['nets_total']} nets" if sm else "")
    head = (f"IR {rep['ir_status'].upper()}: {m['nets_matched']}/{m['nets_total']} nets match exactly; "
            f"{svg_part}; {len(errs)} error(s), {warns} warning(s)." + (f" {detail}" if detail else ""))
    lines = [head] + [f"- [{d['layer']}] {d['kind']} [{d['stage']}]: {d['message']}"
                      + (f" at {tuple(d['at'])}" if "at" in d else "") for d in errs[:20]]
    if len(errs) > 20:
        lines.append(f"- ... {len(errs) - 20} more")
    return "\n".join(lines)
