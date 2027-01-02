"""Unit tests for schemas, dog envelopes, machine ledgers, and Home-Fit scorecard."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from dog_machines.cradle_fit import part_vertices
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
from dog_machines.scad_pipeline import REQUIRED_PART_NAMES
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
            bom = loads_strict_json(REPO_ROOT / "machines" / mid / "sub-bom.json")
            self.assertAlmostEqual(summed_mass, bom["cad_bom_totals"]["total_estimated_mass_kg"], delta=0.001)
            self.assertAlmostEqual(
                summed_mass,
                float(m["estimated_mass_kg"]),
                delta=0.0501,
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
        # Exact D02 288.0 / 203.2 / 255.0 W & D04 288.0 / 48.0 / 219.0 W parity with bench-prototype-pack.json
        d02_pack = loads_strict_json(REPO_ROOT / "machines" / "d02" / "bench-prototype-pack.json")
        d02_pwr = by_id["d02"]["power_profile_w"]
        self.assertAlmostEqual(float(d02_pwr["psu_rated_w"]), 288.0, places=1)
        self.assertAlmostEqual(
            float(d02_pwr["standby_w"]) + float(d02_pwr["fan_w"]) + float(d02_pwr["walk_max_w"]) + float(d02_pwr["belt_brake_w"]),
            203.2,
            places=1,
        )
        self.assertEqual(d02_pwr["walk_max_w"], d02_pack["drive_and_safety_screening"]["steady_walk_power_w"])
        # D02 (1.25 A @ 24 V = 30 W) and D06 (1.5 A @ 24 V = 36 W) brakes need power to release.
        self.assertEqual({mid: m["power_profile_w"].get("belt_brake_w") for mid, m in by_id.items()},
                         {"d01": None, "d02": 1.25 * 24.0, "d03": None, "d04": None, "d05": None, "d06": 1.5 * 24.0})
        d06_pwr = by_id["d06"]["power_profile_w"]
        self.assertAlmostEqual(float(d06_pwr["psu_rated_w"]), 960.0, places=1)
        self.assertAlmostEqual(
            float(d06_pwr["standby_w"]) + float(d06_pwr["fan_w"]) + float(d06_pwr["walk_max_w"]) + float(d06_pwr["belt_brake_w"]),
            510.0,
            places=1,
        )
        self.assertAlmostEqual(float(d06_pwr["waste_capture_w"]), 372.0, places=1)
        self.assertAlmostEqual(float(d06_pwr["wash_and_dry_w"]), 372.0, places=1)
        self.assertAlmostEqual(
            float(d06_pwr["standby_w"]) + float(d06_pwr["fan_w"]) + float(d06_pwr["wash_and_dry_w"]),
            486.0,
            places=1,
        )
        self.assertAlmostEqual(
            float(d02_pwr["standby_w"]) + float(d02_pwr["fan_w"]) + float(d02_pwr["wash_and_dry_w"]),
            float(d02_pack["drive_and_safety_screening"]["concurrent_peak_power_w"]),
            places=1,
        )
        d04_pack = loads_strict_json(REPO_ROOT / "machines" / "d04" / "bench-prototype-pack.json")
        d04_pwr = by_id["d04"]["power_profile_w"]
        self.assertAlmostEqual(float(d04_pwr["psu_rated_w"]), 288.0, places=1)
        self.assertAlmostEqual(
            float(d04_pwr["standby_w"]) + float(d04_pwr["fan_w"]) + float(d04_pwr["wash_and_dry_w"]),
            float(d04_pack["drive_and_safety_screening"]["concurrent_peak_power_w"]),
            places=1,
        )
        # All 5/5 residential machines (D01-D05) inspector cards include their tracked DXF plates
        self.assertTrue(by_id["d01"]["part_inspector"]["frame"]["dxf_plates"])
        self.assertTrue(by_id["d02"]["part_inspector"]["frame"]["dxf_plates"])
        self.assertTrue(by_id["d03"]["part_inspector"]["belt"]["dxf_plates"])
        self.assertTrue(by_id["d04"]["part_inspector"]["frame"]["dxf_plates"])
        self.assertTrue(by_id["d04"]["part_inspector"]["odor_fan"]["dxf_plates"])
        self.assertTrue(by_id["d05"]["part_inspector"]["potty_gate"]["dxf_plates"])

    def test_godot_catalog_publishes_the_relay_restart_hold(self) -> None:
        from dog_machines.ledger import loads_strict_json

        cat = loads_strict_json(REPO_ROOT / "godot" / "data" / "catalog.json")
        # D05 has no relay, and the D06 netlist makes no dwell claim.
        self.assertEqual(
            {m["machine_id"]: m["restart_dwell_s"] for m in cat["machines"]},
            {"d01": 1.0, "d02": 1.0, "d03": 1.0, "d04": 1.0, "d05": 0.0, "d06": 0.0},
        )

    def test_godot_catalog_reads_the_reset_and_walk_key_from_the_wiring(self) -> None:
        cat = json.loads((REPO_ROOT / "godot" / "data" / "catalog.json").read_text(encoding="utf-8"))
        with_flag = {
            flag: [m["machine_id"] for m in cat["machines"] if m[flag] is True]
            for flag in ("manual_reset", "clear_deck_reset", "walk_key")
        }
        # D05 has no electronics. Only D02 and D06 drive a belt with a dog on it.
        self.assertEqual(with_flag, {
            "manual_reset": ["d01", "d02", "d03", "d04", "d06"], "clear_deck_reset": ["d06"], "walk_key": ["d02", "d06"],
        })
        for machine in cat["machines"]:
            mid = machine["machine_id"]
            wiring = json.loads((REPO_ROOT / "machines" / mid / "safety-wiring.json").read_text(encoding="utf-8"))
            parts = {c["id"] for c in wiring["components"]}
            self.assertEqual((machine["manual_reset"], machine["walk_key"]), ("RST1" in parts, "WKEY1" in parts), mid)

    def test_godot_catalog_includes_wave7_build_guide_and_printable_kit(self) -> None:
        from dog_machines.ledger import loads_strict_json
        from dog_machines.printable_stls import FDM_BUILD_VOLUME_MM, PRINTABLE_PART_NAMES
        from dog_machines.scad_pipeline import REQUIRED_PART_NAMES

        cat = loads_strict_json(REPO_ROOT / "godot" / "data" / "catalog.json")
        self.assertIn("printable_kit", cat)
        pkit = cat["printable_kit"]
        self.assertEqual(pkit["model_res_path"], "res://assets/models/printable_stls_kit.glb")
        self.assertEqual(pkit["fdm_build_volume_mm"], list(FDM_BUILD_VOLUME_MM))
        self.assertEqual(pkit["part_count"], 20)
        self.assertEqual(pkit["hardware_status"], "unmeasured")
        self.assertIn("+4.0 mm", pkit["fdm_vs_cnc_fit_note"])
        self.assertEqual(tuple(p["part_name"] for p in pkit["parts"]), PRINTABLE_PART_NAMES)

        valid_rig_parts = set(REQUIRED_PART_NAMES) - {"dog_proxy"}
        by_id = {m["machine_id"]: m for m in cat["machines"]}
        for mid, expected_stages, expected_wires in (
            ("d01", 7, 56),
            ("d02", 8, 84),
            ("d03", 7, 60),
            ("d04", 7, 54),
            ("d05", 7, 0),
            ("d06", 6, 89),
        ):
            bg = by_id[mid].get("build_guide", {})
            self.assertEqual(bg.get("stage_count"), expected_stages)
            self.assertEqual(bg.get("electrical_wire_count"), expected_wires)
            self.assertEqual(len(bg.get("stages", [])), expected_stages)
            self.assertIsInstance(bg.get("pre_power_safety_gates"), list)
            self.assertEqual(bg.get("has_dxf_pack"), mid != "d06")
            self.assertEqual(bg.get("has_printable_kit"), mid != "d06")
            for stg in bg["stages"]:
                active = stg.get("active_parts", [])
                completed = stg.get("completed_parts", [])
                self.assertTrue(active, f"{mid} stage {stg['stage_num']} must have non-empty active_parts")
                self.assertTrue(
                    set(active).issubset(valid_rig_parts),
                    f"{mid} stage {stg['stage_num']} invalid active_parts: {active}",
                )
                self.assertTrue(
                    set(completed).issubset(valid_rig_parts),
                    f"{mid} stage {stg['stage_num']} invalid completed_parts: {completed}",
                )

        # catalog.json embeds full 36-scenario safety_hil payload with trace_channels & trace_samples
        self.assertIn("safety_hil", cat)
        shil = cat["safety_hil"]
        self.assertEqual(shil.get("scenario_count"), 36)
        self.assertEqual(shil.get("passed_count"), 36)
        self.assertIs(shil.get("all_scenarios_passed"), True)
        self.assertEqual(shil.get("overall_simulation_verdict"), "ALL_36_SIMULATED_PASS")
        self.assertEqual(shil.get("hardware_status"), "unmeasured")
        scenarios = shil.get("scenarios", [])
        self.assertEqual(len(scenarios), 36)
        by_sid = {sc["scenario_id"]: sc for sc in scenarios}
        for sc in scenarios:
            self.assertTrue(sc.get("trace_channels"), f"{sc['scenario_id']} missing trace_channels")
            self.assertTrue(sc.get("highlight_parts"), f"{sc['scenario_id']} missing highlight_parts")
            self.assertTrue(set(sc["highlight_parts"]).issubset(valid_rig_parts))
            self.assertGreaterEqual(len(sc.get("trace_samples", [])), 8)
            self.assertTrue(sc["short_title"])
            if sc["machine_id"] == "d06":
                discrete = set(sc["trace_samples"][0]) - {"t_ms", "shutter_pct", "temp_c", "belt_mps", "fault_timer_ms"}
                self.assertEqual(set(sc["step_keys"]), discrete)
                self.assertEqual(sc["fault_onset_x"], 20)
                for channel in sc["trace_channels"]:
                    self.assertEqual(channel["step"], channel["key"] in discrete)
                    for sample in sc["trace_samples"]:
                        self.assertLessEqual(channel["min_val"], sample[channel["key"]])
                        self.assertLessEqual(sample[channel["key"]], channel["max_val"])
        self.assertEqual({sc["machine_id"] for sc in scenarios}, set(EXPECTED_MACHINE_IDS))
        self.assertEqual(by_sid["HIL-20"]["events"], {"Shutter halfway": 80, "Shutter closed": 140})
        self.assertEqual(by_sid["HIL-21"]["events"], {"Thermal cutoff": 740})
        self.assertEqual(by_sid["HIL-22"]["events"],
                         {"Relay open": 34, "Shutter halfway": 94, "Shutter closed": 154})
        self.assertEqual(by_sid["HIL-23"]["events"],
                         {"Relay open": 34, "Reset let go": 160, "Command off": 260, "New command": 320})
        self.assertEqual(by_sid["HIL-24"]["events"],
                         {"Relay open": 34, "Reset let go": 160, "Key back in": 210, "Command off": 260})
        self.assertEqual(by_sid["HIL-30"]["events"],
                         {"Relay open": 34, "Reset let go": 160, "Command off": 260, "New command": 320})
        self.assertEqual(by_sid["HIL-31"]["events"], {"Fault latched (LED1)": 69.0, "Short cleared": 120.0})
        self.assertEqual(by_sid["HIL-32"]["events"], {"KCMD2 EDM closed": 30.0, "EDM fault (LED1)": 70.0, "KCMD2 EDM open": 80.0})
        self.assertEqual(by_sid["HIL-33"]["events"], {"KCMD2 EDM closed": 30, "EDM fault (LED1)": 70, "Retry blocked": 140})
        self.assertEqual(by_sid["HIL-34"]["events"], {"PULL1 trip": 40, "Relay open": 54, "SPR_BRK grips": 85, "Belt stopped": 261})
        self.assertEqual(by_sid["HIL-35"]["events"], {"Fault latched (LED1)": 69, "Short cleared": 120})
        self.assertEqual(by_sid["HIL-36"]["events"], {"KWALK1 closed": 21, "DIAL1 zeroed": 80, "Walk started": 120})
        self.assertIn("Reset let go", by_sid["HIL-28"]["events"])
        self.assertIn("Key back in", by_sid["HIL-29"]["events"])
        hil16_keys = [ch["key"] for ch in by_sid["HIL-16"]["trace_channels"]]
        self.assertEqual(hil16_keys, ["louver_deg", "co2_rise_ppm"])

    def test_all_hil_scenarios_have_step_keys_and_monotonic_events(self) -> None:
        from dog_machines.ledger import loads_strict_json

        cat = loads_strict_json(REPO_ROOT / "godot" / "data" / "catalog.json")
        scenarios = cat["safety_hil"]["scenarios"]
        self.assertEqual(len(scenarios), 36)
        by_sid = {sc["scenario_id"]: sc for sc in scenarios}
        for sc in scenarios:
            sid = sc["scenario_id"]
            with self.subTest(scenario=sid):
                self.assertIn("step_keys", sc)
                self.assertIsInstance(sc["step_keys"], list)
                self.assertIn("events", sc)
                self.assertIsInstance(sc["events"], dict)
                self.assertTrue(sc["events"], f"{sid} must expose at least one semantic event jump")
                samples = sc["trace_samples"]
                xk = sc["trace_x_key"]
                start = float(samples[0][xk])
                end = float(samples[-1][xk])
                prev = max(start, float(sc["fault_onset_x"]))
                for label, stamp in sc["events"].items():
                    t = float(stamp)
                    self.assertGreater(t, prev, f"{sid} event {label!r} not strictly monotonic")
                    self.assertLess(t, end, f"{sid} event {label!r} not inside trace bounds")
                    prev = t
                sample_keys = set(samples[0].keys())
                self.assertTrue(set(sc["step_keys"]).issubset(sample_keys))
                for ch in sc["trace_channels"]:
                    self.assertIn("step", ch)
                    self.assertEqual(ch["step"], ch["key"] in sc["step_keys"])

        # Spot-check residential discrete step_keys and exact millisecond-accurate event milestones
        self.assertEqual(by_sid["HIL-01"]["step_keys"], ["dom_act_v", "occupied"])
        self.assertEqual(by_sid["HIL-01"]["events"], {"STO drop": 33.0})
        self.assertEqual(by_sid["HIL-02"]["events"], {"STO drop": 33.0, "Belt stopped": 116.0})
        self.assertEqual(by_sid["HIL-03"]["events"], {"PSU bus 0 V": 25.0, "Belt stopped": 104.0})
        self.assertEqual(by_sid["HIL-04"]["step_keys"], ["wash_w"])
        self.assertEqual(by_sid["HIL-04"]["events"], {"Thermal cutoff": 5.809})
        self.assertEqual(by_sid["HIL-06"]["events"], {"Cross-fault latch": 21.0, "STO drop": 33.0})
        self.assertEqual([ch["key"] for ch in by_sid["HIL-06"]["trace_channels"]], ["dom_act_v", "cross_fault"])
        self.assertEqual(by_sid["HIL-08"]["events"], {"Drum sealed 0°": 0.232, "10 min spin": 600.0})
        self.assertEqual(by_sid["HIL-10"]["events"], {"STOW1 STO drop": 0.033, "Fold halfway": 7.0, "Fold latch 88°": 9.938})
        self.assertEqual(by_sid["HIL-11"]["events"], {"Thermal cutoff": 6.739})
        self.assertEqual(by_sid["HIL-13"]["events"], {"Bus 0 V": 23.0, "Drum sealed 0°": 252.0, "Deck stopped": 286.0})
        self.assertEqual(by_sid["HIL-14"]["events"], {"Thermal cutoff": 5.405})
        self.assertEqual(
            by_sid["HIL-16"]["events"],
            {"Bus 0 V": 0.025, "LOUV1 halfway": 0.12, "LOUV1 open 85°": 0.224, "Drum sealed 0°": 0.252, "Deck stopped": 0.286},
        )
        self.assertEqual(by_sid["HIL-17"]["events"], {"Thermal cutoff": 5.195})
        self.assertEqual(by_sid["HIL-25"]["events"],
                         {"STO drop": 33.0, "E-stop released": 300.0, "Reset let go": 1500.0, "Command off": 2700.0})
        self.assertEqual(by_sid["HIL-26"]["events"],
                         {"Feed cut": 33.0, "Belt stopped": 293.0, "Key back in": 1400.0, "Command off": 1700.0})
        self.assertEqual(by_sid["HIL-27"]["events"],
                         {"STO drop": 33.0, "E-stop released": 300.0, "Command sticks on": 1450.0,
                          "Reset let go": 1500.0, "Command off": 2700.0})

    def test_residential_hil_helper_edge_cases(self) -> None:
        from dog_machines.home_fit import (
            residential_playback_markers as hf_markers,
            residential_step_keys as hf_step_keys,
        )
        from dog_machines.safety_hil import residential_playback_markers, residential_step_keys

        # home_fit re-exports canonical safety_hil helpers for backward compatibility
        self.assertIs(hf_step_keys, residential_step_keys)
        self.assertIs(hf_markers, residential_playback_markers)
        self.assertEqual(residential_step_keys([]), [])
        self.assertEqual(
            residential_step_keys([{"t_ms": 0, "dom_act_v": 24.0}, {"t_ms": 33, "dom_act_v": 0.0}]),
            ["dom_act_v"],
        )
        self.assertEqual(
            residential_step_keys(
                [{"t_ms": 0, "dom_act_v": 24.0}, {"t_ms": 20, "dom_act_v": 12.32}, {"t_ms": 60, "dom_act_v": 0.0}]
            ),
            [],
        )
        with self.assertRaises(SchemaValidationError):
            residential_playback_markers("HIL-BAD", "t_ms", 20.0, [{"t_ms": 0.0, "dom_act_v": 24.0}])
        with self.assertRaises(SchemaValidationError):
            residential_playback_markers(
                "HIL-BAD",
                "t_ms",
                20.0,
                [{"t_ms": 0.0, "dom_act_v": 24.0}, {"t_ms": 20.0, "dom_act_v": 0.0}, {"t_ms": 80.0, "dom_act_v": 0.0}],
            )

    def test_part_inspector_safety_notes_match_safety_wiring_components(self) -> None:
        cat = json.loads((REPO_ROOT / "godot" / "data" / "catalog.json").read_text(encoding="utf-8"))
        by_id = {m["machine_id"]: m for m in cat["machines"]}

        # Dog-paced powered units (D01, D03, D04) have no BELT_M; D03/D04 have no SPR_BRK
        for mid in ("d01", "d03", "d04"):
            belt_note = by_id[mid]["part_inspector"]["belt"]["sto_chain_note"]
            self.assertIn("dog-paced", belt_note.lower())
            self.assertNotIn("BELT_M", belt_note)
        for mid in ("d03", "d04"):
            belt_note = by_id[mid]["part_inspector"]["belt"]["sto_chain_note"]
            self.assertNotIn("spring brake", belt_note.lower())
            self.assertNotIn("SPR_BRK", belt_note)

        # D02 and D06 motorized belts must reference their drive motor, KSAFE1, and SPR_BRK
        d02_belt = by_id["d02"]["part_inspector"]["belt"]["sto_chain_note"]
        self.assertIn("BELT_M", d02_belt)
        self.assertIn("KSAFE1", d02_belt)
        self.assertIn("SPR_BRK", d02_belt)
        d06_belt = by_id["d06"]["part_inspector"]["belt"]["sto_chain_note"]
        self.assertIn("CONV_M", d06_belt)
        self.assertIn("KSAFE1", d06_belt)
        self.assertIn("SPR_BRK", d06_belt)

        # Machine-specific STO guard switches must match safety-wiring.json (not generic copy)
        d03_guard_note = by_id["d03"]["part_inspector"]["safety_guard"]["sto_chain_note"]
        self.assertIn("STOW1 deck fold switch, which opens KSAFE1", d03_guard_note)
        self.assertIn("E-stop, which opens KEST1 until RST1 is pressed and let go", d03_guard_note)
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

    def test_stated_sizes_match_the_3d_models(self) -> None:
        for machine_id in EXPECTED_MACHINE_IDS:
            size = json.loads((REPO_ROOT / "machines" / machine_id / "profile.json").read_text(encoding="utf-8"))["dimensions"]
            glb = REPO_ROOT / "godot" / "assets" / "models" / f"{machine_id}.glb"
            points = [p for part in REQUIRED_PART_NAMES if part != "dog_proxy" for p in part_vertices(glb, part)]
            for axis, stated in enumerate(size["deployed_footprint_mm"]):
                values = [p[axis] for p in points]
                with self.subTest(machine_id=machine_id, axis="XYZ"[axis]):
                    self.assertTrue(-1.5 <= stated - (max(values) - min(values)) <= 10.5)
            # Only D03 folds. test_fold_deck.py checks its folded size.
            if machine_id != "d03":
                self.assertEqual(size["stowed_footprint_mm"], size["deployed_footprint_mm"])

    def test_home_fit_tier_classifications_and_parity(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        envelopes = load_dog_envelopes(REPO_ROOT / "configs" / "dog_envelopes.json")
        summary = evaluate_home_fit(profiles, envelopes)
        rows = {row["machine_id"]: row for row in summary["machines"]}

        self.assertEqual(rows["d01"]["home_fit_tier"], "Tier A")
        self.assertEqual(rows["d01"]["track"], "track_1_automated_home")
        self.assertEqual(rows["d02"]["home_fit_tier"], "Tier B")
        self.assertEqual(rows["d02"]["tier_flags"], ["mass_gt_80kg"])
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

    def test_build_machine_build_guide_rejects_unhygienic_manual(self) -> None:
        import tempfile
        from dog_machines.home_fit import _build_machine_build_guide

        src = json.loads((REPO_ROOT / "machines" / "d06" / "build-manual.json").read_text(encoding="utf-8"))
        for mutate in (
            lambda d: d["status_boundary"].__setitem__("simulation_only", False),
            lambda d: d.__setitem__("hardware_status", "measured"),
            lambda d: d.__setitem__("mains_safety_warning", "Costs $500"),
            lambda d: d.__setitem__("mains_safety_warning", "Read /home/vscode/secret"),
        ):
            bad = copy.deepcopy(src)
            mutate(bad)
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / "machines" / "d06"
                p.mkdir(parents=True)
                (p / "build-manual.json").write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(SchemaValidationError):
                    _build_machine_build_guide("d06", Path(tmp))


if __name__ == "__main__":
    unittest.main()
