"""Unit tests for deterministic 1 ms safety-state & fault-injection HIL verifier (D02 & D05)."""

from __future__ import annotations

import copy
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from dog_machines.safety_hil import (
    EXPECTED_HIL_SCENARIO_IDS,
    D02PlantSim,
    render_hil_timing_svg,
    run_all_hil_scenarios,
    validate_hil_report,
    validate_tracked_hil_report,
)
from dog_machines.schemas import SAFETY_HIL_SCHEMA, SchemaValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]


def _check_svg_no_overlap(svg_text: str) -> int:
    root = ET.fromstring(svg_text)
    boxes: list[tuple[float, float, float, float, str]] = []
    for elem in root.iter():
        if elem.tag.endswith("rect") and elem.attrib.get("data-role") == "hil-panel":
            x = float(elem.attrib["x"])
            y = float(elem.attrib["y"])
            w = float(elem.attrib["width"])
            h = float(elem.attrib["height"])
            boxes.append((x, y, x + w, y + h, elem.attrib.get("data-id", "")))
    for i in range(len(boxes)):
        ax0, ay0, ax1, ay1, aid = boxes[i]
        for j in range(i + 1, len(boxes)):
            bx0, by0, bx1, by1, bid = boxes[j]
            if ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0:
                raise AssertionError(f"Overlapping HIL SVG panels: {aid} vs {bid}")
    return len(boxes)


