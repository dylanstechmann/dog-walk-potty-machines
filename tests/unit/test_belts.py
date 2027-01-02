"""Every belt closes, and the parts lists, cut plates, 3D rollers and written slat counts agree on it."""

from __future__ import annotations

import re
import unittest
from collections import defaultdict
from pathlib import Path

from dog_machines.belts import (
    BELTS,
    BIRCH_KG_M3,
    D02_BELT_KG,
    D02_BRAKE_MPS2,
    D02_BRAKE_NM,
    D02_ROLLERS_KG,
    D06_BELT_KG,
    D06_BRAKE_MPS2,
    D06_BRAKE_NM,
    D06_ROLLERS_KG,
    POM_KG_M3,
)
from dog_machines.cradle_fit import part_vertices
from dog_machines.dxf_packs import DXF_PACK_MACHINES, parse_dxf_geometry
from dog_machines.ledger import loads_strict_json
from dog_machines.zone_fit import _point_in_slice

REPO_ROOT = Path(__file__).resolve().parents[2]
KG_M3 = {
    "aluminum_6061_t6": 2700.0, "aluminum_5052": 2680.0, "stainless_304": 8000.0, "copper_c110_6mm": 8940.0,
    "pom_c_acetal": POM_KG_M3, "polycarbonate_6mm": 1200.0, "baltic_birch_12mm_sealed": BIRCH_KG_M3,
    "baltic_birch_18mm_sealed": BIRCH_KG_M3,
}
# The part in the parts list that each cut plate becomes, whole or as one piece of it.
PLATE_PARTS = {
    "d01_chassis_side_rail_plate": "chassis_aluminum_extrusion_frame",
    "d01_belt_side_plate": "belt_side_plates",
    "d01_dock_tray": "potty_dock_tray",
    "d01_rear_sump_funnel_blank": "sloped_rear_sump_funnel_pan",
    "d01_rear_potty_relief_grate": "rear_slotted_potty_relief_grate",
    "d01_carbon_plenum_baffle": "carbon_plenum_housing_shell",
    "d01_tpe_birch_slat_core": "elastomer_traction_walking_slats",
    "d01_rear_splash_guard_panel": "polycarbonate_rear_splash_shields",
    "d02_side_chassis_plate": "enclosed_lower_sump_chassis_frame",
    "d02_belt_side_plate": "belt_side_plates",
    "d02_sump_drip_pan": "sloped_stainless_washdown_sump_pan",
    "d02_perforated_slat_profile": "perforated_drainage_belt_slats",
    "d02_scraper_blade_bar": "stainless_solid_waste_scraper_bar",
    "d02_carbon_baffle_plate": "rear_carbon_plenum_baffle_box",
    "d02_splash_guard_panel": "stepped_polycarbonate_splash_guards",
    "d03_wall_cabinet_side_panel": "wall_mount_french_cleat_cabinet",
    "d03_french_cleat_wall_bar": "wall_mount_french_cleat_cabinet",
    "d03_fold_deck_side_rail": "fold_down_deck_side_rails_and_legs",
    "d03_belt_side_plate": "belt_side_plates",
    "d03_dock_tray": "potty_dock_tray",
    "d03_relief_grate_compact": "rear_slotted_potty_grate_compact",
    "d03_carbon_tower_baffle": "upper_cabinet_carbon_housing",
    "d03_splash_pane_and_wing": "swing_in_500mm_splash_wings",
    "d04_base_plinth_side_plate": "heavy_gravity_base_and_basin",
    "d04_belt_side_plate": "belt_side_plates",
    "d04_dock_tray": "potty_dock_tray",
    "d04_acoustic_arch_side_frame": "acoustic_walkthrough_pod_shell",
    "d04_booth_relief_grate": "booth_slotted_relief_grate",
    "d04_rooftop_turret_baffle": "roof_hepa_carbon_turret_housing",
    "d04_tpe_birch_slat_core": "booth_elastomer_walking_slats",
    "d04_interior_splash_liner": "interior_760mm_splash_liners",
    "d05_birch_side_cheek": "baltic_birch_sculpted_side_cheeks",
    "d05_eddy_flywheel_disc": "passive_eddy_current_flywheel_disc",
    "d05_pedal_crank_arm": "pedal_driven_rotary_odor_drum",
    "d05_weight_interlock_latch": "mechanical_weight_interlock_latch",
    "d05_grate_support_frame": "stainless_slotted_relief_grate",
    "d05_splash_guard_panel": "rear_590mm_polycarbonate_splash",
}


