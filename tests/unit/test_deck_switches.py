"""The deck switches: any dog on the deck opens one, their angles hold the heaviest dog, and every document agrees."""

from __future__ import annotations

import unittest
from pathlib import Path

from dog_machines.bench_pack import GRATES
from dog_machines.build_manual import PRESS_CORNERS
from dog_machines.deck_switches import (
    LIGHTEST_DOG_KG,
    OPENS_MM,
    PIECES,
    TRAVEL_MM,
    TRIP_SUM_LIMIT_KG,
    always_seen_kg,
    angle_limit_n,
    describe,
    switch_count,
)
from dog_machines.ledger import loads_strict_json, validate_all_profiles

REPO_ROOT = Path(__file__).resolve().parents[2]
G = 9.80665


class TestDeckSwitches(unittest.TestCase):
    def test_the_lightest_dog_opens_a_switch_however_it_stands(self) -> None:
        self.assertLess(TRIP_SUM_LIMIT_KG, LIGHTEST_DOG_KG)
        self.assertLess(OPENS_MM, TRAVEL_MM)
        for machine_id, pieces in PIECES.items():
            with self.subTest(machine=machine_id):
                self.assertEqual(always_seen_kg(machine_id), round(sum(4 * piece.trip_kg for piece in pieces), 3))
                self.assertLessEqual(always_seen_kg(machine_id), TRIP_SUM_LIMIT_KG)
                # However its weight is shared between the pieces, one of them carries more than its own four trip loads,
                # so the corner with the most load on it is past its trip load.
                for percent in range(101) if len(pieces) == 2 else (0,):
                    rear = LIGHTEST_DOG_KG * percent / 100.0
                    loads = zip(pieces, (rear, LIGHTEST_DOG_KG - rear) if len(pieces) == 2 else (LIGHTEST_DOG_KG,))
                    self.assertTrue(any(load / 4.0 > piece.trip_kg for piece, load in loads), f"{percent}% on the first piece")

    def test_the_angles_hold_the_heaviest_dog(self) -> None:
        for machine_id, profile in validate_all_profiles(REPO_ROOT).items():
            if machine_id in PIECES:
                with self.subTest(machine=machine_id):
                    heaviest_n = profile["canine_envelope"]["max_dog_mass_kg"] * G
                    self.assertGreater(angle_limit_n(machine_id), 3.5 * heaviest_n)

    def test_every_document_describes_the_same_switches(self) -> None:
        self.assertEqual(describe("d03"), (
            "8x sprung dual-NC switches, one under each corner of the potty dock and belt, all in series in both STO channels. They hold "
            "up the whole deck, so a load above 4 kg always opens one, wherever it stands on the deck"
        ))
        for machine_id, pieces in PIECES.items():
            folder, code = REPO_ROOT / "machines" / machine_id, machine_id.upper()
            wiring = loads_strict_json(folder / "safety-wiring.json")
            occ1 = next(part for part in wiring["components"] if part["id"] == "OCC1")
            parts = loads_strict_json(folder / "sub-bom.json")["electrical_parts"]
            bought = next(part for part in parts if part["ids"] == ["OCC1"])
            sheet = (REPO_ROOT / "docs" / f"{code}_BENCH_PROTOTYPE.md").read_text(encoding="utf-8")
            manual = (REPO_ROOT / "docs" / f"{code}_BUILD_AND_WIRING_MANUAL.md").read_text(encoding="utf-8")
            with self.subTest(machine=machine_id):
                self.assertTrue(occ1["spec"].startswith(describe(machine_id)), occ1["spec"])
                self.assertEqual(bought["rating"]["opens_kg"], {piece.name: piece.trip_kg for piece in pieces})
                self.assertIn(bought["qty_est"], (1, switch_count(machine_id)))  # D04 buys its eight as one set with the light beam
                self.assertIn(f"The angle itself bends at {angle_limit_n(machine_id):.0f} N", sheet)
                for piece in pieces:
                    self.assertIn(f"{piece.trip_kg:g} kg on each corner of the {piece.name}", manual)
                self.assertIn(f"(OCC1, {switch_count(machine_id)} corners)", manual)
                self.assertIn(f"Wire the {'four' if machine_id == 'd02' else 'eight'} deck switches in series", manual)
                self.assertIn(PRESS_CORNERS, manual)
                if machine_id in GRATES:
                    grate = GRATES[machine_id]
                    self.assertIn(f"{grate.ribs} strips, 2 mm thick and {grate.rib_mm:g} mm deep, across the window from front to back", manual)
                # No contact shows a deck that cannot sink, so the fault table must send the owner to check it by hand.
                stuck = wiring["single_fault_fmea"][-1]
                self.assertIn("keeps a corner of the deck from sinking", stuck["scenario"])
                self.assertEqual(stuck["residual_risk"], "medium_needs_manual_check")
                self.assertIn("Pressing each corner on its own before use finds it", stuck["hardware_mitigation"])

    def test_readme_gives_the_current_numbers(self) -> None:
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        section = readme.split("## A deck that feels the whole dog (Wave 30)")[1].split("\n## ")[0]
        profiles = validate_all_profiles(REPO_ROOT)
        for title, cells in (
            ("Deck switches", [str(switch_count(machine_id)) for machine_id in PIECES]),
            ("Anything on the deck heavier than this opens one", [f"{always_seen_kg(machine_id):.1f} kg" for machine_id in PIECES]),
            ("Weight now", [f"{profiles[machine_id]['dimensions']['estimated_mass_kg']:.1f} kg" for machine_id in PIECES]),
        ):
            with self.subTest(row=title):
                self.assertIn(f"| {title} | {' | '.join(cells)} |", section)
        pitches = [grate.window_mm[0] / (grate.ribs + 1) for grate in GRATES.values()]
        self.assertIn(f"hold them up every {min(pitches):.0f} to {max(pitches):.0f} mm", section)
        self.assertIn(f"bars ran {min(grate.slot_mm for grate in GRATES.values()):.0f} to {max(grate.slot_mm for grate in GRATES.values()):.0f} mm", section)
        plates = [len(loads_strict_json(path)["plates"]) for path in (REPO_ROOT / "machines").glob("d0*/dxf-pack.json")]
        self.assertIn(f"makes {sum(plates)} cutting files", section)


if __name__ == "__main__":
    unittest.main()
