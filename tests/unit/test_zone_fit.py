"""Independent geometric checks for CTP qualification zones, Wave 19 CAD remediations & HIL parity."""

from __future__ import annotations

import copy
import unittest
from pathlib import Path

from dog_machines.home_fit import residential_playback_markers, residential_step_keys
from dog_machines.ledger import loads_strict_json
from dog_machines.schemas import SchemaValidationError
from dog_machines.test_rig import validate_test_rig_summary
from dog_machines.zone_fit import (
    _part_tris,
    _pedal_adapter_fit,
    _point_in_slice,
    _point_to_seg_dist,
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
            "d01": (6.0, 13.0, 1.709, 4.979, 13.5, 2.209),
            "d02": (5.5, 12.5, 2.075, 5.5, 12.5, 2.075),
            "d03": (6.5, 13.104, 1.813, 4.701, 14.0, 2.709),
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
        # D03 rear combines folding deck hood + stationary frame cowl cleanly
        self.assertEqual(self.fits["d03"]["roller_aprons"]["rear"]["nearest_obstacle"]["part"], "frame+belt")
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
                    validate_test_rig_summary(bad, ROOT)

    def test_residential_hil_helper_edge_cases(self) -> None:
        self.assertEqual(residential_step_keys([]), [])
        self.assertEqual(
            residential_step_keys([{"t_ms": 0, "dom_act_v": 24.0}, {"t_ms": 33, "dom_act_v": 0.0}]),
            ["dom_act_v"],
        )
        self.assertEqual(
            residential_step_keys([{"t_ms": 0, "dom_act_v": 24.0}, {"t_ms": 20, "dom_act_v": 12.32}, {"t_ms": 60, "dom_act_v": 0.0}]),
            [],
        )
        with self.assertRaises(SchemaValidationError):
            residential_playback_markers("HIL-BAD", "t_ms", 20.0, [{"t_ms": 0.0, "dom_act_v": 24.0}])
        with self.assertRaises(SchemaValidationError):
            residential_playback_markers(
                "HIL-BAD",
                "t_ms",
                20.0,
                [{"t_ms": 0.0, "dom_act_v": 24.0}, {"t_ms": 20.0, "dom_act_v": 0.0}, {"t_ms": 80.0, "dom_act_v": 0.0}],
            )


if __name__ == "__main__":
    unittest.main()
