"""Unit tests for D02 & D05 closed-form bench-prototype engineering packs."""

from __future__ import annotations

import copy
import csv
import unittest
from pathlib import Path

from dog_machines.bench_pack import (
    BENCH_PACK_MACHINES,
    GRATES,
    StackContributor,
    build_bench_pack,
    compute_tolerance_stackup,
    validate_all_bench_packs,
    validate_bench_pack,
)
from dog_machines.dxf_packs import validate_all_dxf_packs
from dog_machines.ledger import loads_strict_json, validate_all_profiles
from dog_machines.safety_wiring import validate_all_safety_wiring
from dog_machines.schemas import BENCH_PROTOTYPE_PACK_SCHEMA, SchemaValidationError
from dog_machines.sub_bom import describe_rating, part_label, validate_all_sub_boms

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestBenchPack(unittest.TestCase):
    def test_tolerance_stackup_exact_wc_rss_and_fail_bounds(self) -> None:
        contribs = [
            StackContributor("pitch", +1, 38.0, 0.15, "CNC jig"),
            StackContributor("slat_width", -1, 35.0, 0.15, "POM-C mill"),
            StackContributor("thermal_swell", +1, 0.0, 0.15, "Humidity/temp"),
        ]
        res = compute_tolerance_stackup(
            stack_id="TS-TEST-01",
            title="Synthetic slat gap",
            contributors=contribs,
            allowed_min_mm=1.50,
            allowed_max_mm=4.00,
            mitigation="Keep gap < 4 mm",
        )
        self.assertAlmostEqual(res["nominal_mm"], 3.000, places=3)
        self.assertAlmostEqual(res["wc_range_mm"][0], 2.550, places=3)
        self.assertAlmostEqual(res["wc_range_mm"][1], 3.450, places=3)
        self.assertAlmostEqual(res["rss_range_mm"][0], 3.000 - (3 * 0.15**2) ** 0.5, places=3)
        self.assertAlmostEqual(res["rss_range_mm"][1], 3.000 + (3 * 0.15**2) ** 0.5, places=3)
        self.assertEqual(res["status"], "pass")

        failing = compute_tolerance_stackup(
            stack_id="TS-TEST-FAIL",
            title="Too tight window",
            contributors=contribs,
            allowed_min_mm=2.80,
            allowed_max_mm=3.20,
            mitigation="Fails WC",
        )
        self.assertEqual(failing["status"], "fail")

    def test_build_and_validate_d02_and_d05_bench_packs(self) -> None:
        packs = validate_all_bench_packs(REPO_ROOT)
        boms = validate_all_sub_boms(REPO_ROOT)
        self.assertEqual(tuple(sorted(packs.keys())), BENCH_PACK_MACHINES)

        for mid in BENCH_PACK_MACHINES:
            pack = packs[mid]
            self.assertEqual(pack["schema"], BENCH_PROTOTYPE_PACK_SCHEMA)
            self.assertEqual(pack["hardware_status"], "unmeasured")
            self.assertEqual(pack["bench_measurements"], [])

            # 6 passing 1D WC/RSS tolerance stack-ups per champion, and one more for D03's splash wings
            stacks = pack["tolerance_stackups"]
            self.assertEqual([s["stack_id"] for s in stacks], [f"TS-{mid.upper()}-0{n}" for n in range(1, 8 if mid == "d03" else 7)])
            for s in stacks:
                self.assertEqual(s["status"], "pass", f"{mid}.{s['stack_id']} failed tolerance bounds")
            # Paw-pinch slat gap loop must stay <= 4.0 mm worst-case max
            self.assertLessEqual(stacks[0]["wc_range_mm"][1], 4.0)

            # Slat bending screening must explicitly reject unsupported span and recommend twin rails
            slat_opts = pack["structural_analysis"]["slat_bending_screening"]
            verdicts = {o["verdict"]: o for o in slat_opts}
            self.assertIn("REJECTED", verdicts)
            self.assertIn("RECOMMENDED", verdicts)
            self.assertLess(verdicts["REJECTED"]["analytical_sf"], 1.0)
            self.assertGreaterEqual(verdicts["RECOMMENDED"]["analytical_sf"], 3.0)

            # Shaft bending, ISO 281 bearing L10h life, and lateral tip stability
            drive = pack["structural_analysis"]["shaft_and_bearing"]
            self.assertGreaterEqual(drive["shaft_bending_sf"], 3.0)
            self.assertGreaterEqual(drive["bearing_l10h_hours"], 15000.0)
            self.assertGreaterEqual(pack["structural_analysis"]["tip_stability"]["lateral_tip_sf"], 2.5)

            # Fastener joint schedule
            joints = pack["fastener_joints"]
            self.assertGreaterEqual(len(joints), 5)
            for fj in joints:
                self.assertGreaterEqual(fj["analytical_proof_sf"], 5.0)
                self.assertEqual(fj["hardware_status"], "unmeasured")

            # Tracked CSV cut & fastener schedule exists and has zero currency symbols
            csv_path = REPO_ROOT / pack["cut_fastener_csv_path"]
            self.assertTrue(csv_path.exists(), f"Missing {csv_path}")
            csv_text = csv_path.read_text(encoding="utf-8")
            self.assertNotIn("$", csv_text)
            rows = list(csv.DictReader(csv_text.splitlines()))
            plate_rows = [r for r in rows if r["record_type"] == "cnc_dxf_plate"]
            fastener_rows = [r for r in rows if r["record_type"] == "cots_fastener"]
            electrical_rows = [
                (r["item_id"], r["description"], r["material_or_spec"], r["qty"], r["cad_modeled"])
                for r in rows
                if r["record_type"] == "electrical_part"
            ]
            self.assertEqual(electrical_rows, [
                (part_label(p["ids"]), p["item"], describe_rating(p["rating"]), str(p["qty_est"]), str(p["counted_in"] is not None).lower())
                for p in boms[mid]["electrical_parts"]
            ])
            cut = loads_strict_json(REPO_ROOT / "machines" / mid / "dxf-pack.json")["plates"]
            self.assertEqual([(r["item_id"], r["qty"]) for r in plate_rows], [(plate["plate_id"], str(plate["qty"])) for plate in cut])
            self.assertGreaterEqual(len(fastener_rows), 4)

        # D02 active STO + negative-pressure carbon breakthrough checks
        d02 = packs["d02"]
        self.assertLess(d02["drive_and_safety_screening"]["sto_stopping_distance_mm"], 40.0)
        self.assertNotIn("UL Class-II", str(d02))
        self.assertLessEqual(d02["drive_and_safety_screening"].get("concurrent_peak_power_w", 9999.0), 288.0)
        # I5: ISO 286 H7 unilateral bore fit must be non-interference (WC min >= 0.0)
        self.assertGreaterEqual(d02["tolerance_stackups"][1]["wc_range_mm"][0], 0.0)
        # Rev C: TS-D02-04 must no longer carry stale "redlines 84 mm 3D concept stub" wording
        self.assertNotIn("redlines 84 mm", str(d02["tolerance_stackups"][3]))
        self.assertTrue(d02.get("cad_to_prototype_redlines"))
        psu_verdicts = {o["verdict"] for o in d02["drive_and_safety_screening"]["psu_screening"]}
        self.assertEqual(psu_verdicts, {"REJECTED", "RECOMMENDED"})
        odor2 = d02["odor_and_airflow_screening"]
        self.assertGreaterEqual(odor2["sump_ach"], 400.0)
        self.assertGreaterEqual(odor2["inward_face_velocity_mps"], 0.25)
        self.assertGreaterEqual(odor2["carbon_ebct_s"], 0.10)
        odor_ids = {o["option_id"]: o for o in odor2["blower_and_media_screening"]}
        self.assertIn("unbaffled_full_deck_55_cfm", odor_ids)
        self.assertEqual(odor_ids["unbaffled_full_deck_55_cfm"]["verdict"], "REJECTED")
        self.assertLess(odor_ids["unbaffled_full_deck_55_cfm"]["face_velocity_mps"], 0.25)

        # D01-D05 Rev C CAD/DXF redline closure tracking + Minor #3 dynamic Rev C section 6 heading
        self.assertEqual(BENCH_PACK_MACHINES, ("d01", "d02", "d03", "d04", "d05"))
        # Important #2 & #4: D01 roller diameter reconciles to Ø68 mm 3D CAD (roller_r=34) and 84/80 mm drawer bay
        self.assertAlmostEqual(packs["d01"]["structural_analysis"]["shaft_and_bearing"]["drum_pitch_diameter_mm"], 68.0, places=2)
        self.assertIn("84", str(packs["d01"]["tolerance_stackups"][4]))
        self.assertIn("42 slats", packs["d01"]["drive_and_safety_screening"]["belt_drive_rating"])
        # Wave 9A Minor #2: D01 slat sag rationale prints 0.59 mm matching 0.589 mm table value
        d01_rec_slat = [o for o in packs["d01"]["structural_analysis"]["slat_bending_screening"] if o["verdict"] == "RECOMMENDED"][0]
        self.assertIn("0.59 mm", d01_rec_slat["rationale"])
        self.assertNotIn("0.56 mm", d01_rec_slat["rationale"])
        for mid in ("d01", "d02", "d03", "d04", "d05"):
            self.assertEqual(packs[mid].get("cad_revision"), "rev_c")
            closures = packs[mid].get("rev_b_redline_closures", [])
            self.assertGreaterEqual(len(closures), 3)
            for item in closures:
                self.assertIn("closed_in_rev", str(item.get("status", "")))
                self.assertTrue(item.get("artifact_ref"))
            md_txt = (REPO_ROOT / packs[mid]["markdown_doc_path"]).read_text(encoding="utf-8")
            self.assertIn("## 6. Rev C CAD & DXF Redline Closures", md_txt)
            self.assertNotIn("## 6. Rev B CAD & DXF Redline Closures", md_txt)

        # D01 dog-paced rear potty-dock slat-mill checks (240 W SELV, 45 CFM carbon dock, 6202-2RS H7, Rev C rails)
        d01 = packs["d01"]
        self.assertGreaterEqual(d01["tolerance_stackups"][1]["wc_range_mm"][0], 0.0)
        d01_drv = d01["drive_and_safety_screening"]
        self.assertEqual(d01_drv["psu_rated_power_w"], 240.0)
        self.assertLessEqual(d01_drv["concurrent_peak_power_w"], 240.0)
        self.assertEqual(d01_drv["thermal_cutoff_c"], 40.0)
        self.assertLessEqual(d01_drv["drum_spring_return_s"], 0.50)
        d01_od = d01["odor_and_airflow_screening"]
        self.assertEqual(d01_od["active_fan_cfm"], 45.0)
        self.assertGreaterEqual(d01_od["inward_face_velocity_mps"], 0.25)
        self.assertGreaterEqual(d01_od["carbon_ebct_s"], 0.10)

        # D03 compact wall-mount fold-away checks (16 in studs, lift springs, 192 W SELV, 40 CFM vertical carbon tower)
        d03 = packs["d03"]
        d03_drv = d03["drive_and_safety_screening"]
        self.assertEqual(d03_drv["psu_rated_power_w"], 192.0)
        self.assertLessEqual(d03_drv["concurrent_peak_power_w"], 192.0)
        self.assertEqual(d03_drv["wall_stud_spacing_mm"], 406.4)
        self.assertGreaterEqual(d03_drv["wall_stud_pullout_sf"], 4.0)
        hil = loads_strict_json(REPO_ROOT / "machines" / "safety-hil-report.json")["scenarios"]
        fold = next(s["measured_sim_metrics"] for s in hil if s["scenario_id"] == "HIL-10")
        self.assertAlmostEqual(d03_drv["damped_fold_angular_rate_deg_s"], fold["peak_fold_rate_deg_s"], delta=0.051)
        self.assertLessEqual(d03_drv["damped_fold_angular_rate_deg_s"], 45.0)
        self.assertEqual(d03_drv["thermal_cutoff_c"], 40.0)
        # Wave 8 review Important #3 & Critical #1 honest engineering checks
        d03_rec_slat = [o for o in d03["structural_analysis"]["slat_bending_screening"] if o["verdict"] == "RECOMMENDED"][0]
        self.assertNotIn("< 0.25 mm", d03_rec_slat["rationale"])
        self.assertIn("Splash Wing", d03["tolerance_stackups"][5]["title"])
        self.assertGreaterEqual(d03["fastener_joints"][0]["per_bolt_load_n"], 190.0)
        d03_od = d03["odor_and_airflow_screening"]
        self.assertEqual(d03_od["active_fan_cfm"], 40.0)
        self.assertGreaterEqual(d03_od["inward_face_velocity_mps"], 0.25)
        self.assertGreaterEqual(d03_od["carbon_ebct_s"], 0.10)

        # D04 Tier B Enclosed Carbon-Pod Booth checks (Review Focus #2: acoustic 46 dBA, HEPA H13+2.5 kg carbon, LOUV1 stack vent, Ø68 mm roller)
        d04 = packs["d04"]
        self.assertAlmostEqual(d04["structural_analysis"]["shaft_and_bearing"]["drum_pitch_diameter_mm"], 68.0, places=2)
        self.assertGreaterEqual(d04["tolerance_stackups"][1]["wc_range_mm"][0], 0.0)
        d04_drv = d04["drive_and_safety_screening"]
        self.assertEqual(d04_drv["psu_rated_power_w"], 288.0)
        self.assertLessEqual(d04_drv["concurrent_peak_power_w"], 288.0)
        self.assertEqual(d04_drv["thermal_cutoff_c"], 40.0)
        self.assertLessEqual(d04_drv["louver_fail_open_time_s"], 0.40)
        ac_opts = {o["verdict"]: o for o in d04_drv["acoustic_attenuation_screening"]}
        self.assertGreater(ac_opts["REJECTED"]["estimated_external_dba"], 58.0)
        self.assertLessEqual(ac_opts["RECOMMENDED"]["estimated_external_dba"], 46.0)
        stack_v = d04_drv["passive_stack_ventilation"]
        self.assertLess(stack_v["steady_co2_rise_ppm"], 250.0)
        self.assertLess(stack_v["steady_temp_rise_c"], 2.5)
        # Review Important #3: coupled open-portal + rooftop LOUV1 buoyancy derivation with realistic insulated shell UA <= 10 W/K
        self.assertIn("portal_buoyancy_airflow_m3s", stack_v)
        self.assertIn("louver_stack_airflow_m3s", stack_v)
        self.assertLessEqual(float(stack_v["shell_ua_w_k"]), 10.0)
        self.assertAlmostEqual(
            float(stack_v["portal_buoyancy_airflow_m3s"]) + float(stack_v["louver_stack_airflow_m3s"]),
            float(stack_v["passive_airflow_m3s"]),
            delta=0.0005,
        )
        heat_bal_w = (1.20 * 1005.0 * float(stack_v["passive_airflow_m3s"]) + float(stack_v["shell_ua_w_k"])) * float(stack_v["steady_temp_rise_c"])
        self.assertAlmostEqual(heat_bal_w, 115.0, delta=2.0)
        d04_od = d04["odor_and_airflow_screening"]
        self.assertEqual(d04_od["active_fan_cfm"], 80.0)
        self.assertGreaterEqual(d04_od["inward_face_velocity_mps"], 0.25)
        self.assertGreaterEqual(d04_od["carbon_ebct_s"], 0.15)
        d04_blowers = {o["verdict"]: o for o in d04_od["blower_and_media_screening"]}
        self.assertIn("REJECTED", d04_blowers)
        self.assertIn("RECOMMENDED", d04_blowers)
        self.assertGreaterEqual(d04_blowers["RECOMMENDED"]["static_pressure_pa"], 220.0)

        # D05 0 W copper eddy-current thermal + POM-C pedal-latch mechanical lockout checks
        d05 = packs["d05"]
        self.assertLessEqual(d05["drive_and_safety_screening"]["eddy_steady_temp_c"], 45.0)
        self.assertIn("convection_sensitivity_band_c", d05["drive_and_safety_screening"])
        self.assertEqual(d05["drive_and_safety_screening"].get("latch_neck_mm"), 14.0)
        self.assertGreaterEqual(d05["drive_and_safety_screening"]["latch_shear_sf"], 5.0)
        self.assertGreaterEqual(d05["drive_and_safety_screening"]["latch_bearing_sf"], 5.0)
        self.assertTrue(d05.get("cad_to_prototype_redlines"))
        self.assertEqual(d05["odor_and_airflow_screening"]["active_fan_cfm"], 0.0)
        self.assertGreaterEqual(d05["odor_and_airflow_screening"]["siphon_water_seal_mm"], 30.0)

    def test_bench_pack_validator_fails_closed_on_tamper(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        boms = validate_all_sub_boms(REPO_ROOT)
        safety = validate_all_safety_wiring(REPO_ROOT)
        dxfs = validate_all_dxf_packs(REPO_ROOT)

        base = build_bench_pack("d02", profiles["d02"], boms["d02"], safety["d02"], dxfs["d02"])
        validate_bench_pack(base, "d02", profiles["d02"], boms["d02"], safety["d02"], dxfs["d02"])

        bad_measured = copy.deepcopy(base)
        bad_measured["hardware_status"] = "measured"
        with self.assertRaises(SchemaValidationError):
            validate_bench_pack(bad_measured, "d02", profiles["d02"], boms["d02"], safety["d02"], dxfs["d02"])

        bad_tol = copy.deepcopy(base)
        bad_tol["tolerance_stackups"][0]["status"] = "fail"
        with self.assertRaises(SchemaValidationError):
            validate_bench_pack(bad_tol, "d02", profiles["d02"], boms["d02"], safety["d02"], dxfs["d02"])

        bad_curr = copy.deepcopy(base)
        bad_curr["fastener_joints"][0]["fastener_callout"] = "M6 bolt ($12 pack)"
        with self.assertRaises(SchemaValidationError):
            validate_bench_pack(bad_curr, "d02", profiles["d02"], boms["d02"], safety["d02"], dxfs["d02"])

        bad_mass = copy.deepcopy(base)
        bad_mass["reconciled_summary"]["estimated_mass_kg"] = 999.0
        with self.assertRaises(SchemaValidationError):
            validate_bench_pack(bad_mass, "d02", profiles["d02"], boms["d02"], safety["d02"], dxfs["d02"])

        # I7: direct validator catches tampered bounds, NaN, bool, EBCT, STO, euro/pound currency
        for mutate in (
            lambda d: d["tolerance_stackups"][0].__setitem__("wc_range_mm", [0.0, 999.0]),
            lambda d: d["structural_analysis"]["shaft_and_bearing"].__setitem__("bearing_l10h_hours", 1.0),
            lambda d: d["drive_and_safety_screening"].__setitem__("sto_stopping_distance_mm", 99999.0),
            lambda d: d["odor_and_airflow_screening"].__setitem__("carbon_ebct_s", 0.001),
            lambda d: d["fastener_joints"][0].__setitem__("qty", True),
            lambda d: d["fastener_joints"][0].__setitem__("analytical_proof_sf", float("nan")),
            lambda d: d["fastener_joints"][0].__setitem__("fastener_callout", "M6 €12 pack"),
            lambda d: d["reconciled_summary"].__setitem__("overhead_moving_mass_kg", 99.0),
        ):
            bad = copy.deepcopy(base)
            mutate(bad)
            with self.assertRaises(SchemaValidationError):
                validate_bench_pack(bad, "d02", profiles["d02"], boms["d02"], safety["d02"], dxfs["d02"])

    def test_a_grate_or_rib_that_a_paw_could_bend_is_rejected(self) -> None:
        profiles, boms = validate_all_profiles(REPO_ROOT), validate_all_sub_boms(REPO_ROOT)
        safety, dxfs = validate_all_safety_wiring(REPO_ROOT), validate_all_dxf_packs(REPO_ROOT)
        for mid in GRATES:
            base = build_bench_pack(mid, profiles[mid], boms[mid], safety[mid], dxfs[mid])
            bare, bars, rib = base["structural_analysis"]["grate_bending_screening"]
            self.assertEqual((bare["verdict"], bars["verdict"], rib["verdict"]), ("REJECTED", "RECOMMENDED", "RECOMMENDED"))
            self.assertLess(bare["analytical_sf"], 0.25)
            for row in (1, 2):
                for change in ({"analytical_sf": 1.19}, {"verdict": "REJECTED"}):
                    bad = copy.deepcopy(base)
                    bad["structural_analysis"]["grate_bending_screening"][row].update(change)
                    with self.subTest(machine=mid, row=row, change=change), self.assertRaisesRegex(SchemaValidationError, "a paw may bend"):
                        validate_bench_pack(bad, mid, profiles[mid], boms[mid], safety[mid], dxfs[mid])


if __name__ == "__main__":
    unittest.main()
