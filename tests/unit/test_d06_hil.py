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
        fmea_ids = {row["fault_id"] for row in wiring["single_fault_fmea"]}
        self.assertEqual(len(fmea_ids), 13)
        self.assertEqual([s["fmea_ref"] for s in scenarios], [
            "FMEA-D06-01", "FMEA-D06-02", "FMEA-D06-03", "FMEA-D06-04", "FMEA-D06-05",
            "FMEA-D06-06", "FMEA-D06-07", "FMEA-D06-08", "FMEA-D06-08",
            "FMEA-D06-10", "FMEA-D06-11", "FMEA-D06-12",
        ])
        self.assertTrue({s["fmea_ref"] for s in scenarios}.issubset(fmea_ids))
        self.assertEqual([s["ctp_ref"] for s in scenarios], [
            "CTP-01", "CTP-02", "CTP-03", "CTP-04", "CTP-01", "CTP-03", "CTP-03", "CTP-03", "CTP-01",
            "CTP-03", "CTP-01", "CTP-03",
        ])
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

        # The command is stuck on through the reset. Only the new command at 320 ms runs the conveyor.
        reset = traces["HIL-23"]
        self.assertEqual((reset[33]["conv_v"], reset[34]["conv_v"]), (48, 0))
        self.assertEqual((reset[160]["kest_v"], reset[161]["kest_v"]), (0, 24))
        self.assertEqual((reset[260]["kwalk_v"], reset[261]["kwalk_v"]), (0, 24))
        self.assertEqual((reset[319]["conv_v"], reset[320]["conv_v"]), (0, 48))
        # The key returns at 210 ms with the command still on. No new command follows.
        key = traces["HIL-24"]
        self.assertEqual((key[33]["conv_v"], key[34]["conv_v"]), (48, 0))
        self.assertEqual((key[209]["walk_key"], key[210]["walk_key"]), (0, 1))
        self.assertEqual((key[260]["kwalk_v"], key[261]["kwalk_v"]), (0, 24))
        self.assertEqual({s["conv_v"] for t, s in key.items() if t >= 34}, {0})
        self.assertEqual({s["ksafe_v"] for s in key.values()}, {0})
        # HIL-30: KCMD1 NC contact welded closed; KCMD2 in series still holds KWALK1 open through reset.
        weld = traces["HIL-30"]
        self.assertEqual((weld[33]["conv_v"], weld[34]["conv_v"]), (48, 0))
        self.assertEqual((weld[160]["kest_v"], weld[161]["kest_v"]), (0, 24))
        self.assertEqual((weld[260]["kwalk_v"], weld[261]["kwalk_v"]), (0, 24))
        self.assertEqual((weld[319]["conv_v"], weld[320]["conv_v"]), (0, 48))
        # HIL-33: dormant KCMD1 weld detected via 33-34 NO EDM readback in 50 ms, latching LED1 and blocking retry.
        edm = traces["HIL-33"]
        self.assertEqual((edm[19]["conv_v"], edm[20]["conv_v"]), (0, 48))
        self.assertEqual((edm[29]["kcmd2_edm"], edm[30]["kcmd2_edm"]), (0, 1))
        self.assertEqual((edm[69]["led1_on"], edm[70]["led1_on"]), (0, 1))
        self.assertEqual((edm[69]["conv_v"], edm[70]["conv_v"]), (48, 0))
        self.assertEqual((edm[79]["kcmd2_edm"], edm[80]["kcmd2_edm"]), (1, 0))
        self.assertEqual((edm[140]["conv_v"], edm[200]["conv_v"], edm[200]["led1_on"]), (0, 0, 1))
        self.assertEqual({s["kcmd1_edm"] for s in edm.values()}, {0})
        # HIL-34: 16 N*m SPR_BRK decelerates 35.46 kg conveyor from 2.2 m/s with CONV_M:BRK_OUT stuck closed.
        brk = traces["HIL-34"]
        self.assertEqual((brk[19]["conv_v"], brk[20]["conv_v"]), (48, 0))
        self.assertEqual((brk[20]["brake_v"], brk[53]["brake_v"], brk[54]["brake_v"]), (24, 24, 0))
        self.assertEqual(brk[85]["belt_mps"], 2.2)
        self.assertLess(brk[86]["belt_mps"], 2.2)
        self.assertEqual(brk[261]["belt_mps"], 0.0)
        self.assertEqual(brk[300]["belt_mps"], 0.0)
        hil34_metrics = next(s["measured_sim_metrics"] for s in scenarios if s["scenario_id"] == "HIL-34")
        self.assertEqual(
            (hil34_metrics["healthy_control_brake_v_at_cmd_off"], hil34_metrics["stuck_brake_v_at_cmd_off"]),
            (0, 24),
        )
        # HIL-35: paired KSAFE1:52 NC status +24 V short latches LED1 at 50 ms and blocks wash after short clears.
        st = traces["HIL-35"]
        self.assertEqual((st[19]["status_short"], st[20]["status_short"]), (0, 1))
        self.assertEqual((st[68]["led1_on"], st[69]["led1_on"]), (0, 1))
        self.assertEqual((st[119]["status_short"], st[120]["status_short"]), (1, 0))
        self.assertEqual(st[200]["led1_on"], 1)
        self.assertEqual({s["mac_v"] for s in st.values()}, {0})
        hil35_metrics = next(s["measured_sim_metrics"] for s in scenarios if s["scenario_id"] == "HIL-35")
        self.assertEqual((hil35_metrics["blocked_mac_v"], hil35_metrics["post_clear_mac_v"]), (0, 0))
        # HIL-36: WKEY1 inserted with DIAL1 high holds CONV_M at 0 V until DIAL1 zeros at 80 ms and rises at 120 ms.
        dl = traces["HIL-36"]
        self.assertEqual((dl[20]["kwalk_v"], dl[21]["kwalk_v"]), (0, 24))
        self.assertEqual(dl[79]["conv_v"], 0)
        self.assertEqual((dl[79]["dial_pct"], dl[80]["dial_pct"]), (75.0, 0.0))
        self.assertEqual((dl[119]["conv_v"], dl[120]["conv_v"]), (0, 48))
        self.assertEqual(dl[200]["conv_v"], 48)

    def test_edm_monitor_detects_single_weld_and_allows_healthy_relays(self):
        # Healthy control: both KCMD1 and KCMD2 close within 10 ms; EDM never latches and CONV_M runs cleanly.
        healthy = D06PlantSim("conveyor", pads=(True, False), walk_key_in=True, command_on=False, edm_monitor=True)
        self.run_for(healthy, 20, command_on=False)
        end = self.run_for(healthy, 100, command_on=True)
        self.assertEqual((end["conv_v"], end["led1_on"], end["kcmd1_edm"], end["kcmd2_edm"]), (48, 0, 1, 1))
        self.assertFalse(healthy.edm_fault_latched)
        # Either welded KCMD1 or welded KCMD2 latches LED1 at 50 ms and blocks retries.
        for welded in ({"kcmd1_welded_closed": True}, {"kcmd2_welded_closed": True}):
            with self.subTest(welded=welded):
                plant = D06PlantSim("conveyor", pads=(True, False), walk_key_in=True, command_on=False, edm_monitor=True, **welded)
                self.run_for(plant, 20, command_on=False)
                before = self.run_for(plant, 50, command_on=True)
                self.assertEqual((before["conv_v"], before["led1_on"]), (48, 0))
                latched = plant.step_1ms()
                self.assertEqual((latched["conv_v"], latched["led1_on"]), (0, 1))
                self.run_for(plant, 30, command_on=False)
                retry = self.run_for(plant, 50, command_on=True)
                self.assertEqual((retry["conv_v"], retry["led1_on"]), (0, 1))

    def test_single_kcmd_weld_still_blocks_restart_and_double_weld_is_caught(self):
        # Any single welded KCMD1 or KCMD2 NC contact still holds KSAFE1 and KWALK1 open while a command is on.
        for welded in ({"kcmd1_welded_closed": True}, {"kcmd2_welded_closed": True}):
            with self.subTest(welded=welded):
                plant = D06PlantSim("conveyor", pads=(True, False), walk_key_in=True, **welded)
                self.assertEqual(self.run_for(plant, 40, walk_key_in=False)["conv_v"], 0)
                self.assertEqual(self.run_for(plant, 500, walk_key_in=True)["kwalk_v"], 0)
                ready = self.run_for(plant, 2, command_on=False)
                self.assertEqual((ready["kwalk_v"], ready["conv_v"]), (24, 0))
                self.assertEqual(self.run_for(plant, 1, command_on=True)["conv_v"], 48)
        # Negative control: welding BOTH KCMD1 and KCMD2 defeats restart blocking (proves both participate).
        both = D06PlantSim("conveyor", pads=(True, False), walk_key_in=True, kcmd1_welded_closed=True, kcmd2_welded_closed=True)
        self.assertEqual(self.run_for(both, 40, walk_key_in=False)["conv_v"], 0)
        self.assertEqual(self.run_for(both, 2, walk_key_in=True)["conv_v"], 48)

    def run_for(self, plant, ms, **inputs):
        """Hold these inputs for `ms` ticks and return the last sample."""
        for name, value in inputs.items():
            setattr(plant, name, value)
        for _ in range(ms):
            tick = plant.step_1ms()
        return tick

    def press_reset(self, plant):
        """Hold RST1 for 50 ms, check that nothing closes while it is down, then let it go."""
        before = self.run_for(plant, 1)
        held = self.run_for(plant, 50, rst1_pressed=True)
        self.assertEqual([held[k] for k in ("kest_v", "ksafe_v")], [before[k] for k in ("kest_v", "ksafe_v")])
        return self.run_for(plant, 2, rst1_pressed=False)

    def test_tunnel_stays_off_until_a_reset_with_the_command_off(self):
        plant = D06PlantSim("wash_flush")
        self.assertEqual(self.run_for(plant, 40, pads=(True, False))["mac_v"], 0)
        # The dog has left, but neither time nor a held button restarts the wash.
        self.assertEqual(self.run_for(plant, 2000, pads=(False, False))["ksafe_v"], 0)
        self.assertEqual(self.run_for(plant, 2000, rst1_pressed=True, command_on=False)["ksafe_v"], 0)
        self.assertEqual(self.run_for(plant, 1, rst1_pressed=False, command_on=True)["ksafe_v"], 0)
        # Letting go while the command is on does nothing, and does not count later.
        self.assertEqual(self.press_reset(plant)["ksafe_v"], 0)
        self.assertEqual(self.run_for(plant, 100, command_on=False)["ksafe_v"], 0)
        # A reset with a dog in the tunnel does not count either.
        self.run_for(plant, 1, pads=(False, True))
        self.assertEqual(self.press_reset(plant)["ksafe_v"], 0)
        self.assertEqual(self.run_for(plant, 100, pads=(False, False))["ksafe_v"], 0)
        reset = self.press_reset(plant)
        self.assertEqual((reset["ksafe_v"], reset["mac_v"], reset["rinse_v"]), (24, 0, 0))
        self.assertEqual(self.run_for(plant, 1, command_on=True)["mac_v"], 24)

    def test_pull_cord_needs_one_reset_for_the_supply_and_another_for_the_wash(self):
        plant = D06PlantSim("wash_flush")
        tripped = self.run_for(plant, 40, pull_cords=(True, False))
        self.assertEqual((tripped["kest_v"], tripped["ksafe_v"], tripped["mac_v"]), (0, 0, 0))
        self.assertEqual(self.press_reset(plant)["kest_v"], 0)
        self.run_for(plant, 1, pull_cords=(False, False), command_on=False)
        first = self.press_reset(plant)
        self.assertEqual((first["kest_v"], first["ksafe_v"]), (24, 0))
        self.assertEqual(self.press_reset(plant)["ksafe_v"], 24)

    def test_walk_key_picks_the_belt_or_the_wash_and_never_starts_one(self):
        plant = D06PlantSim("conveyor", pads=(True, False), walk_key_in=True)
        self.assertEqual(plant.step_1ms()["conv_v"], 48)
        self.assertEqual(self.run_for(plant, 40, walk_key_in=False)["conv_v"], 0)
        # The key goes back in with the command stuck on.
        self.assertEqual(self.run_for(plant, 500, walk_key_in=True)["kwalk_v"], 0)
        ready = self.run_for(plant, 2, command_on=False)
        self.assertEqual((ready["kwalk_v"], ready["conv_v"]), (24, 0))
        self.assertEqual(self.run_for(plant, 1, command_on=True)["conv_v"], 48)
        # On an empty deck the key keeps KSAFE1 open, even after a reset.
        self.run_for(plant, 1, pads=(False, False), command_on=False)
        self.assertEqual(self.press_reset(plant)["ksafe_v"], 0)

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

    def test_spr_brk_command_off_vs_stuck_brk_out_and_walk_key_braking(self):
        # Healthy BRK_OUT drops 24 V brake immediately when command_on goes False and stops belt from 2.2 m/s.
        healthy = D06PlantSim("conveyor", pads=(True, False), walk_key_in=True, command_on=True, brake_output_stuck_on=False)
        self.assertEqual(healthy.step_1ms()["brake_v"], 24)
        off_tick = self.run_for(healthy, 1, command_on=False)
        self.assertEqual((off_tick["conv_v"], off_tick["brake_v"]), (0, 0))
        self.assertEqual(self.run_for(healthy, 230, command_on=False)["belt_mps"], 0.0)

        # Stuck BRK_OUT holds 24 V brake released when command_on goes False, keeping belt rolling until WKEY1 is pulled.
        stuck = D06PlantSim("conveyor", pads=(True, False), walk_key_in=True, command_on=True, brake_output_stuck_on=True)
        self.assertEqual(stuck.step_1ms()["brake_v"], 24)
        coasting = self.run_for(stuck, 40, command_on=False)
        self.assertEqual((coasting["conv_v"], coasting["brake_v"], coasting["belt_mps"]), (0, 24, 2.2))
        pulled = self.run_for(stuck, 250, walk_key_in=False)
        self.assertEqual((pulled["kwalk_v"], pulled["brake_v"], pulled["belt_mps"]), (0, 0, 0.0))

        # Positional backward compatibility of D06PlantSim constructor (before kw_only brake fields).
        pos = D06PlantSim("hood", 14, 120, 39_600, True)
        self.assertEqual(pos.step_1ms()["hood_v"], 24)

    def test_full_tick_checks_detect_failures_between_retained_samples(self):
        for sid, at, key, value in (
            ("HIL-18", 0, "mac_v", 0),        # No energized baseline.
            ("HIL-19", 87, "conv_v", 48),     # One-tick restart after release.
            ("HIL-20", 22, "fan_on", 1),
            ("HIL-21", 740, "temp_c", 40.1),
            ("HIL-21", 901, "heater_on", 1),
            ("HIL-22", 73, "shutter_pct", 99),
            ("HIL-23", 100, "kest_v", 24),    # KEST1 back without a reset.
            ("HIL-23", 161, "kest_v", 0),     # Reset ignored.
            ("HIL-23", 200, "kwalk_v", 24),   # Relay closed on a live command.
            ("HIL-23", 200, "conv_v", 48),
            ("HIL-23", 400, "conv_v", 0),     # New command ignored.
            ("HIL-24", 211, "conv_v", 48),    # Restart as the key goes back in.
            ("HIL-24", 211, "kwalk_v", 24),
            ("HIL-24", 90, "ksafe_v", 24),    # The wash relay takes the belt over.
            ("HIL-24", 211, "walk_key", 0),
            ("HIL-30", 200, "kwalk_v", 24),
            ("HIL-30", 200, "conv_v", 48),
            ("HIL-30", 400, "conv_v", 0),
            ("HIL-33", 10, "conv_v", 48),     # Must begin idle.
            ("HIL-33", 30, "kcmd1_edm", 1),   # Welded KCMD1 cannot close its NO contact.
            ("HIL-33", 70, "led1_on", 0),     # Missed 50 ms EDM latch.
            ("HIL-33", 145, "conv_v", 48),    # Retry not blocked.
            ("HIL-34", 20, "brake_v", 0),     # Stuck BRK_OUT must hold 24 V at command off.
            ("HIL-34", 55, "brake_v", 24),    # Brake re-energized after relay drop at tick 54.
            ("HIL-34", 85, "belt_mps", 1.9),  # Decelerated before 31 ms grip delay.
            ("HIL-34", 280, "belt_mps", 0.1), # Belt crept after full brake stop.
            ("HIL-35", 69, "led1_on", 0),     # Missed 50 ms status-short latch.
            ("HIL-35", 150, "mac_v", 24),     # Wash ran after short cleared.
            ("HIL-36", 50, "conv_v", 48),     # Conveyor started with DIAL1 high.
            ("HIL-36", 120, "conv_v", 0),     # Conveyor failed to start after DIAL1 zeroed.
        ):
            with self.subTest(sid=sid, at=at, key=key):
                case = CASES[sid]
                ticks = _simulate(case)
                ticks[at][key] = value
                with self.assertRaises(SchemaValidationError):
                    _evaluate(case, ticks)

        # Verify HIL-34 rejects post-drop brake re-energization and > 350 mm walk stopping distance for the exact reasons.
        ticks34 = _simulate(CASES["HIL-34"])
        ticks34_brk = [dict(s) for s in ticks34]
        ticks34_brk[55]["brake_v"] = 24
        with self.assertRaisesRegex(SchemaValidationError, "keep both CONV_M and SPR_BRK de-energized"):
            _evaluate(CASES["HIL-34"], ticks34_brk)

        ticks34_slow = [dict(s) for s in ticks34]
        v = 2.2
        for i in range(86, len(ticks34_slow)):
            # Mild initial fade then steeper ramp: monotonic, hits 0.0 by tick 270, sums ~385 mm > 350 mm limit.
            v = max(0.0, v - (0.001 if i < 160 else 0.02))
            ticks34_slow[i]["belt_mps"] = round(v, 4)
        with self.assertRaisesRegex(SchemaValidationError, "walk stop .* exceeds 350 mm limit"):
            _evaluate(CASES["HIL-34"], ticks34_slow)

        # step_relays_1ms() must fail closed when internal edm_monitor=True.
        with self.assertRaises(ValueError):
            D06PlantSim("conveyor", edm_monitor=True).step_relays_1ms()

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
