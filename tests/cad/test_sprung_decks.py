"""D01-D04's decks rest on their switches alone: vertical lines through both halves of each solid model, level and tilted."""

from __future__ import annotations

import tempfile
import unittest
from bisect import bisect_left
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from pathlib import Path
from statistics import median

from dog_machines.bench_pack import GRATES
from dog_machines.deck_switches import OPENS_MM, PIECES, TRAVEL_MM
from dog_machines.scad_pipeline import export_scad_part_stl
from dog_machines.stl_to_glb import parse_binary_stl

REPO_ROOT = Path(__file__).resolve().parents[2]
# Each machine's model, deck height, where its walkway ends at the front (for D01 and D04, the end of the ramp), and the widest
# opening meant to be in its floor: the slots in the potty grate, or in D02's slats
MACHINES = {
    "d01": ("d01_rear_dock_mill", 220.0, 765.0, 24.0),
    "d02": ("d02_underdeck_washdown", 260.0, 690.0, 14.7),
    "d03": ("d03_wallmount_foldaway", 190.0, 640.0, 16.0),
    "d04": ("d04_carbon_pod_booth", 220.0, 780.0, 24.0),
}
STEP_MM = 4.0


def _bodies(tris):
    """The mesh split into the pieces that hang together."""
    parent: dict = {}

    def find(key):
        while parent.setdefault(key, key) != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    keys = [tuple(tuple(round(v, 3) for v in p) for p in tri) for tri in tris]
    for a, b, c in keys:
        parent[find(a)] = parent[find(b)] = find(c)
    out = defaultdict(list)
    for tri, (a, _, _) in zip(tris, keys):
        out[find(a)].append(tri)
    return list(out.values())


def _span(tris, axis):
    return min(p[axis] for tri in tris for p in tri), max(p[axis] for tri in tris for p in tri)


def _stations(tris, axis):
    """Every few millimetres, and just to either side of every flat face, so nothing with flat sides is missed."""
    lo, hi = _span(tris, axis)
    faces = {round(tri[0][axis], 2) for tri in tris if max(p[axis] for p in tri) - min(p[axis] for p in tri) < 1e-3}
    grid = {round(lo + 0.137 + STEP_MM * n, 3) for n in range(int((hi - lo) / STEP_MM))}
    return sorted(grid | {round(face + side, 3) for face in faces for side in (-0.1, 0.1)})


def _levels(tris, axis):
    """One plane between every two neighbouring flat faces."""
    faces = sorted({round(tri[0][axis], 2) for tri in tris if max(p[axis] for p in tri) - min(p[axis] for p in tri) < 1e-3})
    return [(a + b) / 2.0 for a, b in zip(faces, faces[1:]) if b - a > 0.3]


def _slice_x(boxed, x):
    """The outline that a mesh leaves on the plane X = x, as (y, z) segments. Boxed is what _boxed returns."""
    out = []
    for lo, hi, tri in boxed:
        if lo < x <= hi:
            cut = []
            for a, b in zip(tri, tri[1:] + tri[:1]):
                if (a[0] < x) != (b[0] < x):
                    s = (x - a[0]) / (b[0] - a[0])
                    cut.append((a[1] + s * (b[1] - a[1]), a[2] + s * (b[2] - a[2])))
            out.append(tuple(cut))
    return out


def _boxed(tris):
    return [(min(p[0] for p in tri), max(p[0] for p in tri), tri) for tri in tris]


def _columns(outline, ys):
    """For the vertical line at each Y, the stretches of Z that run through solid material."""
    cuts = [[] for _ in ys]
    for a, b in outline:
        (y0, z0), (y1, z1) = (a, b) if a[0] < b[0] else (b, a)
        for n in range(bisect_left(ys, y0), bisect_left(ys, y1)):
            cuts[n].append(z0 + (z1 - z0) * (ys[n] - y0) / (y1 - y0))
    return [list(zip(zs[::2], zs[1::2])) for zs in map(sorted, cuts)]


def _openings(across, along, low, radius, limits):
    """Where a ball fits through a floor. Low says at which points there is none: one row for each place in along, one value in
    it for each place in across. The ball's centre stays within the limits for across and for along. For each row the places
    that fit it are worked out, not tried point by point, so an opening just wider than the ball is found too."""
    runs = []
    for row in low:
        stretches = ([n for n, _ in group] for deep, group in groupby(enumerate(row), key=lambda item: item[1]) if deep)
        runs.append([(across[stretch[0]], across[stretch[-1]]) for stretch in stretches])
    found = []
    for at in along:
        fits = [limits[0]] if limits[1][0] <= at <= limits[1][1] else []
        for dx, theirs in sorted((abs(other - at), theirs) for other, theirs in zip(along, runs) if abs(other - at) < radius):
            reach = (radius**2 - dx**2) ** 0.5
            fits = [(max(a, lo + reach), min(b, hi - reach)) for a, b in fits for lo, hi in theirs]
            fits = [(a, b) for a, b in fits if a <= b]
        found += [(at, a, b) for a, b in fits]
    return found


