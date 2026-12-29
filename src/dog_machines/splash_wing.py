"""D03's splash wings: where they hinge, how far one bends when a dog leans on it, and what its hinge screws carry.

Each side of the machine has one 740 mm sheet cut in two. The rear pane is fixed. The front wing hangs on a post and swings
in behind the deck, so the deck can fold. The lean and the shove below are assumptions to check on the bench.
"""

from __future__ import annotations

from functools import lru_cache

G_ACCEL = 9.80665
MAX_DOG_KG = 26.0
LEAN_N = 0.3 * MAX_DOG_KG * G_ACCEL  # a dog leaning a third of its weight on the wing
LEAN_HEIGHT_MM = 300.0  # above the wing's bottom edge
SHOVE_N = 280.0  # what the fasteners have to hold
MAGNET_N = 60.0  # pull of the magnet that holds the wing's bottom front corner

HINGE_PIN_MM = (-135.0, 279.5)  # X and |Y|
WING_MM = 517.5  # hinge pin to front edge
WING_Z_MM = (204.0, 690.0)
STOPS_MM = (10.0, 204.0)  # heights above the bottom edge where the front edge rests against the deck's stop
FIRST_IN_DEG = 102.0  # the wing that swings in first ends up behind the other
SECOND_IN_DEG = 90.0

SHEET_MM = 6.0  # polycarbonate
SHEET_MPA, SHEET_POISSON = 2300.0, 0.37
TUBE_FROM_MM = 80.0  # the bottom tube starts here, ahead of the hinge
TUBE_BEND, TUBE_TWIST = 69_000.0 * 1180.8, 26_000.0 * 2747.5  # 20 x 10 x 1.5 mm aluminium, in N*mm2
POST_BEND = 193_000.0 * 4549.5  # 30 x 15 x 1.5 mm stainless

HINGE_SCREWS = 8  # per leaf, 60 mm apart, the first 15 mm from the end
HINGE_Z_MM = (205.0, 655.0)
POST_BOLTS_Z_MM = (127.0, 177.0)  # the two cross-bolts that hold a post in its slot in the fixed rail
RAIL_TOP_MM = 188.0

_GAUSS = ((0.2386191860831969, 0.467913934572691), (0.6612093864662645, 0.3607615730481386), (0.9324695142031521, 0.1713244923791704))


def _points(a: float, b: float) -> list[tuple[float, float]]:
    """Six Gauss points between a and b, with their weights."""
    return [((a + b + s * (b - a) * x) / 2.0, (b - a) * w / 2.0) for x, w in _GAUSS for s in (-1.0, 1.0)]


def _solve(matrix: list[list[float]], right: list[float]) -> list[float]:
    n = len(right)
    rows = [[*row, r] for row, r in zip(matrix, right, strict=True)]
    for i in range(n):
        pivot = max(range(i, n), key=lambda r: abs(rows[r][i]))
        rows[i], rows[pivot] = rows[pivot], rows[i]
        for r in range(i + 1, n):
            if factor := rows[r][i] / rows[i][i]:
                rows[r] = [a - factor * b for a, b in zip(rows[r], rows[i], strict=True)]
    out = [0.0] * n
    for i in reversed(range(n)):
        out[i] = (rows[i][n] - sum(rows[i][c] * out[c] for c in range(i + 1, n))) / rows[i][i]
    return out


