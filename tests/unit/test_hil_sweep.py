"""Tests for the shared relay model and the D01-D04 timing sweep."""

from __future__ import annotations

import io
import json
import math
import unittest
from collections.abc import Iterator
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from dataclasses import replace
from typing import Any
from unittest.mock import patch

from dog_machines import d02_hil_sweep
from dog_machines.hil_sweep import (
    FOREVER_MS,
    MACHINES,
    FaultCase,
    Pulse,
    cases_for,
    groups_for,
    main,
    run_case,
)
from dog_machines.ledger import (
    repo_root_from_module,
    validate_no_currency,
    validate_no_host_paths,
)
from dog_machines.safety_hil import RelayPlant, _load_hil_thresholds
from dog_machines.safety_relay import RELAY_DROP_MS, SafetyRelay
from dog_machines.safety_wiring import BRAKE_GRIP_MS, RESTART_DWELL_MS
from dog_machines.schemas import SchemaValidationError, validate_status_boundary

THRESHOLDS = _load_hil_thresholds(repo_root_from_module())
RELAY_STEP = SafetyRelay.step
OFF_FROM_40_MS = Pulse(40, FOREVER_MS)


def case_id(machine_id: str, case: FaultCase) -> int:
    return cases_for(machine_id).index(case) + 1


def on_estop(machine_id: str, case: FaultCase) -> FaultCase:
    """The same run with its trip on the E-stop, which D03 keeps apart from its fold switch."""
    return replace(case, estop_trip=case.interlock_trip, interlock_trip=None) if machine_id == "d03" else case


def first_violation(machine_id: str, case: FaultCase) -> tuple[str, int] | None:
    violation = run_case(machine_id, case_id(machine_id, case), THRESHOLDS)["first_violation"]
    return violation and (violation["check"], violation["sample"]["t_ms"])


def relay(step: Any) -> Any:
    """Swap the relay under test on every machine."""
    return patch.object(SafetyRelay, "step", step)


@contextmanager
def rewired(machine_id: str, name: str, change: Any) -> Iterator[None]:
    """Let `change(plant, inputs)` replace some of the inputs that one named relay sees."""
    plant_type = MACHINES[machine_id].plant
    step_1ms = plant_type.step_1ms
    plants: list[Any] = []

    def tracked(plant: Any) -> dict[str, Any]:
        plants[:] = [plant]
        return step_1ms(plant)

    def step(this: SafetyRelay, ch1: bool, ch2: bool, **inputs: bool) -> None:
        inputs = {"ch1": ch1, "ch2": ch2, **inputs}
        if getattr(plants[0], name) is this:
            inputs.update(change(plants[0], inputs))
        RELAY_STEP(this, **inputs)

    with patch.object(plant_type, "step_1ms", tracked), relay(step):
        yield


def wave21_relay(
    this: SafetyRelay, ch1: bool, ch2: bool, *, start: bool, supply_ok: bool = True, supply_lost: bool = False
) -> None:
    """The relay before Wave 22: one healthy tick cancels a drop and re-closes it."""
    this._mismatch_ms = this._mismatch_ms + 1 if ch1 != ch2 else 0
    if this._mismatch_ms >= 2:
        this.cross_fault_latched = True
    if supply_ok and ch1 and ch2 and not this.cross_fault_latched:
        this._open_ms = 0
        this.closed = True
    else:
        this._open_ms += 1
        if this._open_ms >= 14 or supply_lost:
            this.closed = False