def _parts(mid: str) -> dict[str, dict]:
    groups = loads_strict_json(REPO_ROOT / "machines" / mid / "sub-bom.json")["groups"].values()
    return {part["name"]: part for group in groups for part in group["parts"]}


def _plates(mid: str) -> list[dict]:
    return loads_strict_json(REPO_ROOT / "machines" / mid / "dxf-pack.json")["plates"]


def _area_m2(dxf: Path) -> float:
    """Area of the plate's outlines, less their holes."""
    links = defaultdict(list)
    for x0, y0, x1, y1 in parse_dxf_geometry(dxf).segments:
        a, b = (round(x0 * 100), round(y0 * 100)), (round(x1 * 100), round(y1 * 100))
        if a != b:
            links[a].append(b)
            links[b].append(a)
    loops, seen = [], set()
    for start in links:
        if start in seen:
            continue
        loop, last = [start], None
        while True:
            onward = next((p for p in links[loop[-1]] if p != last), start)
            if onward == start:
                break
            last = loop[-1]
            loop.append(onward)
        seen.update(loop)
        loops.append(list(zip(loop, loop[1:] + loop[:1], strict=True)))
    total = 0.0
    for loop in loops:
        # An outline sits inside no other loop, and a hole sits inside one. A sheet cut in two has two outlines.
        depth = sum(_point_in_slice(*loop[0][0], other) for other in loops if other is not loop)
        total += (-1) ** depth * abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in loop)) / 2e10
    return total