@lru_cache(maxsize=None)
def bend(
    load_n: float, along_mm: float, up_mm: float, stops: tuple[float, ...] = STOPS_MM, tubes: bool = True
) -> tuple[float, tuple[float, ...]]:
    """Largest sideways bend of the wing (mm), and the push of each stop on it (N, negative where the wing pulls away).

    A thin plate (Ritz method, fifth-order terms) hinged along the post, with the tubes and the post as beams.
    """
    width, height, order = WING_MM, WING_Z_MM[1] - WING_Z_MM[0], 5
    # Terms without x are the post's own bend. It is clamped at the bottom, so those start at z squared.
    terms = [(0, j) for j in range(2, order + 1)] + [(i, j) for i in range(1, order + 1) for j in range(order + 1)]

    def power(i: int, x: float, slope: int, scale: float) -> float:
        out = 1.0
        for k in range(slope):
            out *= i - k
        return out * (x / scale) ** (i - slope) / scale**slope if i >= slope else 0.0

    def shape(x: float, z: float, dx: int = 0, dz: int = 0) -> list[float]:
        return [power(i, x, dx, width) * power(j, z, dz, height) for i, j in terms]

    stiff = [[0.0] * len(terms) for _ in terms]

    def add(a: list[float], b: list[float], k: float) -> None:
        for row, va in zip(stiff, a, strict=True):
            for c, vb in enumerate(b):
                row[c] += k * va * vb

    plate = SHEET_MPA * SHEET_MM**3 / 12.0 / (1.0 - SHEET_POISSON**2)
    for x, wx in _points(0.0, width):
        for z, wz in _points(0.0, height):
            xx, zz, xz, k = shape(x, z, 2, 0), shape(x, z, 0, 2), shape(x, z, 1, 1), plate * wx * wz
            add(xx, xx, k)
            add(zz, zz, k)
            add(xx, zz, k * SHEET_POISSON)
            add(zz, xx, k * SHEET_POISSON)
            add(xz, xz, 2.0 * k * (1.0 - SHEET_POISSON))
    if tubes:
        edges = [((x, 10.0), 2, w) for x, w in _points(TUBE_FROM_MM, width)] + [((width - 10.0, z), 0, w) for z, w in _points(0.0, height)]
        for at, dx, w in edges:
            curve, twist = shape(*at, dx, 2 - dx), shape(*at, 1, 1)
            add(curve, curve, TUBE_BEND * w)
            add(twist, twist, TUBE_TWIST * w)
    for z, w in _points(0.0, height):
        curve = shape(0.0, z, 0, 2)
        add(curve, curve, POST_BEND * w)
    stop_n_mm = 10_000.0
    at_stops = [shape(width - 10.0, z) for z in stops]
    for row in at_stops:
        add(row, row, stop_n_mm)

    size = _solve(stiff, [load_n * v for v in shape(along_mm, up_mm)])

    def moved(row: list[float]) -> float:
        return sum(a * b for a, b in zip(size, row, strict=True))

    most = max(abs(moved(shape(width * i / 20.0, height * j / 20.0))) for i in range(21) for j in range(21))
    return most, tuple(stop_n_mm * moved(row) for row in at_stops)


def lean() -> tuple[float, float]:
    """Most a leaning dog bends the wing (mm), and the most it pulls on the magnet (N), wherever along the wing it leans."""
    cases = [bend(LEAN_N, WING_MM * k / 10.0, LEAN_HEIGHT_MM) for k in range(1, 10)]
    return max(mm for mm, _ in cases), max(-stops[0] for _, stops in cases)


def hinge_screw_n(load_n: float = SHOVE_N) -> float:
    """Pull on the most loaded hinge screw for a shove anywhere up to LEAN_HEIGHT_MM, with the upper stop alone holding."""
    zs = [HINGE_Z_MM[0] + 15.0 + 60.0 * i - WING_Z_MM[0] for i in range(HINGE_SCREWS)]
    mid = sum(zs) / HINGE_SCREWS
    spread = sum((z - mid) ** 2 for z in zs)
    worst = 0.0
    for along in range(0, int(WING_MM), 10):
        for up in range(0, int(LEAN_HEIGHT_MM) + 1, 10):
            stop = load_n * along / (WING_MM - 10.0)
            turn = load_n * (up - mid) - stop * (STOPS_MM[1] - mid)
            worst = max(worst, *(abs((load_n - stop) / HINGE_SCREWS + turn * (z - mid) / spread) for z in zs))
    return worst


def post_bolt_n(load_n: float = SHOVE_N) -> float:
    """Pull on the lower cross-bolt of a frame post when the shove lands on the hinge.

    The post levers on the top edge of its slot. The top rail helps in practice, but nothing is counted for it.
    """
    return load_n * (WING_Z_MM[0] + LEAN_HEIGHT_MM - RAIL_TOP_MM) / (RAIL_TOP_MM - POST_BOLTS_Z_MM[0])
