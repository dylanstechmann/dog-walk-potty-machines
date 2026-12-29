"""Try every order of events on the wash rules, with the same relay models as the D01-D04 fault cases.

Time runs in coarse ticks, so a few thousand states cover every order of events, however long. In each tick a dog can
come or go, the E-stop, reset, walk key, dial and deck can change, power can fail, MCU1 can restart, D02's blower or
filter can fail and any one status wire can break for good. What should happen is worked out from the events alone.
"""

from __future__ import annotations

import argparse
import json
from collections import deque
from itertools import product
from math import ceil
from typing import Any, NamedTuple

from dog_machines.hil_sweep import MACHINES
from dog_machines.safety_relay import SafetyRelay
from dog_machines.safety_wiring import RESTART_DWELL_MS
from dog_machines.schemas import REQUIRED_STATUS_BOUNDARY
from dog_machines.wash_controller import NOTHING, RULES, Rules, Seen, State, step

SCHEMA = "dog-walk-potty-machines/wash-sweep/1"
# Ticks. As on the machines, KSAFE1's hold is well short of a visit, so a reset alone never counts as one.
HOLD, VISIT, CLEAR = 2, 4, 3
# The status wires of each machine, by the reading they carry, then the events only that machine has.
WIRES = {
    "d01": ("kest1", "ksafe1"),
    "d02": ("kest1", "ksafe1", "kwalk1", "dial", "fan_turns", "filter_clear"),
    "d03": ("kest1", "ksafe1", "deck_down"),
    "d04": ("kest1", "ksafe1"),
}
OWN_EVENTS = {"d02": ("key_in", "dial_up", "fan_stopped", "filter_clogged"), "d03": ("deck_up",)}
WALK = frozenset({"BELT_M"})


class Events(NamedTuple):
    """What happens in one tick."""

    dog: bool = False
    estop: bool = False
    rst1: bool = False
    mains_off: bool = False
    restart: bool = False  # MCU1 restarts by itself
    key_in: bool = False
    dial_up: bool = False
    fan_stopped: bool = False
    filter_clogged: bool = False
    deck_up: bool = False


class Watch(NamedTuple):
    """What the events so far call for."""

    armed: bool = False
    quiet: int = 0  # Ticks since anything last kept KSAFE1 open
    stay: int = 0  # Ticks that KSAFE1 has been open
    owed: bool = False
    ran: int = 0  # Wash steps so far
    dial_was_down: bool = False  # In the last tick
    walking: bool = False


def scaled(machine_id: str) -> Rules:
    """The machine's own wash, at one tick a step."""
    return Rules(tuple((1, loads) for _, loads in RULES[machine_id].steps), visit_ms=VISIT, clear_ms=CLEAR)


def expect(rules: Rules, was: Watch, now: Events, *, kest1: bool, kwalk1: bool, jam: bool) -> tuple[Watch, frozenset[str]]:
    """What the next tick should run. A wash starts CLEAR ticks after KSAFE1 closes, and at no other time.

    The dial has to be at zero with KWALK1 already closed. If a wire can jam on, it only has to be at zero.
    """
    dial_down = not now.dial_up and (kwalk1 or jam)
    if now.mains_off or now.restart:
        was = Watch()
    if not kest1 or not was.armed or now.deck_up:
        return Watch(armed=was.armed if kest1 else not now.mains_off, dial_was_down=dial_down), NOTHING
    quiet = 0 if now.dog or now.key_in else min(was.quiet + 1, HOLD + CLEAR)
    if quiet < HOLD:
        stay = min(was.stay + 1, VISIT)
        walking = kwalk1 and now.dial_up and (was.dial_was_down or was.walking)
        after = Watch(True, quiet, stay, was.owed or stay == VISIT, 0, dial_down, walking)
        return after, WALK if walking else NOTHING
    owed = was.owed and (was.ran > 0 or not (now.fan_stopped or now.filter_clogged))
    if owed and quiet >= HOLD + CLEAR - 1:
        if was.ran < len(rules.steps):
            return Watch(True, quiet, owed=True, ran=was.ran + 1, dial_was_down=dial_down), rules.steps[was.ran][1]
        owed = False
    return Watch(True, quiet, owed=owed, dial_was_down=dial_down), NOTHING


