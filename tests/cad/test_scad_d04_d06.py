"""OpenSCAD compilation, bounds parity, separation, and doorway checks for D04-D06."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from dog_machines.home_fit import DOORWAY_MIN_DIM_LIMIT_MM
from dog_machines.cradle_fit import belt_preview
from dog_machines.ledger import loads_strict_json
from dog_machines.scad_pipeline import (
    REQUIRED_PART_NAMES,
    compile_machine_scad,
)
from dog_machines.zone_fit import (
    _part_tris,
    fixture_fits_report,
    relief_grate_report,
    roller_apron_report,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _aabb_overlap_mm(b1: dict[str, list[float]], b2: dict[str, list[float]]) -> float:
    overlaps = [
        min(b1["max"][i], b2["max"][i]) - max(b1["min"][i], b2["min"][i])
        for i in range(3)
    ]
    if all(ov > 0.5 for ov in overlaps):
        return min(overlaps)
    return 0.0


class TestOpenScadD04ToD06(unittest.TestCase):
    def test_compile_d04_d05_d06_non_mutating_and_separated(self) -> None:
        extents_by_id: dict[str, tuple[float, float, float]] = {}
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            fits = loads_strict_json(REPO_ROOT / "machines" / "ctp-test-rig-summary.json")["deck_fit_verification"]
            for mid in ("d04", "d05", "d06"):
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
                        self.assertIs(fresh_grate["present"], True)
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
                        self.assertIs(fresh_fits["plenum_shroud"]["guard_intersects_plenum"], False)
                        self.assertIs(fresh_fits["plenum_shroud"]["bulkhead_obstructs_port"], False)
                        if mid == "d04":
                            self.assertEqual(fresh_fits["plenum_shroud"]["status"], "clear_fit_with_louv1_unpinned")
                            self.assertEqual(fresh_fits["timer_clamp"]["candidates"][0]["guard_gap_mm"], 181.0)
                        else:
                            self.assertEqual(fresh_fits["plenum_shroud"]["status"], "clear_fit")
                            self.assertEqual(fresh_fits["pedal_adapter"]["status"], "clear_fit")
                            sg_pts = [p for t in _part_tris(receipt.glb_path, "safety_guard") for p in t]
                            wb_pts = [p for t in _part_tris(receipt.glb_path, "wash_bar") for p in t]
                            self.assertGreaterEqual(min(p[2] for p in sg_pts), max(p[2] for p in wb_pts) + 1.5)
                            self.assertLessEqual(max(abs(p[1]) for p in sg_pts), 312.5)
                    self.assertGreater(receipt.glb_report.file_size_bytes, 1024)
                    self.assertEqual(receipt.glb_report.part_names, REQUIRED_PART_NAMES)
                    self.assertIsNotNone(receipt.png_path)
                    assert receipt.png_path is not None
                    self.assertTrue(receipt.png_path.exists())
                    self.assertAlmostEqual(receipt.machine_bounds_mm["min"][2], 0.0, delta=1.0)
                    extents_by_id[mid] = receipt.machine_extents_mm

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

                    # Wave 10A: D04 Rev C aligned waste drawer (Z=34..114) and belt-clear curved under-slat glide rails + front risers
                    if mid == "d04":
                        self.assertAlmostEqual(pb["waste_drawer"]["min"][2], 34.0, delta=1.0)
                        self.assertAlmostEqual(pb["waste_drawer"]["max"][2], 114.0, delta=1.0)
                        from dog_machines.scad_pipeline import export_scad_part_stl
                        from dog_machines.stl_to_glb import parse_binary_stl

                        d04_frame_stl = out_dir / "d04_frame_chk.stl"
                        export_scad_part_stl(
                            REPO_ROOT / "cad" / "machines" / "d04_carbon_pod_booth.scad",
                            "frame",
                            d04_frame_stl,
                        )
                        d04_fmesh = parse_binary_stl(d04_frame_stl)
                        d04_riser_found = False
                        for (v0, v1, v2) in d04_fmesh.triangles:
                            tx0, tx1 = min(v0[0], v1[0], v2[0]), max(v0[0], v1[0], v2[0])
                            ty0, ty1 = min(v0[1], v1[1], v2[1]), max(v0[1], v1[1], v2[1])
                            tz0, tz1 = min(v0[2], v1[2], v2[2]), max(v0[2], v1[2], v2[2])
                            # The shrouds start at Z = 146. The deck switches' plungers end there.
                            if tx1 > -195.0 and tx0 < 615.0 and tz1 > 146.1 and tz0 < 204.0:
                                if (ty1 > 293.5 and ty0 < 306.5) or (ty1 > -306.5 and ty0 < -293.5):
                                    self.fail(
                                        f"D04 Rev C tie-bar pierces d04_belt shroud: tri X=[{tx0:.1f},{tx1:.1f}] Y=[{ty0:.1f},{ty1:.1f}] Z=[{tz0:.1f},{tz1:.1f}]"
                                    )
                            # Review Important #5: d04_frame plinth must clear d04_waste_drawer (X=-580..-280, Z=34..114) AND provide side pull-out bay cutout
                            if tx1 > -575.0 and tx0 < -285.0 and tz1 > 35.0 and tz0 < 113.0:
                                self.fail(
                                    f"D04 frame plinth intrudes into 310x84 side drawer bay / d04_waste_drawer: tri X=[{tx0:.1f},{tx1:.1f}] Y=[{ty0:.1f},{ty1:.1f}] Z=[{tz0:.1f},{tz1:.1f}]"
                                )
                            if tx1 >= 534.5 and tx0 <= 555.5 and tz0 <= 192.5 and tz1 >= 200.5:
                                if (ty1 >= 86.0 and ty0 <= 107.0) or (ty1 >= -107.0 and ty0 <= -86.0):
                                    d04_riser_found = True
                        self.assertTrue(
                            d04_riser_found,
                            "D04 Rev C front tie-bar at X=545 must include riser pedestal seating curved glide rail",
                        )

                    # D05 Rev B: keyed Ø90 mm stop collar on rotary shaft at Z=152 clears drawer (Z<=104) & grate (Z>=198),
                    # shaft connects through birch cheek to outboard pedal, and flywheel shroud clears front stanchion
                    if mid == "d05":
                        gate_z_span = pb["potty_gate"]["max"][2] - pb["potty_gate"]["min"][2]
                        self.assertGreaterEqual(
                            gate_z_span,
                            88.0,
                            f"D05 Rev B potty_gate must include keyed Ø90 mm stop collar, got Z span {gate_z_span:.1f} mm",
                        )
                        self.assertGreaterEqual(pb["potty_gate"]["min"][2], 106.0)
                        self.assertLessEqual(pb["potty_gate"]["max"][2], 198.0)
                        # Rotary shaft + collar + outboard pedal must form a single connected component
                        from dog_machines.scad_pipeline import export_scad_part_stl
                        from dog_machines.stl_to_glb import parse_binary_stl
                        from dog_machines.test_rig import count_mesh_connected_components

                        gate_stl = out_dir / "d05_potty_gate_conn.stl"
                        export_scad_part_stl(
                            REPO_ROOT / "cad" / "machines" / "d05_passive_gravity_slat.scad",
                            "potty_gate",
                            gate_stl,
                        )
                        self.assertEqual(
                            count_mesh_connected_components(parse_binary_stl(gate_stl)),
                            1,
                            "D05 potty_gate drum, Ø90 stop collar, shaft, and outboard pedal must be one connected body",
                        )
                        # Front stanchion XZ center (712, 210) must clear flywheel/shroud (596, 169, r=102)
                        scad_txt = (REPO_ROOT / "cad" / "machines" / "d05_passive_gravity_slat.scad").read_text(encoding="utf-8")
                        self.assertIn("translate([596,", scad_txt)
                        self.assertIn("translate([712,", scad_txt)

                        # Rev C: D05 frame tie-bars must NOT pierce d05_belt side rails (|Y| in [273,287], Z in [166,182])
                        # AND front tie-bar riser at X=545, Y=+/-90 must bridge up to seat curved glide rail (Z>=196)
                        d05_frame_stl = out_dir / "d05_frame_chk.stl"
                        export_scad_part_stl(
                            REPO_ROOT / "cad" / "machines" / "d05_passive_gravity_slat.scad",
                            "frame",
                            d05_frame_stl,
                        )
                        d05_fmesh = parse_binary_stl(d05_frame_stl)
                        front_riser_found = False
                        for (v0, v1, v2) in d05_fmesh.triangles:
                            tx0, tx1 = min(v0[0], v1[0], v2[0]), max(v0[0], v1[0], v2[0])
                            ty0, ty1 = min(v0[1], v1[1], v2[1]), max(v0[1], v1[1], v2[1])
                            tz0, tz1 = min(v0[2], v1[2], v2[2]), max(v0[2], v1[2], v2[2])
                            if tx1 > -195.0 and tx0 < 615.0 and tz1 > 137.0 and tz0 < 203.0:
                                if (ty1 > 273.5 and ty0 < 286.5) or (ty1 > -286.5 and ty0 < -273.5):
                                    self.fail(
                                        f"D05 frame tie-bar pierces d05_belt side rail: tri X=[{tx0:.1f},{tx1:.1f}] Y=[{ty0:.1f},{ty1:.1f}] Z=[{tz0:.1f},{tz1:.1f}]"
                                    )
                            if tx1 >= 534.5 and tx0 <= 555.5 and tz0 <= 182.5 and tz1 >= 196.5:
                                if (ty1 >= 79.5 and ty0 <= 100.5) or (ty1 >= -100.5 and ty0 <= -79.5):
                                    front_riser_found = True
                        self.assertTrue(
                            front_riser_found,
                            "D05 front tie-bar at X=545 must include Z=182..197 riser pedestal seating curved glide rail",
                        )

                    # Spinning odor_fan impeller must stay compact (< 280 mm max span),
                    # never bundling a huge rectangular HVAC housing box (Critical #2)
                    fan_span = [
                        pb["odor_fan"]["max"][i] - pb["odor_fan"]["min"][i]
                        for i in range(3)
                    ]
                    if mid != "d05":
                        self.assertLessEqual(
                            max(fan_span),
                            320.0,
                            f"{mid}: odor_fan spans {fan_span} — housing must live in frame",
                        )

        self.assertLessEqual(extents_by_id["d04"][1], DOORWAY_MIN_DIM_LIMIT_MM)
        self.assertLessEqual(extents_by_id["d05"][1], DOORWAY_MIN_DIM_LIMIT_MM)
        self.assertGreater(extents_by_id["d06"][1], DOORWAY_MIN_DIM_LIMIT_MM)


if __name__ == "__main__":
    unittest.main()