class TestSafetyHil(unittest.TestCase):
    def test_tracked_hil_report_and_timing_svg_pass_all_8_scenarios(self) -> None:
        report = validate_tracked_hil_report(REPO_ROOT)
        self.assertEqual(report["schema"], SAFETY_HIL_SCHEMA)
        self.assertEqual(report["hardware_status"], "unmeasured")
        self.assertEqual(report["bench_measurements"], [])
        self.assertEqual(report["scenario_count"], 8)
        self.assertEqual(report["passed_count"], 8)
        self.assertEqual(report["overall_simulation_verdict"], "ALL_8_SIMULATED_PASS")
        self.assertEqual(tuple(s["scenario_id"] for s in report["scenarios"]), EXPECTED_HIL_SCENARIO_IDS)

        svg_path = REPO_ROOT / report["timing_svg_path"]
        self.assertTrue(svg_path.exists())
        svg_txt = svg_path.read_text(encoding="utf-8")
        panel_cnt = _check_svg_no_overlap(svg_txt)
        self.assertEqual(panel_cnt, 4)
        self.assertEqual(svg_txt, render_hil_timing_svg(report))

        # Review Important #2 & #4: exact inclusive 14.0 ms STO drop parity + SVG interpolation + HIL-03 dual speed regimes
        by_id = {s["scenario_id"]: s for s in report["scenarios"]}
        self.assertEqual(by_id["HIL-01"]["measured_sim_metrics"]["sto_drop_time_ms"], 14.0)
        self.assertIn("14 ms KSAFE1 drop", svg_txt)
        mod_rep = copy.deepcopy(report)
        mod_rep["scenarios"][0]["measured_sim_metrics"]["sto_drop_time_ms"] = 19.0
        self.assertIn("19 ms KSAFE1 drop", render_hil_timing_svg(mod_rep))

        m3 = by_id["HIL-03"]["measured_sim_metrics"]
        self.assertIn("wash_index_stopping_distance_mm", m3)
        self.assertLessEqual(m3["wash_index_stopping_distance_mm"], 50.0)
        self.assertLessEqual(m3["trot_stopping_distance_mm"], 260.0)
        self.assertEqual(m3["dom_act_residual_v"], 0.0)

    def test_d02_plant_enforces_mcu_isolation_cross_fault_and_thermistor_control(self) -> None:
        # Review Important #3: active MCU thermistor regulates rinse heater <= 36.5 C without tripping TFUSE1;
        # freezing MCU thermistor causes runaway that mechanical TFUSE1 snaps open <= 40.0 C
        nom = D02PlantSim(mcu_force_wash_cmd=True, heater_mosfet_shorted=False, mcu_thermistor_frozen=False)
        for _ in range(8000):
            nom.step_1ms()
        self.assertTrue(nom.tfuse1_closed, "Healthy MCU thermistor should regulate rinse heater without blowing TFUSE1")
        self.assertLessEqual(nom.rinse_heater_temp_c, 36.5)

        frozen = D02PlantSim(mcu_force_wash_cmd=True, heater_mosfet_shorted=False, mcu_thermistor_frozen=True)
        for _ in range(8000):
            frozen.step_1ms()
        self.assertFalse(frozen.tfuse1_closed, "Frozen MCU thermistor runaway must trip mechanical TFUSE1 <= 40 C")
        self.assertEqual(frozen.wash_power_w, 0.0)

        # Prove MCU1 can NEVER energize DOM-ACT when OCC1 or PAW1 is open
        plant = D02PlantSim()
        plant.dog_mass_kg = 5.0
        plant.mcu_force_wash_cmd = True
        plant.mcu_force_belt_cmd = True
        for _ in range(40):
            plant.step_1ms()
        self.assertFalse(plant.ksafe1_closed)
        self.assertEqual(plant.dom_act_voltage_v, 0.0)
        self.assertEqual(plant.wash_power_w, 0.0)
        self.assertEqual(plant.scraper_power_w, 0.0)

        # Prove single-channel welded OCC1 Ch1 mismatch latches cross-fault lockout even after dog exits
        plant2 = D02PlantSim()
        plant2.occ1_ch1_welded_closed = True
        plant2.dog_mass_kg = 5.0
        for _ in range(30):
            plant2.step_1ms()
        self.assertTrue(plant2.ksafe1_cross_fault_latched)
        self.assertEqual(plant2.dom_act_voltage_v, 0.0)
        # Even after dog leaves and MCU demands start, restart remains locked out
        plant2.dog_mass_kg = 0.0
        plant2.mcu_force_wash_cmd = True
        for _ in range(30):
            plant2.step_1ms()
        self.assertFalse(plant2.ksafe1_closed)
        self.assertEqual(plant2.dom_act_voltage_v, 0.0)

    def test_hil_validator_fails_closed_on_tamper(self) -> None:
        base = run_all_hil_scenarios(REPO_ROOT)

        for mutate in (
            lambda d: d["status_boundary"].__setitem__("physical_operation_authorized", True),
            lambda d: d.__setitem__("hardware_status", "measured"),
            lambda d: d.__setitem__("bench_measurements", [{"id": "fake"}]),
            lambda d: d["scenarios"][0].__setitem__("passed", False),
            lambda d: d["scenarios"][0]["measured_sim_metrics"].__setitem__("sto_drop_time_ms", 99.0),
            lambda d: d["scenarios"][3]["measured_sim_metrics"].__setitem__("thermal_cutoff_trip_c", 52.0),
            lambda d: d["scenarios"][6]["measured_sim_metrics"].__setitem__("drum_rotation_deg", 8.5),
            lambda d: d.__setitem__("scenario_count", True),
            lambda d: d["scenarios"][0].__setitem__("title", "Test ($50 sensor)"),
            lambda d: d["scenarios"][0].__setitem__("title", "Read /home/vscode/hil.json"),
            # Review Important #3 & #4 negative tamper checks:
            lambda d: d["scenarios"].__setitem__(0, "not_a_dict"),
            lambda d: d["scenarios"][0].__setitem__("machine_id", "d99"),
            lambda d: d["scenarios"][0]["measured_sim_metrics"].__setitem__("post_drop_scraper_power_w", 52.0),
            lambda d: d["scenarios"][1]["measured_sim_metrics"].__setitem__("final_belt_speed_mps", 0.25),
            lambda d: d["scenarios"][1]["measured_sim_metrics"].__setitem__("dom_act_residual_v", 24.0),
            lambda d: d["scenarios"][2]["measured_sim_metrics"].__setitem__("wash_index_stopping_distance_mm", 75.0),
            lambda d: d["scenarios"][2]["measured_sim_metrics"].__setitem__("trot_stopping_distance_mm", 900.0),
            lambda d: d["scenarios"][2]["measured_sim_metrics"].__setitem__("final_belt_speed_mps", 0.5),
            lambda d: d["scenarios"][2]["measured_sim_metrics"].__setitem__("dom_act_residual_v", 24.0),
            lambda d: d["scenarios"][4]["measured_sim_metrics"].__setitem__("blocked_wash_power_w", 152.0),
            lambda d: d["scenarios"][4]["measured_sim_metrics"].__setitem__("sump_odor_5s_ppm", 18.0),
            lambda d: d["scenarios"][5]["measured_sim_metrics"].__setitem__("post_exit_wash_power_w", 152.0),
        ):
            bad = copy.deepcopy(base)
            mutate(bad)
            with self.assertRaises(SchemaValidationError):
                validate_hil_report(bad, REPO_ROOT)


if __name__ == "__main__":
    unittest.main()
