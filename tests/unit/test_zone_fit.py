"""Independent geometric checks for Wave 18 CTP qualification zones & fixture fits."""

from __future__ import annotations

import copy
import unittest
from pathlib import Path

from dog_machines.home_fit import residential_playback_markers, residential_step_keys
from dog_machines.ledger import loads_strict_json
from dog_machines.schemas import SchemaValidationError
from dog_machines.test_rig import validate_test_rig_summary
from dog_machines.zone_fit import clamp_geometry, pedal_adapter_geometry, shroud_geometry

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
                "collar_height_mm": 95.0,
                "outer_width_mm": 56.0,
                "jaw_width_mm": 32.0,
                "wall_thickness_mm": 12.0,
                "throat_width_mm": 8.0,
            },
        )
        self.assertEqual(
            pedal_adapter_geometry(self.rig_glb),
            {
                "saddle_length_mm": 84.0,
                "saddle_width_mm": 64.0,
                "saddle_height_mm": 46.0,
                "pocket_x_mm": 40.0,
                "pocket_y_mm": 40.0,
                "wall_thickness_mm": 12.0,
                "front_wall_x_mm": 22.0,
                "seat_floor_z_mm": 12.0,
                "pin_center_z_mm": 34.0,
                "pin_diameter_mm": 10.0,
            },
        )
        self.assertEqual(
            shroud_geometry(self.rig_glb),
            {
                "outer_x_mm": 256.0,
                "outer_y_mm": 256.0,
                "aperture_x_mm": 220.0,
                "aperture_y_mm": 220.0,
                "height_mm": 170.0,
            },
        )

    def test_roller_aprons_across_d01_to_d05_and_d02_front_overlap(self) -> None:
        expected_gaps = {
            "d01": (77.75, 29.0, 0.0, 78.75, 30.0, 0.0),
            "d02": (55.5, 10.0, 0.0, 39.5, -6.0, 6.0),
            "d03": (107.75, 60.0, 0.0, 51.75, 4.0, 0.0),
            "d04": (103.75, 50.0, 0.0, 121.75, 68.0, 0.0),
            "d05": (123.75, 80.0, 0.0, None, None, 0.0),
        }
        for mid, (r_sgap, r_rgap, r_ov, f_sgap, f_rgap, f_ov) in expected_gaps.items():
            with self.subTest(machine=mid):
                ap = self.fits[mid]["roller_aprons"]
                self.assertEqual(ap["probe_diameter_mm"], 12.0)
                self.assertIs(ap["apron_probe_verified"], False)
                self.assertEqual(ap["rear"]["slat_to_obstacle_gap_mm"], r_sgap)
                self.assertEqual(ap["rear"]["roller_to_obstacle_gap_mm"], r_rgap)
                self.assertEqual(ap["rear"]["solid_overlap_mm"], r_ov)
                self.assertIs(ap["rear"]["admits_12mm_probe"], True)
                self.assertEqual(ap["front"]["slat_to_obstacle_gap_mm"], f_sgap)
                self.assertEqual(ap["front"]["roller_to_obstacle_gap_mm"], f_rgap)
                self.assertEqual(ap["front"]["solid_overlap_mm"], f_ov)
                self.assertIs(ap["front"]["admits_12mm_probe"], True)
                self.assertIs(ap["has_solid_overlap"], mid == "d02")

        # Independent CAD check of D02 front apron X=654..690 vs front Ø72 mm roller X=588..660
        d02_front = self.fits["d02"]["roller_aprons"]["front"]
        self.assertEqual(d02_front["roller_x_mm"], [588.0, 660.0])
        self.assertEqual(d02_front["nearest_obstacle"]["x_mm"], [654.0, 690.0])
        self.assertEqual(d02_front["status"], "solid_overlap_and_open_top")
        self.assertEqual(self.fits["d05"]["roller_aprons"]["front"]["status"], "open_end_no_apron")

    def test_stationary_rear_relief_grates_vs_dxf_and_drum_clearance(self) -> None:
        self.assertIs(self.fits["d02"]["relief_grate"]["present"], False)
        self.assertIs(self.fits["d02"]["relief_grate"]["grate_access_verified"], False)

        expected = {
            # (len_x, wid_y, dxf_w, dxf_span, plenum_ov, drum_core_clr, drum_flange_clr)
            "d01": (320.0, 548.0, 24.0, 484.0, 5.0, 33.316, 20.197),
            "d03": (200.0, 464.0, 16.0, 412.0, 0.0, 16.152, 4.175),
            "d04": (320.0, 566.0, 24.0, 502.0, 0.0, 33.316, 20.197),
            "d05": (300.0, 526.0, 24.0, 470.0, 0.0, 24.734, 12.186),
        }
        for mid, (lx, wy, dw, ds, pov, c_core, c_flange) in expected.items():
            with self.subTest(machine=mid):
                gr = self.fits[mid]["relief_grate"]
                self.assertIs(gr["present"], True)
                self.assertIs(gr["grate_access_verified"], False)
                self.assertEqual(gr["slot_count"], 6)
                self.assertEqual(gr["dxf_slot_count"], 6)
                self.assertEqual(gr["grate_thickness_mm"], 12.0)
                self.assertEqual(gr["dxf_thickness_mm"], 3.0)
                # Independent formula from cad/lib/subsystems.scad potty_relief_grate():
                bar_step = (lx - 24.0) / 6.0
                self.assertAlmostEqual(gr["slot_width_x_mm"], round(bar_step * 0.56, 3), places=3)
                self.assertEqual(gr["slot_span_y_mm"], wy - 36.0)
                self.assertEqual(gr["dxf_slot_width_x_mm"], dw)
                self.assertEqual(gr["dxf_slot_span_y_mm"], ds)
                self.assertAlmostEqual(gr["width_delta_vs_dxf_mm"], gr["slot_width_x_mm"] - dw, places=3)
                self.assertEqual(gr["span_delta_vs_dxf_mm"], (wy - 36.0) - ds)
                self.assertEqual(gr["plenum_overlap_x_mm"], pov)
                self.assertAlmostEqual(gr["clearance_to_drum_core_mm"], c_core, places=3)
                self.assertAlmostEqual(gr["clearance_to_drum_flange_mm"], c_flange, places=3)
                self.assertIs(gr["admits_4mm_blade"], True)
                self.assertIs(gr["admits_12mm_rod"], True)

    def test_remaining_ctp_fixture_fits_across_d01_to_d05(self) -> None:
        # 1. sto_drop_timer_mount across all 5 residential machines
        self.assertEqual(self.fits["d01"]["fixture_fits"]["timer_clamp"]["status"], "conditional_shim_and_end_thread")
        d01_secs = [c["section_mm"][0] for c in self.fits["d01"]["fixture_fits"]["timer_clamp"]["candidates"]]
        self.assertEqual(d01_secs, [30.0, 28.0])
        self.assertEqual(self.fits["d02"]["fixture_fits"]["timer_clamp"]["status"], "shim_fit_end_thread")
        self.assertEqual(self.fits["d02"]["fixture_fits"]["timer_clamp"]["candidates"][0]["guard_gap_mm"], 41.0)
        self.assertEqual(self.fits["d03"]["fixture_fits"]["timer_clamp"]["status"], "blocked_span_shortfall")
        for c in self.fits["d03"]["fixture_fits"]["timer_clamp"]["candidates"]:
            self.assertEqual(c["clear_span_z_mm"], 92.0)
            self.assertIs(c["fits_height"], False)
        self.assertEqual(self.fits["d04"]["fixture_fits"]["timer_clamp"]["status"], "blocked_no_stanchion")
        self.assertEqual(self.fits["d04"]["fixture_fits"]["timer_clamp"]["candidates"][0]["section_mm"][0], 38.0)
        self.assertEqual(self.fits["d05"]["fixture_fits"]["timer_clamp"]["status"], "direct_fit_end_thread")

        # 2. pedal_abuse_load_adapter on D05 vs D01-D04
        for mid in ("d01", "d02", "d03", "d04"):
            self.assertIs(self.fits[mid]["fixture_fits"]["pedal_adapter"]["applicable"], False)
        d05_pa = self.fits["d05"]["fixture_fits"]["pedal_adapter"]
        self.assertIs(d05_pa["applicable"], True)
        self.assertEqual(d05_pa["treadle_to_cheek_gap_mm"], 3.0)
        self.assertEqual(d05_pa["min_cheek_overlap_mm"], 9.0)
        self.assertEqual(d05_pa["centered_cheek_overlap_mm"], 17.0)
        self.assertIs(d05_pa["crank_arm_wall_overlap"], True)
        self.assertIs(d05_pa["crank_arm_pin_overlap"], True)
        self.assertEqual(d05_pa["status"], "blocked_cheek_and_crank_overlap")

        # 3. smoke_tracer_plenum_shroud across D01-D05
        expected_ports = {"d01": 180.0, "d02": 188.0, "d03": 204.0, "d04": 224.0, "d05": 90.0}
        for mid, pd in expected_ports.items():
            ps = self.fits[mid]["fixture_fits"]["plenum_shroud"]
            self.assertEqual(ps["port_diameter_mm"], pd)
            self.assertEqual(ps["aperture_margin_mm"], 220.0 - pd)
            self.assertIs(ps["guard_intersects_plenum"], mid in ("d01", "d02", "d05"))
            self.assertIs(ps["shroud_fit_verified"], False)
        self.assertIs(self.fits["d02"]["fixture_fits"]["plenum_shroud"]["bulkhead_obstructs_port"], True)
        self.assertIs(self.fits["d04"]["fixture_fits"]["plenum_shroud"]["louv1_conflict"], True)
        self.assertEqual(self.fits["d05"]["fixture_fits"]["plenum_shroud"]["rear_wall_gap_mm"], 8.0)
        self.assertEqual(self.fits["d05"]["fixture_fits"]["plenum_shroud"]["top_overhang_x_mm"], 136.0)

    def test_zone_and_fixture_tamper_fails_closed(self) -> None:
        tamper_cases = [
            ("d02", lambda d: d["roller_aprons"].__setitem__("apron_probe_verified", True)),
            ("d02", lambda d: d["roller_aprons"]["front"].__setitem__("solid_overlap_mm", 0.0)),
            ("d01", lambda d: d["relief_grate"].__setitem__("plenum_overlap_x_mm", 0.0)),
            ("d03", lambda d: d["fixture_fits"]["timer_clamp"].__setitem__("status", "direct_fit_end_thread")),
            ("d05", lambda d: d["fixture_fits"]["pedal_adapter"].__setitem__("min_cheek_overlap_mm", 0.0)),
            ("d04", lambda d: d["fixture_fits"]["plenum_shroud"].__setitem__("aperture_margin_mm", 0.0)),
        ]
        for mid, mutate in tamper_cases:
            with self.subTest(machine=mid):
                bad = copy.deepcopy(self.summary)
                mutate(bad["deck_fit_verification"][mid])
                with self.assertRaises(SchemaValidationError):
                    validate_test_rig_summary(bad, ROOT)

    def test_residential_hil_helper_edge_cases(self) -> None:
        self.assertEqual(residential_step_keys([]), [])
        # Binary dom_act_v is discrete, multi-valued RC decay is continuous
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
        # Event landing on or before fault_onset must fail closed
        with self.assertRaises(SchemaValidationError):
            residential_playback_markers(
                "HIL-BAD",
                "t_ms",
                20.0,
                [{"t_ms": 0.0, "dom_act_v": 24.0}, {"t_ms": 20.0, "dom_act_v": 0.0}, {"t_ms": 80.0, "dom_act_v": 0.0}],
            )


if __name__ == "__main__":
    unittest.main()
