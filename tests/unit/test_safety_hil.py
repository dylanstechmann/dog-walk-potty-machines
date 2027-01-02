"""Unit tests for deterministic 1 ms safety-state & fault-injection HIL verifier (D01–D06)."""

from __future__ import annotations

import copy
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from dog_machines import fold_deck
from dog_machines.ledger import loads_strict_json
from dog_machines.safety_hil import (
    EXPECTED_HIL_SCENARIO_IDS,
    D01PlantSim,
    D02PlantSim,
    D03PlantSim,
    D04PlantSim,
    _load_hil_thresholds,
    _run_hil_25_estop_release,
    _run_hil_27_d03_estop_release,
    _svg_polyline_points,
    render_d01_hil_timing_svg,
    render_d03_hil_timing_svg,
    render_d04_hil_timing_svg,
    render_d06_hil_timing_svg,
    render_hil_timing_svg,
    residential_console_meta,
    run_all_hil_scenarios,
    validate_hil_report,
    validate_tracked_hil_report,
)
from dog_machines.safety_relay import SafetyRelay
from dog_machines.safety_wiring import BRAKE_GRIP_MS, RESTART_DWELL_MS
from dog_machines.schemas import SAFETY_HIL_SCHEMA, SchemaValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]


def _check_svg_no_overlap(svg_text: str) -> int:
    root = ET.fromstring(svg_text)
    vb = [float(v) for v in root.attrib["viewBox"].split()]
    vb_w, vb_h = vb[2], vb[3]
    boxes: list[tuple[float, float, float, float, str]] = []
    text_boxes: list[tuple[float, float, float, float, str]] = []
    for elem in root.iter():
        if elem.tag.endswith("rect") and elem.attrib.get("data-role") == "hil-panel":
            x = float(elem.attrib["x"])
            y = float(elem.attrib["y"])
            w = float(elem.attrib["width"])
            h = float(elem.attrib["height"])
            boxes.append((x, y, x + w, y + h, elem.attrib.get("data-id", "")))
        elif elem.tag.endswith("text"):
            tx = float(elem.attrib.get("x", "0"))
            ty = float(elem.attrib.get("y", "0"))
            fs = float(elem.attrib.get("font-size", "10"))
            txt = (elem.text or "").strip()
            if not (0.0 <= tx <= vb_w and 0.0 <= ty <= vb_h):
                raise AssertionError(f"HIL SVG <text> out of viewBox ({tx}, {ty}): {txt!r}")
            est_w = max(8.0, len(txt) * fs * 0.52)
            anchor = elem.attrib.get("text-anchor", "start")
            if anchor == "middle":
                x0, x1 = tx - est_w / 2.0, tx + est_w / 2.0
            elif anchor == "end":
                x0, x1 = tx - est_w, tx
            else:
                x0, x1 = tx, tx + est_w
            text_boxes.append((x0, ty - fs * 0.85, x1, ty + fs * 0.15, txt))
    for i in range(len(boxes)):
        ax0, ay0, ax1, ay1, aid = boxes[i]
        for j in range(i + 1, len(boxes)):
            bx0, by0, bx1, by1, bid = boxes[j]
            if ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0:
                raise AssertionError(f"Overlapping HIL SVG panels: {aid} vs {bid}")
    for i in range(len(text_boxes)):
        ax0, ay0, ax1, ay1, atxt = text_boxes[i]
        for j in range(i + 1, len(text_boxes)):
            bx0, by0, bx1, by1, btxt = text_boxes[j]
            if ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0:
                raise AssertionError(f"Overlapping HIL SVG text: {atxt!r} vs {btxt!r}")
    return len(boxes)


