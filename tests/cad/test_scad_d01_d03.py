"""OpenSCAD compilation, bounds parity, clearance, and fail-closed tests for D01-D03."""

from __future__ import annotations

import math
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

from dog_machines import fold_deck, splash_wing
from dog_machines.cradle_fit import belt_preview
from dog_machines.guard_check import guard_report
from dog_machines.ledger import loads_strict_json
from dog_machines.scad_pipeline import (
    MACHINE_PART_PIVOTS_MM,
    REQUIRED_PART_NAMES,
    compile_machine_scad,
    export_scad_part_stl,
)
from dog_machines.slot_depth import slot_depth_report
from dog_machines.stl_to_glb import parse_binary_stl
from dog_machines.zone_fit import (
    _part_tris,
    _seg_to_seg_dist,
    _slice_tris_y,
    fixture_fits_report,
    relief_grate_report,
    roller_apron_report,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _aabb_overlap_mm(b1: dict[str, list[float]], b2: dict[str, list[float]]) -> float:
    """Return minimum positive penetration depth across X,Y,Z (0.0 if separated)."""
    overlaps = [
        min(b1["max"][i], b2["max"][i]) - max(b1["min"][i], b2["min"][i])
        for i in range(3)
    ]
    if all(ov > 0.5 for ov in overlaps):
        return min(overlaps)
    return 0.0


def _turned(segs, deg):
    """Slice segments of D03's deck, turned about its hinge."""
    (hx, hz), c, s = fold_deck.HINGE_MM, math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [tuple((hx + (x - hx) * c - (z - hz) * s, hz + (x - hx) * s + (z - hz) * c) for x, z in seg) for seg in segs]


def _arms(segs, centre):
    """Split segments where they pass closest to the centre, so that along each piece the distance only grows."""
    out = []
    for a, b in segs:
        (ax, ay), (bx, by) = ((p[0] - centre[0], p[1] - centre[1]) for p in (a, b))
        dx, dy = bx - ax, by - ay
        t = min(max(-(ax * dx + ay * dy) / (dx * dx + dy * dy), 0.0), 1.0)
        near = (ax + t * dx, ay + t * dy)
        out += [(math.hypot(*near), math.hypot(*end), near, end) for end in ((ax, ay), (bx, by)) if math.dist(near, end) > 1e-6]
    return out


def _bearing(arm, r):
    """Direction in degrees from the centre to the point of a piece at distance r."""
    (x, y), (ex, ey) = arm[2:]
    dx, dy = ex - x, ey - y
    a, b, c = dx * dx + dy * dy, x * dx + y * dy, x * x + y * y - r * r
    s = (math.sqrt(max(b * b - a * c, 0.0)) - b) / a
    return math.degrees(math.atan2(y + s * dy, x + s * dx))


def _first_touch(moving, fixed, centre, stop, way=1.0):
    """Smallest turn in degrees (up to stop) that brings one outline onto the other, or None.

    Two outlines can only meet at points equally far from the centre, so no angle is stepped over.
    """
    first, still = None, _arms(fixed, centre)
    for m in _arms(moving, centre):
        for f in still:
            low, high = max(m[0], f[0]), min(m[1], f[1])
            if low > high:
                continue
            turns = [(way * (_bearing(f, r) - _bearing(m, r)) + 180.0) % 360.0 - 180.0 for r in (low, (low + high) / 2.0, high)]
            crossed = min(turns) < 0.0 < max(turns) < min(turns) + 90.0  # they already cut through each other
            turn = 0.0 if crossed else min(t % 360.0 for t in turns)
            if turn <= stop and (first is None or turn < first):
                first = turn
    return first


def _between_faces(tris, axis):
    """One level between every two neighbouring flat faces, so no flat-sided part can hide between two slices."""
    faces = sorted({round(tri[0][axis], 2) for tri in tris if max(p[axis] for p in tri) - min(p[axis] for p in tri) < 1e-3})
    return [(a + b) / 2.0 for a, b in zip(faces, faces[1:]) if b - a > 0.1]


def _slice_z(tris, z):
    return _slice_tris_y([tuple((x, h, y) for x, y, h in tri) for tri in tris], z)


def _is_wing(tri) -> bool:
    """True for D03's splash wings, which lie ahead of the hinge pins. The hinge's 7 mm knuckle stays with the fixed panes."""
    px, py = splash_wing.HINGE_PIN_MM
    return min(p[0] for p in tri) > px + 1.0 and max(math.hypot(p[0] - px, abs(p[1]) - py) for p in tri) > 3.6


def _swung(tris, side, deg):
    """D03's splash wing on one side (+1 or -1), turned in behind the deck."""
    (px, py), c, s = splash_wing.HINGE_PIN_MM, math.cos(math.radians(deg)), math.sin(math.radians(deg))
    wing = [tri for tri in tris if _is_wing(tri) and tri[0][1] * side > 0.0]
    return [tuple((px + (x - px) * c + (y * side - py) * s, side * (py + (y * side - py) * c - (x - px) * s), z) for x, y, z in tri) for tri in wing]


def _welded(tris, start, goal) -> bool:
    """True if one connected surface holds both a start vertex and a goal vertex."""
    links, found, goals = defaultdict(set), set(), set()
    for tri in tris:
        keys = [tuple(round(v * 10) for v in p) for p in tri]
        for key, p in zip(keys, tri):
            links[key].update(keys)
            if start(p):
                found.add(key)
            if goal(p):
                goals.add(key)
    queue = list(found)
    while queue and not found & goals:
        fresh = links[queue.pop()] - found
        found |= fresh
        queue.extend(fresh)
    return bool(found & goals)


class TestOpenScadD01ToD03(unittest.TestCase):
    def test_compile_d01_d02_d03_non_mutating_and_separated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            fits = loads_strict_json(REPO_ROOT / "machines" / "ctp-test-rig-summary.json")["deck_fit_verification"]
            for mid in ("d01", "d02", "d03"):
                with self.subTest(machine_id=mid):
                    receipt = compile_machine_scad(
                        mid,
                        repo_root=REPO_ROOT,
                        render_png=True,
                        check_bounds=True,
                        output_dir=out_dir,
                    )
                    self.assertTrue(receipt.glb_path.is_relative_to(out_dir))
                    self.assertTrue(receipt.glb_path.exists())
                    if mid != "d06":
                        profile = loads_strict_json(REPO_ROOT / "machines" / mid / "profile.json")
                        deck_z = float(profile["sim_tuning"]["deck_surface_height_mm"])
                        rig_glb = REPO_ROOT / "godot" / "assets" / "models" / "ctp_test_rig.glb"
                        self.assertEqual(belt_preview(
                            receipt.glb_path, deck_z,
                            profile["canine_envelope"]["usable_deck_width_mm"],
                        ), fits[mid]["preview"], f"{mid}: fresh slats disagree with cradle preview")
                        fresh_aprons = roller_apron_report(mid, receipt.glb_path, rig_glb, fits[mid]["preview"], deck_z)
                        self.assertEqual(
                            fresh_aprons,
                            fits[mid]["roller_aprons"],
                            f"{mid}: fresh GLB disagrees with roller-apron report",
                        )
                        self.assertIs(fresh_aprons["has_solid_overlap"], False)
                        self.assertIs(fresh_aprons["has_slat_wrap_interference"], False)
                        for end in ("rear", "front"):
                            self.assertIs(fresh_aprons[end]["admits_12mm_probe"], False)
                        if fresh_aprons["rear"]["wash_bar_to_roller_gap_mm"] is not None:
                            self.assertGreater(fresh_aprons["rear"]["wash_bar_to_roller_gap_mm"], 10.0)
                        fresh_grate = relief_grate_report(mid, REPO_ROOT, receipt.glb_path, rig_glb, deck_z)
                        self.assertEqual(
                            fresh_grate,
                            fits[mid]["relief_grate"],
                            f"{mid}: fresh GLB disagrees with relief-grate report",
                        )
                        if fresh_grate["present"]:
                            self.assertEqual(fresh_grate["plenum_overlap_x_mm"], 0.0)
                            self.assertEqual(fresh_grate["width_delta_vs_dxf_mm"], 0.0)
                            self.assertEqual(fresh_grate["span_delta_vs_dxf_mm"], 0.0)
                            self.assertEqual(fresh_grate["thickness_delta_vs_dxf_mm"], 0.0)
                        fresh_fits = fixture_fits_report(mid, REPO_ROOT, receipt.glb_path, rig_glb, deck_z)
                        self.assertEqual(
                            fresh_fits,
                            fits[mid]["fixture_fits"],
                            f"{mid}: fresh GLB disagrees with fixture-fit report",
                        )
                        self.assertEqual(fresh_fits["timer_clamp"]["status"], "side_entry_fit_with_shim")
                        self.assertEqual(fresh_fits["plenum_shroud"]["status"], "clear_fit")
                        self.assertIs(fresh_fits["plenum_shroud"]["guard_intersects_plenum"], False)
                        self.assertIs(fresh_fits["plenum_shroud"]["bulkhead_obstructs_port"], False)
                        if mid == "d01":
                            sg_pts = [p for t in _part_tris(receipt.glb_path, "safety_guard") for p in t]
                            self.assertGreaterEqual(min(abs(p[1]) for p in sg_pts if p[0] > -605.0), 317.5)
                    if mid == "d02":
                        fit = fits[mid]
                        self.assertEqual(
                            slot_depth_report(receipt.glb_path, fit["preview"], fit["opening_screen"]),
                            fit["slot_depth"], "Fresh D02 belt and frame disagree with the depth sweep",
                        )
                        gauge = REPO_ROOT / "godot" / "assets" / "models" / "ctp_test_rig.glb"
                        self.assertEqual(guard_report(receipt.glb_path, gauge, fit), fit["guard_check"])
                    self.assertGreater(receipt.glb_report.file_size_bytes, 1024)
                    self.assertEqual(receipt.glb_report.part_names, REQUIRED_PART_NAMES)
                    self.assertIsNotNone(receipt.png_path)
                    assert receipt.png_path is not None
                    self.assertTrue(receipt.png_path.is_relative_to(out_dir))
                    self.assertTrue(receipt.png_path.exists())
                    self.assertAlmostEqual(receipt.machine_bounds_mm["min"][2], 0.0, delta=1.0)

                    # Moving subassemblies must have zero 3D AABB intersection
                    pb = receipt.glb_report.part_bounds_mm
                    for p1, p2 in (
                        ("belt", "potty_gate"),
                        ("potty_gate", "waste_drawer"),
                        ("potty_gate", "wash_bar"),
                        ("belt", "wash_bar"),
                        ("waste_drawer", "wash_bar"),
                    ):
                        ov = _aabb_overlap_mm(pb[p1], pb[p2])
                        self.assertEqual(
                            ov,
                            0.0,
                            f"{mid}: moving parts {p1} and {p2} overlap by {ov:.1f} mm",
                        )

                    # D01 Rev C: twin curved under-slat POM-C glide rails (Y=+/-93.35 mm, 186.7 mm span)
                    # must exist inside d01_frame without piercing d01_belt side shrouds or return slats
                    if mid == "d01":
                        from dog_machines.stl_to_glb import parse_binary_stl

                        d01_frame_stl = out_dir / "d01_frame_chk.stl"
                        export_scad_part_stl(
                            REPO_ROOT / "cad" / "machines" / "d01_rear_dock_mill.scad",
                            "frame",
                            d01_frame_stl,
                        )
                        fmesh1 = parse_binary_stl(d01_frame_stl)
                        rail_hits = 0
                        for (v0, v1, v2) in fmesh1.triangles:
                            tx0, tx1 = min(v0[0], v1[0], v2[0]), max(v0[0], v1[0], v2[0])
                            ty0, ty1 = min(v0[1], v1[1], v2[1]), max(v0[1], v1[1], v2[1])
                            tz0, tz1 = min(v0[2], v1[2], v2[2]), max(v0[2], v1[2], v2[2])
                            if tx1 > -135.0 and tx0 < 555.0 and tz1 > 190.0 and tz0 < 218.0:
                                if (ty1 > 82.0 and ty0 < 105.0) or (ty1 > -105.0 and ty0 < -82.0):
                                    rail_hits += 1
                            if tx1 > -145.0 and tx0 < 565.0 and tz1 > 147.0 and tz0 < 213.0:
                                if (ty1 > 283.5 and ty0 < 296.5) or (ty1 > -296.5 and ty0 < -283.5):
                                    self.fail(
                                        f"D01 frame rail/tie-bar pierces d01_belt side shroud: X=[{tx0:.1f},{tx1:.1f}] Y=[{ty0:.1f},{ty1:.1f}] Z=[{tz0:.1f},{tz1:.1f}]"
                                    )
                            if tx1 > -145.0 and tx0 < 565.0 and ty1 > -274.0 and ty0 < 274.0 and tz1 > 133.5 and tz0 < 143.0:
                                self.fail(
                                    f"D01 frame intrudes into return slats: X=[{tx0:.1f},{tx1:.1f}] Y=[{ty0:.1f},{ty1:.1f}] Z=[{tz0:.1f},{tz1:.1f}]"
                                )
                        self.assertGreaterEqual(
                            rail_hits,
                            20,
                            f"D01 Rev C under-slat POM-C glide rails missing in d01_frame (hits={rail_hits})",
                        )

                    # D02 Rev B/C: production HDPE waste drawer is 80 mm tall at Z=36..116 mm (aligned to DXF bay Z=34..118),
                    # clears d02_frame sump pan (Z<=34 mm), and rail crossbars clear d02_belt side rails (|Y|>=282 mm)
                    if mid == "d02":
                        drawer_h = pb["waste_drawer"]["max"][2] - pb["waste_drawer"]["min"][2]
                        self.assertAlmostEqual(
                            drawer_h,
                            80.0,
                            delta=1.0,
                            msg=f"D02 Rev C waste_drawer height expected 80 mm, got {drawer_h:.1f} mm",
                        )
                        self.assertAlmostEqual(
                            pb["waste_drawer"]["min"][2],
                            36.0,
                            delta=1.0,
                            msg=f"D02 Rev C waste_drawer min_z expected 36 mm (DXF bay datum), got {pb['waste_drawer']['min'][2]:.1f}",
                        )
                        from dog_machines.stl_to_glb import parse_binary_stl

                        frame_stl = out_dir / "d02_frame_chk.stl"
                        export_scad_part_stl(
                            REPO_ROOT / "cad" / "machines" / "d02_underdeck_washdown.scad",
                            "frame",
                            frame_stl,
                        )
                        fmesh = parse_binary_stl(frame_stl)
                        # Check no frame geometry AABB overlaps the drawer bay (X in [-495,-185], |Y|<260, Z in [34.5,117.5])
                        # or pierces d02_belt side rails (X in [-510,640], |Y| in [282.5,297.5], Z in [185,251])
                        for (v0, v1, v2) in fmesh.triangles:
                            tx0, tx1 = min(v0[0], v1[0], v2[0]), max(v0[0], v1[0], v2[0])
                            ty0, ty1 = min(v0[1], v1[1], v2[1]), max(v0[1], v1[1], v2[1])
                            tz0, tz1 = min(v0[2], v1[2], v2[2]), max(v0[2], v1[2], v2[2])
                            if tx1 > -495.0 and tx0 < -185.0 and ty1 > -260.0 and ty0 < 260.0 and tz1 > 34.5 and tz0 < 117.5:
                                self.fail(
                                    f"D02 frame sump/structure intrudes into waste_drawer bay: tri Z=[{tz0:.1f},{tz1:.1f}]"
                                )
                            if tx1 > -510.0 and tx0 < 640.0 and tz1 > 185.0 and tz0 < 251.0:
                                if (ty1 > 282.5 and ty0 < 297.5) or (ty1 > -297.5 and ty0 < -282.5):
                                    self.fail(
                                        f"D02 frame rail crossbar pierces d02_belt side rail: tri X=[{tx0:.1f},{tx1:.1f}] Y=[{ty0:.1f},{ty1:.1f}] Z=[{tz0:.1f},{tz1:.1f}]"
                                    )

                    # D03's hinged deck stays ahead of the potty gate and carries its 726 mm rails and front legs
                    if mid == "d03":
                        self.assertGreaterEqual(pb["potty_gate"]["min"][0], -360.0)
                        self.assertGreaterEqual(pb["belt"]["min"][0], pb["potty_gate"]["max"][0])
                        self.assertAlmostEqual(pb["belt"]["min"][0], fold_deck.HINGE_MM[0] - 37.8, delta=0.5)
                        self.assertAlmostEqual(pb["belt"]["max"][0], 640.0, delta=2.0)
                        self.assertAlmostEqual(pb["belt"]["min"][2], 0.0, delta=1.0)

    def test_d03_deck_and_wings_swing_without_touching_anything(self) -> None:
        """Turn slices of the deck and of both wings past slices of everything else, and find the first contact."""
        hx, hz = fold_deck.HINGE_MM
        self.assertEqual(MACHINE_PART_PIVOTS_MM["d03"]["belt"], (hx, 0.0, hz))
        scad = REPO_ROOT / "cad" / "machines" / "d03_wallmount_foldaway.scad"
        tris = {}
        with tempfile.TemporaryDirectory() as tmp:
            for part in ("belt", "frame", "frame_without_flap", "wash_bar", "safety_guard"):
                stl = Path(tmp) / f"{part}.stl"
                export_scad_part_stl(scad, part, stl)
                tris[part] = parse_binary_stl(stl).triangles
        panes = [tri for tri in tris["safety_guard"] if not _is_wing(tri)]
        out = {side: _swung(tris["safety_guard"], side, 0.0) for side in (1, -1)}
        self.assertEqual(len(panes) + len(out[1]) + len(out[-1]), len(tris["safety_guard"]))

        # Deck down: either wing swings in first, then the other. Nothing is in their way at any height.
        first, second = splash_wing.FIRST_IN_DEG, splash_wing.SECOND_IN_DEG
        everything = [tri for part in ("belt", "frame", "wash_bar", "safety_guard") for tri in tris[part]]
        heights = [p[2] for tri in out[1] + out[-1] for p in tri]
        for z in [z for z in _between_faces(everything, 2) if min(heights) < z < max(heights)]:
            around = [seg for part in ("belt", "frame", "wash_bar") for seg in _slice_z(tris[part], z)] + _slice_z(panes, z)
            for side in (1, -1):
                pin = (splash_wing.HINGE_PIN_MM[0], side * splash_wing.HINGE_PIN_MM[1])
                wing, other = _slice_z(out[side], z), _slice_z(out[-side], z)
                parked = _slice_z(_swung(tris["safety_guard"], -side, first), z)
                self.assertTrue(wing and parked)
                with self.subTest(z=z, side=side):
                    self.assertIsNone(_first_touch(wing, around + other, pin, first, way=-side))
                    self.assertIsNone(_first_touch(wing, around + parked, pin, second, way=-side))

        # Both wings in: the deck folds until its rails land on the rubber buffers, and touches nothing else on the way.
        landed = defaultdict(list)
        for y in _between_faces(everything, 1):
            deck = _slice_tris_y(tris["belt"], y)
            fixed = [seg for part in ("frame_without_flap", "wash_bar") for seg in _slice_tris_y(tris[part], y)] + _slice_tris_y(panes, y)
            self.assertTrue(deck and fixed, f"nothing to compare at Y = {y}")
            for left, right in ((first, second), (second, first)):
                wings = [seg for side, deg in ((1, left), (-1, right)) for seg in _slice_tris_y(_swung(tris["safety_guard"], side, deg), y)]
                with self.subTest(y=y, left=left):
                    touch = _first_touch(deck, fixed + wings, (hx, hz), 89.0)
                    if touch is not None:
                        landed[left, y > 0.0].append(touch)
                        self.assertGreater(touch, fold_deck.FULL_FOLD_DEG - 0.06)
                        self.assertTrue(290.0 < abs(y) < 323.0)
        self.assertEqual(len(landed), 4, "in either order, both rails land")
        for touches in landed.values():
            self.assertAlmostEqual(min(touches), fold_deck.FULL_FOLD_DEG, delta=0.06)

        # A wing that is still out stops the deck before it can rise. The lift springs pass beside the stops on the deck.
        for side in (1, -1):
            touch = _first_touch(_slice_tris_y(tris["belt"], side * 288.0), _slice_tris_y(out[side], side * 288.0), (hx, hz), 88.0)
            self.assertTrue(0.05 < touch < 0.5, touch)
            stop = [seg for seg in _slice_tris_y(tris["belt"], side * 312.0) if min(seg[0][1], seg[1][1]) > 200.0]
            for deg in range(0, 89):
                spring = (fold_deck.CABINET_PIN_MM, _turned([(fold_deck.DECK_PIN_MM, fold_deck.HINGE_MM)], deg)[0][0])
                self.assertGreater(min(_seg_to_seg_dist(seg, spring) for seg in _turned(stop, deg)), 12.0, deg)

        # The hood's nose keeps one narrow gap to the fixed cowl, too small for a claw, at every angle. The flap covers the
        # groove above it, so with the deck down the way from the deck to the dock is level.
        nose = _slice_tris_y(tris["belt"], 0.0005)
        cowl = [seg for seg in _slice_tris_y(tris["frame_without_flap"], 0.0005) if min(seg[0][0], seg[1][0]) > -120.0]
        for deg in (0, 22, 44, 66, 88):
            gap = min(_seg_to_seg_dist(a, b) for a in _turned(nose, deg) for b in cowl)
            self.assertTrue(2.0 <= gap <= 3.0, f"{gap:.2f} mm between hood and cowl at {deg} deg")
        for y in (0.0005, 200.0, -200.0, 288.0, -288.0):
            floor = [seg for part in ("belt", "frame") for seg in _slice_tris_y(tris[part], y)]
            wing = _slice_tris_y(out[1 if y > 0.0 else -1], y)
            for x in range(-126 if abs(y) < 280.0 else -132, -30, 2):
                tops = [z0 + (x + 0.1 - x0) * (z1 - z0) / (x1 - x0) for (x0, z0), (x1, z1) in floor if (x0 < x + 0.1) != (x1 < x + 0.1)]
                low = [z0 + (x + 0.1 - x0) * (z1 - z0) / (x1 - x0) for (x0, z0), (x1, z1) in wing if (x0 < x + 0.1) != (x1 < x + 0.1)]
                with self.subTest(x=x, y=y):
                    self.assertTrue(187.7 < max(tops) < 190.1, max(tops))
                    self.assertTrue(abs(y) < 280.0 or 1.0 < min(low) - max(tops) < 4.0, "a gap under the wing")
        # Further forward, no point along a wing's lower edge is more than a claw's width from the deck.
        for side in (1, -1):
            floor, wing = _slice_tris_y(tris["belt"], side * 288.0), _slice_tris_y(out[side], side * 288.0)
            for x in range(-30, 376, 2):
                low = min(z0 + (x + 0.1 - x0) * (z1 - z0) / (x1 - x0) for (x0, z0), (x1, z1) in wing if (x0 < x + 0.1) != (x1 < x + 0.1))
                gap = min(_seg_to_seg_dist(((x + 0.1, low), (x + 0.1, low + 0.01)), seg) for seg in floor)
                self.assertTrue(1.0 < gap < 4.0, f"{gap:.2f} mm under the wing at X = {x}")

        # On both sides the hinge shaft runs through a hole in a fixed bracket that is part of the frame.
        for y in (327.0, -327.0):
            hole = [math.hypot(p[0] - hx, p[1] - hz) for seg in _slice_tris_y(tris["frame"], y) for p in seg]
            shaft = [math.hypot(p[0] - hx, p[1] - hz) for seg in _slice_tris_y(tris["belt"], y) for p in seg]
            self.assertAlmostEqual(max(r for r in shaft if r < 10.0), 6.0, delta=0.05)
            self.assertTrue(6.05 < min(hole) < 6.3, f"the shaft hole's radius is {min(hole):.2f} mm")
        for sign in (1.0, -1.0):
            self.assertTrue(_welded(tris["frame"], lambda v: v[1] * sign > 325.0 and math.hypot(v[0] - hx, v[2] - hz) < 21.0,
                                    lambda v: v[1] * sign < 281.0 and v[0] < -300.0), "hinge bracket is loose")
            self.assertTrue(_welded(tris["frame"], lambda v: abs(v[1]) < 272.5 and -129.0 < v[0] < -61.0 and v[2] > 189.0,
                                    lambda v: v[1] * sign > 290.0 and v[0] < -300.0), "cowl or its flap is loose")
            self.assertTrue(_welded(tris["belt"], lambda v: abs(v[1]) < 281.0 and 7.0 < v[0] < 27.0 and v[2] > 195.0,
                                    lambda v: v[1] * sign > 290.0 and v[0] > 600.0), "rear hood is loose")

        # The spring pins sit where the lift is worked out.
        for part, (px, pz) in (("frame", fold_deck.CABINET_PIN_MM), ("belt", fold_deck.DECK_PIN_MM)):
            for sign in (1.0, -1.0):
                xs, zs = zip(*(p for seg in _slice_tris_y(tris[part], sign * 326.0) for p in seg if math.dist(p, (px, pz)) < 95.0))
                self.assertTrue(min(xs) < px < max(xs) and min(zs) < pz < max(zs), f"no {part} pin at {px}, {pz}")

    def test_invalid_part_name_fails_closed(self) -> None:
        scad_path = REPO_ROOT / "cad" / "machines" / "d01_rear_dock_mill.scad"
        self.assertTrue(scad_path.exists(), f"Missing {scad_path}")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises((ValueError, RuntimeError)):
                export_scad_part_stl(scad_path, "nonexistent_part", Path(tmp) / "bad.stl")


if __name__ == "__main__":
    unittest.main()
