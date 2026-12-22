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

    def test_rejects_cad_modeled_fastener_mass_drift_and_currency(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        base = build_sub_bom("d02", profiles["d02"])
        validate_sub_bom(base, "d02", profiles["d02"])

        # Fastener marked cad_modeled=True must fail (Review Focus #2)
        bad_fastener = copy.deepcopy(base)
        bad_fastener["cots_fastener_schedule"][0]["cad_modeled"] = True
        with self.assertRaises(SchemaValidationError):
            validate_sub_bom(bad_fastener, "d02", profiles["d02"])

        # Mass drift > 0.20 kg from profile must fail
        bad_mass = copy.deepcopy(base)
        bad_mass["groups"]["fabricated_structural"]["parts"][0]["est_mass_kg"] += 5.0
        with self.assertRaises(SchemaValidationError):
            validate_sub_bom(bad_mass, "d02", profiles["d02"])

        # Currency string in description must fail
        bad_currency = copy.deepcopy(base)
        bad_currency["serviceability_notes"] = "Costs $25 per cassette"
        with self.assertRaises(SchemaValidationError):
            validate_sub_bom(bad_currency, "d02", profiles["d02"])


if __name__ == "__main__":
    unittest.main()
