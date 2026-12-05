"""Load the verifier's layout input (PROVISIONAL format, layout_version "0.1-draft").

This stands in until the geometry conventions (work plan M1-B, with Yaohui) are
fixed; then only this loader changes. See docs/verifier.md section 2.

Principle 3 of the work plan: connectivity is rebuilt from geometry and visible
text only. Any `net` field in the input is never read.
"""
from __future__ import annotations

from dataclasses import dataclass

LAYOUT_VERSION = "0.1-draft"


class LayoutError(ValueError):
    """Layout cannot be read -> report status 'unverifiable'."""


Point = tuple[int, int]


@dataclass(frozen=True)
class Wire:
    id: str
    a: Point
    b: Point


@dataclass(frozen=True)
class Label:
    text: str
    at: Point


@dataclass
class Layout:
    devices: dict[str, dict]            # id -> {"type": str, "pins": {pin: Point}}
    wires: list[Wire]
    junctions: set[Point]
    labels: list[Label]
    grid: float | None = None           # SVG units per grid step, if the layout states it


def _point(v, where: str) -> Point:
    if (not isinstance(v, (list, tuple)) or len(v) != 2
            or not all(isinstance(c, int) and not isinstance(c, bool) for c in v)):
        raise LayoutError(f"{where}: expected [x, y] with integer grid coordinates, got {v!r}")
    return (v[0], v[1])


def load(doc: dict) -> Layout:
    if not isinstance(doc, dict):
        raise LayoutError("layout must be a JSON object")
    if doc.get("layout_version") != LAYOUT_VERSION:
        raise LayoutError(f"layout_version must be {LAYOUT_VERSION!r}, got {doc.get('layout_version')!r}")

    for key in ("devices", "wires", "junctions", "labels"):
        if not isinstance(doc.get(key, []), list):
            raise LayoutError(f"{key!r} must be a list, got {type(doc.get(key)).__name__}")
    grid = doc.get("grid")
    if grid is not None and (isinstance(grid, bool) or not isinstance(grid, (int, float)) or not grid > 0
                             or grid != grid or grid == float("inf")):
        raise LayoutError(f"grid must be a positive number, got {grid!r}")

    devices: dict[str, dict] = {}
    for i, d in enumerate(doc.get("devices", [])):
        where = f"devices[{i}]"
        if not isinstance(d, dict) or not isinstance(d.get("id"), str) or not isinstance(d.get("pins"), dict):
            raise LayoutError(f"{where}: needs 'id' (string) and 'pins' (object)")
        if d["id"] in devices:
            raise LayoutError(f"{where}: duplicate device id {d['id']!r}")
        body = d.get("body", "drawn")
        if body not in ("drawn", "implied"):
            raise LayoutError(f"{where}: body must be 'drawn' or 'implied', got {body!r}")
        if body == "implied" and "b" in d["pins"]:
            raise LayoutError(f"{where}: body is 'implied' but a 'b' pin anchor is given")
        if not all(isinstance(p, str) for p in d["pins"]):
            raise LayoutError(f"{where}: pin names must be strings")
        devices[d["id"]] = {
            "type": d.get("type"),
            "body": body,
            "pins": {p: _point(v, f"{where}.pins.{p}") for p, v in d["pins"].items()},
        }

    wires: list[Wire] = []
    seen_ids: set[str] = set()
    for i, w in enumerate(doc.get("wires", [])):
        where = f"wires[{i}]"
        if not isinstance(w, dict) or not isinstance(w.get("id"), str):
            raise LayoutError(f"{where}: needs 'id' (string)")
        if w["id"] in seen_ids:
            raise LayoutError(f"{where}: duplicate wire id {w['id']!r}")
        seen_ids.add(w["id"])
        wires.append(Wire(w["id"], _point(w.get("from"), f"{where}.from"), _point(w.get("to"), f"{where}.to")))

    junctions = {_point(j, f"junctions[{i}]") for i, j in enumerate(doc.get("junctions", []))}

    labels = []
    for i, lab in enumerate(doc.get("labels", [])):
        if not isinstance(lab, dict) or not isinstance(lab.get("text"), str) or not lab["text"]:
            raise LayoutError(f"labels[{i}]: needs non-empty 'text'")
        labels.append(Label(lab["text"], _point(lab.get("at"), f"labels[{i}].at")))

    return Layout(devices, wires, junctions, labels, grid)
