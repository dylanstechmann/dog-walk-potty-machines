"""Tests for the wash rules: every order of events in coarse ticks, then the real times on the 1 ms models."""

from __future__ import annotations

import io
import json
import re
import unittest
from collections.abc import Callable
from contextlib import redirect_stdout
from dataclasses import replace
from itertools import product
from typing import Any
from unittest.mock import patch

from dog_machines.belts import BELTS
from dog_machines.ledger import loads_strict_json, repo_root_from_module
from dog_machines.safety_relay import RELAY_DROP_MS
from dog_machines.safety_wiring import RESTART_DWELL_MS
from dog_machines.schemas import validate_status_boundary
from dog_machines.wash_controller import CLEAR_MS, NOTHING, RULES, SKEW_MS, VISIT_MS, Rules, Seen, State, read_dial, step
from dog_machines.wash_sweep import CLEAR, HOLD, PAIRED_WIRES, VISIT, WIRES, explore, main, rehearse

REPO_ROOT = repo_root_from_module()
RESET = [(0.5, 0.7)]  # Every run below starts with a power-up and one press of RST1
WALK = {"key_in": [(2, 20)], "dog": [(3, 19)], "dial_up": [(4, 18)]}
# The part behind each reading.
READS = {
    "kest1": "KEST1", "ksafe1": "KSAFE1",
    "kest1_nc": "KEST1", "ksafe1_nc": "KSAFE1",
    "kwalk1": "KWALK1", "kwalk1_nc": "KWALK1",
    "dial": "DIAL1",
    "deck_down": "STOW1", "deck_up": "STOW1",
    "fan_turns": "FAN1", "filter_clear": "DP1",
    "kcmd1_no": "KCMD1", "kcmd2_no": "KCMD2",
}

Control = Callable[[Rules, State, Seen], tuple[State, frozenset[str]]]


def with_rules(**changes: Any) -> Control:
    return lambda rules, was, seen: step(replace(rules, **changes), was, seen)


def misread(**changes: bool) -> Control:
    """The rules ignore one of the inputs (and its complementary partner when paired)."""
    paired = {"deck_down": "deck_up", "kest1": "kest1_nc", "ksafe1": "ksafe1_nc", "kwalk1": "kwalk1_nc"}
    full = dict(changes)
    for key, val in changes.items():
        if key in paired and paired[key] not in full:
            full[paired[key]] = not val
    return lambda rules, was, seen: step(rules, was, seen._replace(**full))


def after(fix: Callable[[State, State, Seen], State]) -> Control:
    """The rules, but with something else kept in mind at the end of a pass."""

    def control(rules: Rules, was: State, seen: Seen) -> tuple[State, frozenset[str]]:
        now, on = step(rules, was, seen)
        return fix(was, now, seen), on

    return control


def estop_keeps_the_visit(rules: Rules, was: State, seen: Seen) -> tuple[State, frozenset[str]]:
    return step(rules, was, seen) if seen.kest1 else (was._replace(armed=True, run_ms=0, clear_ms=0), NOTHING)


def fold_keeps_the_visit(rules: Rules, was: State, seen: Seen) -> tuple[State, frozenset[str]]:
    folded = seen.kest1 and was.armed and not seen.deck_down
    return (was._replace(run_ms=0, clear_ms=0), NOTHING) if folded else step(rules, was, seen)


def commands_outlast_the_relay(rules: Rules, was: State, seen: Seen) -> tuple[State, frozenset[str]]:
    interrupted = seen.kest1 and was.armed and seen.deck_down and not seen.ksafe1 and was.run_ms > 0
    return step(rules, was, seen._replace(ksafe1=True, ksafe1_nc=False) if interrupted else seen)


def bad_air_stops_a_wash(rules: Rules, was: State, seen: Seen) -> tuple[State, frozenset[str]]:
    return step(rules, was if seen.fan_turns else was._replace(run_ms=0), seen)


def on_deck(now: State, seen: Seen) -> bool:
    return seen.kest1 and now.armed and not seen.ksafe1


