"""OpenSCAD compilation, bounds parity, clearance, and fail-closed tests for D01-D03."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from dog_machines.cradle_fit import belt_preview
from dog_machines.guard_check import guard_report
from dog_machines.ledger import loads_strict_json
from dog_machines.scad_pipeline import (
    REQUIRED_PART_NAMES,
    compile_machine_scad,
    export_scad_part_stl,
)
from dog_machines.slot_depth import slot_depth_report
from dog_machines.zone_fit import fixture_fits_report, relief_grate_report, roller_apron_report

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
                        self.assertEqual(
                            roller_apron_report(mid, receipt.glb_path, rig_glb, fits[mid]["preview"], deck_z),
                            fits[mid]["roller_aprons"],
                            f"{mid}: fresh GLB disagrees with roller-apron report",
                        )
                        self.assertEqual(
                            relief_grate_report(mid, REPO_ROOT, receipt.glb_path, rig_glb, deck_z),
                            fits[mid]["relief_grate"],
                            f"{mid}: fresh GLB disagrees with relief-grate report",
                        )
                        self.assertEqual(
                            fixture_fits_report(mid, REPO_ROOT, receipt.glb_path, rig_glb, deck_z),
                            fits[mid]["fixture_fits"],
                            f"{mid}: fresh GLB disagrees with fixture-fit report",
                        )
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

                    # D03 potty_gate and hinged belt must clear the rear wall cabinet & wash_bar,
                    # and d03_belt must carry the hinged 726 mm fold rails & front legs (X=-86..+640, Z>=0)
                    # with exact 2D/3D hinge-bore parity (28 mm from rail rear edge -> X=-58, Z=152),
                    # zero swept-angle (0..88 deg) collision with wash_bar or retracted safety_guard,
                    # and zero stationary frame/strut penetration through safety_guard panels.
                    if mid == "d03":
                        import math
                        from dog_machines.scad_pipeline import MACHINE_PART_PIVOTS_MM
                        from dog_machines.stl_to_glb import parse_binary_stl

                        self.assertGreaterEqual(pb["potty_gate"]["min"][0], -360.0)
                        self.assertGreaterEqual(pb["belt"]["min"][0], pb["potty_gate"]["max"][0])
                        self.assertAlmostEqual(pb["belt"]["min"][0], -86.0, delta=2.0)
                        self.assertAlmostEqual(pb["belt"]["max"][0], 640.0, delta=2.0)
                        self.assertAlmostEqual(pb["belt"]["min"][2], 0.0, delta=1.0)
                        piv = MACHINE_PART_PIVOTS_MM["d03"]["belt"]
                        self.assertEqual(piv, (-58.0, 0.0, 152.0))

                        scad3 = REPO_ROOT / "cad" / "machines" / "d03_wallmount_foldaway.scad"
                        belt_stl = out_dir / "d03_belt_sweep.stl"
                        frame_stl = out_dir / "d03_frame_strut.stl"
                        export_scad_part_stl(scad3, "belt", belt_stl)
                        export_scad_part_stl(scad3, "frame", frame_stl)
                        bmesh = parse_binary_stl(belt_stl)
                        fmesh = parse_binary_stl(frame_stl)

                        wb = pb["wash_bar"]
                        # Retracted safety_guard (scale_x=0.30 around X=-350 -> X in [-350, -128])
                        sg_retracted_max_x = -350.0 + (pb["safety_guard"]["max"][0] - (-350.0)) * 0.30
                        for deg in (15, 30, 45, 60, 75, 88):
                            rad = math.radians(deg)
                            c, s = math.cos(rad), math.sin(rad)
                            for tri in bmesh.triangles:
                                for (vx, vy, vz) in tri:
                                    dx, dz = vx - piv[0], vz - piv[2]
                                    rx = piv[0] + dx * c - dz * s
                                    rz = piv[2] + dx * s + dz * c
                                    if (
                                        wb["min"][0] <= rx <= wb["max"][0]
                                        and wb["min"][1] <= vy <= wb["max"][1]
                                        and wb["min"][2] <= rz <= wb["max"][2]
                                    ):
                                        self.fail(
                                            f"D03 folded belt at {deg} deg clips wash_bar at ({rx:.1f}, {vy:.1f}, {rz:.1f})"
                                        )
                                    if deg == 88 and (
                                        -350.0 <= rx <= sg_retracted_max_x
                                        and 292.0 <= abs(vy) <= 312.0
                                        and 190.0 <= rz <= 690.0
                                    ):
                                        self.fail(
                                            f"D03 folded belt at 88 deg clips retracted safety_guard at ({rx:.1f}, {vy:.1f}, {rz:.1f})"
                                        )
                                    # Wave 19: Folded belt + rear hood must clear stationary rear apron cowl across 0..88 deg
                                    if abs(vy) <= 272.0 and (
                                        (-116.0 <= rx <= -113.5 and 116.0 <= rz <= 203.5)
                                        or (-116.0 <= rx <= -94.5 and 200.5 <= rz <= 203.5)
                                    ):
                                        self.fail(
                                            f"D03 folded belt at {deg} deg clips stationary rear cowl at ({rx:.1f}, {vy:.1f}, {rz:.1f})"
                                        )

                        # Frame/struts must NOT pierce the polycarbonate splash wing panels (X>-348, |Y| in [297,307], Z in [196,685])
                        for tri in fmesh.triangles:
                            for (vx, vy, vz) in tri:
                                if vx > -348.0 and 297.0 <= abs(vy) <= 307.0 and 196.0 <= vz <= 685.0:
                                    self.fail(
                                        f"D03 frame/strut vertex pierces splash wing at ({vx:.1f}, {vy:.1f}, {vz:.1f})"
                                    )

    def test_invalid_part_name_fails_closed(self) -> None:
        scad_path = REPO_ROOT / "cad" / "machines" / "d01_rear_dock_mill.scad"
        self.assertTrue(scad_path.exists(), f"Missing {scad_path}")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises((ValueError, RuntimeError)):
                export_scad_part_stl(scad_path, "nonexistent_part", Path(tmp) / "bad.stl")


if __name__ == "__main__":
    unittest.main()