def _tilts(piece):
    """How far down each point goes when one corner, one end or one side sinks far enough to open its switch."""
    (rear, front), half = piece.x_mm, piece.y_mm
    ends = [lambda x, y: (front - x) / (front - rear), lambda x, y: (x - rear) / (front - rear)]
    sides = [lambda x, y: (half - y) / (2.0 * half), lambda x, y: (half + y) / (2.0 * half)]
    corners = [lambda x, y, e=e, s=s: e(x, y) + s(x, y) - 1.0 for e in ends for s in sides]
    return [lambda x, y, t=t: OPENS_MM * t(x, y) for t in ends + sides + corners]


class TestSprungDecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(3) as pool:
            def compiled(job):
                machine, half = job
                stl = export_scad_part_stl(REPO_ROOT / "cad" / "machines" / f"{MACHINES[machine][0]}.scad", half, Path(tmp) / f"{machine}_{half}.stl")
                return [tuple(tuple(map(float, p)) for p in tri) for tri in parse_binary_stl(stl).triangles]

            jobs = [(machine, half) for machine in MACHINES for half in ("sprung", "fixed")]
            cls.tris = dict(zip(jobs, pool.map(compiled, jobs)))

    def test_only_the_switches_hold_the_deck_up(self) -> None:
        for machine, (_, deck, front, slot) in MACHINES.items():
            sprung, fixed = self.tris[machine, "sprung"], self.tris[machine, "fixed"]
            # The slats ride on the belt's rollers. Everything else hangs together as one of the sprung pieces.
            groups = sorted(_bodies(sprung), key=lambda body: _span(body, 0))
            sizes = [[hi - lo for lo, hi in (_span(body, axis) for axis in range(3))] for body in groups]
            across = median(size[1] for size in sizes)
            is_slat = [abs(size[1] - across) < 11.0 and max(size[0], size[2]) < 45.0 for size in sizes]  # the two runs differ by 10 mm
            pieces = [body for body, slat in zip(groups, is_slat) if not slat]
            self.assertEqual(len(pieces), len(PIECES[machine]), f"{machine}: something on the sprung half is loose")
            pieces[-1] = pieces[-1] + [tri for body, slat in zip(groups, is_slat) if slat for tri in body]
            pieces = [_boxed(piece) for piece in pieces]
            stands = [_boxed(body) for body in _bodies(fixed) if _span(body, 2)[0] < 1.0]

            for spec, body in zip(PIECES[machine], pieces):
                for x in spec.x_mm:
                    for y in (spec.y_mm, -spec.y_mm):
                        with self.subTest(machine=machine, piece=spec.name, switch=(x, y)):
                            under = min(_columns(_slice_x(body, x + 0.137), [y + 0.137])[0], key=lambda s: abs(s[0] - deck))[0]
                            tops = [top for stand in stands for _, top in _columns(_slice_x(stand, x + 0.137), [y + 0.137])[0]]
                            self.assertTrue(any(abs(top - under) < 0.01 for top in tops), f"no switch meets the underside at Z = {under:.1f}")

            ys = _stations(sprung + fixed, 1)
            half, rear = max(abs(v) for v in _span(sprung, 1)), _span(sprung, 0)[0]
            tilts, frame = [_tilts(spec) for spec in PIECES[machine]], _boxed(fixed)
            clash, floors = {}, []
            for x in _stations(sprung + fixed, 0):
                columns = [_columns(_slice_x(part, x), ys) for part in (*pieces, frame)]
                if rear <= x <= front:
                    floors.append((x, [max((top for column in columns for _, top in column[n] if top < deck + 70.0), default=0.0) for n in range(len(ys))]))
                for n, y in enumerate(ys):
                    *solids, rest = (column[n] for column in columns)
                    for spec, states, solid in zip(PIECES[machine], tilts, solids):
                        if not solid or not rest or any(abs(x - sx) < 6.0 and abs(abs(y) - spec.y_mm) < 6.0 for sx in spec.x_mm):
                            continue
                        moves = [state(x, y) for state in states]
                        # The rubber flap over D03's groove meets the side rail half a millimetre early.
                        sinks = TRAVEL_MM - (0.5 if machine == "d03" and -73.0 < x < -60.0 and abs(y) > 279.0 else 0.0)
                        for lo, hi in solid:
                            for c, d in rest:
                                if lo < d - 1e-3 and c < hi - 1e-3:
                                    clash.setdefault((spec.name, "overlap"), (x, y, lo, d))
                                elif d < hi and lo - d < max(sinks, *moves) - 0.011:
                                    clash.setdefault((spec.name, "lands"), (x, y, lo, d))
                                elif c > lo and c - hi < -min(moves) - 0.011:
                                    clash.setdefault((spec.name, "rises into"), (x, y, hi, c))
            with self.subTest(machine=machine):
                self.assertEqual(clash, {})

            # Nothing wider than those slots is open anywhere on the way through, for a small dog's leg to drop into: a ball half
            # a millimetre wider fits nowhere past the floor, or beside the ramp up to it.
            xs, low = [x for x, _ in floors], []
            for _, line in floors:
                level = min(deck, max(z for y, z in zip(ys, line) if abs(y) <= half))
                low.append([z < level - 30.0 for z in line])
            radius, width, length = slot / 2.0 + 0.25, (-half, half), (rear, front)
            with self.subTest(machine=machine):
                self.assertEqual(_openings(ys, xs, low, radius, (width, length))[:3], [], "looked at from end to end")
                self.assertEqual(_openings(xs, ys, list(zip(*low)), radius, (length, width))[:3], [], "looked at from side to side")

    def test_nothing_rubs_on_the_deck_from_the_side(self) -> None:
        for machine in MACHINES:
            sprung, fixed = self.tris[machine, "sprung"], self.tris[machine, "fixed"]
            tight = []
            for across, along in ((0, 1), (1, 0)):  # at every level, lines from side to side and then from end to end
                ours, theirs = (_boxed([tuple((p[2], p[across], p[along]) for p in tri) for tri in half]) for half in (sprung, fixed))
                spots = _stations(sprung, across)
                for z in _levels(sprung, 2):
                    for spot, a, b in zip(spots, _columns(_slice_x(ours, z), spots), _columns(_slice_x(theirs, z), spots)):
                        tight += [("XY"[across], spot, z, lo, hi, c, d) for lo, hi in a for c, d in b if max(c - hi, lo - d) < 1.99]
            with self.subTest(machine=machine):
                self.assertEqual(tight[:3], [])

    def test_the_trays_ribs_are_as_the_strength_check_has_them(self) -> None:
        for machine, grate in GRATES.items():
            deck, sprung = MACHINES[machine][1], _boxed(self.tris[machine, "sprung"])
            slots, bars = [], {}
            for x in range(*map(int, PIECES[machine][0].x_mm)):
                outline = _slice_x(sprung, x + 0.137)
                across = [((za, ya), (zb, yb)) for (ya, za), (yb, zb) in outline]
                (top,), (under,) = _columns(across, [deck - 1.5]), _columns(across, [deck - 3.5])
                if len(top) > 1:
                    slots.append(x)
                else:
                    bars[x] = outline, under
            bars = {x: found for x, found in bars.items() if slots[0] < x < slots[-1]}
            with self.subTest(machine=machine):
                self.assertEqual(len(bars), 5 * grate.bar_mm, "five bars between six slots, looked at every millimetre")
            for x, (outline, (left, *ribs, right)) in bars.items():
                with self.subTest(machine=machine, x=x):
                    self.assertEqual(len(ribs), grate.ribs)
                    self.assertAlmostEqual(right[0] - left[1], grate.window_mm[0], delta=0.01)
                    edges = [left, *ribs, right]
                    self.assertLess(max(b[0] - a[1] for a, b in zip(edges, edges[1:])), grate.window_mm[0] / (grate.ribs + 1))
                    for a, b in ribs:
                        self.assertAlmostEqual(b - a, 2.0, delta=0.01)
                        column = _columns(outline, [(a + b) / 2.0])[0]
                        self.assertTrue(any(abs(lo - (deck - 3.0 - grate.rib_mm)) < 0.01 and abs(hi - deck) < 0.01 for lo, hi in column), column)
            # The ribs run the whole length of the window, from its rear edge to the bar at its front.
            y = (ribs[0][0] + ribs[0][1]) / 2.0
            along = _boxed([tuple((py, px, pz) for px, py, pz in tri) for _, _, tri in sprung])
            (rib,) = _columns([((za, xa), (zb, xb)) for (xa, za), (xb, zb) in _slice_x(along, y)], [deck - 4.0])
            window = _columns([((za, xa), (zb, xb)) for (xa, za), (xb, zb) in _slice_x(along, y + 20.0)], [deck - 4.0])[0]
            holes = [(a[1], b[0]) for a, b in zip(window, window[1:])]
            rear, front = max(holes, key=lambda hole: hole[1] - hole[0])
            with self.subTest(machine=machine):
                self.assertAlmostEqual(front - rear, grate.window_mm[1], delta=0.01)
                self.assertTrue(any(lo < rear and hi > front for lo, hi in rib), rib)


if __name__ == "__main__":
    unittest.main()