class TestWashRules(unittest.TestCase):
    def test_every_order_of_events_runs_what_it_should(self) -> None:
        # The counts are here so that a check that starts skipping events shows up (with skew_ms=2).
        for machine_id, states in (("d01", 2363), ("d02", 12088), ("d03", 3706), ("d04", 2363), ("d06", 13456)):
            with self.subTest(machine=machine_id):
                result = explore(machine_id)
                self.assertIsNone(result["problem"], result)
                self.assertEqual(result["states"], states)
                self.assertGreater(result["washes_started"], 0)
                self.assertEqual(result["walks_started"] > 0, machine_id in ("d02", "d06"))

    def test_wrong_rules_are_caught(self) -> None:
        wrong_loads = "the loads are not the ones called for"
        for name, machine_id, control, problem in (
            ("the E-stop keeps the visit", "d01", estop_keeps_the_visit, wrong_loads),
            ("the E-stop keeps the visit", "d03", estop_keeps_the_visit, wrong_loads),
            ("a fold keeps the visit", "d03", fold_keeps_the_visit, wrong_loads),
            ("the fold switch goes unread", "d03", misread(deck_down=True), wrong_loads),
            ("the filter goes unread", "d02", misread(filter_clear=True), wrong_loads),
            ("the blower goes unread", "d02", misread(fan_turns=True), wrong_loads),
            ("the relays are never seen to open", "d01", lambda r, was, seen: step(r, was._replace(armed=True), seen), wrong_loads),
            ("the wait does not start again", "d01", after(lambda was, now, seen: now._replace(clear_ms=was.clear_ms) if on_deck(now, seen) else now), wrong_loads),
            ("a command outlasts the relay", "d01", commands_outlast_the_relay, wrong_loads),
            ("a command outlasts the relay", "d02", commands_outlast_the_relay, wrong_loads),
            ("one visit washes for ever", "d01",
             after(lambda was, now, seen: now._replace(owed=True) if seen.kest1 and seen.ksafe1 and was.run_ms and not now.run_ms else now), wrong_loads),
            ("the belt starts with the dial up", "d02",
             lambda r, was, seen: step(r, was._replace(dial_zeroed=True) if seen.kwalk1 else was, seen), wrong_loads),
            ("an old zero on the dial still counts", "d02",
             after(lambda was, now, seen: now._replace(dial_zeroed=now.dial_zeroed or was.dial_zeroed)), wrong_loads),
            ("a wash picks up where it stopped", "d01",
             after(lambda was, now, seen: now._replace(run_ms=was.run_ms) if seen.kest1 and now.armed and now.owed and was.run_ms and not now.run_ms else now), wrong_loads),
            ("a short visit cancels a wash", "d04",
             after(lambda was, now, seen: now._replace(owed=now.open_ms == VISIT) if on_deck(now, seen) else now), wrong_loads),
            ("a stopped blower cuts a wash short", "d02", bad_air_stops_a_wash, wrong_loads),
            ("a reset counts as a visit", "d01", with_rules(visit_ms=1), wrong_loads),
            ("a reset counts as a visit", "d03", with_rules(visit_ms=2), wrong_loads),
            ("the wait is too short", "d01", with_rules(clear_ms=1), wrong_loads),
            ("the wait is too long", "d01", with_rules(clear_ms=CLEAR + 1), wrong_loads),
            ("skew window outlasts KSAFE1 hold and preserves clear_ms", "d01",
             lambda r, was, seen: (
                 lambda now, on: (now._replace(clear_ms=was.clear_ms) if not now.wire_fault and now.bad_ms > was.bad_ms else now, on)
             )(*step(replace(r, skew_ms=HOLD + 1), was, seen)),
             "a broken ksafe1_nc wire starts a load"),
            ("KEST1/STOW1 disagreement preserves pending visit during stagger", "d03",
             after(lambda was, now, seen: was._replace(bad_ms=now.bad_ms, dial_zeroed=False)
                   if not now.wire_fault and now.bad_ms > was.bad_ms else now),
             "a broken deck_up wire starts a load"),
            ("complementary NC wires go unread", "d01",
             lambda r, was, seen: step(r, was, seen._replace(kest1_nc=not seen.kest1, ksafe1_nc=not seen.ksafe1)),
             "a shorted ksafe1 wire starts a load"),
            ("D06 counts pause between RST1 #1 and RST1 #2 as a visit", "d06",
             lambda r, was, seen: step(r, was._replace(ready=True) if was.armed else was, seen),
             wrong_loads),
            ("D06 blower goes unread", "d06", misread(fan_turns=True), wrong_loads),
            ("D06 belt starts with the dial up", "d06",
             lambda r, was, seen: step(r, was._replace(dial_zeroed=True) if seen.kwalk1 else was, seen), wrong_loads),
            ("D06 command outlasts the relay", "d06", commands_outlast_the_relay, wrong_loads),
            ("D06 broken ksafe1_nc wire skips clear wait", "d06",
             after(lambda was, now, seen: now._replace(clear_ms=was.clear_ms) if not now.wire_fault and now.bad_ms > was.bad_ms else now),
             "a broken ksafe1_nc wire starts a load"),
        ):
            with self.subTest(name=name, machine=machine_id):
                result = explore(machine_id, control=control)
                self.assertEqual(result["problem"], problem)
                self.assertTrue(result["events"])

    def assert_runs(self, machine_id: str, seconds: float, expected: list[tuple[float, str]], **events: Any) -> None:
        """Compare a 1 ms run with the changes expected of it. A step may be 5 ms off, for the ticks between the relays."""
        found = rehearse(machine_id, seconds, **{"rst1": RESET, **events})
        with self.subTest(machine=machine_id, events=events):
            self.assertEqual([loads for _, loads in found], [loads for _, loads in expected], found)
            for (at, _), (wanted, _) in zip(found, expected):
                self.assertAlmostEqual(at, wanted, delta=0.005)

    def test_times_on_the_1_ms_models(self) -> None:
        def wash(machine_id: str, clear_at: float) -> list[tuple[float, str]]:
            """The whole wash for a deck that clears at that second. KSAFE1 closes 1 s later, and the wait follows."""
            at, changes = clear_at + 1.0 + CLEAR_MS / 1000.0, []
            for length_ms, loads in RULES[machine_id].steps:
                changes.append((at, " ".join(sorted(loads))))
                at += length_ms / 1000.0
            return [*changes, (at, "")]

        for machine_id in ("d01", "d03", "d04"):
            self.assert_runs(machine_id, 55, wash(machine_id, 15), dog=[(3, 15)])
        self.assertEqual([at for at, _ in wash("d01", 15)], [26.0, 31.0, 51.0])
        walked = [(4.0, "BELT_M"), (18.0, "")]
        self.assert_runs("d02", 70, [*walked, *wash("d02", 20)], **WALK)

        # A dog back on the deck stops the rinse. The whole wash runs once it has gone, even after a short visit.
        drop = RELAY_DROP_MS / 1000.0
        self.assert_runs("d01", 75, [(26.0, "GATE_M"), (31.0, "WASH_V"), (35.0 + drop, ""), *wash("d01", 37)], dog=[(3, 15), (35, 37)])
        # A hop off the deck for less than the wait starts the wait again.
        self.assert_runs("d01", 60, wash("d01", 24), dog=[(3, 15), (22, 24)])
        # Too short to be a visit.
        self.assert_runs("d01", 20, [], dog=[(3, 6.5)])

        # A person did something to the machine after the visit, so nothing starts. Each run goes on well past the wait.
        self.assert_runs("d01", 40, [], dog=[(3, 15)], estop=[(20, 21)], rst1=[*RESET, (22, 22.3)])
        self.assert_runs("d01", 45, [], dog=[(3, 15)], mains_off=[(20, 25)], rst1=[*RESET, (27, 27.3)])
        self.assert_runs("d01", 40, [], dog=[(3, 15)], restart=[(20, 20.01)])
        self.assert_runs("d03", 45, [], dog=[(3, 15)], deck_up=[(20, 27)])
        self.assert_runs("d01", 35, [], estop=[(5, 15)], rst1=[*RESET, (18, 18.3)])
        self.assert_runs("d03", 35, [], deck_up=[(5, 15)])

        # D02's blower stops before the wash, or during it.
        self.assert_runs("d02", 50, walked, **WALK, fan_stopped=[(25, 35)])
        self.assert_runs("d02", 45, walked, **WALK, filter_clogged=[(25, 26)])
        self.assert_runs("d02", 70, [*walked, *wash("d02", 20)], **WALK, fan_stopped=[(35, 40)])
        # The dial is up before the key goes in, so the belt waits until it has been at zero.
        self.assert_runs("d02", 20, [(10.0, "BELT_M"), (18.0, "")], key_in=[(2, 40)], dog=[(3, 40)], dial_up=[(1, 8), (10, 18)])
        # The key comes out with the dial still up, and goes back in.
        self.assert_runs("d02", 20, [(4.0, "BELT_M"), (10.0 + drop, "")], key_in=[(2, 10), (12, 40)], dog=[(3, 40)], dial_up=[(4, 30)])

        # D06 manual-reset rules: a 10 s pause between RST1 #1 (KEST1) and RST1 #2 (KSAFE1) must start NOTHING (ready latch).
        self.assert_runs("d06", 35, [], rst1=[*RESET, (11.0, 11.2)])
        # D06 full wash: after RST1 #2 arms ready=True, a dog visits (12..22 s), leaves, operator presses RST1 #3 (24.0..24.2 s),
        # and after the 10 s clear wait (at 34.2 s), CONV_M+MAC_P runs for 15 s (to 49.2 s) then CONV_M+UVC_H for 25 s (to 74.2 s).
        self.assert_runs(
            "d06", 80,
            [(34.2, "CONV_M MAC_P"), (49.2, "CONV_M UVC_H"), (74.2, "")],
            rst1=[*RESET, (1.5, 1.7), (24.0, 24.2)], dog=[(12, 22)],
        )
        # D06 walk + DIAL1 zero-start guard + stopped FAN1 before vs during wash.
        d06_walk = {"rst1": [*RESET, (1.5, 1.7), (22.0, 22.2)], "key_in": [(2, 20)], "dog": [(3, 19)], "dial_up": [(4, 18)]}
        d06_walked = [(4.0, "CONV_M"), (18.0, "")]
        self.assert_runs("d06", 80, [*d06_walked, (32.2, "CONV_M MAC_P"), (47.2, "CONV_M UVC_H"), (72.2, "")], **d06_walk)
        self.assert_runs("d06", 60, d06_walked, **d06_walk, fan_stopped=[(25, 35)])
        self.assert_runs("d06", 80, [*d06_walked, (32.2, "CONV_M MAC_P"), (47.2, "CONV_M UVC_H"), (72.2, "")], **d06_walk, fan_stopped=[(35, 40)])
        self.assert_runs("d06", 20, [(10.0, "CONV_M"), (18.0, "")], key_in=[(2, 40)], dog=[(3, 40)], dial_up=[(1, 8), (10, 18)])
        # D06 E-stop clears a pending visit, and walk-only (KWALK1 closing without prior RST1 #2) arms ready=True.
        self.assert_runs("d06", 55, [], rst1=[*RESET, (1.5, 1.7), (24.0, 24.2), (26.0, 26.2)], dog=[(12, 22)], estop=[(23, 23.5)])
        self.assert_runs(
            "d06", 80,
            [*d06_walked, (32.2, "CONV_M MAC_P"), (47.2, "CONV_M UVC_H"), (72.2, "")],
            rst1=[*RESET, (22.0, 22.2)], key_in=[(2, 20)], dog=[(3, 19)], dial_up=[(4, 18)],
        )

    def test_shorted_and_broken_paired_status_wires_latch_safe_and_tolerate_stagger(self) -> None:
        # Jammed on since power-up, any paired status wire latches a wire fault the moment its contact disagrees
        # (immediately at power-up for NO wires, or on first actuation for NC wires whose startup state is high).
        for machine_id, wires in PAIRED_WIRES.items():
            for wire in wires:
                if wire == "kwalk1_nc":
                    events: dict[str, Any] = dict(WALK)
                elif wire == "deck_down":
                    events = {"deck_up": [(5, 20)]}
                elif machine_id == "d06":
                    events = {"rst1": [*RESET, (1.5, 1.7), (20.0, 20.2)], "dog": [(3, 15)]}
                else:
                    events = {"dog": [(3, 15)]}
                with self.subTest(phase="startup_jam", machine=machine_id, wire=wire):
                    self.assert_runs(machine_id, 40, [], **events, jam=(wire, 0.0))

        # The Wave 29 single-shorted-wire attacks AND open-circuit breaks on NC/NO wires now start NOTHING:
        # the complementary pair disagrees and latches wire_fault until power is cycled.
        for name, changes in (
            ("a reset, with KEST1 Y32 shorted to +24 V",
             rehearse("d01", 40, estop=[(5, 20)], rst1=[*RESET, (22, 22.3)], jam=("kest1", 1.0))),
            ("lowering the deck, with STOW1 NC shorted to +24 V",
             rehearse("d03", 40, rst1=RESET, deck_up=[(5, 20)], jam=("deck_down", 0.1))),
            ("a visit, with KSAFE1 Y32 shorted to +24 V trying to cut the 10 s wait short",
             rehearse("d01", 35, rst1=RESET, dog=[(3, 18.5)], jam=("ksafe1", 10.0))),
            ("walk key with KWALK1 Y32 shorted to +24 V",
             rehearse("d02", 20, rst1=RESET, key_in=[(4, 15)], dog=[(5, 14)], dial_up=[(2, 6), (8, 10)], jam=("kwalk1", 0.1))),
            ("a visit with KSAFE1 NC aux shorted to +24 V",
             rehearse("d01", 55, rst1=RESET, dog=[(3, 15)], jam=("ksafe1_nc", 10.0))),
            ("startup with KEST1 NC aux broken open before RST1",
             rehearse("d01", 55, rst1=RESET, dog=[(3, 15)], break_wire=("kest1_nc", 0.0))),
            ("E-stop after a visit with KEST1 NC aux broken open",
             rehearse("d01", 55, estop=[(20, 21)], rst1=[*RESET, (22, 22.3)], dog=[(3, 15)], break_wire=("kest1_nc", 10.0))),
            ("D03 fold with STOW1 NO broken open",
             rehearse("d03", 45, rst1=RESET, deck_up=[(5, 20)], break_wire=("deck_up", 1.0))),
            ("D03 brief (<50 ms) deck bounce after visit with STOW1 NO broken open",
             rehearse("d03", 45, rst1=RESET, dog=[(3, 10)], deck_up=[(12.0, 12.03)], break_wire=("deck_up", 1.0))),
            ("D03 brief (<50 ms) deck bounce after visit with STOW1 NC shorted to +24 V",
             rehearse("d03", 45, rst1=RESET, dog=[(3, 10)], deck_up=[(12.0, 12.03)], jam=("deck_down", 1.0))),
            ("D01 brief (<50 ms) E-stop+reset after visit with KEST1 NC broken open",
             rehearse("d01", 45, rst1=[*RESET, (12.01, 12.035)], dog=[(3, 10)], estop=[(12.0, 12.01)], break_wire=("kest1_nc", 1.0))),
            ("D01 brief (<50 ms) E-stop+reset after visit with KEST1 Y32 shorted to +24 V",
             rehearse("d01", 45, rst1=[*RESET, (12.01, 12.035)], dog=[(3, 10)], estop=[(12.0, 12.01)], jam=("kest1", 1.0))),
            ("D06 visit with KSAFE1 NC aux shorted to +24 V",
             rehearse("d06", 55, rst1=[*RESET, (1.5, 1.7), (20.0, 20.2)], dog=[(3, 15)], jam=("ksafe1_nc", 10.0))),
            ("D06 visit with KSAFE1 NC aux broken open",
             rehearse("d06", 55, rst1=[*RESET, (1.5, 1.7), (20.0, 20.2)], dog=[(3, 15)], break_wire=("ksafe1_nc", 10.0))),
            ("D06 walk key with KWALK1 Y32 shorted to +24 V",
             rehearse("d06", 20, rst1=RESET, key_in=[(4, 15)], dog=[(5, 14)], dial_up=[(2, 6), (8, 10)], jam=("kwalk1", 0.1))),
        ):
            with self.subTest(attack=name):
                self.assertEqual(changes, [], f"{name} started loads: {changes}")

        # Switching stagger on KSAFE1: < SKEW_MS (49 ms) pauses outputs without latching wire_fault or losing a pending wash,
        # resets clear_ms and run_ms to 0, and leaky-bucket decay clears bad_ms gradually while catching chattering faults.
        rules = RULES["d01"]
        st = State(armed=True, owed=True, clear_ms=rules.clear_ms - 10, run_ms=50)
        for _ in range(SKEW_MS - 1):
            st, out = step(rules, st, Seen(True, True, kest1_nc=False, ksafe1_nc=True))
            self.assertEqual(out, NOTHING)
            self.assertEqual((st.clear_ms, st.run_ms), (0, 0))
            self.assertFalse(st.wire_fault)
            self.assertTrue(st.owed)
        # On D06, an E-stop during an active KCMD dropout (cmd_on=False while KCMD1/2 NO are still dropping out)
        # must enter the EDM dropout branch (bad_ms == 1) and clear ready=False immediately.
        d06_rules = RULES["d06"]
        st6_estop, out6 = step(
            d06_rules,
            State(armed=True, ready=True, owed=True, cmd_on=False, run_ms=10),
            Seen(False, False, kest1_nc=True, ksafe1_nc=True, kcmd1_no=True, kcmd2_no=True),
        )
        self.assertEqual((out6, st6_estop.ready, st6_estop.owed, st6_estop.bad_ms), (NOTHING, False, False, 1))
        self.assertEqual(st.bad_ms, SKEW_MS - 1)
        # One valid tick decays bad_ms by 1 (not instant reset), keeping owed intact.
        st, out = step(rules, st, Seen(True, True, kest1_nc=False, ksafe1_nc=False))
        self.assertEqual((st.bad_ms, st.wire_fault, st.owed), (SKEW_MS - 2, False, True))
        # Zero or negative bad_ms always clamps at 0 on a valid tick (never decrements negative).
        for bad_in in (0, -1):
            clamped, _ = step(rules, State(armed=True, bad_ms=bad_in), Seen(True, True, kest1_nc=False, ksafe1_nc=False))
            self.assertEqual(clamped.bad_ms, 0)
        # Chattering fault (2 more bad ticks after 1 good tick) hits SKEW_MS and latches wire_fault, wiping owed.
        st, out = step(rules, st, Seen(True, True, kest1_nc=False, ksafe1_nc=True))
        self.assertEqual((st.bad_ms, st.wire_fault, out), (SKEW_MS - 1, False, NOTHING))
        st, out = step(rules, st, Seen(True, True, kest1_nc=False, ksafe1_nc=True))
        self.assertTrue(st.wire_fault)
        self.assertFalse(st.owed)
        self.assertEqual(out, NOTHING)
        st, out = step(rules, st, Seen(True, True, kest1_nc=False, ksafe1_nc=False))
        self.assertEqual((st.wire_fault, out), (True, NOTHING))

        # Any KEST1 or STOW1 disagreement wipes pending visits immediately on tick 1 (never preserves owed).
        for label, bad_seen in (
            ("KEST1 both high", Seen(True, True, kest1_nc=True, ksafe1_nc=False)),
            ("KEST1 both low", Seen(False, True, kest1_nc=False, ksafe1_nc=False)),
            ("STOW1 both low", Seen(True, True, kest1_nc=False, ksafe1_nc=False, deck_down=False, deck_up=False)),
            ("STOW1 both high", Seen(True, True, kest1_nc=False, ksafe1_nc=False, deck_down=True, deck_up=True)),
        ):
            with self.subTest(immediate_wipe=label):
                pending = State(armed=True, open_ms=100, clear_ms=rules.clear_ms - 1, owed=True, run_ms=50)
                after_tick, out = step(rules, pending, bad_seen)
                self.assertEqual(out, NOTHING)
                self.assertEqual((after_tick.owed, after_tick.open_ms, after_tick.clear_ms, after_tick.run_ms), (False, 0, 0, 0))
                self.assertEqual((after_tick.bad_ms, after_tick.wire_fault), (1, False))

        # 1 ms plant stagger: 30 ms relay switching skew on D01 completes a normal wash; 60 ms (>= SKEW_MS) latches safe.
        self.assertEqual(
            [loads for _, loads in rehearse("d01", 55, rst1=RESET, dog=[(3, 15)], skew=("ksafe1_nc", 30))],
            ["GATE_M", "WASH_V", ""],
        )
        self.assertEqual(
            rehearse("d01", 55, rst1=RESET, dog=[(3, 15)], skew=("ksafe1_nc", 60)),
            [],
        )
        # D02 1 ms walk-key skew: 30 ms stagger on kwalk1_nc completes walk + wash; 50 ms (>= SKEW_MS) latches safe.
        self.assertEqual(
            [loads for _, loads in rehearse("d02", 70, rst1=RESET, **WALK, skew=("kwalk1_nc", 30))],
            ["BELT_M", "", "BELT_M SCRP_M", "BELT_M WASH_V", ""],
        )
        self.assertEqual(
            rehearse("d02", 70, rst1=RESET, **WALK, skew=("kwalk1_nc", 50)),
            [],
        )
        # D06 1 ms ksafe1_nc skew: 30 ms stagger completes wash; 50 ms (>= SKEW_MS) latches safe.
        self.assertEqual(
            [loads for _, loads in rehearse("d06", 80, rst1=[*RESET, (1.5, 1.7), (24.0, 24.2)], dog=[(12, 22)], skew=("ksafe1_nc", 30))],
            ["CONV_M MAC_P", "CONV_M UVC_H", ""],
        )
        self.assertEqual(
            rehearse("d06", 80, rst1=[*RESET, (1.5, 1.7), (24.0, 24.2)], dog=[(12, 22)], skew=("ksafe1_nc", 50)),
            [],
        )
        # D02 walk-key overlap (ksafe1=True, kwalk1=True for 13 ms while KSAFE1 drops) never false-latches wire_fault.
        d02_rules = RULES["d02"]
        st2 = State(armed=True)
        for _ in range(20):
            st2, out2 = step(d02_rules, st2, Seen(True, True, kest1_nc=False, ksafe1_nc=False, kwalk1=True, kwalk1_nc=False))
            self.assertEqual((out2, st2.wire_fault), (NOTHING, False))

    def test_kcmd_edm_runtime_monitoring_catches_welds_and_shorts(self) -> None:
        # Negative control: explore() starts unfaulted then injects a stuck EDM wire from every reachable state;
        # real step() latches wire_fault after the fault (bounding washes/walks to pre-fault states only),
        # whereas a mutant that ignores kcmd1_no/kcmd2_no keeps starting loads after the fault too.
        ignore_edm: Control = lambda r, was, seen: step(
            r, was, seen._replace(kcmd1_no=was.cmd_on, kcmd2_no=was.cmd_on)
        )
        for mid in ("d01", "d02", "d06"):
            for wire in ("kcmd1_no", "kcmd2_no"):
                with self.subTest(phase="explore_edm", machine=mid, wire=wire):
                    real_res = explore(mid, stuck=wire)
                    self.assertIsNone(real_res["problem"])
                    mutant_res = explore(mid, stuck=wire, control=ignore_edm)
                    self.assertGreater(mutant_res["washes_started"], real_res["washes_started"])
                    if mid in ("d02", "d06"):
                        self.assertGreater(mutant_res["walks_started"], real_res["walks_started"])
            # Direct step() check: stuck-high EDM wire while idle latches wire_fault at SKEW_MS, whereas ignore_edm starts loads.
            rules = RULES[mid]
            real_st = State(armed=True, owed=True, clear_ms=rules.clear_ms - SKEW_MS - 5, ready=rules.manual_ksafe_reset)
            mut_st = real_st
            mut_ran = False
            for _ in range(SKEW_MS + 10):
                seen_stuck = Seen(True, True, kest1_nc=False, ksafe1_nc=False, kcmd1_no=True, kcmd2_no=False)
                real_st, real_out = step(rules, real_st, seen_stuck)
                self.assertEqual(real_out, NOTHING)
                mut_st, mut_out = ignore_edm(rules, mut_st, seen_stuck)
                mut_ran = mut_ran or bool(mut_out)
            self.assertTrue(real_st.wire_fault)
            self.assertTrue(mut_ran and not mut_st.wire_fault)

        # 1 ms rehearse(): idle shorted EDM wire starts nothing.
        for wire in ("kcmd1_no", "kcmd2_no"):
            self.assertEqual(rehearse("d01", 55, rst1=RESET, dog=[(3, 15)], jam=(wire, 1.0)), [])
            self.assertEqual(rehearse("d02", 70, rst1=RESET, **WALK, jam=(wire, 1.0)), [])
            self.assertEqual(rehearse("d06", 70, rst1=[*RESET, (1.5, 1.7), (22.0, 22.2)], **WALK, jam=(wire, 1.0)), [])

        # 1 ms rehearse(): dormant KCMD1 or KCMD2 NC weld blocks its 33-34 NO EDM contact, latching off at SKEW_MS (50 ms)
        # and blocking all subsequent visits until power is cycled.
        for weld in ({"kcmd1_welded_closed": True}, {"kcmd2_welded_closed": True}):
            with self.subTest(phase="rehearse_d01_weld", weld=weld):
                found = rehearse("d01", 75, rst1=RESET, dog=[(3, 15), (30, 40)], **weld)
                self.assertEqual([loads for _, loads in found], ["GATE_M", ""])
                self.assertAlmostEqual(found[0][0], 26.0, delta=0.005)
                self.assertAlmostEqual(found[1][0] - found[0][0], SKEW_MS / 1000.0, delta=0.002)
            with self.subTest(phase="rehearse_d02_weld", weld=weld):
                found2 = rehearse("d02", 70, rst1=RESET, **WALK, **weld)
                self.assertEqual([loads for _, loads in found2], ["BELT_M", ""])
                self.assertAlmostEqual(found2[0][0], 4.0, delta=0.005)
                self.assertAlmostEqual(found2[1][0] - found2[0][0], SKEW_MS / 1000.0, delta=0.002)
            with self.subTest(phase="rehearse_d06_weld", weld=weld):
                found6 = rehearse("d06", 70, rst1=[*RESET, (1.5, 1.7), (22.0, 22.2)], **WALK, **weld)
                self.assertEqual([loads for _, loads in found6], ["CONV_M", ""])
                self.assertAlmostEqual(found6[0][0], 4.0, delta=0.005)
                self.assertAlmostEqual(found6[1][0] - found6[0][0], SKEW_MS / 1000.0, delta=0.002)

        # A dog stepping back onto the deck during the < 50 ms EDM pickup window cuts outputs immediately on KSAFE1 drop.
        drop = RELAY_DROP_MS / 1000.0
        early_dog = rehearse("d01", 32, rst1=RESET, dog=[(3, 15), (26.005, 29)], kcmd1_welded_closed=True)
        self.assertEqual([loads for _, loads in early_dog], ["GATE_M", ""])
        self.assertAlmostEqual(early_dog[1][0], 26.005 + drop, delta=0.005)
        self.assertLess(early_dog[1][0] - early_dog[0][0], SKEW_MS / 1000.0)

    def test_a_dial_reads_zero_at_its_stop_and_with_a_broken_wire(self) -> None:
        def volts(turn: float, top: float, track: float, bottom: float, pull_down: float, end: float, *, broken: str = "") -> float:
            """DIAL1 between two resistors on 5 V, and the resistor from its wiper to 0 V at MCU1. All in kOhm."""
            if broken in ("5 V", "wiper"):
                return 0.0
            above, below = top + end + track * (1.0 - turn), bottom + end + track * turn
            to_zero = pull_down if broken == "0 V" else below * pull_down / (below + pull_down)
            return 5.0 * to_zero / (above + to_zero)

        # The values are the ones the D02 and D06 manuals give in their parts list, wires, step and power-off check.
        five, twenty = (0.95, 1.05), (0.8, 1.2)
        for code in ("D02", "D06"):
            manual = (REPO_ROOT / "docs" / f"{code}_BUILD_AND_WIRING_MANUAL.md").read_text(encoding="utf-8")
            at_ends = re.findall(r"a ([\d.]+) k(?:Ω|Ohm) resistor (?:in series )?at (?:each end|the dial)", manual)
            self.assertEqual((len(at_ends), len(set(at_ends))), (4, 1), (code, at_ends))
            [at_end, whole_track, to_ground] = map(float, [
                at_ends[0], *re.findall(r"a ([\d.]+) kΩ linear potentiometer", manual), *re.findall(r"Fit ([\d.]+) kOhm from this input to 0 V", manual),
            ])
            ideal = (at_end, whole_track, at_end, to_ground, 0.0)
            self.assertIn(f"The dial reads from about {at_end:g} to {at_end + whole_track:g} kOhm.", manual)
            self.assertIn(f"Reads about {volts(0.0, *ideal):.1f} to {volts(1.0, *ideal):.1f} V while all three wires are sound.", manual)
            for top, track, bottom, pull_down, end in product(five, twenty, five, five, (0.0, 0.1)):
                parts = (at_end * top, whole_track * track, at_end * bottom, to_ground * pull_down, end)
                with self.subTest(code=code, parts=parts):
                    turned = [read_dial(volts(n / 20.0, *parts)) for n in range(21)]
                    self.assertEqual((turned[0], turned[-1]), (0.0, 1.0))
                    self.assertEqual(turned, sorted(turned))
                    for broken in ("5 V", "0 V", "wiper"):
                        self.assertEqual({read_dial(volts(n / 20.0, *parts, broken=broken)) for n in range(21)}, {0.0}, broken)
            self.assertAlmostEqual(read_dial(volts(0.5, *ideal)), 0.5, delta=0.01)
            self.assertEqual((read_dial(0.0), read_dial(5.0)), (0.0, 0.0))  # The wiper shorted to either side

    def test_the_rules_use_what_the_harness_wires(self) -> None:
        self.assertEqual(tuple(READS), Seen._fields)
        for machine_id, rules in RULES.items():
            nets = loads_strict_json(REPO_ROOT / "machines" / machine_id / "safety-wiring.json")["nets"]
            reported = {n["from_id"] for n in nets if n["to_id"] == "MCU1" and n["signal_type"] == "status_signal"}
            commanded = {n["to_id"] for n in nets if n["from_id"] == "MCU1" and n["signal_type"] == "non_safety_cmd"}
            with self.subTest(machine=machine_id):
                # TEMP1 is for the heater alone. On D01, the blower's speed only lights LED1.
                self.assertEqual({READS[wire] for wire in WIRES[machine_id]}, reported - {"TEMP1"} - ({"FAN1"} if machine_id == "d01" else set()))
                self.assertEqual(frozenset().union(*(loads for _, loads in rules.steps)), commanded - {"KCMD1", "KCMD2"})
                for _, loads in rules.steps:
                    self.assertFalse(loads & {"GATE_M", "SCRP_M"} and loads & {"WASH_V", "MIST_V"}, loads)
                    self.assertFalse(loads & {"MAC_P"} and loads & {"UVC_H"}, loads)

    def test_the_documents_give_the_same_rules(self) -> None:
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8").split("## What starts a wash (Wave 29)\n")[1].split("\n## ")[0]
        self.assertIn(f"spend {VISIT_MS // 1000} s on the deck, leave, and stay off it for {(RESTART_DWELL_MS + CLEAR_MS) // 1000} s.", readme)
        words = {"waste drum": "GATE_M", "belt": "BELT_M", "scraper": "SCRP_M", "warm rinse": "WASH_V", "warm mist": "MIST_V"}
        printed = {}
        for codes, *cells in re.findall(r"^\| (D0.*?) \| (.+) for (\d+) s \| (.+) for (\d+) s \|$", readme, re.M):
            steps = tuple(
                (int(seconds) * 1000, frozenset(words[word] for word in loads.lower().split(" and ")))
                for loads, seconds in zip(cells[::2], cells[1::2])
            )
            printed.update(dict.fromkeys(codes.lower().split(", "), steps))
        self.assertEqual(printed, {mid: rules.steps for mid, rules in RULES.items() if mid != "d06"})

        hil_md = (REPO_ROOT / "docs" / "SAFETY_HIL_VERIFICATION.md").read_text(encoding="utf-8").split("## What starts a wash\n")[1].split("\n## ")[0]
        hil_printed = {}
        for code, *cells in re.findall(r"^\| (D0\d) \| (`[^|]+`) for `(\d+) s`, then (`[^|]+`) for `(\d+) s` \|$", hil_md, re.M):
            steps = tuple(
                (int(seconds) * 1000, frozenset(re.findall(r"`([A-Z_]+)`", loads)))
                for loads, seconds in zip(cells[::2], cells[1::2])
            )
            hil_printed[code.lower()] = steps
        self.assertEqual(hil_printed, {mid: rules.steps for mid, rules in RULES.items()})

        for machine_id in RULES:
            manual = (REPO_ROOT / "docs" / f"{machine_id.upper()}_BUILD_AND_WIRING_MANUAL.md").read_text(encoding="utf-8")
            section = manual.split("## 6. What the MCU1 Software Must Do\n")[1].split("\n## ")[0]
            named = {title: set(re.findall(r"`([A-Z]\w+)`", duty)) for title, duty in re.findall(r"^- \*\*(.+?)\.\*\* (.+)$", section, re.M)}
            parts = {
                "Power-up": {"KEST1", "KSAFE1", "RST1"},
                "Paired status wires": {"Y32", "KEST1", "KSAFE1", "LED1"},
                "Command-relay EDM": {"KCMD1", "KCMD2", "LED1"},
                "Visit": {"KEST1", "KSAFE1"},
                "Wash": {"KSAFE1"}.union(*(loads for _, loads in RULES[machine_id].steps)),
                "Interruption": {"KSAFE1"}, "No surprise washes": {"KEST1"}, "Heater": {"TEMP1"},
                "Fault light": {"LED1"},
            }
            if machine_id == "d02":
                parts["Power-up"].add("KWALK1")
                parts["Paired status wires"].add("KWALK1")
                parts |= {
                    "Blower and filter": {"FAN1", "DP1"}, "Walk": {"BELT_M", "KWALK1", "DIAL1"}, "Dial": set(),
                    "Impossible reading": {"KSAFE1", "KWALK1"}, "Fault light": {"LED1", "FAN1", "DP1"},
                }
            if machine_id == "d03":
                parts["Paired status wires"].add("STOW1")
                parts["Visit"].add("STOW1")
            if machine_id == "d01":
                parts["Fault light"] = {"LED1", "FAN1"}
            if machine_id == "d06":
                parts["Power-up"].add("KWALK1")
                parts["Paired status wires"].add("KWALK1")
                parts["Visit"] |= {"KWALK1", "RST1"}
                parts["Wash"].add("RST1")
                parts |= {
                    "Blower": {"FAN1"}, "Walk": {"CONV_M", "KWALK1", "DIAL1"}, "Dial": set(),
                    "Impossible reading": {"KSAFE1", "KWALK1"}, "Fault light": {"LED1", "FAN1"},
                }
            with self.subTest(machine=machine_id):
                self.assertEqual(named, parts)
                # Every status wire is used by at least one rule.
                self.assertLessEqual({READS[wire] for wire in WIRES[machine_id]}, set().union(*named.values()))

    def test_the_belt_turns_twice_past_the_scraper_and_four_times_in_the_rinse(self) -> None:
        (scrape_ms, _), (rinse_ms, _) = RULES["d02"].steps
        speeding_up = 0.45**2 / (2 * 2.0)  # metres lost while the drive reaches 0.45 m/s at 2 m/s2, as in the 1 ms model
        turn = BELTS["d02"].path_mm / 1000.0
        self.assertGreaterEqual(0.45 * scrape_ms / 1000.0 - speeding_up, 2 * turn)
        self.assertGreaterEqual(0.45 * rinse_ms / 1000.0, 4 * turn)

    def test_command_line_reports_a_broken_promise(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--machine", "d03"]), 0)
        report = json.loads(out.getvalue())
        validate_status_boundary(report["status_boundary"], "wash_sweep")
        self.assertEqual((list(report["machines"]), report["hardware_status"]), (["d03"], "unmeasured"))
        self.assertEqual((report["machines"]["d03"]["manual_ksafe_reset"], report["machines"]["d03"]["ksafe1_hold"]), (False, HOLD))
        out6 = io.StringIO()
        stub6 = {"states": 1, "steps": 1, "washes_started": 0, "walks_started": 0, "problem": None}
        with patch("dog_machines.wash_sweep.explore", return_value=stub6), redirect_stdout(out6):
            self.assertEqual(main(["--machine", "d06"]), 0)
        rep6 = json.loads(out6.getvalue())
        self.assertEqual((rep6["machines"]["d06"]["manual_ksafe_reset"], rep6["machines"]["d06"]["ksafe1_hold"]), (True, 0))
        with patch("dog_machines.wash_sweep.explore", return_value={"problem": "a load runs under a dog"}), redirect_stdout(io.StringIO()):
            self.assertEqual(main([]), 2)


if __name__ == "__main__":
    unittest.main()
