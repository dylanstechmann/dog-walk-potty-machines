"""Unit tests for schemas, dog envelopes, machine ledgers, and Home-Fit scorecard."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from dog_machines.dog_envelopes import check_dog_fit, load_dog_envelopes
from dog_machines.home_fit import (
    evaluate_home_fit,
    validate_home_fit_artifacts,
)
from dog_machines.ledger import (
    EXPECTED_MACHINE_IDS,
    validate_all_profiles,
    validate_no_currency,
    validate_no_host_paths,
)
from dog_machines.schemas import (
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    validate_status_boundary,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestSchemasAndHomeFit(unittest.TestCase):
    def test_status_boundary_rejects_missing_or_flipped_flags(self) -> None:
        valid = dict(REQUIRED_STATUS_BOUNDARY)
        validate_status_boundary(valid, "unit_valid")

        flipped_sim = dict(REQUIRED_STATUS_BOUNDARY)
        flipped_sim["simulation_only"] = False
        with self.assertRaises(SchemaValidationError):
            validate_status_boundary(flipped_sim, "flipped_sim")

        flipped_vet = dict(REQUIRED_STATUS_BOUNDARY)
        flipped_vet["veterinary_or_animal_tested"] = True
        with self.assertRaises(SchemaValidationError):
            validate_status_boundary(flipped_vet, "flipped_vet")

        missing_key = dict(REQUIRED_STATUS_BOUNDARY)
        del missing_key["human_review_required"]
        with self.assertRaises(SchemaValidationError):
            validate_status_boundary(missing_key, "missing_key")

    def test_host_paths_and_currency_rejected(self) -> None:
        with self.assertRaises(SchemaValidationError):
            validate_no_host_paths({"note": "/workspace/dog-walk-potty-machines"}, "test")
        with self.assertRaises(SchemaValidationError):
            validate_no_host_paths({"note": "/home/vscode/secret"}, "test")
        with self.assertRaises(SchemaValidationError):
            validate_no_host_paths({"note": r"C:\Users\alice\project"}, "test")
        with self.assertRaises(SchemaValidationError):
            validate_no_currency({"cost": "$499"}, "test")
        with self.assertRaises(SchemaValidationError):
            validate_no_currency({"cost": "approx 350 USD"}, "test")

    def test_footprint_rejects_bool_and_envelopes_reject_nan(self) -> None:
        import tempfile
        from dog_machines.ledger import _validate_footprint

        with self.assertRaises(SchemaValidationError):
            _validate_footprint([True, 700.0, 900.0], "bool_footprint")

        with tempfile.TemporaryDirectory() as tmp:
            bad_env = Path(tmp) / "bad_envelopes.json"
            bad_env.write_text(
                '{"schema":"dog-walk-potty-machines/dog-envelopes/1","envelopes":{"x":{"mass_kg":NaN}}}',
                encoding="utf-8",
            )
            with self.assertRaises(SchemaValidationError):
                load_dog_envelopes(bad_env)

    def test_godot_catalog_includes_per_machine_explode_offsets(self) -> None:
        from dog_machines.ledger import loads_strict_json

        cat = loads_strict_json(REPO_ROOT / "godot" / "data" / "catalog.json")
        by_id = {m["machine_id"]: m for m in cat["machines"]}
        self.assertIn("explode_offsets_m", by_id["d03"])
        # D03 wall-cabinet fan must explode outward (+X), not backward through the wall
        self.assertGreater(by_id["d03"]["explode_offsets_m"]["odor_fan"][0], 0.0)

    def test_godot_catalog_includes_wave4_inspector_power_and_ctp_rig(self) -> None:
        from dog_machines.ledger import loads_strict_json
        from dog_machines.scad_pipeline import REQUIRED_PART_NAMES

        cat = loads_strict_json(REPO_ROOT / "godot" / "data" / "catalog.json")
        self.assertIn("ctp_test_rig", cat)
        rig = cat["ctp_test_rig"]
        self.assertEqual(rig["model_res_path"], "res://assets/models/ctp_test_rig.glb")
        self.assertEqual(len(rig["fixtures"]), 6)
        self.assertIn("d02", rig["deck_fit_verification"])
        self.assertIn("d05", rig["deck_fit_verification"])

        by_id = {m["machine_id"]: m for m in cat["machines"]}
        for mid in EXPECTED_MACHINE_IDS:
            m = by_id[mid]
            self.assertIn("part_inspector", m)
            insp = m["part_inspector"]
            self.assertEqual(set(insp.keys()), set(REQUIRED_PART_NAMES))
            summed_mass = round(sum(float(v["sub_bom_mass_kg"]) for v in insp.values()), 3)
            self.assertAlmostEqual(
                summed_mass,
                float(m["estimated_mass_kg"]),
                delta=0.001,
                msg=f"{mid}: part_inspector summed mass drifted from estimated_mass_kg",
            )
            self.assertIn("power_profile_w", m)
            pwr = m["power_profile_w"]
            self.assertEqual(pwr["hardware_status"], "unmeasured")
            if mid == "d05":
                self.assertEqual(float(pwr["psu_rated_w"]), 0.0)
                self.assertEqual(float(pwr["walk_max_w"]), 0.0)
                self.assertEqual(float(pwr["waste_capture_w"]), 0.0)
                self.assertEqual(float(pwr["wash_and_dry_w"]), 0.0)
            else:
                self.assertGreater(float(pwr["psu_rated_w"]), 0.0)
                self.assertLessEqual(
                    float(pwr["standby_w"]) + float(pwr["fan_w"]) + float(pwr["walk_max_w"]),
                    float(pwr["psu_rated_w"]),
                )
                self.assertLessEqual(
                    float(pwr["standby_w"]) + float(pwr["fan_w"]) + float(pwr["waste_capture_w"]),
                    float(pwr["psu_rated_w"]),
                )
                self.assertLessEqual(
                    float(pwr["standby_w"]) + float(pwr["fan_w"]) + float(pwr["wash_and_dry_w"]),
                    float(pwr["psu_rated_w"]),
                )
        # Exact D02 288.0 / 173.2 / 225.0 W parity with bench-prototype-pack.json
        d02_pack = loads_strict_json(REPO_ROOT / "machines" / "d02" / "bench-prototype-pack.json")
        d02_pwr = by_id["d02"]["power_profile_w"]
        self.assertAlmostEqual(float(d02_pwr["psu_rated_w"]), 288.0, places=1)
        self.assertAlmostEqual(
            float(d02_pwr["standby_w"]) + float(d02_pwr["fan_w"]) + float(d02_pwr["walk_max_w"]),
            173.2,
            places=1,
        )
        self.assertAlmostEqual(
            float(d02_pwr["standby_w"]) + float(d02_pwr["fan_w"]) + float(d02_pwr["wash_and_dry_w"]),
            float(d02_pack["drive_and_safety_screening"]["concurrent_peak_power_w"]),
            places=1,
        )
        # D02 & D05 inspector cards include their tracked DXF plates
        self.assertTrue(by_id["d02"]["part_inspector"]["frame"]["dxf_plates"])
        self.assertTrue(by_id["d05"]["part_inspector"]["potty_gate"]["dxf_plates"])

    def test_part_inspector_safety_notes_match_safety_wiring_components(self) -> None:
        cat = json.loads((REPO_ROOT / "godot" / "data" / "catalog.json").read_text(encoding="utf-8"))
        by_id = {m["machine_id"]: m for m in cat["machines"]}

        # Dog-paced powered units (D01, D03, D04) have no BELT_M; D03/D04/D06 have no SPR_BRK
        for mid in ("d01", "d03", "d04"):
            belt_note = by_id[mid]["part_inspector"]["belt"]["sto_chain_note"]
            self.assertIn("dog-paced", belt_note.lower())
            self.assertNotIn("BELT_M", belt_note)
        for mid in ("d03", "d04", "d06"):
            belt_note = by_id[mid]["part_inspector"]["belt"]["sto_chain_note"]
            self.assertNotIn("spring brake", belt_note.lower())
            self.assertNotIn("SPR_BRK", belt_note)

        # D02 motorized belt must reference BELT_M, KSAFE1, and SPR_BRK
        d02_belt = by_id["d02"]["part_inspector"]["belt"]["sto_chain_note"]
        self.assertIn("BELT_M", d02_belt)
        self.assertIn("KSAFE1", d02_belt)
        self.assertIn("SPR_BRK", d02_belt)

        # Machine-specific STO guard switches must match safety-wiring.json (not generic copy)
        self.assertIn("STOW1", by_id["d03"]["part_inspector"]["safety_guard"]["sto_chain_note"])
        self.assertIn("PORT1", by_id["d04"]["part_inspector"]["safety_guard"]["sto_chain_note"])
        self.assertIn("PULL1", by_id["d06"]["part_inspector"]["safety_guard"]["sto_chain_note"])
        self.assertIn("UV_SH", by_id["d06"]["part_inspector"]["wash_bar"]["sto_chain_note"])

    def test_all_six_profiles_valid_and_dog_envelopes_checked(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        self.assertEqual(tuple(sorted(profiles.keys())), EXPECTED_MACHINE_IDS)

        envelopes = load_dog_envelopes(REPO_ROOT / "configs" / "dog_envelopes.json")
        self.assertEqual(set(envelopes.keys()), {"small_8kg", "medium_22kg", "large_38kg"})

        # D01, D02, D04, D05, D06 must fit all three dog sizes
        for mid in ("d01", "d02", "d04", "d05", "d06"):
            for size_id, env in envelopes.items():
                res = check_dog_fit(profiles[mid], env)
                self.assertTrue(
                    res.fits,
                    f"{mid} should fit {size_id}, got reasons={res.reasons}",
                )

        # D03 Wall-Mount Fold-Away fits small & medium, but must fail large_38kg
        # with exact positive overflow metrics (Review Focus #3)
        self.assertTrue(check_dog_fit(profiles["d03"], envelopes["small_8kg"]).fits)
        self.assertTrue(check_dog_fit(profiles["d03"], envelopes["medium_22kg"]).fits)

        d03_large = check_dog_fit(profiles["d03"], envelopes["large_38kg"])
        self.assertFalse(d03_large.fits)
        self.assertGreater(d03_large.length_overflow_mm, 0.0)
        self.assertGreater(d03_large.weight_overflow_kg, 0.0)
        self.assertIn("deck_length_exceeded", d03_large.reasons)
        self.assertIn("dog_mass_exceeded", d03_large.reasons)

    def test_home_fit_tier_classifications_and_parity(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        envelopes = load_dog_envelopes(REPO_ROOT / "configs" / "dog_envelopes.json")
        summary = evaluate_home_fit(profiles, envelopes)
        rows = {row["machine_id"]: row for row in summary["machines"]}

        self.assertEqual(rows["d01"]["home_fit_tier"], "Tier A")
        self.assertEqual(rows["d01"]["track"], "track_1_automated_home")
        self.assertEqual(rows["d02"]["home_fit_tier"], "Tier A")
        self.assertEqual(rows["d02"]["track"], "track_1_automated_home")
        self.assertEqual(rows["d03"]["home_fit_tier"], "Tier A")
        self.assertEqual(rows["d03"]["track"], "track_1_automated_home")

        self.assertEqual(rows["d05"]["home_fit_tier"], "Tier A")
        self.assertEqual(rows["d05"]["track"], "track_2_zero_electronics")

        self.assertEqual(rows["d04"]["home_fit_tier"], "Tier B")
        self.assertIn("mass_gt_80kg", rows["d04"]["tier_flags"])
        self.assertIn("overhead_moving_mass_gt_0.75kg", rows["d04"]["tier_flags"])

        self.assertEqual(rows["d06"]["home_fit_tier"], "Tier C")
        self.assertIn("doorway_width_gt_760mm", rows["d06"]["tier_flags"])
        self.assertIn("deployed_area_gt_1.60m2", rows["d06"]["tier_flags"])
        self.assertIn("commercial_plumbing_required", rows["d06"]["tier_flags"])

        # Committed home-fit-summary.json & docs/HOME_FIT.md stay strictly in sync
        validate_home_fit_artifacts(REPO_ROOT)

        # Ensure tampering with copy fails validation
        bad = copy.deepcopy(profiles["d02"])
        bad["status_boundary"]["physical_operation_authorized"] = True
        with self.assertRaises(SchemaValidationError):
            validate_status_boundary(bad["status_boundary"], "tampered_d02")


if __name__ == "__main__":
    unittest.main()
