"""Independent geometric checks for CTP qualification zones, Wave 19 CAD remediations & HIL parity."""

from __future__ import annotations

import copy
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dog_machines import test_rig, zone_fit
from dog_machines.bench_intake import validate_tracked_intake_templates
from dog_machines.bench_pack import D04_PASSIVE_STACK_CONSTANTS
from dog_machines.dxf_packs import extract_closed_loop_boxes, parse_dxf_geometry
from dog_machines.ledger import (
    first_json_mismatch,
    humanize_criteria_text,
    loads_strict_json,
    validate_all_profiles,
)
from dog_machines.safety_hil import residential_playback_markers
from dog_machines.schemas import REQUIRED_STATUS_BOUNDARY, SchemaValidationError, validate_status_boundary
from dog_machines.test_rig import validate_test_rig_summary
from dog_machines.zone_fit import (
    _canonical_dxf_path,
    _extract_roller_bounds,
    _merge_collinear_segments,
    _outer_skirt_bounds,
    _part_tris,
    _pedal_adapter_fit,
    _plenum_shroud_fit,
    _point_in_slice,
    _point_to_seg_dist,
    _timer_clamp_fit,
    clamp_geometry,
    pedal_adapter_geometry,
    shroud_geometry,
)

ROOT = Path(__file__).resolve().parents[2]


class TestZoneFitAndHilParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = loads_strict_json(ROOT / "machines" / "ctp-test-rig-summary.json")
        cls.fits = cls.summary["deck_fit_verification"]
        cls.rig_glb = ROOT / "godot" / "assets" / "models" / "ctp_test_rig.glb"
        cls.profiles = validate_all_profiles(ROOT)
        cls.templates = validate_tracked_intake_templates(ROOT)

    def test_rig_fixture_dimensions_extracted_from_glb(self) -> None:
        self.assertEqual(
            clamp_geometry(self.rig_glb),
            {
                "collar_height_mm": 76.0,
                "outer_width_mm": 64.0,
                "jaw_width_mm": 40.0,
                "wall_thickness_mm": 12.0,
                "throat_width_mm": 40.0,
            },
        )
        self.assertEqual(
            pedal_adapter_geometry(self.rig_glb),
            {
                "saddle_length_mm": 76.0,
                "saddle_width_mm": 44.0,
                "saddle_height_mm": 56.0,
                "pocket_x_mm": 56.0,
                "pocket_y_mm": 28.0,
                "wall_thickness_mm": 8.0,
                "front_wall_x_mm": 0.0,
                "seat_floor_z_mm": 12.0,
                "pin_center_z_mm": 44.0,
                "pin_diameter_mm": 10.0,
            },
        )
        self.assertEqual(
            shroud_geometry(self.rig_glb),
            {
                "outer_x_mm": 260.0,
                "outer_y_mm": 260.0,
                "aperture_x_mm": 236.0,
                "aperture_y_mm": 236.0,
                "height_mm": 170.0,
            },
        )

    def test_roller_aprons_across_d01_to_d05_remediated_with_zero_overlap(self) -> None:
        expected_clearances = {
            # (rear_gap, rear_roller_clr, rear_corner_clr, front_gap, front_roller_clr, front_corner_clr)
            "d01": (6.0, 13.0, 1.706, 4.611, 13.5, 2.206),
            "d02": (5.5, 12.5, 2.075, 5.5, 12.5, 2.075),
            "d03": (6.493, 13.215, 2.636, 4.363, 18.0, 7.421),
            "d04": (6.0, 13.0, 1.709, 5.15, 13.5, 2.209),
            "d05": (6.0, 13.0, 1.709, 4.944, 13.5, 2.209),
        }
        for mid, (r_gap, r_rclr, r_cclr, f_gap, f_rclr, f_cclr) in expected_clearances.items():
            with self.subTest(machine=mid):
                ap = self.fits[mid]["roller_aprons"]
                self.assertEqual(ap["probe_diameter_mm"], 12.0)
                self.assertIs(ap["apron_probe_verified"], False)
                self.assertIs(ap["has_solid_overlap"], False)
                self.assertIs(ap["has_slat_wrap_interference"], False)
                for end, sgap, rclr, cclr in (
                    ("rear", r_gap, r_rclr, r_cclr),
                    ("front", f_gap, f_rclr, f_cclr),
                ):
                    e = ap[end]
                    self.assertAlmostEqual(e["slat_to_obstacle_gap_mm"], sgap, delta=0.05)
                    self.assertLess(e["top_opening_2d_mm"], 12.0)
                    self.assertAlmostEqual(e["roller_to_obstacle_gap_mm"], rclr, delta=0.05)
                    self.assertGreater(e["slat_outer_clearance_mm"], 5.0)
                    self.assertAlmostEqual(e["slat_corner_clearance_mm"], cclr, delta=0.05)
                    self.assertGreater(e["slat_corner_clearance_mm"], 1.5)
                    self.assertLess(e["max_hood_seam_gap_mm"], 12.0)
                    self.assertEqual(e["solid_overlap_mm"], 0.0)
                    self.assertIs(e["outer_end_closed"], True)
                    self.assertIs(e["admits_12mm_probe"], False)
                    self.assertEqual(e["status"], "covered_apron_blocks_probe")
                    self.assertGreater(len(e["nearest_obstacle"]["profile_segments_xz_mm"]), 0)

        # Independent check of D02 front apron hood clearing Ø72 mm front roller (X = 588..660) & moving slat corners
        d02_front = self.fits["d02"]["roller_aprons"]["front"]
        self.assertEqual(d02_front["roller_x_mm"], [588.0, 660.0])
        self.assertEqual(d02_front["nearest_obstacle"]["x_mm"], [614.5, 690.0])
        # D03's rear hood folds with the deck and hides the hinge shaft and the seam behind it
        self.assertEqual(self.fits["d03"]["roller_aprons"]["rear"]["nearest_obstacle"]["part"], "belt")
        self.assertEqual(self.fits["d03"]["roller_aprons"]["rear"]["max_hood_seam_gap_mm"], 0.0)
        # D05 front end now has a covered frame-mounted anti-pinch roller apron hood
        self.assertEqual(self.fits["d05"]["roller_aprons"]["front"]["nearest_obstacle"]["part"], "frame")

    def test_stationary_rear_relief_grates_match_dxf_and_clear_plenum(self) -> None:
        self.assertIs(self.fits["d02"]["relief_grate"]["present"], False)
        self.assertIs(self.fits["d02"]["relief_grate"]["grate_access_verified"], False)

        expected = {
            # (dxf_w, dxf_span, drum_core_clr, drum_flange_clr)
            "d01": (24.0, 484.0, 42.316, 29.197),
            "d03": (16.0, 412.0, 25.152, 13.175),
            "d04": (24.0, 502.0, 42.316, 29.197),
            "d05": (24.0, 470.0, 33.734, 21.186),
        }
        for mid, (dw, ds, c_core, c_flange) in expected.items():
            with self.subTest(machine=mid):
                gr = self.fits[mid]["relief_grate"]
                self.assertIs(gr["present"], True)
                self.assertIs(gr["grate_access_verified"], False)
                self.assertEqual(gr["slot_count"], 6)
                self.assertEqual(gr["dxf_slot_count"], 6)
                self.assertEqual(gr["grate_thickness_mm"], 3.0)
                self.assertEqual(gr["dxf_thickness_mm"], 3.0)
                self.assertEqual(gr["thickness_delta_vs_dxf_mm"], 0.0)
                self.assertEqual(gr["slot_width_x_mm"], dw)
                self.assertEqual(gr["slot_span_y_mm"], ds)
                self.assertEqual(gr["dxf_slot_width_x_mm"], dw)
                self.assertEqual(gr["dxf_slot_span_y_mm"], ds)
                self.assertEqual(gr["width_delta_vs_dxf_mm"], 0.0)
                self.assertEqual(gr["span_delta_vs_dxf_mm"], 0.0)
                self.assertIs(gr["dxf_match"], True)
                self.assertEqual(gr["plenum_overlap_x_mm"], 0.0)
                self.assertAlmostEqual(gr["clearance_to_drum_core_mm"], c_core, places=3)
                self.assertAlmostEqual(gr["clearance_to_drum_flange_mm"], c_flange, places=3)
                self.assertIs(gr["admits_4mm_blade"], True)
                self.assertIs(gr["admits_12mm_rod"], True)

    def test_remaining_ctp_fixture_fits_unblocked_across_d01_to_d05(self) -> None:
        # 1. sto_drop_timer_mount: 40 mm open-throat 76 mm C-clamp mounts laterally across all 5 machines
        expected_tc = {
            "d01": (30.0, 10.0, 527.0),
            "d02": (28.0, 12.0, 632.0),
            "d03": (28.0, 12.0, 92.0),
            "d04": (38.0, 2.0, 880.0),
            "d05": (32.0, 8.0, 496.0),
        }
        for mid, (sec_w, shim_mm, span_z) in expected_tc.items():
            with self.subTest(timer_clamp=mid):
                tc = self.fits[mid]["fixture_fits"]["timer_clamp"]
                self.assertEqual(tc["status"], "side_entry_fit_with_shim")
                self.assertIs(tc["clamp_fit_verified"], False)
                p = tc["candidates"][0]
                self.assertEqual(p["section_mm"][0], sec_w)
                self.assertEqual(p["shim_needed_mm"], shim_mm)
                self.assertEqual(p["clear_span_z_mm"], span_z)
                self.assertIs(p["fits_section"], True)
                self.assertIs(p["fits_height"], True)
                self.assertIs(p["clears_guard_wall"], True)
                self.assertIs(p["end_thread_required"], False)
        self.assertEqual(self.fits["d02"]["fixture_fits"]["timer_clamp"]["candidates"][0]["guard_gap_mm"], 41.0)
        self.assertEqual(self.fits["d02"]["fixture_fits"]["timer_clamp"]["candidates"][2]["guard_gap_mm"], 85.0)
        self.assertEqual(self.fits["d04"]["fixture_fits"]["timer_clamp"]["candidates"][0]["section_mm"], [38.0, 240.0])
        self.assertEqual(self.fits["d04"]["fixture_fits"]["timer_clamp"]["candidates"][0]["guard_gap_mm"], 181.0)
        # Secondary stanchions on D01 and D05 also clear relocated splash guards (>= 14 mm >= 12 mm clamp wall)
        self.assertEqual(self.fits["d01"]["fixture_fits"]["timer_clamp"]["candidates"][1]["guard_gap_mm"], 14.0)
        self.assertEqual(self.fits["d05"]["fixture_fits"]["timer_clamp"]["candidates"][1]["guard_gap_mm"], 14.0)

        # 2. pedal_abuse_load_adapter on D05 vs D01-D04
        for mid in ("d01", "d02", "d03", "d04"):
            self.assertIs(self.fits[mid]["fixture_fits"]["pedal_adapter"]["applicable"], False)
        d05_pa = self.fits["d05"]["fixture_fits"]["pedal_adapter"]
        self.assertIs(d05_pa["applicable"], True)
        self.assertEqual(d05_pa["treadle_to_cheek_gap_mm"], 11.0)
        self.assertEqual(d05_pa["min_cheek_overlap_mm"], 0.0)
        self.assertEqual(d05_pa["centered_cheek_overlap_mm"], 0.0)
        self.assertEqual(d05_pa["pin_bore_z_seated_mm"], [154.0, 164.0])
        self.assertLess(d05_pa["crank_arm_bounds_mm"]["x_mm"][0], -440.0)
        self.assertEqual(d05_pa["crank_arm_bounds_mm"]["x_mm"][1], -354.0)
        self.assertEqual(d05_pa["crank_arm_bounds_mm"]["y_mm"], [-334.0, -326.0])
        self.assertEqual(d05_pa["crank_arm_bounds_mm"]["z_mm"], [133.0, 151.0])
        self.assertIs(d05_pa["crank_arm_wall_overlap"], False)
        self.assertIs(d05_pa["crank_arm_pin_overlap"], False)
        self.assertEqual(d05_pa["status"], "clear_fit")
        self.assertIs(d05_pa["pedal_fit_verified"], False)
        # Fail-closed regression check: restoring a closed -X front wall must actively trigger crank_arm_wall_overlap
        closed_front = dict(d05_pa["fixture_geometry"], front_wall_x_mm=22.0)
        blocked_pa = _pedal_adapter_fit("d05", ROOT / "godot" / "assets" / "models" / "d05.glb", closed_front)
        self.assertIs(blocked_pa["crank_arm_wall_overlap"], True)
        self.assertEqual(blocked_pa["status"], "blocked_cheek_and_crank_overlap")

        # 3. smoke_tracer_plenum_shroud across D01-D05 (236 mm aperture / 260 mm flange)
        expected_ports = {"d01": 180.0, "d02": 188.0, "d03": 204.0, "d04": 224.0, "d05": 90.0}
        for mid, pd in expected_ports.items():
            with self.subTest(plenum_shroud=mid):
                ps = self.fits[mid]["fixture_fits"]["plenum_shroud"]
                self.assertEqual(ps["port_diameter_mm"], pd)
                self.assertEqual(ps["aperture_margin_mm"], 236.0 - pd)
                self.assertGreater(ps["aperture_margin_mm"], 0.0)
                self.assertEqual(ps["flange_overhang_mm"], [0.0, 0.0])
                self.assertEqual(ps["top_overhang_x_mm"], 0.0)
                self.assertIs(ps["guard_intersects_plenum"], False)
                self.assertEqual(ps["guard_overlap_z_mm"], 0.0)
                self.assertIs(ps["bulkhead_obstructs_port"], False)
                self.assertIs(ps["shroud_fit_verified"], False)
                self.assertEqual(
                    ps["status"],
                    "clear_fit_with_louv1_unpinned" if mid == "d04" else "clear_fit",
                )
        self.assertIs(self.fits["d04"]["fixture_fits"]["plenum_shroud"]["louv1_conflict"], True)
        self.assertIsNone(self.fits["d05"]["fixture_fits"]["plenum_shroud"]["rear_wall_gap_mm"])
        self.assertEqual(self.fits["d05"]["fixture_fits"]["plenum_shroud"]["plenum_face_mm"], [280.0, 320.0])

    def test_2d_cross_section_distance_and_containment_primitives(self) -> None:
        # Verify signed clearance detects both positive clearance (+4.0 mm) and solid overlap (-6.0 mm)
        box = [
            ((654.0, 36.0), (690.0, 36.0)),
            ((690.0, 36.0), (690.0, 260.0)),
            ((690.0, 260.0), (654.0, 260.0)),
            ((654.0, 260.0), (654.0, 36.0)),
        ]
        # Roller centered at (624, 217), r = 36 -> left face at X=654 is 30 mm away -> -6.0 mm overlap
        self.assertAlmostEqual(min(_point_to_seg_dist(624.0, 217.0, s) for s in box) - 36.0, -6.0)
        self.assertFalse(_point_in_slice(624.0, 217.0, box))
        self.assertTrue(_point_in_slice(672.0, 150.0, box))
        # Shifted box X = 664..690 gives exact +4.0 mm clearance
        clear_box = [((x0 + 10.0, z0), (x1 + 10.0, z1)) for (x0, z0), (x1, z1) in box]
        self.assertAlmostEqual(min(_point_to_seg_dist(624.0, 217.0, s) for s in clear_box) - 36.0, 4.0)

    def test_only_a_part_under_a_hood_is_left_out_of_the_seam_check(self) -> None:
        def box(x0: float, z0: float, x1: float, z1: float) -> list:
            corners = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
            return list(zip(corners, corners[1:] + corners[:1], strict=True))

        # An L-shaped rear hood: a top plate, and a skirt on its outer side
        corners = [(-40.0, 0.0), (-37.0, 0.0), (-37.0, 47.0), (0.0, 47.0), (0.0, 50.0), (-40.0, 50.0)]
        hood = list(zip(corners, corners[1:] + corners[:1], strict=True))
        shaft = box(-20.0, 20.0, -8.0, 32.0)
        self.assertEqual(zone_fit._max_open_seam([*hood, *shaft], "rear"), 0.0)
        # The same shaft is reachable where it sits outboard of the skirt, above the plate, or under a hood facing the other way.
        self.assertEqual(zone_fit._max_open_seam([*hood, *box(-70.0, 20.0, -55.0, 32.0)], "rear"), 15.0)
        self.assertEqual(zone_fit._max_open_seam([*hood, *box(-20.0, 63.0, -8.0, 75.0)], "rear"), 13.0)
        self.assertEqual(zone_fit._max_open_seam([*hood, *shaft], "front"), 15.0)

    def test_remediated_safety_guards_clear_frame_wash_bar_and_d05_envelope(self) -> None:
        # Verify relocated D01 and D05 splash guards sit cleanly on frame rails/cheeks with zero wash_bar overlap,
        # and D05 overall GLB width matches its 680.0 mm declared profile width exactly.
        d05_glb = ROOT / "godot" / "assets" / "models" / "d05.glb"
        all_ys = [
            p[1]
            for part in ("frame", "belt", "potty_gate", "waste_drawer", "wash_bar", "odor_fan", "safety_guard")
            for tri in _part_tris(d05_glb, part)
            for p in tri
        ]
        self.assertAlmostEqual(max(all_ys) - min(all_ys), 680.0, places=2)
        d05_sg_pts = [p for tri in _part_tris(d05_glb, "safety_guard") for p in tri]
        d05_wb_pts = [p for tri in _part_tris(d05_glb, "wash_bar") for p in tri]
        self.assertGreaterEqual(min(p[2] for p in d05_sg_pts), max(p[2] for p in d05_wb_pts) + 1.5)
        self.assertLessEqual(max(abs(p[1]) for p in d05_sg_pts), 312.5)
        d01_glb = ROOT / "godot" / "assets" / "models" / "d01.glb"
        d01_sg_pts = [p for tri in _part_tris(d01_glb, "safety_guard") for p in tri]
        self.assertGreaterEqual(min(abs(p[1]) for p in d01_sg_pts if p[0] > -605.0), 317.5)

    def test_zone_and_fixture_tamper_fails_closed(self) -> None:
        tamper_cases = [
            ("d02", lambda d: d["roller_aprons"].__setitem__("apron_probe_verified", True)),
            ("d02", lambda d: d["roller_aprons"]["front"].__setitem__("solid_overlap_mm", 6.0)),
            ("d01", lambda d: d["relief_grate"].__setitem__("plenum_overlap_x_mm", 5.0)),
            ("d03", lambda d: d["fixture_fits"]["timer_clamp"].__setitem__("status", "blocked_span_shortfall")),
            ("d05", lambda d: d["fixture_fits"]["pedal_adapter"].__setitem__("min_cheek_overlap_mm", 9.0)),
            ("d04", lambda d: d["fixture_fits"]["plenum_shroud"].__setitem__("aperture_margin_mm", -4.0)),
        ]
        for mid, mutate in tamper_cases:
            with self.subTest(machine=mid):
                bad = copy.deepcopy(self.summary)
                mutate(bad["deck_fit_verification"][mid])
                with self.assertRaises(SchemaValidationError):
                    validate_test_rig_summary(bad, ROOT, profiles=self.profiles, templates=self.templates)

    def test_synthetic_failure_paths_across_aprons_and_all_fixtures(self) -> None:
        # 1. _extract_roller_bounds must keep BOTH thick and 3 mm thin intruding belt-mounted hood skirts
        # at BOTH front and rear ends while recovering exact roller (rx, rz) coordinates.
        n_sides = 32
        for end, rcx, slat_x, skirt_x0, skirt_x1 in (
            ("front", 624.0, 600.0, 620.0, 623.0),
            ("rear", -624.0, -600.0, -623.0, -620.0),
        ):
            rcz, rad = 217.0, 36.0
            roller_segs = [
                (
                    (rcx + rad * math.cos(2 * math.pi * i / n_sides), rcz + rad * math.sin(2 * math.pi * i / n_sides)),
                    (rcx + rad * math.cos(2 * math.pi * ((i + 1) % n_sides) / n_sides), rcz + rad * math.sin(2 * math.pi * ((i + 1) % n_sides) / n_sides)),
                )
                for i in range(n_sides)
            ]
            # Realistic 3 mm thin intruding belt-mounted skirt dropping to Z = 160 mm
            thin_skirt = [
                ((skirt_x0, 160.0), (skirt_x1, 160.0)),
                ((skirt_x1, 160.0), (skirt_x1, 265.0)),
                ((skirt_x1, 265.0), (skirt_x0, 265.0)),
                ((skirt_x0, 265.0), (skirt_x0, 160.0)),
            ]
            rx, rz, guard_segs = _extract_roller_bounds(roller_segs + thin_skirt, slat_x, 260.0, end, 260.0)
            self.assertEqual(rx, (rcx - rad, rcx + rad), f"{end}: thin skirt corrupted roller X bounds")
            self.assertEqual(rz, (rcz - rad, rcz + rad), f"{end}: thin skirt corrupted roller Z bounds")
            self.assertEqual(len(guard_segs), 4, f"{end}: thin intruding skirt segments must remain intact")
            self.assertTrue(_point_in_slice((skirt_x0 + skirt_x1) * 0.5, rcz, guard_segs))

        # 2. _outer_skirt_bounds detects continuous outer skirt vs gapped/open skirt
        closed_skirt = [((664.0, 200.0), (664.0, 260.0))]
        open_skirt = [((664.0, 235.0), (664.0, 260.0))]
        self.assertEqual(_outer_skirt_bounds(closed_skirt, (588.0, 660.0), (181.0, 253.0), "front"), (True, 664.0))
        self.assertEqual(_outer_skirt_bounds(open_skirt, (588.0, 660.0), (181.0, 253.0), "front"), (False, None))

        # 3. _merge_collinear_segments collapses triangulation splits cleanly without altering endpoints
        split_square = [
            ((0.0, 0.0), (5.0, 0.0)),
            ((5.0, 0.0), (10.0, 0.0)),
            ((10.0, 0.0), (10.0, 10.0)),
            ((10.0, 10.0), (0.0, 10.0)),
            ((0.0, 10.0), (0.0, 0.0)),
        ]
        merged = _merge_collinear_segments(split_square)
        self.assertEqual(len(merged), 4)
        self.assertIn(((0.0, 0.0), (10.0, 0.0)), merged)

        # 4. _timer_clamp_fit synthetic failure modes: span shortfall, narrow jaw, wall interference, end-thread
        d03_glb = ROOT / "godot" / "assets" / "models" / "d03.glb"
        d02_glb = ROOT / "godot" / "assets" / "models" / "d02.glb"
        base_clamp = clamp_geometry(self.rig_glb)
        short_span = _timer_clamp_fit("d03", d03_glb, {**base_clamp, "collar_height_mm": 120.0}, 190.0)
        self.assertEqual(short_span["status"], "blocked_span_shortfall")
        narrow_jaw = _timer_clamp_fit("d02", d02_glb, {**base_clamp, "jaw_width_mm": 24.0}, 260.0)
        self.assertEqual(narrow_jaw["status"], "blocked_no_stanchion")
        thick_wall = _timer_clamp_fit("d02", d02_glb, {**base_clamp, "wall_thickness_mm": 50.0}, 260.0)
        self.assertEqual(thick_wall["status"], "blocked_guard_interference")
        narrow_throat = _timer_clamp_fit("d02", d02_glb, {**base_clamp, "throat_width_mm": 18.0}, 260.0)
        self.assertEqual(narrow_throat["status"], "fit_requires_end_thread")

        # 5. _pedal_adapter_fit synthetic failure modes: wall cheek overlap, isolated crank-pin overlap (Z=35), pocket shortfall
        d05_glb = ROOT / "godot" / "assets" / "models" / "d05.glb"
        base_pa = pedal_adapter_geometry(self.rig_glb)
        for bad_override in (
            {"wall_thickness_mm": 14.0},
            {"pin_center_z_mm": 35.0},
            {"pocket_x_mm": 20.0},
            {"pocket_y_mm": 18.0},
        ):
            res = _pedal_adapter_fit("d05", d05_glb, {**base_pa, **bad_override})
            self.assertEqual(res["status"], "blocked_cheek_and_crank_overlap", f"Expected block for {bad_override}")
            if "pin_center_z_mm" in bad_override:
                # At pin_center_z_mm=35.0 (pin Z=148..158), treadle top (141) clears while crank top (151) overlaps
                self.assertIs(res["crank_arm_pin_overlap"], True)

        # 6. _plenum_shroud_fit uniformly flags aperture shortfall (including Y-axis!) and flange overhang on ALL 5 machines
        base_sh = shroud_geometry(self.rig_glb)
        for mid in ("d01", "d02", "d03", "d04", "d05"):
            m_glb = ROOT / "godot" / "assets" / "models" / f"{mid}.glb"
            small_ap = _plenum_shroud_fit(mid, ROOT, m_glb, {**base_sh, "aperture_x_mm": 80.0, "aperture_y_mm": 80.0})
            self.assertTrue(small_ap["status"].startswith("blocked"), f"{mid}: port > aperture must block, got {small_ap['status']}")
            small_y_ap = _plenum_shroud_fit(mid, ROOT, m_glb, {**base_sh, "aperture_y_mm": 80.0})
            self.assertTrue(small_y_ap["status"].startswith("blocked"), f"{mid}: port > aperture_y must block, got {small_y_ap['status']}")
            huge_flange = _plenum_shroud_fit(mid, ROOT, m_glb, {**base_sh, "outer_y_mm": 450.0})
            self.assertTrue(huge_flange["status"].startswith("blocked"), f"{mid}: outer_y overhang must block, got {huge_flange['status']}")

    def test_zone_fit_cli_json_mismatch_dxf_hardening_and_d04_portal_parity(self) -> None:
        # 1. zone_fit CLI enforces fail-closed parity with or without --check (including negative tamper rejection)
        self.assertEqual(zone_fit.main(["--check"]), 0)
        self.assertEqual(zone_fit.main([]), 0)

        for tamper_fn in (
            lambda d: d["deck_fit_verification"]["d02"]["roller_aprons"]["front"].__setitem__("solid_overlap_mm", 5.0),
            lambda d: d.__setitem__("hardware_status", "measured"),
        ):
            bad_summary = copy.deepcopy(self.summary)
            tamper_fn(bad_summary)
            real_loads = test_rig.loads_strict_json

            def _intercept(path: Path, _bad: dict = bad_summary, _real=real_loads):
                return _bad if path.name == "ctp-test-rig-summary.json" else _real(path)

            with mock.patch.object(test_rig, "loads_strict_json", side_effect=_intercept):
                with self.assertRaises(SchemaValidationError):
                    zone_fit.main([])

        # 2. residential_playback_markers fails cleanly with SchemaValidationError on malformed/non-finite samples
        for bad_samples in (
            ["not_a_dict", {"t_ms": 10.0, "dom_act_v": 0.0}],
            [{"t_ms": 0.0, "dom_act_v": 24.0}, {"dom_act_v": 0.0}],
            [{"t_ms": 0.0, "dom_act_v": 24.0}, {"t_ms": 10.0}],
            [{"t_ms": 0.0, "dom_act_v": 24.0}, {"t_ms": float("nan"), "dom_act_v": 0.0}],
        ):
            with self.assertRaises(SchemaValidationError):
                residential_playback_markers("HIL-BAD", "t_ms", 0.0, bad_samples)

        # 2. first_json_mismatch locates nested bool/int, int/float, and -0.0/0.0 leaf drifts concisely
        d_bool = first_json_mismatch({"a": {"flag": 0}}, {"a": {"flag": False}})
        self.assertIn("$.a.flag", d_bool)
        self.assertIn("type int", d_bool)
        d_num = first_json_mismatch({"a": [1]}, {"a": [1.0]})
        self.assertIn("$.a[0]", d_num)
        d_zero = first_json_mismatch({"a": {"z": -0.0}}, {"a": {"z": 0.0}})
        self.assertIn("$.a.z", d_zero)

        # 3. humanize_criteria_text humanizes lowercase snake_case tags without touching uppercase hardware IDs
        self.assertEqual(
            humanize_criteria_text("Cut (WASH_V) with (heavy_gravity_base_over_70kg)"),
            "Cut (WASH_V) with (heavy gravity base over 70kg)",
        )

        # 4. validate_status_boundary rejects unexpected extra keys
        with self.assertRaises(SchemaValidationError):
            validate_status_boundary({**REQUIRED_STATUS_BOUNDARY, "extra_flag": True}, "test")

        # 5. _canonical_dxf_path rejects traversal / mismatched paths, and DXF parser rejects NaN & open contours
        with self.assertRaises(SchemaValidationError):
            _canonical_dxf_path(ROOT, "d01", "d01_rear_potty_relief_grate", "../machines/d01/profile.json")
        with tempfile.TemporaryDirectory() as tmp:
            nan_dxf = Path(tmp) / "nan_poly.dxf"
            nan_dxf.write_text(
                "0\nSECTION\n2\nENTITIES\n0\nLWPOLYLINE\n70\n1\n10\nNaN\n20\n0.0\n10\n10.0\n20\n0.0\n0\nENDSEC\n0\nEOF\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                parse_dxf_geometry(nan_dxf)

            open_dxf = Path(tmp) / "open.dxf"
            open_dxf.write_text(
                "0\nSECTION\n2\nENTITIES\n0\nLINE\n10\n0\n20\n0\n11\n10\n21\n0\n0\nLINE\n10\n10\n20\n0\n11\n10\n21\n10\n0\nENDSEC\n0\nEOF\n",
                encoding="utf-8",
            )
            stats = parse_dxf_geometry(open_dxf)
            with self.assertRaises(ValueError):
                extract_closed_loop_boxes(stats)

        # 6. D04 open front walk-in portal width in d04.glb matches bench_pack D04_PASSIVE_STACK_CONSTANTS["portal_width_m"]
        d04_frame_tris = _part_tris(ROOT / "godot" / "assets" / "models" / "d04.glb", "frame")
        pos_jamb_ys = [
            p[1]
            for t in d04_frame_tris
            if min(q[2] for q in t) <= 650.0 <= max(q[2] for q in t)
            and min(q[1] for q in t) >= 310.0
            and min(q[0] for q in t) >= 520.0
            for p in t
        ]
        neg_jamb_ys = [
            p[1]
            for t in d04_frame_tris
            if min(q[2] for q in t) <= 650.0 <= max(q[2] for q in t)
            and max(q[1] for q in t) <= -310.0
            and min(q[0] for q in t) >= 520.0
            for p in t
        ]
        clear_portal_w_m = round((min(pos_jamb_ys) - max(neg_jamb_ys)) / 1000.0, 3)
        self.assertEqual(clear_portal_w_m, D04_PASSIVE_STACK_CONSTANTS["portal_width_m"])


if __name__ == "__main__":
    unittest.main()