class TestRelays(unittest.TestCase):
    def visit(
        self, machine_id: str, *, ticks: int, occupied: Any, idle_from: int = FOREVER_MS, **state: Any
    ) -> tuple[RelayPlant, dict[int, bool]]:
        """Run one plant with its commands on until `idle_from`. Return it with KSAFE1's state at each tick."""
        machine = MACHINES[machine_id]
        plant = machine.plant(**machine.energized, **state)
        closed = {}
        for tick in range(1, ticks + 1):
            if tick == idle_from:
                for name in vars(plant):
                    if name.startswith("mcu_force_"):
                        setattr(plant, name, False)
            plant.dog_mass_kg = 5.0 if occupied(tick) else 0.0
            plant.step_1ms()
            closed[tick] = plant.ksafe1.closed
        return plant, closed

    def test_ksafe1_drops_on_time_and_recloses_after_the_dwell(self) -> None:
        for machine_id in MACHINES:
            with self.subTest(machine=machine_id):
                _, closed = self.visit(machine_id, ticks=1100, occupied=lambda t: 20 <= t < 60, idle_from=40)
                edges = [t for t in range(2, 1101) if closed[t] != closed[t - 1]]
                self.assertEqual(edges, [19 + RELAY_DROP_MS, 59 + RESTART_DWELL_MS])
                self.assertEqual(edges, [33, 1059])

    def test_ksafe1_stays_open_while_a_command_is_on(self) -> None:
        for machine_id in MACHINES:
            with self.subTest(machine=machine_id):
                _, closed = self.visit(machine_id, ticks=5000, occupied=lambda t: 20 <= t < 60, idle_from=4000)
                self.assertFalse(any(closed[t] for t in range(33, 4000)))
                # The hold is long over by then, so the relay closes as soon as the commands go off.
                self.assertTrue(closed[4000])

    def test_chattering_pad_never_reenergizes_the_rail(self) -> None:
        # One clear tick in every 15 kept the Wave 21 relay closed under the dog.
        def chatter(tick: int) -> bool:
            return tick >= 20 and (tick - 20) % 15 != 1

        # The commands are off, so nothing but the hold keeps the relay open.
        for machine_id in MACHINES:
            with self.subTest(machine=machine_id):
                _, closed = self.visit(machine_id, ticks=3000, occupied=chatter, idle_from=1)
                self.assertFalse(any(closed[t] for t in range(33, 3001)))
                with relay(wave21_relay):
                    _, closed = self.visit(machine_id, ticks=3000, occupied=chatter, idle_from=1)
                self.assertTrue(any(closed[t] for t in range(45, 3001)))

    def test_welded_contact_latches_until_power_off_on_every_machine(self) -> None:
        for machine_id in MACHINES:
            with self.subTest(machine=machine_id):
                plant, closed = self.visit(
                    machine_id, ticks=60 + 3 * RESTART_DWELL_MS, occupied=lambda t: 20 <= t < 60, idle_from=40,
                    occ1_ch1_welded_closed=True,
                )
                self.assertTrue(plant.ksafe1.cross_fault_latched)
                self.assertFalse(any(closed[t] for t in range(33, len(closed) + 1)))
                self.assertEqual(plant.dom_act_voltage_v, 0.0)

    def test_dwell_covers_twice_the_assumed_hop(self) -> None:
        airborne_ms = 2000 * math.sqrt(2 * 0.30 / 9.81)
        self.assertGreaterEqual(RESTART_DWELL_MS, 2 * airborne_ms)
        for machine_id in MACHINES:
            self.assertEqual(THRESHOLDS[f"{machine_id}_restart_dwell_ms"], RESTART_DWELL_MS)

    def test_every_estop_needs_a_reset_and_the_d03_fold_switch_does_not(self) -> None:
        switches = [(machine_id, machine.estop, True) for machine_id, machine in MACHINES.items()]
        for machine_id, switch, needs_reset in (*switches, ("d03", MACHINES["d03"].fold, False)):
            with self.subTest(machine=machine_id, switch=switch):
                plant: Any = MACHINES[machine_id].plant()

                def run(ticks: int) -> tuple[bool, bool]:
                    for _ in range(ticks):
                        plant.step_1ms()
                    return plant.kest1.closed, plant.ksafe1.closed

                setattr(plant, switch, True)
                self.assertEqual(run(40), (not needs_reset, False))
                setattr(plant, switch, False)
                self.assertEqual(run(2 * RESTART_DWELL_MS), (not needs_reset, not needs_reset))
                plant.rst1_pressed = True
                self.assertEqual(run(40), (not needs_reset, not needs_reset))
                plant.rst1_pressed = False
                self.assertEqual(run(RESTART_DWELL_MS), (True, True))


