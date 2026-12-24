"""Unit tests for reconciled per-machine hardware sub-BOMs (D01-D06)."""

from __future__ import annotations

import copy
import unittest
from pathlib import Path

from dog_machines.ledger import EXPECTED_MACHINE_IDS, validate_all_profiles
from dog_machines.schemas import SchemaValidationError
from dog_machines.sub_bom import (
    SUB_BOM_CATEGORIES,
    SUB_BOM_SCHEMA,
    build_sub_bom,
    validate_all_sub_boms,
    validate_sub_bom,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestSubBom(unittest.TestCase):
    def test_all_six_sub_boms_reconcile_mass_and_parity(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        boms = validate_all_sub_boms(REPO_ROOT)
        self.assertEqual(tuple(sorted(boms.keys())), EXPECTED_MACHINE_IDS)

        for mid in EXPECTED_MACHINE_IDS:
            bom = boms[mid]
            prof = profiles[mid]
            self.assertEqual(bom["schema"], SUB_BOM_SCHEMA)
            self.assertEqual(tuple(bom["groups"].keys()), SUB_BOM_CATEGORIES)

            # Reconciled CAD mass must match profile estimated_mass_kg within ±0.20 kg
            profile_mass = float(prof["dimensions"]["estimated_mass_kg"])
            bom_mass = float(bom["cad_bom_totals"]["total_estimated_mass_kg"])
            self.assertAlmostEqual(bom_mass, profile_mass, delta=0.20)

            # Every unmodeled COTS fastener/seal must explicitly declare cad_modeled=False
            self.assertGreaterEqual(len(bom["cots_fastener_schedule"]), 4)
            for item in bom["cots_fastener_schedule"]:
                self.assertIs(item["cad_modeled"], False)
                self.assertGreater(int(item["qty_est"]), 0)

            self.assertGreaterEqual(len(bom["assembly_sequence"]), 4)
            self.assertTrue(bom["serviceability_notes"].strip())

        # Wave 8 review Important #4: D03 hinged deck rails & legs live on scad_part='belt'
        d03_struct = {p["name"]: p for p in boms["d03"]["groups"]["fabricated_structural"]["parts"]}
        self.assertEqual(d03_struct["fold_down_deck_side_rails_and_legs"]["scad_part"], "belt")

        # Wave 10 review Important #6: D04 continuous-loop walking slats reconciled to 44 matching DXF/nesting/manual
        d04_soft = {p["name"]: p for p in boms["d04"]["groups"]["soft_contact_and_consumables"]["parts"]}
        self.assertEqual(d04_soft["booth_elastomer_walking_slats"]["qty"], 44)

    def test_rejects_cad_modeled_fastener_mass_drift_and_currency(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        base = build_sub_bom("d02", profiles["d02"])
        validate_sub_bom(base, "d02", profiles["d02"])

        # Fastener marked cad_modeled=True must fail (Review Focus #2)
        bad_fastener = copy.deepcopy(base)
        bad_fastener["cots_fastener_schedule"][0]["cad_modeled"] = True
        with self.assertRaises(SchemaValidationError):
            validate_sub_bom(bad_fastener, "d02", profiles["d02"])

        # Mass drift > 0.20 kg from profile (consistent line + group + totals) must hit profile delta check
        bad_mass = copy.deepcopy(base)
        bad_mass["groups"]["fabricated_structural"]["parts"][0]["unit_mass_kg"] += 5.0
        bad_mass["groups"]["fabricated_structural"]["parts"][0]["est_mass_kg"] += 5.0
        bad_mass["groups"]["fabricated_structural"]["est_mass_kg"] += 5.0
        bad_mass["cad_bom_totals"]["total_estimated_mass_kg"] += 5.0
        with self.assertRaisesRegex(SchemaValidationError, "differs from profile"):
            validate_sub_bom(bad_mass, "d02", profiles["d02"])

        # Unknown scad_part must fail closed
        bad_scad_part = copy.deepcopy(base)
        bad_scad_part["groups"]["fabricated_structural"]["parts"][0]["scad_part"] = "mystery_part"
        with self.assertRaisesRegex(SchemaValidationError, "scad_part"):
            validate_sub_bom(bad_scad_part, "d02", profiles["d02"])

        # Bool totals or mismatched per-category counts must fail closed
        bad_bool_total = copy.deepcopy(base)
        bad_bool_total["cad_bom_totals"]["part_count"] = True
        with self.assertRaises(SchemaValidationError):
            validate_sub_bom(bad_bool_total, "d02", profiles["d02"])

        bad_cat_total = copy.deepcopy(base)
        bad_cat_total["cad_bom_totals"]["fabricated_part_count"] = 999
        with self.assertRaisesRegex(SchemaValidationError, "fabricated_part_count"):
            validate_sub_bom(bad_cat_total, "d02", profiles["d02"])

        # I7: NaN masses must fail closed
        bad_nan_mass = copy.deepcopy(base)
        bad_nan_mass["groups"]["fabricated_structural"]["parts"][0]["unit_mass_kg"] = float("nan")
        with self.assertRaises(SchemaValidationError):
            validate_sub_bom(bad_nan_mass, "d02", profiles["d02"])

        # Currency string in description must fail
        bad_currency = copy.deepcopy(base)
        bad_currency["serviceability_notes"] = "Costs $25 per cassette"
        with self.assertRaises(SchemaValidationError):
            validate_sub_bom(bad_currency, "d02", profiles["d02"])


if __name__ == "__main__":
    unittest.main()