def explore(machine_id: str, *, control: Any = step, stuck: str | None = None) -> dict[str, Any]:
    """Follow every order of events from power-up until no new state turns up, or a promise breaks.

    Any one status wire can break, and then loads may only be left out. ``stuck`` names one that can jam on instead.
    That can start a wash nobody asked for. It must not run a load under a dog, other than the belt the dial asks for.
    """
    rules, wires = scaled(machine_id), (stuck,) if stuck else WIRES[machine_id]
    plant = MACHINES[machine_id].plant()
    names = ["kest1", "ksafe1", *(["kwalk1"] if machine_id == "d02" else [])]
    relays = [SafetyRelay(closed=False, drop_ms=1, start_delay_ms=HOLD if name == "ksafe1" else 0) for name in names]
    for name, relay in zip(names, relays):
        setattr(plant, name, relay)
    kinds = ("dog", "estop", "rst1", "mains_off", "restart", *OWN_EVENTS.get(machine_id, ()))
    choices = [Events(**dict(zip(kinds, values))) for values in product((False, True), repeat=len(kinds))]
    # Without power nothing reads the last three, and either fault in the airflow is as good as both.
    choices = [e for e in choices if not (e.mains_off and (e.restart or e.dial_up or e.fan_stopped or e.filter_clogged))]
    choices = [e for e in choices if not (e.fan_stopped and e.filter_clogged)]
    # The relays feel nothing of a restart, the dial or the airflow.
    felt = [e._replace(restart=False, dial_up=False, fan_stopped=False, filter_clogged=False) for e in choices]
    relay_memo: dict[Any, Any] = {}
    control_memo: dict[Any, Any] = {}

    def step_relays(was: tuple, now: Events, command_on: bool) -> tuple[tuple, tuple[bool, ...]]:
        key = (was, now, command_on)
        if key not in relay_memo:
            plant._rst1_was_pressed, plant.rst1_pressed = was[0], now.rst1
            for relay, (relay.closed, relay._open_ms, relay._healthy_ms) in zip(relays, was[1:]):
                pass
            if machine_id == "d02":
                plant.walk_key_in = now.key_in
            plant._step_relays(
                occupied=now.dog, estop_open=now.estop, command_on=command_on, supply_ok=not now.mains_off,
                supply_lost=now.mains_off, **({"guard_open": now.deck_up} if machine_id == "d03" else {}),
            )
            after = (now.rst1, *((r.closed, r._open_ms, min(r._healthy_ms, HOLD)) for r in relays))
            relay_memo[key] = after, tuple(r.closed for r in relays)
        return relay_memo[key]

    start = ((False, *((False, 0, 0) for _ in relays)), State(), Watch(), NOTHING, None)
    came_from: dict[Any, Any] = {start: None}
    todo = deque([start])
    counts = {"states": 0, "steps": 0, "washes_started": 0, "walks_started": 0}
    while todo:
        here = todo.popleft()
        relays_were, control_was, watch, was_on, bad_wire = here
        counts["states"] += 1
        for now, at_relays in zip(choices, felt):
            relays_now, (kest1, ksafe1, *walk) = step_relays(relays_were, at_relays, bool(was_on))
            kwalk1 = walk == [True]
            sound = Seen(kest1, ksafe1, kwalk1, float(now.dial_up), not now.deck_up, not now.fan_stopped, not now.filter_clogged)
            watched, wanted = expect(rules, watch, now, kest1=kest1, kwalk1=kwalk1, jam=bool(stuck))
            # A wire may as well go bad when that first changes a reading.
            for wire in (bad_wire,) if bad_wire else (None, *(w for w in wires if bool(getattr(sound, w)) != bool(stuck))):
                counts["steps"] += 1
                seen = sound._replace(**{wire: type(getattr(sound, wire))(bool(stuck))}) if wire else sound
                key = (State() if now.mains_off or now.restart else control_was, seen)
                if key not in control_memo:
                    control_memo[key] = control(rules, *key)
                memory, on = (State(), NOTHING) if now.mains_off else control_memo[key]
                fed = on if ksafe1 else on & WALK if kwalk1 else NOTHING
                problem = (
                    "a load runs under a dog" if now.dog and not fed <= wanted else
                    "the belt walks with the key out" if fed == WALK and not kwalk1 else
                    None if stuck else
                    "the loads are not the ones called for" if on != wanted and not wire else
                    f"a broken {wire} wire starts a load" if not on <= wanted else
                    "KSAFE1 stays open on a clear deck" if watched.quiet >= HOLD and not ksafe1 else None
                )
                if problem:
                    path = [now]
                    while came_from[here] is not None:
                        here, earlier = came_from[here]
                        path.append(earlier)
                    events = [" ".join(k for k, happens in zip(e._fields, e) if happens) or "nothing" for e in reversed(path)]
                    return {**counts, "problem": problem, "ran": sorted(on), "called_for": sorted(wanted), "events": events}
                counts["washes_started"] += fed != NOTHING and was_on == NOTHING and ksafe1
                counts["walks_started"] += fed != NOTHING and was_on == NOTHING and kwalk1
                after = (relays_now, memory, watched, on, wire)
                if after not in came_from:
                    came_from[after] = (here, now)
                    todo.append(after)
    return {**counts, "problem": None}