class TestHilSweep(unittest.TestCase):
    def run_cli(self, *args: str, entry: Any = main) -> tuple[int, dict[str, Any]]:
        output = io.StringIO()
        with redirect_stdout(output):
            status = entry(list(args))
        return status, json.loads(output.getvalue())

    def test_every_case_passes_on_every_machine(self) -> None:
        status, report = self.run_cli("--sweep")
        self.assertEqual(status, 0)
        self.assertEqual([m["machine_id"] for m in report["machines"]], ["d01", "d02", "d03", "d04"])
        self.assertEqual((report["cases_tested"], report["cases_failed"]), (2 * 3082 + 3150 + 5688, 0))
        for machine in report["machines"]:
            groups = {
                "overlap": (1, 2610), "late_bounce": (2611, 220), "chatter": (2831, 120), "recovery": (2951, 36),
                "restart": (2987, 45), "reset": (3032, 35),
            }
            groups.update({
                "d01": {"kcmd_weld": (3067, 16)},
                "d02": {"walk": (3067, 56), "kcmd_weld": (3123, 28)},
                "d03": {"estop": (3067, 2598), "kcmd_weld": (5665, 24)},
                "d04": {"kcmd_weld": (3067, 16)},
            }[machine["machine_id"]])
            self.assertEqual((machine["cases_tested"], machine["cases_failed"]), (sum(n for _, n in groups.values()), 0))
            self.assertIsNone(machine["first_failed_case"])
            self.assertEqual(
                {name: (g["first_case_id"], g["cases_tested"]) for name, g in machine["case_groups"].items()}, groups
            )
        self.assertEqual(report["hardware_status"], "unmeasured")
        self.assertEqual(report["bench_measurements"], [])
        validate_status_boundary(report["status_boundary"], "hil_sweep.--sweep")
        validate_no_currency(report, "hil_sweep.--sweep")
        validate_no_host_paths(report, "hil_sweep.--sweep")

    def test_case_ids_are_distinct_and_stable(self) -> None:
        for machine_id in MACHINES:
            self.assertEqual(len(set(cases_for(machine_id))), len(cases_for(machine_id)))
            self.assertEqual(cases_for(machine_id)[:3066], cases_for("d01")[:3066])
        for number, expected in (
            (1, FaultCase(False)),
            (1899, FaultCase(True, 1, Pulse(20, 2), Pulse(21, 6))),
            (2610, FaultCase(True, 2, Pulse(34, 25), Pulse(34, 6))),
            (2611, FaultCase(False, 3)),
            (2831, FaultCase(False, 1, bounce_every_ms=2)),
            (2951, FaultCase(False, duration_ms=1070)),
            (2987, FaultCase(False, duration_ms=1070, idle=OFF_FROM_40_MS)),
            (3032, FaultCase(False, interlock_trip=Pulse(40, 60), duration_ms=1600)),
            (3067, FaultCase(False, duration_ms=1070, kcmd1_welded_closed=True)),
        ):
            self.assertEqual(cases_for("d01")[number - 1], expected)
        for machine_id, number, expected in (
            ("d02", 3067, FaultCase(False, key_in=(Pulse(0, 40),), visit=Pulse(0, 30), duration_ms=1300)),
            ("d02", 3123, FaultCase(False, duration_ms=1070, kcmd1_welded_closed=True)),
            ("d03", 3067, FaultCase(False, estop_trip=Pulse(6, 1))),
            ("d03", 5641, FaultCase(False, interlock_trip=Pulse(20, 40), estop_trip=Pulse(40, 60), reset=Pulse(120, 40), duration_ms=1700)),
            ("d03", 5665, FaultCase(False, duration_ms=1070, kcmd1_welded_closed=True)),
        ):
            self.assertEqual(cases_for(machine_id)[number - 1], expected)

    def test_d03_repeats_every_estop_case_the_other_machines_get(self) -> None:
        trips = [case for case in cases_for("d01")[:3066] if case.interlock_trip]
        self.assertEqual(len(trips), 2574)
        repeats, together = groups_for("d03")["estop"][:2574], groups_for("d03")["estop"][2574:]
        self.assertEqual(list(repeats), [on_estop("d03", case) for case in trips])
        self.assertTrue(all(case.interlock_trip and case.estop_trip for case in together))

    def test_sweep_catches_loss_of_redundant_kcmd_when_either_relay_is_welded(self) -> None:
        for attr in ("kcmd1_welded_closed", "kcmd2_welded_closed"):
            def single_relay_start_loop(plant: RelayPlant, command_on: bool, *, welded_attr: str = attr) -> bool:
                return getattr(plant, welded_attr) or not command_on

            welded = FaultCase(False, duration_ms=1070, **{attr: True})
            for machine_id in MACHINES:
                with self.subTest(machine=machine_id, welded=attr):
                    self.assertIsNone(first_violation(machine_id, welded))
                    with patch.object(RelayPlant, "_start_loop_closed", single_relay_start_loop):
                        self.assertEqual(first_violation(machine_id, welded), ("actuator_rail_isolation", 1059))

    def test_verification_guide_lists_the_current_case_ids(self) -> None:
        guide = (repo_root_from_module() / "docs" / "SAFETY_HIL_VERIFICATION.md").read_text(encoding="utf-8")
        for machine_id in MACHINES:
            first_id = 1
            for name, group in groups_for(machine_id).items():
                self.assertIn(f"| `{name}` | `{first_id}`–`{first_id + len(group) - 1}` |", guide)
                first_id += len(group)
        d01, d02, d03, d04 = (len(cases_for(machine_id)) for machine_id in MACHINES)
        self.assertEqual(d01, d04)
        self.assertIn(f"runs `{d01:,}` cases each on D01 and D04, `{d02:,}` on D02 and `{d03:,}` on D03", guide)

    def test_wave21_relay_fails_on_every_machine(self) -> None:
        # Bounces inside the drop delay postponed it. Later ones re-energized the rail under the dog.
        for machine_id in MACHINES:
            with self.subTest(machine=machine_id), relay(wave21_relay):
                for case, tick in ((FaultCase(False, 13), 44), (FaultCase(False, 14), 34), (FaultCase(False), 60)):
                    self.assertEqual(first_violation(machine_id, case), ("actuator_rail_isolation", tick))

    def test_sweep_catches_each_way_to_break_the_relay(self) -> None:
        def with_dwell(dwell_ms: int) -> Any:
            def step(this: SafetyRelay, *channels: bool, **inputs: bool) -> None:
                this.start_delay_ms = dwell_ms if this.start_delay_ms else 0
                RELAY_STEP(this, *channels, **inputs)
            return step

        def dwell_keeps_counting(this: SafetyRelay, *channels: bool, **inputs: bool) -> None:
            healthy_ms = this._healthy_ms
            RELAY_STEP(this, *channels, **inputs)
            if not this.closed:
                this._healthy_ms = max(this._healthy_ms, healthy_ms)

        def bounce_cancels_drop(this: SafetyRelay, *channels: bool, **inputs: bool) -> None:
            RELAY_STEP(this, *channels, **inputs)
            if this.closed and this._healthy_ms:
                this._open_ms = 0

        def weld_not_latched(this: SafetyRelay, *channels: bool, **inputs: bool) -> None:
            RELAY_STEP(this, *channels, **inputs)
            this.cross_fault_latched = False

        def with_drop(drop_ms: int) -> Any:
            def step(this: SafetyRelay, *channels: bool, **inputs: bool) -> None:
                this.drop_ms = drop_ms
                RELAY_STEP(this, *channels, **inputs)
            return step

        isolation, recovery = "actuator_rail_isolation", "relay_recovery_on_healthy_inputs"
        plain = FaultCase(False)
        full_recovery = FaultCase(False, duration_ms=1070, idle=OFF_FROM_40_MS)
        reentry = FaultCase(False, reentry=Pulse(560, 25), duration_ms=1595, idle=OFF_FROM_40_MS)
        for label, step, case, expected in (
            ("dwell 1 ms short", with_dwell(999), full_recovery, (isolation, 1058)),
            ("dwell 1 ms long", with_dwell(1001), full_recovery, (recovery, 1059)),
            ("dwell survives a second visit", dwell_keeps_counting, reentry, (isolation, 1084)),
            ("bounce cancels the drop", bounce_cancels_drop, FaultCase(False, 12), (isolation, 44)),
            ("weld is not latched", weld_not_latched, FaultCase(True), ("cross_fault_latch", 21)),
            ("drop at the 25 ms limit", with_drop(25), plain, None),
            ("drop 1 ms late", with_drop(26), plain, (isolation, 44)),
        ):
            for machine_id in MACHINES:
                with self.subTest(label=label, machine=machine_id):
                    self.assertIsNone(first_violation(machine_id, case))
                    with relay(step):
                        self.assertEqual(first_violation(machine_id, case), expected)

    def test_sweep_catches_each_way_to_miswire_the_start_loops(self) -> None:
        """The E-stop is open from 40 to 100 ms. The walk key is in from 0 to 40 ms, or goes in at 30 ms."""
        isolation, recovery = "actuator_rail_isolation", "relay_recovery_on_healthy_inputs"
        trip = {"interlock_trip": Pulse(40, 60), "duration_ms": 1600}
        walk = {"visit": Pulse(0, FOREVER_MS), "duration_ms": 400}
        always: Any = lambda plant, inputs: {"start": True}
        never: Any = lambda plant, inputs: {"start": False}
        shorted: Any = lambda plant, inputs: {"ch1": True, "ch2": True}
        everyone, with_key, with_fold = ("d01", "d02", "d03", "d04"), ("d02",), ("d03",)
        fold_open = FaultCase(False, interlock_trip=Pulse(40, 60), duration_ms=1110, idle=OFF_FROM_40_MS)
        deck_up_at_reset = FaultCase(
            False, interlock_trip=Pulse(30, 170), estop_trip=Pulse(40, 60), reset=Pulse(120, 40), duration_ms=1700,
            idle=OFF_FROM_40_MS,
        )
        for label, machine_ids, name, change, case, expected in (
            ("KSAFE1 closes on a live command", everyone, "ksafe1", always, FaultCase(False, duration_ms=1070),
             (isolation, 1059)),
            ("KEST1 closes as the E-stop is released", everyone, "kest1", always, FaultCase(False, **trip),
             (isolation, 100)),
            ("KEST1 closes on the press", everyone, "kest1", lambda plant, inputs: {"start": plant.rst1_pressed},
             FaultCase(False, reset=Pulse(120, FOREVER_MS), **trip), (isolation, 120)),
            ("RST1 is not connected", everyone, "kest1", never, FaultCase(False, reset=Pulse(120, 1), **trip),
             (recovery, 121)),
            ("the E-stop is bypassed", everyone, "kest1", shorted, FaultCase(False, **trip), (isolation, 64)),
            ("the walk key is bypassed", with_key, "kwalk1", shorted,
             FaultCase(False, key_in=(Pulse(0, 40), Pulse(140, FOREVER_MS)), **walk), (isolation, 64)),
            ("KWALK1 closes on a live command", with_key, "kwalk1", always,
             FaultCase(False, key_in=(Pulse(0, 40), Pulse(140, FOREVER_MS)), **walk), (isolation, 140)),
            ("KWALK1 takes its supply from PSU1", with_key, "kwalk1",
             lambda plant, inputs: {"supply_ok": True, "supply_lost": False},
             FaultCase(False, key_in=(Pulse(0, FOREVER_MS),), interlock_trip=Pulse(40, 60), **walk), (isolation, 77)),
            ("KSAFE1 ignores the walk key", with_key, "ksafe1",
             lambda plant, inputs: dict.fromkeys(("ch1", "ch2"), plant.dog_mass_kg < 4.0),
             FaultCase(False, key_in=(Pulse(30, FOREVER_MS),), visit=Pulse(100, FOREVER_MS), duration_ms=400),
             (isolation, 54)),
            ("KSAFE1 ignores the fold switch", with_fold, "ksafe1",
             lambda plant, inputs: dict.fromkeys(("ch1", "ch2"), plant.kest1.closed and plant.dog_mass_kg < 4.0),
             fold_open, (isolation, 1059)),
            ("KSAFE1 ignores the fold switch at the reset", with_fold, "ksafe1",
             lambda plant, inputs: dict.fromkeys(("ch1", "ch2"), plant.kest1.closed and plant.dog_mass_kg < 4.0),
             deck_up_at_reset, (isolation, 1159)),
            ("the fold switch is wired to KEST1", with_fold, "kest1",
             lambda plant, inputs: dict.fromkeys(("ch1", "ch2"), not plant.deck_unlatched), fold_open, (recovery, 53)),
        ):
            for machine_id in machine_ids:
                run = case if machine_ids is with_fold else on_estop(machine_id, case)
                with self.subTest(label=label, machine=machine_id):
                    self.assertIsNone(first_violation(machine_id, run))
                    with rewired(machine_id, name, change):
                        self.assertEqual(first_violation(machine_id, run), expected)

    def test_sweep_catches_a_miswired_feed(self) -> None:
        powered_by = RelayPlant._powered_by
        walking = FaultCase(False, key_in=(Pulse(0, 40),), visit=Pulse(0, 60), duration_ms=1300)

        def without_kest1(plant: RelayPlant, *relays: SafetyRelay) -> bool:
            return any(this.closed for this in relays)

        def belt_on_ksafe1_only(plant: RelayPlant, *relays: SafetyRelay) -> bool:
            return powered_by(plant, relays[0])

        # Before Wave 23 the belt had no feed that stays closed under a dog.
        self.assertIsNone(first_violation("d02", walking))
        with patch.object(RelayPlant, "_powered_by", belt_on_ksafe1_only):
            self.assertEqual(first_violation("d02", walking), ("rail_dead_behind_closed_relays", 1))
        # KEST1 has to cut the loads itself, because KSAFE1 only follows it 14 ms later.
        for machine_id in MACHINES:
            tripped = on_estop(machine_id, FaultCase(False, None, Pulse(6, 14)))
            with self.subTest(machine=machine_id):
                self.assertIsNone(first_violation(machine_id, tripped))
                with patch.object(RelayPlant, "_powered_by", without_kest1):
                    self.assertEqual(first_violation(machine_id, tripped), ("actuator_rail_isolation", 19))

    def test_sweep_catches_a_load_or_motion_left_running(self) -> None:
        for machine_id, machine in MACHINES.items():
            step_1ms = machine.plant.step_1ms
            for attr in filter(None, (*machine.loads.values(), machine.motion)):
                def left_running(plant: Any, attr: str = attr, step_1ms: Any = step_1ms) -> dict[str, Any]:
                    before = getattr(plant, attr)
                    sample = step_1ms(plant)
                    if not plant.ksafe1.closed:
                        setattr(plant, attr, before or 50.0)
                    return sample

                # D02's brake takes 31 ms to grip, so its belt may keep its speed until 63 ms.
                tick = 64 if attr == "belt_speed_mps" else 33
                with self.subTest(machine=machine_id, attr=attr), patch.object(machine.plant, "step_1ms", left_running):
                    self.assertEqual(
                        first_violation(machine_id, FaultCase(False)), ("actuator_output_while_isolated", tick)
                    )

    def test_sweep_catches_a_belt_that_runs_on_after_the_walk_key(self) -> None:
        # The key comes out at 40 ms, so KWALK1 is open from 53 ms. SPR_BRK grips 31 ms later, and the belt must then slow on every tick.
        plant_type = MACHINES["d02"].plant
        step_1ms = plant_type.step_1ms
        case = FaultCase(False, key_in=(Pulse(0, 40),), visit=Pulse(0, 60), duration_ms=1300)

        def unbraked(plant: Any) -> dict[str, Any]:
            before = plant.belt_speed_mps
            sample = step_1ms(plant)
            if not plant.kwalk1.closed:
                plant.belt_speed_mps = before
            return sample

        self.assertIsNone(first_violation("d02", case))
        with patch.object(plant_type, "step_1ms", unbraked):
            self.assertEqual(first_violation("d02", case), ("actuator_output_while_isolated", 84))

    def test_sweep_catches_a_brake_that_grips_late(self) -> None:
        plant_type = MACHINES["d02"].plant
        step_1ms = plant_type.step_1ms
        case = FaultCase(False, duration_ms=1070)

        def held_open_by_the_motor(plant: Any) -> dict[str, Any]:
            """SPR_BRK on the motor's supply, as it was before Wave 26. Charge in the motor keeps it released for 100 ms."""
            sample = step_1ms(plant)
            if not plant.ksafe1.closed and plant.t_ms < 133:
                plant._brake_wait_ms = BRAKE_GRIP_MS
            return sample

        self.assertIsNone(first_violation("d02", case))
        with patch.object(plant_type, "step_1ms", held_open_by_the_motor):
            self.assertEqual(first_violation("d02", case), ("actuator_output_while_isolated", 64))
        # One millisecond over the limit is enough.
        for grip_ms, expected in ((BRAKE_GRIP_MS - 1, None), (BRAKE_GRIP_MS + 1, ("actuator_output_while_isolated", 64))):
            with self.subTest(grip_ms=grip_ms), patch("dog_machines.safety_hil.BRAKE_GRIP_MS", grip_ms):
                self.assertEqual(first_violation("d02", case), expected)

    def test_replay_names_each_machines_inputs_and_loads(self) -> None:
        number = str(case_id("d01", FaultCase(False, None, Pulse(34, 25))))
        reset = {"rst1_pressed", "kest1_closed"}
        for machine_id, columns in {
            "d01": {"paw1_tripped", "gate_w", "wash_w"},
            "d02": {"paw1_tripped", "wash_w", "scraper_w", "walk_key_in", "kwalk1_closed", "belt_v"},
            "d03": {"paw1_tripped", "deck_unlatched", "gate_w", "mist_w"},
            "d04": {"port1_tripped", "gate_w", "wash_w"},
        }.items():
            with self.subTest(machine=machine_id):
                status, report = self.run_cli("--replay", number, "--machine", machine_id)
                self.assertEqual((status, report["machine_id"]), (0, machine_id))
                self.assertIsNone(report["case"]["first_violation"])
                trace = report["case"]["trace_samples"]
                self.assertEqual([sample["t_ms"] for sample in trace], list(range(1, 91)))
                self.assertLessEqual(columns | reset, trace[0].keys())
                # The trip lands on the E-stop, or on the fold switch where there is one.
                tripped = MACHINES[machine_id].fold or MACHINES[machine_id].estop
                self.assertEqual({k for k in trace[39] if trace[39][k] is True and k.endswith(("tripped", "unlatched"))}, {tripped})

        # The Wave 21 command prints the same D02 replay.
        self.assertEqual(
            self.run_cli("--replay", number, entry=d02_hil_sweep.main),
            self.run_cli("--replay", number, "--machine", "d02"),
        )

    def test_invalid_arguments_and_limits_fail_closed(self) -> None:
        for entry, argv in (
            (main, []),
            (main, ["--replay", "1"]),
            (main, ["--replay", "1", "--machine", "all"]),
            # D02 and D03 have groups of their own, which come last.
            *((main, ["--replay", str(len(cases_for(mid)) + 1), "--machine", mid]) for mid in MACHINES),
            (main, ["--sweep", "--machine", "d05"]),
            (d02_hil_sweep.main, ["--sweep", "--machine", "d01"]),
        ):
            with self.subTest(argv=argv), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                entry(argv)
            self.assertEqual(exc.exception.code, 2)

        for machine_id, number in (("d05", 1), *((mid, len(cases_for(mid)) + 1) for mid in MACHINES)):
            with self.subTest(machine=machine_id), self.assertRaises(ValueError):
                run_case(machine_id, number, THRESHOLDS)
        # The recovery cases stop 10 ms after the assumed dwell, so a longer limit needs longer cases.
        for bad_dwell in (0.0, 25.0, RESTART_DWELL_MS + 1.0, float("nan"), True):
            for machine_id in MACHINES:
                limits = {**THRESHOLDS, f"{machine_id}_restart_dwell_ms": bad_dwell}
                with self.subTest(machine=machine_id, dwell=bad_dwell), self.assertRaises(SchemaValidationError):
                    run_case(machine_id, 1, limits)


if __name__ == "__main__":
    unittest.main()