class TestBelts(unittest.TestCase):
    def test_every_belt_closes_with_the_fewest_slats(self) -> None:
        for mid, belt in BELTS.items():
            with self.subTest(machine=mid):
                self.assertGreaterEqual(belt.slats * belt.slat_pitch_mm, belt.path_mm)
                self.assertLess((belt.slats - 1) * belt.slat_pitch_mm, belt.path_mm)
                self.assertTrue(0.0 <= belt.slack_mm < 9.0, belt.slack_mm)
                self.assertTrue(3.0 <= belt.gap_mm <= 3.5, belt.gap_mm)

    def test_parts_lists_and_cut_plates_have_the_same_slats(self) -> None:
        for mid, belt in BELTS.items():
            slats = [part for name, part in _parts(mid).items() if name.endswith("_slats")]
            with self.subTest(machine=mid):
                self.assertEqual([(s["qty"], s["unit_mass_kg"]) for s in slats], [(belt.slats, belt.slat_kg)])
                if mid in ("d01", "d02", "d04"):
                    plate = next(p for p in _plates(mid) if PLATE_PARTS[p["plate_id"]].endswith("_slats"))
                    self.assertEqual(plate["qty"], belt.slats)
                    drawn = parse_dxf_geometry(REPO_ROOT / plate["dxf_path"])
                    self.assertAlmostEqual(drawn.width_mm, belt.slat_length_mm, places=1)
                    self.assertAlmostEqual(drawn.height_mm, belt.slat_width_mm, places=1)

    def test_rollers_in_the_3d_models_are_where_the_belt_says(self) -> None:
        fits = loads_strict_json(REPO_ROOT / "machines" / "ctp-test-rig-summary.json")["deck_fit_verification"]
        for mid in ("d01", "d02", "d03", "d04", "d05"):
            belt, radius = BELTS[mid], BELTS[mid].roller_dia_mm / 2.0
            for end, x in (("rear", belt.rear_x_mm), ("front", belt.front_x_mm)):
                roller = fits[mid]["roller_aprons"][end]
                with self.subTest(machine=mid, end=end):
                    self.assertEqual(roller["roller_diameter_mm"], belt.roller_dia_mm)
                    for got, centre in ((roller["roller_x_mm"], x), (roller["roller_z_mm"], belt.axis_z_mm)):
                        self.assertAlmostEqual(got[0], centre - radius, delta=0.2)
                        self.assertAlmostEqual(got[1], centre + radius, delta=0.2)

        # D06 has no test-rig report. Its belt part reaches from one roller's outer edge to the other's, and hangs no lower.
        belt, radius = BELTS["d06"], BELTS["d06"].roller_dia_mm / 2.0
        xs, _, zs = zip(*part_vertices(REPO_ROOT / "godot" / "assets" / "models" / "d06.glb", "belt"), strict=True)
        for got, want in ((min(xs), belt.rear_x_mm - radius), (max(xs), belt.front_x_mm + radius), (min(zs), belt.axis_z_mm - radius)):
            self.assertAlmostEqual(got, want, delta=0.2)

    def test_the_brake_stops_the_whole_belt(self) -> None:
        parts = _parts("d02")
        listed = sum(parts[name]["qty"] * parts[name]["unit_mass_kg"] for name in (
            "perforated_drainage_belt_slats", "soft_start_belt_rollers_and_drive"))
        self.assertAlmostEqual(D02_BELT_KG, listed, delta=0.01)
        self.assertGreater(D02_BELT_KG, D02_ROLLERS_KG + 18.0)
        self.assertAlmostEqual(D02_BRAKE_MPS2 * D02_BELT_KG * BELTS["d02"].roller_dia_mm / 2000.0, D02_BRAKE_NM, delta=0.01)

        d06_parts = _parts("d06")
        d06_listed = sum(d06_parts[name]["qty"] * d06_parts[name]["unit_mass_kg"] for name in (
            "heavy_perforated_conveyor_slats", "commercial_conveyor_rollers_motor"))
        self.assertAlmostEqual(D06_BELT_KG, d06_listed, delta=0.01)
        self.assertEqual(D06_ROLLERS_KG, 9.8)
        self.assertAlmostEqual(D06_BELT_KG, 35.46, places=2)
        self.assertAlmostEqual(D06_BRAKE_MPS2, 12.534, places=3)
        self.assertAlmostEqual(D06_BRAKE_MPS2 * D06_BELT_KG * BELTS["d06"].roller_dia_mm / 2000.0, D06_BRAKE_NM, delta=0.01)

    def test_nothing_in_a_parts_list_weighs_less_than_its_cut_plates(self) -> None:
        for mid in DXF_PACK_MACHINES:
            parts, cut = _parts(mid), defaultdict(float)
            for plate in _plates(mid):
                area = _area_m2(REPO_ROOT / plate["dxf_path"])
                name = PLATE_PARTS[plate["plate_id"]]
                cut[name] += plate["qty"] * area * plate["thickness_mm"] / 1000.0 * KG_M3[plate["material"]]
            for name, kg in cut.items():
                with self.subTest(machine=mid, part=name):
                    self.assertGreaterEqual(parts[name]["qty"] * parts[name]["unit_mass_kg"], kg - 0.03)

    def test_readme_table_matches_the_parts_lists(self) -> None:
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        weights = [loads_strict_json(REPO_ROOT / "machines" / mid / "profile.json")["dimensions"]["estimated_mass_kg"] for mid in BELTS]
        self.assertIn("| Slats now | " + " | ".join(str(belt.slats) for belt in BELTS.values()) + " |", readme)
        self.assertIn("| Estimated weight now | " + " | ".join(f"{kg:.1f} kg" for kg in weights) + " |", readme)
        stop = loads_strict_json(REPO_ROOT / "machines" / "d02" / "bench-prototype-pack.json")["drive_and_safety_screening"]
        self.assertIn(f"a stop from wash speed takes {stop['sto_stopping_distance_mm']} mm", readme)

    def test_written_slat_counts_match(self) -> None:
        """Checks counts such as "42 marine-sealed birch core slats" and "43-Slat Deck"."""
        counts = re.compile(r"(?<![\w.])(\d{2,3})[ -](?:(?!mm\b|x\b|to\b|V\b)[A-Za-z-]+[ -]){0,4}?[Ss]lats?\b(?! on top)")
        docs = [path for path in (REPO_ROOT / "docs").rglob("*.*") if path.suffix in (".md", ".svg")]
        for mid, belt in BELTS.items():
            found = 0
            own = [path for path in docs if re.match(f"{mid}_(?!d05)", path.name.lower())]
            for path in (*(REPO_ROOT / "machines" / mid).glob("*.json"), REPO_ROOT / "machines" / mid / "README.md", *own):
                for match in counts.finditer(path.read_text(encoding="utf-8")):
                    found += 1
                    with self.subTest(file=path.name, text=match.group()):
                        self.assertEqual(int(match.group(1)), belt.slats)
            self.assertGreater(found, 0, mid)


if __name__ == "__main__":
    unittest.main()