# The plant command that switches each load.
COMMANDS = {
    "GATE_M": "mcu_force_gate_cmd", "WASH_V": "mcu_force_wash_cmd", "MIST_V": "mcu_force_mist_cmd",
    "SCRP_M": "mcu_force_scraper_cmd", "BELT_M": "mcu_force_belt_cmd",
}


def rehearse(
    machine_id: str, seconds: float, *, jam: tuple[str, float] = ("", 0.0), **spans: list[tuple[float, float]]
) -> list[tuple[float, str]]:
    """Run the machine's own rules on its 1 ms plant from power-up. ``spans`` says when each event lasts, in seconds.

    ``jam`` names a status wire that jams on, and when. Returns the time of every change in which loads run.
    """
    rules, machine = RULES[machine_id], MACHINES[machine_id]
    plant = machine.plant(kest1=SafetyRelay(closed=False), ksafe1=SafetyRelay(closed=False, start_delay_ms=RESTART_DWELL_MS))
    memory, running, changes, now = State(), "", [], Events()
    edges = {1, *(ceil(at * 1000) for times in spans.values() for span in times for at in span)}
    for ms in range(1, round(seconds * 1000) + 1):
        if ms in edges:
            now = Events(**{name: any(start * 1000 <= ms < end * 1000 for start, end in times) for name, times in spans.items()})
        plant.dog_mass_kg, plant.rst1_pressed, plant.ac_mains_ok = 5.0 * now.dog, now.rst1, not now.mains_off
        setattr(plant, machine.estop, now.estop)
        if machine.fold:
            setattr(plant, machine.fold, now.deck_up)
        if machine_id == "d02":
            plant.walk_key_in, plant.fan_stalled = now.key_in, now.fan_stopped
        plant.step_1ms()
        ksafe1, kwalk1 = plant.ksafe1.closed, machine_id == "d02" and plant.kwalk1.closed
        seen = Seen(plant.kest1.closed, ksafe1, kwalk1, float(now.dial_up), not now.deck_up, not now.fan_stopped, not now.filter_clogged)
        if jam[0] and ms >= jam[1] * 1000:
            seen = seen._replace(**{jam[0]: True})
        memory, on = step(rules, memory, seen) if plant.psu_voltage_v >= 12.0 and not now.restart else (State(), NOTHING)
        for load, command in COMMANDS.items():
            if hasattr(plant, command):
                setattr(plant, command, load in on)
        now_running = " ".join(sorted(on if ksafe1 else on & WALK if kwalk1 else NOTHING))
        if now_running != running:
            running = now_running
            changes.append((ms / 1000, running))
    return changes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--machine", choices=(*WIRES, "all"), default="all", help="Machine to check (default: all).")
    args = parser.parse_args(argv)
    machines = {mid: explore(mid) for mid in (WIRES if args.machine == "all" else (args.machine,))}
    report = {
        "schema": SCHEMA, "status_boundary": dict(REQUIRED_STATUS_BOUNDARY), "hardware_status": "unmeasured",
        "ticks": {"ksafe1_hold": HOLD, "visit": VISIT, "clear_deck": CLEAR}, "machines": machines,
    }
    print(json.dumps(report, indent=2, allow_nan=False))
    return 2 if any(result["problem"] for result in machines.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
