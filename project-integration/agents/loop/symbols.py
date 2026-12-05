"""
Textbook symbols for the stand-in renderer (MockEnv.render), so a picture of the agent's own layout
shows what a reader (and the vision critic) needs to see: which way a transistor points (gate side,
source arrow), whether its body is drawn, resistors as zigzags, capacitors as two plates.

Each symbol is drawn in its local frame (the agents.ir symbol, centre at 0, 0, pins at the SYMBOLS
offsets) and mapped through the placement's mirror and rotation, exactly as the pins are, so the
drawing always meets the pins the router wires. Yaohui's Schemdraw renderer replaces this later.
"""
from __future__ import annotations

import math

from agents.ir import SYMBOLS, DeviceType, Placement, _transform

LW = 1.2


def _xy(p: Placement, pts):
    return [(p.x + dx, p.y + dy) for dx, dy in (_transform(x, y, p) for x, y in pts)]


def _line(ax, p, pts, **kw):
    xs, ys = zip(*_xy(p, pts))
    ax.plot(xs, ys, color=kw.pop("color", "black"), linewidth=kw.pop("lw", LW), solid_capstyle="round", **kw)


def _arrow(ax, p, tail, head, size=0.45):
    """A filled arrowhead at `head`, pointing from `tail`."""
    (tx, ty), (hx, hy) = tail, head
    ux, uy = hx - tx, hy - ty
    norm = math.hypot(ux, uy) or 1
    ux, uy = ux / norm, uy / norm
    base = (hx - ux * size, hy - uy * size)
    tri = [head, (base[0] - uy * size * 0.6, base[1] + ux * size * 0.6),
           (base[0] + uy * size * 0.6, base[1] - ux * size * 0.6)]
    ax.fill(*zip(*_xy(p, tri)), color="black", linewidth=0)


def _mos(ax, p, dtype, show_body):
    pins = SYMBOLS[dtype].pins
    sy = 1 if pins["S"][1] > 0 else -1          # source end: below for NMOS, above for PMOS
    _line(ax, p, [(-2, 0), (-0.6, 0)])                       # gate lead
    _line(ax, p, [(-0.6, -1), (-0.6, 1)])                    # gate plate
    _line(ax, p, [(-0.2, -1.2), (-0.2, 1.2)], lw=2.2)        # channel
    _line(ax, p, [(-0.2, -sy), (1, -sy), (1, -2 * sy)])      # drain
    _line(ax, p, [(-0.2, sy), (1, sy), (1, 2 * sy)])         # source
    if dtype is DeviceType.NMOS:                              # arrow out of the channel
        _arrow(ax, p, (0.1, sy), (0.8, sy))
    else:                                                     # PMOS: into the channel
        _arrow(ax, p, (0.9, sy), (0.1, sy))
    if show_body:
        _line(ax, p, [(-0.2, 0), (2, 0)], linestyle=(0, (2, 1.5)))


def _bjt(ax, p, dtype):
    pins = SYMBOLS[dtype].pins
    ey = 1 if pins["E"][1] > 0 else -1
    _line(ax, p, [(-3, 0), (-0.8, 0)])
    _line(ax, p, [(-0.8, -1.2), (-0.8, 1.2)], lw=2.2)
    _line(ax, p, [(-0.8, -0.6 * ey), (0, -1.4 * ey), (0, -2 * ey)])     # collector
    _line(ax, p, [(-0.8, 0.6 * ey), (0, 1.4 * ey), (0, 2 * ey)])        # emitter
    if dtype is DeviceType.NPN:
        _arrow(ax, p, (-0.8, 0.6 * ey), (0, 1.4 * ey))
    else:
        _arrow(ax, p, (0, 1.4 * ey), (-0.6, 0.75 * ey))


def _two_terminal(ax, p, dtype):
    if dtype is DeviceType.RESISTOR:
        zig = [(0, -2), (0, -1.2)] + [(0.45 * (-1) ** k, -1.2 + 0.3 * (k + 0.5)) for k in range(8)] + [(0, 1.2), (0, 2)]
        _line(ax, p, zig)
    elif dtype is DeviceType.CAPACITOR:
        _line(ax, p, [(0, -2), (0, -0.3)])
        _line(ax, p, [(-0.9, -0.3), (0.9, -0.3)], lw=2)
        _line(ax, p, [(-0.9, 0.3), (0.9, 0.3)], lw=2)
        _line(ax, p, [(0, 0.3), (0, 2)])
    elif dtype is DeviceType.INDUCTOR:
        coil = [(0.55 * abs(math.sin(math.pi * 4 * t / 40)), -2 + 4 * t / 40) for t in range(41)]
        _line(ax, p, [(0, -3), (0, -2)])
        _line(ax, p, coil)
        _line(ax, p, [(0, 2), (0, 3)])
    elif dtype in (DeviceType.VSOURCE, DeviceType.ISOURCE):
        circle = [(1.2 * math.cos(a / 30 * 2 * math.pi), 1.2 * math.sin(a / 30 * 2 * math.pi)) for a in range(31)]
        _line(ax, p, circle)
        _line(ax, p, [(0, -2), (0, -1.2)])
        _line(ax, p, [(0, 1.2), (0, 2)])
        if dtype is DeviceType.ISOURCE:                       # current from P (top) to N (bottom)
            _line(ax, p, [(0, -0.7), (0, 0.5)])
            _arrow(ax, p, (0, -0.2), (0, 0.8))
        else:
            _line(ax, p, [(-0.3, -0.6), (0.3, -0.6)])
            _line(ax, p, [(0, -0.9), (0, -0.3)])
            _line(ax, p, [(-0.3, 0.6), (0.3, 0.6)])
    elif dtype is DeviceType.DIODE:
        _line(ax, p, [(-2, 0), (-0.6, 0)])
        ax.fill(*zip(*_xy(p, [(-0.6, -0.7), (-0.6, 0.7), (0.6, 0)])), color="black", linewidth=0)
        _line(ax, p, [(0.6, -0.7), (0.6, 0.7)], lw=2)
        _line(ax, p, [(0.6, 0), (2, 0)])


def draw_device(ax, p: Placement, dtype: DeviceType, name: str | None) -> None:
    """name: written beside the symbol at a fixed spot (MockEnv(text="fixed")); None: the caller
    writes it (agents/loop/text_place.py picks a clear spot)."""
    if dtype in (DeviceType.NMOS, DeviceType.PMOS):
        _mos(ax, p, dtype, bool(p.show_body))
    elif dtype in (DeviceType.NPN, DeviceType.PNP):
        _bjt(ax, p, dtype)
    elif dtype in SYMBOLS:
        _two_terminal(ax, p, dtype)
    else:                                                     # subcircuit: a box
        ax.add_patch(__import__("matplotlib.pyplot").pyplot.Rectangle((p.x - 2, p.y - 2), 4, 4, fill=False))
    if name is None:
        return
    # the name beside the symbol, on the side away from the gate / control pin
    gx = _transform(*SYMBOLS[dtype].pins.get("G", SYMBOLS[dtype].pins.get("B", (-1, 0))), p)[0] if dtype in SYMBOLS else -1
    side = -1 if gx > 0 else 1
    ax.text(p.x + side * 2.4, p.y, name, ha="left" if side > 0 else "right", va="center",
            fontsize=8, style="italic")
