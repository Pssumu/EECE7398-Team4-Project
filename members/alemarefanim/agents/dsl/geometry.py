"""
Orientation algebra and pin geometry for placements (shared by the edit language and
agents/eval/perturb.py).

A placement's orientation is ours: rotate(mirror(local)), clockwise rotation, y down. As 2x2
matrices on (dx, dy): A = R(rotation) . M(mirror). A screen-space operation S (a reflection or a
rotation applied to the drawn symbol) gives A' = S . A, written back as (rotation, mirror) with
mirror NONE or HORIZONTAL (every orthogonal transform has exactly one such form).
"""
from __future__ import annotations

from agents.ir import DeviceType, Mirror, Placement, pin_position

_M = {Mirror.NONE: ((1, 0), (0, 1)), Mirror.HORIZONTAL: ((-1, 0), (0, 1)), Mirror.VERTICAL: ((1, 0), (0, -1))}
FLIP_H = ((-1, 0), (0, 1))          # screen reflection left <-> right
FLIP_V = ((1, 0), (0, -1))          # screen reflection top <-> bottom

CHANNEL_PIN = {DeviceType.NMOS: "D", DeviceType.PMOS: "D", DeviceType.NPN: "C", DeviceType.PNP: "C"}
CONTROL_PIN = {DeviceType.NMOS: "G", DeviceType.PMOS: "G", DeviceType.NPN: "B", DeviceType.PNP: "B"}


def _mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(2)) for j in range(2)) for i in range(2))


def rot_matrix(degrees: int):
    m = ((1, 0), (0, 1))
    for _ in range((degrees // 90) % 4):
        m = _mul(((0, -1), (1, 0)), m)          # 90 degrees clockwise: (dx, dy) -> (-dy, dx)
    return m


def transform_orientation(p: Placement, screen) -> None:
    """Apply a screen-space operation (2x2 matrix) to a placement's orientation, in place."""
    a = _mul(screen, _mul(rot_matrix(p.rotation), _M[p.mirror]))
    det = a[0][0] * a[1][1] - a[0][1] * a[1][0]
    base = a if det == 1 else _mul(a, _M[Mirror.HORIZONTAL])
    p.rotation = next(r for r in (0, 90, 180, 270) if rot_matrix(r) == base)
    p.mirror = Mirror.NONE if det == 1 else Mirror.HORIZONTAL


def channel_x(p: Placement, dtype: DeviceType) -> int:
    """x of a transistor's drain/source (collector/emitter) line; the centre for other parts."""
    return pin_position(p, dtype, CHANNEL_PIN[dtype])[0] if dtype in CHANNEL_PIN else p.x


def gate_side(p: Placement, dtype: DeviceType) -> int:
    """-1 if the gate (base) points left of the channel, +1 if right, 0 otherwise."""
    if dtype not in CONTROL_PIN:
        return 0
    gx, cx = pin_position(p, dtype, CONTROL_PIN[dtype])[0], channel_x(p, dtype)
    return (gx > cx) - (gx < cx)