class TestSafetyHil(unittest.TestCase):
    def test_tracked_hil_report_and_timing_svgs_pass_all_scenarios(self) -> None:
        report = validate_tracked_hil_report(REPO_ROOT)
        self.assertEqual(report["schema"], SAFETY_HIL_SCHEMA)
        self.assertEqual(report["hardware_status"], "unmeasured")
        self.assertEqual(report["bench_measurements"], [])
        self.assertEqual(report["scenario_count"], 36)
        self.assertEqual(report["passed_count"], 36)
        self.assertEqual(report["overall_simulation_verdict"], "ALL_36_SIMULATED_PASS")
        self.assertEqual(tuple(s["scenario_id"] for s in report["scenarios"]), EXPECTED_HIL_SCENARIO_IDS)

        # Every HIL scenario must provide >= 8 waveform trace_samples for Godot HIL Console
        for sc in report["scenarios"]:
            self.assertGreaterEqual(
                len(sc.get("trace_samples", [])),
                8,
                f"{sc['scenario_id']}: expected >= 8 trace_samples for live waveform plotting",
            )

        d01_svg_path = REPO_ROOT / report["d01_timing_svg_path"]
        self.assertTrue(d01_svg_path.exists())
        d01_svg_txt = d01_svg_path.read_text(encoding="utf-8")
        self.assertEqual(_check_svg_no_overlap(d01_svg_txt), 3)
        self.assertEqual(d01_svg_txt, render_d01_hil_timing_svg(report))

        svg_path = REPO_ROOT / report["timing_svg_path"]
        self.assertTrue(svg_path.exists())
        svg_txt = svg_path.read_text(encoding="utf-8")
        panel_cnt = _check_svg_no_overlap(svg_txt)
        self.assertEqual(panel_cnt, 10)
        self.assertIn("HIL-25: E-Stop Released and Reset", svg_txt)
        self.assertIn("HIL-26: Walk Key Pulled", svg_txt)
        self.assertIn("HIL-28: Welded KCMD1 NC on E-Stop Reset", svg_txt)
        self.assertIn("HIL-29: Welded KCMD1 NC on Walk Key Pull", svg_txt)
        self.assertIn("HIL-31: Shorted KSAFE1 NC Status Wire", svg_txt)
        self.assertIn("HIL-32: Welded KCMD1 NC Detected via 33-34 NO EDM", svg_txt)
        self.assertEqual(svg_txt, render_hil_timing_svg(report))

        d03_svg_path = REPO_ROOT / report["d03_timing_svg_path"]
        self.assertTrue(d03_svg_path.exists())
        d03_svg_txt = d03_svg_path.read_text(encoding="utf-8")
        d03_panel_cnt = _check_svg_no_overlap(d03_svg_txt)
        self.assertEqual(d03_panel_cnt, 4)
        self.assertIn("HIL-27: E-Stop Released, Then Reset", d03_svg_txt)
        self.assertIn(">Command sticks on</text>", d03_svg_txt)
        self.assertEqual(d03_svg_txt, render_d03_hil_timing_svg(report))

        d04_svg_path = REPO_ROOT / report["d04_timing_svg_path"]
        self.assertTrue(d04_svg_path.exists())
        d04_svg_txt = d04_svg_path.read_text(encoding="utf-8")
        self.assertEqual(_check_svg_no_overlap(d04_svg_txt), 3)
        self.assertEqual(d04_svg_txt, render_d04_hil_timing_svg(report))
        # Review Important #4: HIL-16 panel must plot BOTH louver_deg (#22c55e) and co2_rise_ppm (#e879f9) polylines
        self.assertIn('data-channel="louver_deg"', d04_svg_txt)
        self.assertIn('data-channel="co2_rise_ppm"', d04_svg_txt)
        self.assertIn("85 deg Open", d04_svg_txt)
        self.assertGreaterEqual(d04_svg_txt.count("<polyline"), 4)

        d06_svg = (REPO_ROOT / report["d06_timing_svg_path"]).read_text(encoding="utf-8")
        self.assertEqual(_check_svg_no_overlap(d06_svg), 12)
        self.assertEqual(d06_svg, render_d06_hil_timing_svg(report))
        self.assertEqual(d06_svg.count('data-channel="shutter_pct"'), 2)
        self.assertIn("Closed in 134 ms", d06_svg)
        self.assertIn("Closed in 120 ms", d06_svg)
        self.assertIn("EDM latch in 50 ms", d06_svg)
        self.assertIn("SPR_BRK stop", d06_svg)
        self.assertIn("Status latch in 50 ms", d06_svg)
        self.assertIn("Walks at 120 ms (48 V)", d06_svg)

        # Review Important #2 & #4 + Wave 7A Minor #9: t=0 anchor, inclusive 14.0 ms STO drop, HIL-03 dual regimes, D03 HIL-09..11
        by_id = {s["scenario_id"]: s for s in report["scenarios"]}
        self.assertEqual(by_id["HIL-01"]["trace_samples"][0]["t_ms"], 0.0)
        self.assertEqual(by_id["HIL-06"]["trace_samples"][0]["t_ms"], 0.0)
        self.assertEqual(by_id["HIL-09"]["trace_samples"][0]["t_ms"], 0.0)
        self.assertEqual(by_id["HIL-01"]["measured_sim_metrics"]["sto_drop_time_ms"], 14.0)
        self.assertIn("14 ms KSAFE1 drop", svg_txt)
        mod_rep = copy.deepcopy(report)
        mod_rep["scenarios"][0]["measured_sim_metrics"]["sto_drop_time_ms"] = 19.0
        self.assertIn("19 ms KSAFE1 drop", render_hil_timing_svg(mod_rep))

        m3 = by_id["HIL-03"]["measured_sim_metrics"]
        self.assertIn("wash_index_stopping_distance_mm", m3)
        self.assertLessEqual(m3["wash_index_stopping_distance_mm"], 50.0)
        self.assertLessEqual(m3["trot_stopping_distance_mm"], 307.2)
        self.assertEqual(m3["dom_act_residual_v"], 0.0)

        # HIL-07 1 ms elastic loop verification + Wave 9A Minor #5: HIL-08 crisp 0.5 s drum close sample
        m7 = by_id["HIL-07"]["measured_sim_metrics"]
        self.assertEqual(m7["sim_duration_ms"], 150)
        self.assertLessEqual(m7["drum_rotation_deg"], 1.0)
        h08_05 = [s for s in by_id["HIL-08"]["trace_samples"] if abs(float(s["t_s"]) - 0.5) < 1e-6]
        self.assertEqual(len(h08_05), 1, "Wave 9A Minor #5: HIL-08 must include t_s=0.5 s drum_deg=0.0 sample")
        self.assertEqual(float(h08_05[0]["drum_deg"]), 0.0)

        # D03 HIL-09..11 verification
        m9 = by_id["HIL-09"]["measured_sim_metrics"]
        self.assertLessEqual(m9["sto_drop_time_ms"], 25.0)
        self.assertEqual(m9["post_drop_gate_power_w"], 0.0)
        self.assertEqual(m9["post_drop_mist_power_w"], 0.0)
        m10 = by_id["HIL-10"]["measured_sim_metrics"]
        self.assertLessEqual(m10["sto_drop_time_ms"], 25.0)
        self.assertGreaterEqual(m10.get("final_fold_angle_deg", 0.0), 87.5)
        self.assertGreaterEqual(m10["peak_fold_rate_deg_s"], 30.0)
        self.assertLessEqual(m10["peak_fold_rate_deg_s"], 45.0)
        self.assertEqual(m10["post_drop_mist_power_w"], 0.0)
        self.assertIn("fold_angle_deg", by_id["HIL-10"]["trace_samples"][-1])
        self.assertGreaterEqual(float(by_id["HIL-10"]["trace_samples"][-1]["fold_angle_deg"]), 87.5)
        m11 = by_id["HIL-11"]["measured_sim_metrics"]
        self.assertLessEqual(m11["thermal_cutoff_trip_c"], 40.0)
        self.assertEqual(m11["post_trip_mist_power_w"], 0.0)

        # D01 HIL-12..14 verification
        m12 = by_id["HIL-12"]["measured_sim_metrics"]
        # Important #5: HIL-13 deck speed must hold at 1.6 m/s before AC loss at t=20 ms (no pre-fault braking)
        h13_at_10 = next(s for s in by_id["HIL-13"]["trace_samples"] if abs(float(s["t_ms"]) - 10.0) < 0.1)
        h13_at_20 = next(s for s in by_id["HIL-13"]["trace_samples"] if abs(float(s["t_ms"]) - 20.0) < 0.1)
        self.assertEqual(float(h13_at_10["deck_mps"]), 1.6)
        self.assertGreaterEqual(float(h13_at_20["deck_mps"]), 1.59)
        self.assertGreaterEqual(float(by_id["HIL-13"]["measured_sim_metrics"]["mag_brake_coast_stop_s"]), 0.265)
        self.assertLessEqual(m12["sto_drop_time_ms"], 25.0)
        self.assertEqual(m12["post_drop_gate_power_w"], 0.0)
        self.assertEqual(m12["post_drop_wash_power_w"], 0.0)
        m13 = by_id["HIL-13"]["measured_sim_metrics"]
        self.assertLessEqual(m13["drum_return_time_s"], 0.50)
        self.assertEqual(m13["final_deck_speed_mps"], 0.0)
        self.assertEqual(m13["dom_act_residual_v"], 0.0)
        m14 = by_id["HIL-14"]["measured_sim_metrics"]
        self.assertLessEqual(m14["thermal_cutoff_trip_c"], 40.0)
        self.assertEqual(m14["post_trip_wash_power_w"], 0.0)

        # D04 HIL-15..17 verification (Review Focus #3: OCC1, LOUV1 fail-open + stack vent + pre-fault deck hold, TFUSE1)
        m15 = by_id["HIL-15"]["measured_sim_metrics"]
        self.assertLessEqual(m15["sto_drop_time_ms"], 25.0)
        self.assertEqual(m15["post_drop_gate_power_w"], 0.0)
        self.assertEqual(m15["post_drop_wash_power_w"], 0.0)
        m16 = by_id["HIL-16"]["measured_sim_metrics"]
        self.assertLessEqual(m16["louver_open_time_s"], 0.40)
        self.assertGreaterEqual(m16["final_louver_deg"], 84.5)
        self.assertLessEqual(m16["drum_return_time_s"], 0.50)
        self.assertLess(m16["peak_co2_rise_ppm"], 250.0)
        self.assertLess(m16["peak_temp_rise_c"], 2.5)
        self.assertEqual(m16["dom_act_residual_v"], 0.0)
        h16_t0 = by_id["HIL-16"]["trace_samples"][0]
        self.assertEqual(float(h16_t0["louver_deg"]), 10.0)
        self.assertGreaterEqual(float(by_id["HIL-16"]["trace_samples"][-1]["louver_deg"]), 84.5)
        m17 = by_id["HIL-17"]["measured_sim_metrics"]
        self.assertLessEqual(m17["thermal_cutoff_trip_c"], 40.0)
        self.assertEqual(m17["post_trip_wash_power_w"], 0.0)

        # E-stop and walk key runs with a command stuck on. All recover once it goes off.
        for sid in ("HIL-25", "HIL-27"):
            self.assertEqual(by_id[sid]["measured_sim_metrics"],
                             {"sto_drop_time_ms": 14.0, "max_dom_act_v_after_release": 0.0,
                              "max_dom_act_v_after_reset": 0.0, "recovers_when_command_off": True})
        m26 = by_id["HIL-26"]["measured_sim_metrics"]
        self.assertEqual(m26["sto_drop_time_ms"], 14.0)
        self.assertLessEqual(m26["walk_key_stopping_distance_mm"], 307.2)
        self.assertEqual((m26["max_belt_v_while_command_stuck"], m26["max_belt_speed_after_stop_mps"]), (0.0, 0.0))
        self.assertTrue(m26["recovers_when_command_off"])
        # Wave 31: single welded KCMD1 NC contact on D02 E-stop reset (HIL-28), D02 walk key (HIL-29) & D06 pull cord (HIL-30)
        self.assertEqual(by_id["HIL-28"]["measured_sim_metrics"],
                         {"sto_drop_time_ms": 14.0, "max_dom_act_v_after_release": 0.0,
                          "max_dom_act_v_after_reset": 0.0, "recovers_when_command_off": True,
                          "kcmd1_welded_closed": True})
        m29 = by_id["HIL-29"]["measured_sim_metrics"]
        self.assertEqual(m29["sto_drop_time_ms"], 14.0)
        self.assertLessEqual(m29["walk_key_stopping_distance_mm"], 307.2)
        self.assertEqual((m29["max_belt_v_while_command_stuck"], m29["max_belt_speed_after_stop_mps"]), (0.0, 0.0))
        self.assertTrue(m29["recovers_when_command_off"])
        self.assertTrue(m29["kcmd1_welded_closed"])
        m30 = by_id["HIL-30"]["measured_sim_metrics"]
        self.assertEqual((m30["sto_drop_time_ms"], m30["stuck_command_max_conv_v"], m30["new_command_conv_v"]), (14, 0, 48))
        self.assertTrue(m30["kcmd1_welded_closed"])
        # Wave 32: paired status-wire short (HIL-31) and runtime KCMD1 EDM weld detection (HIL-32 D02, HIL-33 D06)
        m31 = by_id["HIL-31"]["measured_sim_metrics"]
        self.assertGreater(m31["control_wash_power_w"], 0.0)
        self.assertEqual(m31["fault_latch_elapsed_ms"], 50.0)
        self.assertTrue(m31["led1_fault_latched"])
        self.assertEqual((m31["blocked_wash_power_w"], m31["post_clear_wash_power_w"]), (0.0, 0.0))
        m32 = by_id["HIL-32"]["measured_sim_metrics"]
        self.assertTrue(m32["kcmd1_welded_closed"])
        self.assertTrue(m32["control_wash_completed_without_fault"])
        self.assertEqual((m32["kcmd2_edm_close_ms"], m32["edm_latch_elapsed_ms"]), (10.0, 50.0))
        self.assertTrue(m32["led1_fault_latched"])
        self.assertEqual(m32["post_latch_actuator_power_w"], 0.0)
        m33 = by_id["HIL-33"]["measured_sim_metrics"]
        self.assertTrue(m33["kcmd1_welded_closed"])
        self.assertEqual((m33["kcmd2_edm_close_ms"], m33["edm_latch_elapsed_ms"], m33["post_latch_conv_v"]), (10, 50, 0))
        self.assertTrue(m33["retry_blocked"])
        # Wave 33: D06 16 N*m SPR_BRK stop (HIL-34), paired status-wire short (HIL-35), and DIAL1 zero-start guard (HIL-36)
        m34 = by_id["HIL-34"]["measured_sim_metrics"]
        self.assertEqual((m34["sto_drop_time_ms"], m34["brake_grip_elapsed_ms"], m34["belt_stopped_at_ms"]), (14, 31, 261))
        self.assertAlmostEqual(m34["trot_stopping_distance_mm"], 293.18, delta=0.5)
        self.assertAlmostEqual(m34["wash_index_stopping_distance_mm"], 28.55, delta=0.5)
        self.assertLessEqual(m34["wash_index_stopping_distance_mm"], 50.0)
        self.assertTrue(m34["brake_out_stuck_on"])
        self.assertEqual((m34["final_belt_speed_mps"], m34["post_drop_brake_v"]), (0.0, 0))
        m35 = by_id["HIL-35"]["measured_sim_metrics"]
        self.assertEqual((m35["control_mac_v"], m35["fault_latch_elapsed_ms"], m35["blocked_mac_v"], m35["post_clear_mac_v"]), (24, 50, 0, 0))
        self.assertTrue(m35["led1_fault_latched"])
        m36 = by_id["HIL-36"]["measured_sim_metrics"]
        self.assertEqual((m36["kwalk1_closed_ms"], m36["max_conv_v_before_zero"], m36["dial_zeroed_at_ms"], m36["walk_started_at_ms"], m36["post_zero_conv_v"]), (21, 0, 80, 120, 48))

    def test_series_kcmd1_and_kcmd2_survive_any_single_weld_across_all_plants(self) -> None:
        plants = ((D01PlantSim, "mcu_force_wash_cmd"), (D02PlantSim, "mcu_force_wash_cmd"),
                  (D03PlantSim, "mcu_force_mist_cmd"), (D04PlantSim, "mcu_force_wash_cmd"))
        for plant_type, cmd in plants:
            for weld in ({"kcmd1_welded_closed": True}, {"kcmd2_welded_closed": True}):
                with self.subTest(plant=plant_type.__name__, weld=weld):
                    plant = plant_type(**{cmd: True}, **weld)
                    self.run_plant(plant, 20, dog_mass_kg=5.0)
                    # Single welded KCMD1 or KCMD2 still blocks restart while command stays on.
                    self.assertEqual(self.run_plant(plant, 2500, dog_mass_kg=0.0), 0.0)
                    # Recovers immediately once the stuck command goes off.
                    self.assertEqual(self.run_plant(plant, 1, **{cmd: False}), 24.0)
            # Negative control: welding BOTH KCMD1 and KCMD2 defeats start blocking (proves both participate).
            both = plant_type(**{cmd: True}, kcmd1_welded_closed=True, kcmd2_welded_closed=True)
            self.run_plant(both, 20, dog_mass_kg=5.0)
            self.assertEqual(self.run_plant(both, RESTART_DWELL_MS + 5, dog_mass_kg=0.0), 24.0)
        # D02 walk mode with single KCMD1 or KCMD2 weld vs double weld
        for weld in ({"kcmd1_welded_closed": True}, {"kcmd2_welded_closed": True}):
            p = D02PlantSim.walking(**weld)
            self.run_plant(p, 20, walk_key_in=False)
            self.assertEqual(self.run_plant(p, 500, walk_key_in=True), 0.0)
            self.assertEqual(self.run_plant(p, 1, mcu_force_belt_cmd=False), 24.0)
        both_walk = D02PlantSim.walking(kcmd1_welded_closed=True, kcmd2_welded_closed=True)
        self.run_plant(both_walk, 20, walk_key_in=False)
        self.assertEqual(self.run_plant(both_walk, 2, walk_key_in=True), 24.0)

    def run_plant(self, plant, ms, **inputs):
        """Hold these inputs for `ms` ticks and return the highest actuator rail voltage seen."""
        for name, value in inputs.items():
            self.assertTrue(hasattr(plant, name), name)
            setattr(plant, name, value)
        peak_v = 0.0
        for _ in range(ms):
            plant.step_1ms()
            peak_v = max(peak_v, plant.dom_act_voltage_v, getattr(plant, "belt_voltage_v", 0.0))
        return peak_v

    def test_no_plant_restarts_on_a_live_command_or_an_unreset_estop(self) -> None:
        # Any one command stuck on has to hold KSAFE1 open.
        plants = ((D01PlantSim, "gate wash"), (D02PlantSim, "belt scraper wash"), (D03PlantSim, "gate mist"), (D04PlantSim, "gate wash"))
        for plant_type, command in ((plant_type, f"mcu_force_{load}_cmd") for plant_type, loads in plants for load in loads.split()):
            estop = "port1_tripped" if plant_type is D04PlantSim else "paw1_tripped"
            with self.subTest(plant=plant_type.__name__, command=command):
                plant = plant_type(**{command: True})
                self.assertEqual(self.run_plant(plant, 5), 24.0)
                self.run_plant(plant, 20, dog_mass_kg=5.0)
                # The dog leaves with the command stuck on. Time alone must not restart it.
                self.assertEqual(self.run_plant(plant, 5000, dog_mass_kg=0.0), 0.0)
                self.assertEqual(self.run_plant(plant, 1, **{command: False}), 24.0)

                self.run_plant(plant, 20, **{estop: True})
                # Released with the command off, for five times the hold, and then with RST1 held down.
                self.assertEqual(self.run_plant(plant, 5000, **{estop: False}), 0.0)
                self.assertEqual(self.run_plant(plant, 5000, rst1_pressed=True), 0.0)
                self.assertFalse(plant.kest1.closed)
                # Letting RST1 go starts the KSAFE1 hold, not a load.
                self.assertEqual(self.run_plant(plant, RESTART_DWELL_MS - 1, rst1_pressed=False), 0.0)
                self.assertTrue(plant.kest1.closed)
                self.assertEqual(self.run_plant(plant, 1), 24.0)

                # A press while the E-stop is still open does not count once it is released.
                self.run_plant(plant, 20, **{estop: True})
                self.run_plant(plant, 20, rst1_pressed=True)
                self.run_plant(plant, 20, rst1_pressed=False)
                self.assertEqual(self.run_plant(plant, 5000, **{estop: False}), 0.0)

                # The same after a power cut, which nobody reset either.
                plant = plant_type()
                self.run_plant(plant, 10, ac_mains_ok=False)
                self.assertEqual(self.run_plant(plant, 5000, ac_mains_ok=True), 0.0)

    def test_hil_27_shows_a_relay_that_closes_without_its_reset(self) -> None:
        """HIL-25 keeps its command on, so KCMD1 hides a KEST1 that closes as the E-stop is released."""
        thresholds = _load_hil_thresholds(REPO_ROOT)
        relay_step = SafetyRelay.step

        def restarts_by_itself(this: SafetyRelay, *channels: bool, **inputs: bool) -> None:
            relay_step(this, *channels, **{**inputs, "start": True} if this.start_delay_ms == 0 else inputs)

        def ignores_commands(this: SafetyRelay, *channels: bool, **inputs: bool) -> None:
            relay_step(this, *channels, **{**inputs, "start": True} if this.start_delay_ms else inputs)

        for step, hil_25_v, hil_27_v in (
            (relay_step, (0.0, 0.0), (0.0, 0.0)), (restarts_by_itself, (0.0, 0.0), (24.0, 24.0)), (ignores_commands, (0.0, 24.0), (0.0, 24.0)),
        ):
            for run, volts in ((_run_hil_25_estop_release, hil_25_v), (_run_hil_27_d03_estop_release, hil_27_v)):
                with self.subTest(run=run.__name__, step=step.__name__), patch.object(SafetyRelay, "step", step):
                    result = run(thresholds)
                    metrics = result["measured_sim_metrics"]
                    self.assertEqual((metrics["max_dom_act_v_after_release"], metrics["max_dom_act_v_after_reset"]), volts)
                    self.assertEqual(result["passed"], volts == (0.0, 0.0))

    def test_a_timing_graph_never_cuts_off_its_run(self) -> None:
        report = copy.deepcopy(loads_strict_json(REPO_ROOT / "machines" / "safety-hil-report.json"))
        fold = next(s for s in report["scenarios"] if s["scenario_id"] == "HIL-10")
        fold["trace_samples"][-1]["t_s"] = 12.5
        with self.assertRaisesRegex(ValueError, "HIL-10 runs past the 12"):
            render_d03_hil_timing_svg(report)

    def test_d02_belt_keeps_its_speed_until_the_brake_grips(self) -> None:
        for speed, decel, plant in ((0.45, 8.485, D02PlantSim(mcu_force_belt_cmd=True)), (1.8, 7.85, D02PlantSim.walking())):
            with self.subTest(speed=speed):
                self.run_plant(plant, 1000)
                self.assertEqual(plant.belt_speed_mps, speed)
                self.run_plant(plant, 14, paw1_tripped=True)
                self.assertEqual((plant.belt_voltage_v, plant.belt_speed_mps), (0.0, speed))
                travel = plant.belt_travel_mm
                self.run_plant(plant, BRAKE_GRIP_MS - 1)
                self.assertEqual(plant.belt_speed_mps, speed)
                self.assertAlmostEqual(plant.belt_travel_mm - travel, 30 * speed, places=6)
                self.run_plant(plant, 1)
                self.assertAlmostEqual(plant.belt_speed_mps, speed - decel / 1000.0)
        # Turning the belt command off takes the brake's power too, although KSAFE1 stays closed.
        plant = D02PlantSim(mcu_force_belt_cmd=True)
        self.run_plant(plant, 1000)
        self.assertEqual(self.run_plant(plant, BRAKE_GRIP_MS, mcu_force_belt_cmd=False), 24.0)
        self.assertEqual(plant.belt_speed_mps, 0.45)
        self.run_plant(plant, 54)
        self.assertEqual(plant.belt_speed_mps, 0.0)

    def test_d02_walk_key_picks_the_belt_or_the_wash(self) -> None:
        plant = D02PlantSim.walking(mcu_force_wash_cmd=True, mcu_force_scraper_cmd=True)
        self.run_plant(plant, 100)
        # A trotting dog: the belt has power, while a stuck wash command reaches nothing.
        self.assertEqual((plant.belt_voltage_v, plant.dom_act_voltage_v), (24.0, 0.0))
        self.assertEqual((plant.wash_power_w, plant.scraper_power_w), (0.0, 0.0))
        self.assertEqual(plant.belt_speed_mps, 1.8)

        # The dog stepping off does not stop the belt. Pulling the key does.
        self.run_plant(plant, 100, dog_mass_kg=0.0)
        self.assertEqual(plant.belt_speed_mps, 1.8)
        self.run_plant(plant, 14, walk_key_in=False)
        self.assertEqual(plant.belt_voltage_v, 0.0)
        self.run_plant(plant, 400)
        self.assertEqual(plant.belt_speed_mps, 0.0)
        # The deck is clear, so KSAFE1 could feed the belt next. The live commands hold it open.
        self.assertEqual(self.run_plant(plant, 5000), 0.0)
        self.assertEqual(self.run_plant(plant, 5000, walk_key_in=True), 0.0)
        self.assertEqual(plant.belt_speed_mps, 0.0)

        # With the commands off, the relay that matches the key closes and the other stays open.
        self.run_plant(plant, 1, mcu_force_belt_cmd=False, mcu_force_wash_cmd=False, mcu_force_scraper_cmd=False)
        self.assertEqual((plant.kwalk1.closed, plant.ksafe1.closed), (True, False))
        self.run_plant(plant, 14 + RESTART_DWELL_MS, walk_key_in=False)
        self.assertEqual((plant.kwalk1.closed, plant.ksafe1.closed), (False, True))

        # The E-stop cuts the belt in walk mode too, and it needs RST1 like any other load.
        plant = D02PlantSim.walking()
        self.run_plant(plant, 14, paw1_tripped=True)
        self.assertEqual(plant.belt_voltage_v, 0.0)
        self.assertEqual(self.run_plant(plant, 5000, paw1_tripped=False, mcu_force_belt_cmd=False), 0.0)

    def test_d04_plant_enforces_occ1_louver_stack_vent_and_tfuse1_control(self) -> None:
        nom = D04PlantSim(mcu_force_wash_cmd=True, heater_mosfet_shorted=False, mcu_thermistor_frozen=False)
        for _ in range(8000):
            nom.step_1ms()
        self.assertTrue(nom.tfuse1_closed)
        self.assertLessEqual(nom.wash_heater_temp_c, 36.5)

        ac_loss = D04PlantSim(drum_angle_deg=90.0, deck_speed_mps=1.6, deck_driven=True, mcu_force_gate_cmd=True)
        for _ in range(19):
            ac_loss.step_1ms()
        self.assertEqual(ac_loss.deck_speed_mps, 1.6)
        ac_loss.ac_mains_ok = False
        ac_loss.deck_driven = False
        for _ in range(500):
            ac_loss.step_1ms()
        self.assertFalse(ac_loss.ksafe1.closed)
        self.assertEqual(ac_loss.dom_act_voltage_v, 0.0)
        self.assertGreaterEqual(ac_loss.louver_angle_deg, 84.5)
        self.assertEqual(ac_loss.drum_angle_deg, 0.0)
        self.assertEqual(ac_loss.deck_speed_mps, 0.0)

    def test_d01_plant_enforces_occ1_spring_drum_mag_brake_and_tfuse1_control(self) -> None:
        nom = D01PlantSim(mcu_force_wash_cmd=True, heater_mosfet_shorted=False, mcu_thermistor_frozen=False)
        for _ in range(8000):
            nom.step_1ms()
        self.assertTrue(nom.tfuse1_closed)
        self.assertLessEqual(nom.wash_heater_temp_c, 36.5)

        ac_loss = D01PlantSim(drum_angle_deg=90.0, deck_speed_mps=1.6, mcu_force_gate_cmd=True)
        ac_loss.ac_mains_ok = False
        for _ in range(500):
            ac_loss.step_1ms()
        self.assertFalse(ac_loss.ksafe1.closed)
        self.assertEqual(ac_loss.dom_act_voltage_v, 0.0)
        self.assertEqual(ac_loss.drum_angle_deg, 0.0)
        self.assertEqual(ac_loss.deck_speed_mps, 0.0)

    def test_d03_plant_enforces_occ1_stow1_damped_fold_and_tfuse1_control(self) -> None:
        # Healthy MCU thermistor regulates MIST_V heater <= 36.5 C without tripping TFUSE1
        nom = D03PlantSim(mcu_force_mist_cmd=True, heater_mosfet_shorted=False, mcu_thermistor_frozen=False)
        for _ in range(8000):
            nom.step_1ms()
        self.assertTrue(nom.tfuse1_closed)
        self.assertLessEqual(nom.mist_heater_temp_c, 36.5)

        # STOW1 open drops DOM-ACT to 0 V within <= 25 ms and limits damped fold rate <= 45 deg/s
        fold = D03PlantSim(mcu_force_mist_cmd=True, mcu_force_gate_cmd=True)
        fold.deck_unlatched = True
        peak_rate = 0.0
        for _ in range(12000):
            st = fold.step_1ms()
            peak_rate = max(peak_rate, float(st["fold_rate_deg_s"]))
        self.assertFalse(fold.ksafe1.closed)
        self.assertEqual(fold.dom_act_voltage_v, 0.0)
        self.assertEqual(fold.mist_power_w, 0.0)
        self.assertEqual(fold.gate_power_w, 0.0)
        self.assertEqual(fold.fold_angle_deg, fold_deck.FULL_FOLD_DEG)
        self.assertAlmostEqual(peak_rate, fold_deck.free_fold()[1], delta=0.1)
        self.assertLessEqual(peak_rate, 45.0)

        # A reset with the deck up closes KEST1 and nothing else. The rail returns a full hold after the deck locks down.
        plant = D03PlantSim()
        self.run_plant(plant, 20, paw1_tripped=True, deck_unlatched=True)
        self.run_plant(plant, 20, paw1_tripped=False, rst1_pressed=True)
        self.assertEqual(self.run_plant(plant, 5000, rst1_pressed=False), 0.0)
        self.assertEqual((plant.kest1.closed, plant.ksafe1.closed), (True, False))
        self.assertEqual(self.run_plant(plant, RESTART_DWELL_MS - 1, deck_unlatched=False), 0.0)
        self.assertEqual(self.run_plant(plant, 1), 24.0)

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
        plant.mcu_force_wash_cmd = plant.mcu_force_scraper_cmd = plant.mcu_force_belt_cmd = True
        for _ in range(40):
            plant.step_1ms()
        self.assertFalse(plant.ksafe1.closed)
        self.assertEqual(plant.dom_act_voltage_v, 0.0)
        self.assertEqual(plant.wash_power_w, 0.0)
        self.assertEqual(plant.scraper_power_w, 0.0)

        # Prove single-channel welded OCC1 Ch1 mismatch latches cross-fault lockout even after dog exits
        plant2 = D02PlantSim()
        plant2.occ1_ch1_welded_closed = True
        plant2.dog_mass_kg = 5.0
        for _ in range(30):
            plant2.step_1ms()
        self.assertTrue(plant2.ksafe1.cross_fault_latched)
        self.assertEqual(plant2.dom_act_voltage_v, 0.0)
        # Even after dog leaves and MCU demands start, restart remains locked out
        plant2.dog_mass_kg = 0.0
        plant2.mcu_force_wash_cmd = True
        for _ in range(30):
            plant2.step_1ms()
        self.assertFalse(plant2.ksafe1.closed)
        self.assertEqual(plant2.dom_act_voltage_v, 0.0)

    def test_hil_validator_fails_closed_on_tamper(self) -> None:
        from dog_machines.d06_hil import run_d06_scenarios
        from dog_machines.safety_hil import _load_hil_thresholds

        base = run_all_hil_scenarios(REPO_ROOT)
        thresholds = _load_hil_thresholds(REPO_ROOT)
        d06_scenarios = run_d06_scenarios(REPO_ROOT)

        for mutate in (
            lambda d: d["status_boundary"].__setitem__("physical_operation_authorized", True),
            lambda d: d.__setitem__("hardware_status", "measured"),
            lambda d: d.__setitem__("bench_measurements", [{"id": "fake"}]),
            lambda d: d.__setitem__("all_scenarios_passed", False),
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
            # D06 rejects inconsistent metrics, links and playback values even with a PASS flag.
            lambda d: d["scenarios"][17]["measured_sim_metrics"].__setitem__("sto_drop_time_ms", 26),
            lambda d: d["scenarios"][18]["trace_samples"][-1].__setitem__("conv_v", False),
            lambda d: d["scenarios"][19]["trace_samples"][-1].__setitem__("shutter_pct", 100),
            lambda d: d["scenarios"][20]["measured_sim_metrics"].__setitem__("thermal_cutoff_trip_c", 42.0),
            lambda d: d["scenarios"][21]["trace_samples"].pop(1),
            lambda d: d["scenarios"][21].__setitem__("fmea_ref", "FMEA-D06-01"),
            lambda d: d["scenarios"][22]["measured_sim_metrics"].__setitem__("stuck_command_max_conv_v", 48),
            lambda d: d["scenarios"][22]["measured_sim_metrics"].__setitem__("new_command_conv_v", 0),
            lambda d: d["scenarios"][23]["trace_samples"][-1].__setitem__("conv_v", 48),
            # D02 and D03 E-stop runs, then the walk key runs & HIL-28..30 welded-KCMD1 runs:
            *(
                lambda d, run=run, key=key, value=value: d["scenarios"][run]["measured_sim_metrics"].__setitem__(key, value)
                for run in (24, 26, 27)
                for key, value in (
                    ("sto_drop_time_ms", 26.0), ("max_dom_act_v_after_release", 24.0),
                    ("max_dom_act_v_after_reset", 24.0), ("recovers_when_command_off", False),
                )
            ),
            lambda d: d["scenarios"][26].__setitem__("machine_id", "d02"),
            lambda d: d["scenarios"][27]["measured_sim_metrics"].__setitem__("kcmd1_welded_closed", False),
            *(
                lambda d, run=run, key=key, value=value: d["scenarios"][run]["measured_sim_metrics"].__setitem__(key, value)
                for run in (25, 28)
                for key, value in (
                    ("sto_drop_time_ms", 26.0), ("walk_key_stopping_distance_mm", 307.3),
                    ("max_belt_v_while_command_stuck", 24.0), ("max_belt_speed_after_stop_mps", 0.45),
                    ("recovers_when_command_off", False),
                )
            ),
            lambda d: d["scenarios"][28]["measured_sim_metrics"].__setitem__("kcmd1_welded_closed", False),
            lambda d: d["scenarios"][29]["measured_sim_metrics"].__setitem__("stuck_command_max_conv_v", 48),
            # Wave 32 HIL-31..33 fail-closed tamper checks:
            lambda d: d["scenarios"][30]["measured_sim_metrics"].__setitem__("control_wash_power_w", 0.0),
            lambda d: d["scenarios"][30]["measured_sim_metrics"].__setitem__("fault_latch_elapsed_ms", 60.0),
            lambda d: d["scenarios"][30]["measured_sim_metrics"].__setitem__("led1_fault_latched", False),
            lambda d: d["scenarios"][30]["measured_sim_metrics"].__setitem__("blocked_wash_power_w", 52.0),
            lambda d: d["scenarios"][30]["measured_sim_metrics"].__setitem__("post_clear_wash_power_w", 52.0),
            lambda d: d["scenarios"][31]["measured_sim_metrics"].__setitem__("kcmd1_welded_closed", False),
            lambda d: d["scenarios"][31]["measured_sim_metrics"].__setitem__("control_wash_completed_without_fault", False),
            lambda d: d["scenarios"][31]["measured_sim_metrics"].__setitem__("kcmd2_edm_close_ms", 55.0),
            lambda d: d["scenarios"][31]["measured_sim_metrics"].__setitem__("edm_latch_elapsed_ms", 60.0),
            lambda d: d["scenarios"][31]["measured_sim_metrics"].__setitem__("led1_fault_latched", False),
            lambda d: d["scenarios"][31]["measured_sim_metrics"].__setitem__("post_latch_actuator_power_w", 52.0),
            lambda d: d["scenarios"][32]["measured_sim_metrics"].__setitem__("post_latch_conv_v", 48),
            lambda d: d["scenarios"][32]["measured_sim_metrics"].__setitem__("retry_blocked", False),
            # Wave 33 HIL-34..36 fail-closed tamper checks:
            lambda d: d["scenarios"][33]["measured_sim_metrics"].__setitem__("trot_stopping_distance_mm", 360.0),
            lambda d: d["scenarios"][33]["measured_sim_metrics"].__setitem__("wash_index_stopping_distance_mm", 55.0),
            lambda d: d["scenarios"][33]["measured_sim_metrics"].__setitem__("post_drop_brake_v", 24),
            lambda d: d["scenarios"][34]["measured_sim_metrics"].__setitem__("fault_latch_elapsed_ms", 60),
            lambda d: d["scenarios"][34]["measured_sim_metrics"].__setitem__("post_clear_mac_v", 24),
            lambda d: d["scenarios"][35]["measured_sim_metrics"].__setitem__("max_conv_v_before_zero", 48),
            lambda d: d["scenarios"][35]["measured_sim_metrics"].__setitem__("post_zero_conv_v", 0),
            # D03 HIL-09..11 tamper checks:
            lambda d: d["scenarios"][8]["measured_sim_metrics"].__setitem__("sto_drop_time_ms", 42.0),
            lambda d: d["scenarios"][9]["measured_sim_metrics"].__setitem__("peak_fold_rate_deg_s", 75.0),
            lambda d: d["scenarios"][10]["measured_sim_metrics"].__setitem__("thermal_cutoff_trip_c", 48.0),
            # D01 HIL-12..14 tamper checks:
            lambda d: d["scenarios"][11]["measured_sim_metrics"].__setitem__("sto_drop_time_ms", 40.0),
            lambda d: d["scenarios"][12]["measured_sim_metrics"].__setitem__("drum_return_time_s", 1.2),
            lambda d: d["scenarios"][13]["measured_sim_metrics"].__setitem__("thermal_cutoff_trip_c", 49.0),
            # Review Important #7: D04 HIL-15..17 fail-closed tamper checks:
            lambda d: d["scenarios"][14]["measured_sim_metrics"].__setitem__("sto_drop_time_ms", 35.0),
            lambda d: d["scenarios"][15]["measured_sim_metrics"].__setitem__("louver_open_time_s", 0.55),
            lambda d: d["scenarios"][15]["measured_sim_metrics"].__setitem__("final_louver_deg", 60.0),
            lambda d: d["scenarios"][15]["measured_sim_metrics"].__setitem__("peak_co2_rise_ppm", 265.0),
            lambda d: d["scenarios"][15]["measured_sim_metrics"].__setitem__("peak_temp_rise_c", 2.8),
            lambda d: d["scenarios"][16]["measured_sim_metrics"].__setitem__("thermal_cutoff_trip_c", 44.0),
            # Residential playback marker invariant check inside validate_hil_report
            lambda d: d["scenarios"][0].__setitem__("trace_samples", [{"t_ms": 0.0, "dom_act_v": 24.0}]),
        ):
            bad = copy.deepcopy(base)
            mutate(bad)
            with self.assertRaises(SchemaValidationError):
                validate_hil_report(bad, REPO_ROOT, thresholds=thresholds, d06_scenarios=d06_scenarios)

    def test_svg_step_polyline_and_exact_1ms_switching_edges(self) -> None:
        # 1. _svg_polyline_points emits vertical-hold staircase corner when step=True and straight diagonal when step=False
        samples = [{"t": 0.0, "v": 24.0}, {"t": 10.0, "v": 0.0}]
        pts_step = _svg_polyline_points(samples, "t", 10.0, "v", 0.0, 24.0, 0.0, 0.0, 100.0, 100.0, step=True)
        pts_lin = _svg_polyline_points(samples, "t", 10.0, "v", 0.0, 24.0, 0.0, 0.0, 100.0, 100.0, step=False)
        self.assertEqual(pts_step, ["0.0,0.0", "100.0,0.0", "100.0,100.0"])
        self.assertEqual(pts_lin, ["0.0,0.0", "100.0,100.0"])

        # 2. All 27 scenarios have strictly increasing timestamps (zero duplicate t_ms / t_s samples)
        report = run_all_hil_scenarios(REPO_ROOT)
        by_id = {s["scenario_id"]: s for s in report["scenarios"]}
        for sid, sc in by_id.items():
            samps = sc["trace_samples"]
            xk = "t_s" if "t_s" in samps[0] else "t_ms"
            ts = [float(s[xk]) for s in samps]
            self.assertEqual(ts[0], 0.0, f"{sid}: first sample must anchor at 0.0")
            for a, b in zip(ts, ts[1:]):
                self.assertLess(a, b, f"{sid}: duplicate or non-monotonic {xk} ({a} >= {b})")

        # 3. Exact 1 ms pre-edge & post-edge bracketing across switched residential scenarios
        expected_edges = [
            ("HIL-01", "t_ms", "dom_act_v", 32.0, 24.0, 33.0, 0.0),
            ("HIL-02", "t_ms", "dom_act_v", 32.0, 24.0, 33.0, 0.0),
            ("HIL-04", "t_s", "wash_w", 5.808, 152.0, 5.809, 0.0),
            ("HIL-06", "t_ms", "cross_fault", 20.0, 0.0, 21.0, 1.0),
            ("HIL-06", "t_ms", "dom_act_v", 32.0, 24.0, 33.0, 0.0),
            ("HIL-09", "t_ms", "dom_act_v", 32.0, 24.0, 33.0, 0.0),
            ("HIL-10", "t_s", "dom_act_v", 0.032, 24.0, 0.033, 0.0),
            ("HIL-11", "t_s", "mist_w", 6.738, 115.0, 6.739, 0.0),
            ("HIL-12", "t_ms", "dom_act_v", 32.0, 24.0, 33.0, 0.0),
            ("HIL-13", "t_ms", "dom_act_v", 22.0, 12.0, 23.0, 0.0),
            ("HIL-14", "t_s", "wash_w", 5.404, 155.0, 5.405, 0.0),
            ("HIL-17", "t_s", "wash_w", 5.194, 171.0, 5.195, 0.0),
            ("HIL-25", "t_ms", "dom_act_v", 32.0, 24.0, 33.0, 0.0),
            ("HIL-25", "t_ms", "rst1", 1499.0, 1.0, 1500.0, 0.0),
            ("HIL-25", "t_ms", "dom_act_v", 2699.0, 0.0, 2700.0, 24.0),
            ("HIL-26", "t_ms", "belt_v", 32.0, 24.0, 33.0, 0.0),
            ("HIL-26", "t_ms", "walk_key", 1399.0, 0.0, 1400.0, 1.0),
            ("HIL-26", "t_ms", "belt_v", 1699.0, 0.0, 1700.0, 24.0),
            ("HIL-27", "t_ms", "dom_act_v", 32.0, 24.0, 33.0, 0.0),
            ("HIL-27", "t_ms", "command", 1449.0, 0.0, 1450.0, 1.0),
            ("HIL-27", "t_ms", "rst1", 1499.0, 1.0, 1500.0, 0.0),
            ("HIL-27", "t_ms", "dom_act_v", 2699.0, 0.0, 2700.0, 24.0),
            ("HIL-28", "t_ms", "dom_act_v", 32.0, 24.0, 33.0, 0.0),
            ("HIL-28", "t_ms", "rst1", 1499.0, 1.0, 1500.0, 0.0),
            ("HIL-28", "t_ms", "dom_act_v", 2699.0, 0.0, 2700.0, 24.0),
            ("HIL-29", "t_ms", "belt_v", 32.0, 24.0, 33.0, 0.0),
            ("HIL-29", "t_ms", "walk_key", 1399.0, 0.0, 1400.0, 1.0),
            ("HIL-29", "t_ms", "belt_v", 1699.0, 0.0, 1700.0, 24.0),
            ("HIL-31", "t_ms", "status_short", 19.0, 0.0, 20.0, 1.0),
            ("HIL-31", "t_ms", "led1_on", 68.0, 0.0, 69.0, 1.0),
            ("HIL-31", "t_ms", "status_short", 119.0, 1.0, 120.0, 0.0),
            ("HIL-32", "t_ms", "command", 19.0, 0.0, 20.0, 1.0),
            ("HIL-32", "t_ms", "kcmd2_edm", 29.0, 0.0, 30.0, 1.0),
            ("HIL-32", "t_ms", "led1_on", 69.0, 0.0, 70.0, 1.0),
            ("HIL-32", "t_ms", "command", 69.0, 1.0, 70.0, 0.0),
            ("HIL-32", "t_ms", "kcmd2_edm", 79.0, 1.0, 80.0, 0.0),
        ]
        for sid, xk, yk, t_pre, v_pre, t_post, v_post in expected_edges:
            with self.subTest(edge=f"{sid}:{yk}"):
                by_t = {float(s[xk]): float(s[yk]) for s in by_id[sid]["trace_samples"]}
                self.assertIn(t_pre, by_t, f"{sid}: missing pre-edge sample {xk}={t_pre}")
                self.assertIn(t_post, by_t, f"{sid}: missing post-edge sample {xk}={t_post}")
                self.assertEqual(by_t[t_pre], v_pre)
                self.assertEqual(by_t[t_post], v_post)

        # 4. HIL-06 cross_fault channel has headroom (max_val == 1.1) so 1.0 line clears top plot border
        cf_ch = next(c for c in residential_console_meta()["HIL-06"]["trace_channels"] if c["key"] == "cross_fault")
        self.assertEqual(cf_ch["max_val"], 1.1)


if __name__ == "__main__":
    unittest.main()
