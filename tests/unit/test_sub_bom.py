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
    describe_rating,
    part_label,
    validate_all_sub_boms,
    validate_sub_bom,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
FASTENER_ROWS = {"d01": 5, "d02": 4, "d03": 7, "d04": 5, "d05": 5, "d06": 2}
ELECTRICAL_ROWS = {"d01": 17, "d02": 23, "d03": 18, "d04": 17, "d05": 0, "d06": 22}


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

            # Reconciled CAD mass must match profile estimated_mass_kg, which is rounded to 0.1 kg
            profile_mass = float(prof["dimensions"]["estimated_mass_kg"])
            bom_mass = float(bom["cad_bom_totals"]["total_estimated_mass_kg"])
            self.assertAlmostEqual(bom_mass, profile_mass, delta=0.0501)

            # Every unmodeled COTS fastener/seal must explicitly declare cad_modeled=False
            self.assertEqual(len(bom["cots_fastener_schedule"]), FASTENER_ROWS[mid])
            for item in bom["cots_fastener_schedule"]:
                self.assertIs(item["cad_modeled"], False)
                self.assertGreater(int(item["qty_est"]), 0)

            self.assertGreaterEqual(len(bom["assembly_sequence"]), 4)
            self.assertTrue(bom["serviceability_notes"].strip())

        # Wave 8 review Important #4: D03 hinged deck rails & legs live on scad_part='belt'
        d03_struct = {p["name"]: p for p in boms["d03"]["groups"]["fabricated_structural"]["parts"]}
        self.assertEqual(d03_struct["fold_down_deck_side_rails_and_legs"]["scad_part"], "belt")

        # Wave 10 review Important #6: D04 continuous-loop walking slats reconciled to 43 matching DXF/nesting/manual
        d04_soft = {p["name"]: p for p in boms["d04"]["groups"]["soft_contact_and_consumables"]["parts"]}
        self.assertEqual(d04_soft["booth_elastomer_walking_slats"]["qty"], 43)

    def test_electrical_rows_are_complete_and_never_repeat_a_part(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        boms = {mid: build_sub_bom(mid, profiles[mid]) for mid in EXPECTED_MACHINE_IDS}
        self.assertEqual({mid: len(bom["electrical_parts"]) for mid, bom in boms.items()}, ELECTRICAL_ROWS)

        for mid, message, change in (
            ("d02", "needs electrical_parts", lambda bom: bom["electrical_parts"].clear()),
            ("d02", "needs electrical_parts", lambda bom: bom.pop("electrical_parts")),
            ("d05", "0 W machine has none", lambda bom: bom["electrical_parts"].append(boms["d02"]["electrical_parts"][0])),
            ("d02", "KEST1 is already on the list", lambda bom: bom["electrical_parts"][5].update(ids=["KEST1"])),
            ("d02", "F9 is already on the list", lambda bom: bom["electrical_parts"][5].update(ids=["F9"])),
            ("d02", "F1-F1 is already on the list", lambda bom: bom["electrical_parts"][2].update(ids=["F1", "F1"])),
            ("d02", "name at least one part", lambda bom: bom["electrical_parts"][5].update(ids=[])),
            ("d02", "missing item", lambda bom: bom["electrical_parts"][5].update(item=" ")),
            ("d02", "invalid qty_est", lambda bom: bom["electrical_parts"][5].update(qty_est=0)),
            ("d02", "names no CAD part", lambda bom: bom["electrical_parts"][5].update(counted_in="FAN1")),
            ("d02", "rating must be an object", lambda bom: bom["electrical_parts"][5].update(rating="24 V")),
            ("d06", "must not be empty", lambda bom: bom["cots_fastener_schedule"].clear()),
        ):
            bad = copy.deepcopy(boms[mid])
            change(bad)
            with self.subTest(machine=mid, message=message), self.assertRaisesRegex(SchemaValidationError, message):
                validate_sub_bom(bad, mid, profiles[mid])

    def test_ratings_read_the_way_a_shop_lists_them(self) -> None:
        rows = {part_label(row["ids"]): row for row in validate_all_sub_boms(REPO_ROOT)["d02"]["electrical_parts"]}
        for label, text in (
            ("AC_GFCI", "at least 5 A at 120 V AC"),
            ("F1-F10", "F1 5 A, F2 15 A, F3 3 A, F4 0.5 A, F5 1 A, F6 10 A, F7 5 A, F8 10 A, F9 1 A, F10 2 A"),
            ("TB1-TB4", "TB1 2, TB2 47, TB3 24, TB4 9"),
            ("KEST1", "3 NO + 1 NC contacts; at least 15 A on 13-14 at 24 V DC; status output for 0.01 A, on while the contacts are closed"),
            ("RST1", "1 NO contact"),
            ("KSAFE1", "4 NO + 1 NC contacts; at least 7.5 A on 13-14, 3.2 A on 23-24, 8.2 A on 33-34, 1.6 A on 43-44 at 24 V DC; "
                       "status output for 0.01 A, on while the contacts are closed; start delay at least 1000 ms"),
            ("KWALK1", "2 NO + 1 NC contacts; at least 7.5 A on 13-14, 1.6 A on 23-24 at 24 V DC; "
                       "status output for 0.01 A, on while the contacts are closed"),
            ("KCMD1-KCMD2", "1 NO + 2 NC contacts"),
            ("DIAL1", ""),
            ("WKEY1", "2 NO + 2 NC contacts"),
            ("TFUSE1", "at least 8.2 A at 24 V DC; opens by 40 °C"),
            ("BELT_M", "at least 1.6 A on BRK_OUT at 24 V DC; draws at most 6 A at 24 V DC"),
            ("SPR_BRK", "draws at most 1.25 A at 24 V DC; grips within 31 ms of losing power"),
            ("TEMP1", ""),
            ("DP1", "1 NC contact"),
        ):
            with self.subTest(part=label):
                self.assertEqual(describe_rating(rows[label]["rating"]), text)

        d06_rows = {part_label(row["ids"]): row for row in validate_all_sub_boms(REPO_ROOT)["d06"]["electrical_parts"]}
        for label, text in (
            ("AC_GFCI", "at least 10 A at 240 V AC"),
            ("PSU1", "at least 20 A at 24 V DC and 10 A at 48 V DC"),
            ("F1-F11", "F1 10 A, F2 15 A, F3 6 A, F4 1 A, F5 1 A, F6 10 A, F7 15 A, F8 15 A, F9 1 A, F10 3 A, F11 10 A"),
            ("TB1-TB4", "TB1 2, TB2 49, TB3 26, TB4 10"),
            ("KEST1", "4 NO + 1 NC contacts; at least 9.4 A on 13-14 at 48 V DC, 15 A on 43-44 at 24 V DC; status output for 0.01 A, on while the contacts are closed"),
            ("RST1", "2 NO contacts"),
            ("KSAFE1", "4 NO + 1 NC contacts; at least 9.4 A on 13-14 at 48 V DC, 12.5 A on 23-24 at 24 V DC, 12.5 A on 33-34 at 24 V DC, 1.9 A on 43-44 at 24 V DC; "
                       "status output for 0.01 A, on while the contacts are closed"),
            ("KWALK1", "2 NO + 1 NC contacts; at least 9.4 A on 13-14 at 48 V DC, 1.9 A on 23-24 at 24 V DC; "
                       "status output for 0.01 A, on while the contacts are closed"),
            ("TFUSE1", "at least 12.5 A at 24 V DC; opens by 40 °C"),
            ("CONV_M", "at least 1.9 A on BRK_OUT at 24 V DC; draws at most 7.5 A at 48 V DC"),
            ("SPR_BRK", "draws at most 1.5 A at 24 V DC; grips within 31 ms of losing power"),
            ("FAN1", "draws at most 4 A at 24 V DC"),
        ):
            with self.subTest(machine="d06", part=label):
                self.assertEqual(describe_rating(d06_rows[label]["rating"]), text)

    def test_rejects_cad_modeled_fastener_mass_drift_and_currency(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        base = build_sub_bom("d02", profiles["d02"])
        validate_sub_bom(base, "d02", profiles["d02"])

        # Fastener marked cad_modeled=True must fail (Review Focus #2)
        bad_fastener = copy.deepcopy(base)
        bad_fastener["cots_fastener_schedule"][0]["cad_modeled"] = True
        with self.assertRaises(SchemaValidationError):
            validate_sub_bom(bad_fastener, "d02", profiles["d02"])

        # Mass drift > 0.05 kg from profile (consistent line + group + totals) must hit profile delta check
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

        # D06 dual-rail min_48v_a and contacts_at validation must fail closed
        d06_bom = build_sub_bom("d06", profiles["d06"])
        bad_48v = copy.deepcopy(d06_bom)
        psu_idx = next(i for i, r in enumerate(bad_48v["electrical_parts"]) if "PSU1" in r["ids"])
        bad_48v["electrical_parts"][psu_idx]["rating"]["min_48v_a"] = 0
        with self.assertRaisesRegex(SchemaValidationError, "min_48v_a"):
            validate_sub_bom(bad_48v, "d06", profiles["d06"])

        bad_nan_48v = copy.deepcopy(d06_bom)
        bad_nan_48v["electrical_parts"][psu_idx]["rating"]["min_48v_a"] = float("nan")
        with self.assertRaisesRegex(SchemaValidationError, "min_48v_a"):
            validate_sub_bom(bad_nan_48v, "d06", profiles["d06"])

        bad_unpaired_48v = copy.deepcopy(d06_bom)
        del bad_unpaired_48v["electrical_parts"][psu_idx]["rating"]["min_a"]
        with self.assertRaisesRegex(SchemaValidationError, "min_48v_a must be paired"):
            validate_sub_bom(bad_unpaired_48v, "d06", profiles["d06"])

        bad_cat = copy.deepcopy(d06_bom)
        kest_idx = next(i for i, r in enumerate(bad_cat["electrical_parts"]) if "KEST1" in r["ids"])
        bad_cat["electrical_parts"][kest_idx]["rating"]["contacts_at"]["99-100"] = "48 V DC"
        with self.assertRaisesRegex(SchemaValidationError, "contacts_at"):
            validate_sub_bom(bad_cat, "d06", profiles["d06"])


if __name__ == "__main__":
    unittest.main()
