"""Commercial tunnel interlock traces, timing boundaries and fault isolation."""

import json
import tempfile
import unittest
from pathlib import Path

from dog_machines.d06_hil import CASES, D06PlantSim, _evaluate, _simulate, run_d06_scenarios
from dog_machines.schemas import SchemaValidationError

ROOT = Path(__file__).resolve().parents[2]


class TestCommercialTunnel(unittest.TestCase):
    def test_all_faults_link_to_netlist_and_capture_switching_edges(self):
        wiring = json.loads((ROOT / "machines/d06/safety-wiring.json").read_text())
        scenarios = run_d06_scenarios(ROOT)
        self.assertEqual([s["fmea_ref"] for s in scenarios],
                         [row["fault_id"] for row in wiring["single_fault_fmea"]])
        self.assertEqual([s["ctp_ref"] for s in scenarios],
                         ["CTP-01", "CTP-02", "CTP-03", "CTP-04", "CTP-01"])
        traces = {}
        for sc in scenarios:
            samples = sc["trace_samples"]
            times = [s["t_ms"] for s in samples]
            self.assertEqual(times, sorted(set(times)))
            self.assertEqual(times[0], 0)
            self.assertTrue({19, 20}.issubset(times))
            traces[sc["scenario_id"]] = {s["t_ms"]: s for s in samples}

        for channel in ("mac_v", "rinse_v"):
            self.assertEqual(traces["HIL-18"][33][channel], 24)
            self.assertEqual(traces["HIL-18"][34][channel], 0)
        pull = traces["HIL-19"]
        self.assertEqual(pull[33]["conv_v"], 48)
        self.assertEqual(pull[34]["conv_v"], 0)
        self.assertEqual(pull[59]["pull_trip"], 1)
        self.assertEqual(pull[60]["pull_trip"], 0)
        self.assertEqual(pull[200]["conv_v"], 0)
        for sid, drop, fan in (("HIL-20", 20, 0), ("HIL-22", 34, 1)):
            trace = traces[sid]
            self.assertEqual(trace[drop - 1]["hood_v"], 24)
            self.assertEqual(trace[drop]["hood_v"], 0)
            self.assertEqual(trace[drop]["fan_on"], fan)
            self.assertEqual(trace[drop]["shutter_pct"], 100)
            self.assertGreater(trace[drop + 119]["shutter_pct"], 0)
            self.assertEqual(trace[drop + 120]["shutter_pct"], 0)
        hot = traces["HIL-21"]
        self.assertEqual(hot[19]["heater_on"], 0)
        self.assertEqual(hot[20]["heater_on"], 1)
        self.assertEqual(hot[739]["rinse_v"], 24)
        self.assertEqual(hot[740]["temp_c"], 39.6)
        self.assertEqual(hot[740]["rinse_v"], 0)
        self.assertEqual(hot[1000]["ksafe_v"], 24)

    def test_either_end_trips_independently_and_a_short_pulse_latches(self):
        for interlock in ("pads", "curtains", "pull_cords"):
            for pair in ((True, False), (False, True)):
                with self.subTest(interlock=interlock, pair=pair):
                    plant = D06PlantSim("hood")
                    self.assertEqual(plant.step_1ms()["hood_v"], 24)
                    setattr(plant, interlock, pair)
                    self.assertEqual(plant.step_1ms()["hood_v"], 24)
                    setattr(plant, interlock, (False, False))
                    for _ in range(13):
                        self.assertEqual(plant.step_1ms()["hood_v"], 24)
                    for _ in range(150):
                        tick = plant.step_1ms()
                        self.assertEqual(tick["hood_v"], 0)
                        self.assertEqual(tick["fan_on"], 1)
                    self.assertEqual(tick["shutter_pct"], 0)

    def test_startup_inhibit_and_mains_loss_during_relay_delay(self):
        blocked = D06PlantSim("hood", pads=(True, False))
        first = blocked.step_1ms()
        self.assertEqual(first["hood_v"], 0)
        self.assertEqual(first["shutter_pct"], 0)
        plant = D06PlantSim("hood")
        plant.step_1ms()
        plant.curtains = (False, True)
        plant.step_1ms()
        plant.mains_ok = False
        lost = plant.step_1ms()
        self.assertEqual(lost["ksafe_v"], 0)
        self.assertEqual(lost["fan_on"], 0)
        plant.mains_ok = True
        plant.curtains = (False, False)
        self.assertEqual(plant.step_1ms()["hood_v"], 0)

    def test_thermal_trip_leaves_nonthermal_branches_independent(self):
        normal = D06PlantSim("rinse")
        for _ in range(1001):
            tick = normal.step_1ms()
        self.assertEqual(tick["temp_c"], 36)
        self.assertTrue(normal.tfuse_closed)
        short = D06PlantSim("wash_flush", heater_shorted=True)
        for _ in range(1001):
            tick = short.step_1ms()
        self.assertFalse(short.tfuse_closed)
        self.assertEqual(tick["rinse_v"], 0)
        self.assertEqual(tick["mac_v"], 24)
        self.assertEqual(tick["fan_on"], 1)
        short.mode = "hood"
        self.assertEqual(short.step_1ms()["hood_v"], 0)

    def test_full_tick_checks_detect_failures_between_retained_samples(self):
        for sid, at, key, value in (
            ("HIL-18", 0, "mac_v", 0),        # No energized baseline.
            ("HIL-19", 87, "conv_v", 48),     # One-tick restart after release.
            ("HIL-20", 22, "fan_on", 1),
            ("HIL-21", 740, "temp_c", 40.1),
            ("HIL-21", 901, "heater_on", 1),
            ("HIL-22", 73, "shutter_pct", 99),
        ):
            with self.subTest(sid=sid, at=at, key=key):
                case = CASES[sid]
                ticks = _simulate(case)
                ticks[at][key] = value
                with self.assertRaises(SchemaValidationError):
                    _evaluate(case, ticks)

    def test_drop_deadline_is_inclusive_and_counts_from_the_fault(self):
        for delay in (25, 26, 500):
            plant = D06PlantSim("wash_flush", relay_delay_ms=delay)
            ticks = []
            for t in range(201):
                plant.pads = (t >= 20, False)
                ticks.append(plant.step_1ms())
            if delay == 25:
                self.assertEqual(_evaluate(CASES["HIL-18"], ticks)["sto_drop_time_ms"], 25)
            else:
                with self.assertRaises(SchemaValidationError):
                    _evaluate(CASES["HIL-18"], ticks)

    def test_netlist_drift_prevents_publishing_a_passing_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "machines/d06"
            folder.mkdir(parents=True)
            (folder / "profile.json").write_bytes((ROOT / "machines/d06/profile.json").read_bytes())
            wiring = json.loads((ROOT / "machines/d06/safety-wiring.json").read_text())
            hood_feed = next(n for n in wiring["nets"] if n["to_id"] == "UVC_H")
            hood_feed["from_id"] = "KSAFE1"
            (folder / "safety-wiring.json").write_text(json.dumps(wiring))
            with self.assertRaises(SchemaValidationError):
                run_d06_scenarios(Path(tmp))
