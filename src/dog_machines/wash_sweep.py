"""Try every order of events on the wash rules, with the same relay models as the D01-D04 and D06 fault cases.

Time runs in coarse ticks, so a few thousand states cover every order of events, however long. In each tick a dog can
come or go, the E-stop, reset, walk key, dial and deck can change, power can fail, MCU1 can restart, D02's or D06's
blower or filter can fail, any one status wire can break for good, and any one complementary status wire can short to
+24 V for good. What should happen is worked out from the events alone.
"""

from __future__ import annotations

import argparse
import json
from collections import deque
from itertools import product
from math import ceil
from typing import Any, NamedTuple

from dog_machines.d06_hil import D06PlantSim
from dog_machines.hil_sweep import MACHINES
from dog_machines.safety_relay import SafetyRelay
from dog_machines.safety_wiring import RESTART_DWELL_MS
from dog_machines.schemas import REQUIRED_STATUS_BOUNDARY
from dog_machines.wash_controller import NOTHING, RULES, Rules, Seen, State, step

SCHEMA = "dog-walk-potty-machines/wash-sweep/1"
# Ticks. As on the machines, KSAFE1's hold is well short of a visit, and SKEW = 2 exercises the < skew_ms window.
HOLD, VISIT, CLEAR, SKEW = 2, 4, 3, 2
# The status wires of each machine, by the reading they carry, then monitored (paired & EDM) wires and machine events.
WIRES = {
    "d01": ("kest1", "kest1_nc", "ksafe1", "ksafe1_nc", "kcmd1_no", "kcmd2_no"),
    "d02": (
        "kest1", "kest1_nc", "ksafe1", "ksafe1_nc", "kwalk1", "kwalk1_nc",
        "kcmd1_no", "kcmd2_no", "dial", "fan_turns", "filter_clear",
    ),
    "d03": ("kest1", "kest1_nc", "ksafe1", "ksafe1_nc", "deck_down", "deck_up", "kcmd1_no", "kcmd2_no"),
    "d04": ("kest1", "kest1_nc", "ksafe1", "ksafe1_nc", "kcmd1_no", "kcmd2_no"),
    "d06": (
        "kest1", "kest1_nc", "ksafe1", "ksafe1_nc", "kwalk1", "kwalk1_nc",
        "kcmd1_no", "kcmd2_no", "dial", "fan_turns",
    ),
}
PAIRED_WIRES = {
    "d01": ("kest1", "kest1_nc", "ksafe1", "ksafe1_nc", "kcmd1_no", "kcmd2_no"),
    "d02": ("kest1", "kest1_nc", "ksafe1", "ksafe1_nc", "kwalk1", "kwalk1_nc", "kcmd1_no", "kcmd2_no"),
    "d03": ("kest1", "kest1_nc", "ksafe1", "ksafe1_nc", "deck_down", "deck_up", "kcmd1_no", "kcmd2_no"),
    "d04": ("kest1", "kest1_nc", "ksafe1", "ksafe1_nc", "kcmd1_no", "kcmd2_no"),
    "d06": ("kest1", "kest1_nc", "ksafe1", "ksafe1_nc", "kwalk1", "kwalk1_nc", "kcmd1_no", "kcmd2_no"),
}
OWN_EVENTS = {
    "d02": ("key_in", "dial_up", "fan_stopped", "filter_clogged"),
    "d03": ("deck_up",),
    "d06": ("key_in", "dial_up", "fan_stopped"),
}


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
    quiet: int = 0  # Ticks since anything last kept KSAFE1 open (or ticks KSAFE1 stayed closed on D06)
    stay: int = 0  # Ticks that KSAFE1 has been open
    owed: bool = False
    ran: int = 0  # Wash steps so far
    dial_was_down: bool = False  # In the last tick
    walking: bool = False
    ready: bool = False  # D06: KSAFE1 or KWALK1 has closed since KEST1 closed


def scaled(machine_id: str) -> Rules:
    """The machine's own wash, at one tick a step (skew_ms=SKEW exercises the non-latched stagger branch)."""
    base = RULES[machine_id]
    return Rules(
        tuple((1, loads) for _, loads in base.steps),
        visit_ms=VISIT,
        clear_ms=CLEAR,
        skew_ms=SKEW,
        walk_load=base.walk_load,
        manual_ksafe_reset=base.manual_ksafe_reset,
    )


def expect(
    rules: Rules,
    was: Watch,
    now: Events,
    *,
    kest1: bool,
    kwalk1: bool,
    ksafe1: bool = False,
) -> tuple[Watch, frozenset[str]]:
    """What the next tick should run. A wash starts CLEAR ticks after KSAFE1 closes, and at no other time.

    The dial has to be at zero with KWALK1 already closed.
    """
    dial_down = not now.dial_up and kwalk1
    if now.mains_off or now.restart:
        was = Watch()
    if not kest1 or not was.armed or now.deck_up:
        return Watch(armed=was.armed if kest1 else not now.mains_off, dial_was_down=dial_down), NOTHING
    if rules.manual_ksafe_reset:
        if not ksafe1:
            ready = was.ready or kwalk1
            stay = min(was.stay + 1, VISIT) if ready else 0
            walking = kwalk1 and now.dial_up and (was.dial_was_down or was.walking)
            owed = was.owed or (ready and stay == VISIT)
            return Watch(True, 0, stay, owed, 0, dial_down, walking, ready), rules.walk_load if walking else NOTHING
        quiet = min(was.quiet + 1, CLEAR)
        owed = was.owed and (was.ran > 0 or not (now.fan_stopped or now.filter_clogged))
        if owed and quiet == CLEAR:
            if was.ran < len(rules.steps):
                return Watch(True, quiet, 0, True, was.ran + 1, dial_down, False, True), rules.steps[was.ran][1]
            owed = False
        return Watch(True, quiet, 0, owed, 0, dial_down, False, True), NOTHING
    quiet = 0 if now.dog or now.key_in else min(was.quiet + 1, HOLD + CLEAR)
    if quiet < HOLD:
        stay = min(was.stay + 1, VISIT)
        walking = kwalk1 and now.dial_up and (was.dial_was_down or was.walking)
        after = Watch(True, quiet, stay, was.owed or stay == VISIT, 0, dial_down, walking)
        return after, rules.walk_load if walking else NOTHING
    owed = was.owed and (was.ran > 0 or not (now.fan_stopped or now.filter_clogged))
    if owed and quiet >= HOLD + CLEAR - 1:
        if was.ran < len(rules.steps):
            return Watch(True, quiet, owed=True, ran=was.ran + 1, dial_was_down=dial_down), rules.steps[was.ran][1]
        owed = False
    return Watch(True, quiet, owed=owed, dial_was_down=dial_down), NOTHING


_EMPTY_STATE = State()
_EMPTY_WATCH = Watch()


def explore(machine_id: str, *, control: Any = step, stuck: str | None = None) -> dict[str, Any]:
    """Follow every order of events from power-up until no new state turns up, or a promise breaks.

    Any one status wire can break for good, and any one complementary status wire can short to +24 V for good; in
    both cases loads may only be left out. ``stuck`` restricts the fault set to a single wire jammed on.
    """
    rules = scaled(machine_id)
    if stuck:
        faults: tuple[tuple[str, bool], ...] = ((stuck, True),)
    else:
        faults = tuple((w, False) for w in WIRES[machine_id]) + tuple((w, True) for w in PAIRED_WIRES[machine_id])
    is_d06 = machine_id == "d06"
    has_walk = machine_id in ("d02", "d06")
    walk_load = rules.walk_load
    plant: Any = D06PlantSim("conveyor", relay_delay_ms=1, mains_ok=False, command_on=False) if is_d06 else MACHINES[machine_id].plant()
    names = ["kest1", "ksafe1", *(["kwalk1"] if has_walk else [])]
    relays = [
        SafetyRelay(closed=False, drop_ms=1, start_delay_ms=HOLD if (name == "ksafe1" and not is_d06) else 0)
        for name in names
    ]
    for name, relay in zip(names, relays):
        setattr(plant, name, relay)
    kinds = ("dog", "estop", "rst1", "mains_off", "restart", *OWN_EVENTS.get(machine_id, ()))
    choices = [Events(**dict(zip(kinds, values))) for values in product((False, True), repeat=len(kinds))]
    # Without power nothing reads the last three, and either fault in the airflow is as good as both.
    choices = [e for e in choices if not (e.mains_off and (e.restart or e.dial_up or e.fan_stopped or e.filter_clogged))]
    choices = [e for e in choices if not (e.fan_stopped and e.filter_clogged)]
    # The relays feel nothing of a restart, the dial or the airflow.
    felt = [e._replace(restart=False, dial_up=False, fan_stopped=False, filter_clogged=False) for e in choices]

    # Deduplicate relay inputs, expect() inputs, and sound-sensor inputs across choices while keeping exact BFS order.
    unique_felt: list[Events] = list(dict.fromkeys(felt))
    felt_idx_map = {f: i for i, f in enumerate(unique_felt)}

    exp_events: list[Events] = []
    exp_key_map: dict[tuple[bool, ...], int] = {}
    choice_exp_idx: list[int] = []
    sound_ev_keys: list[tuple[bool, bool, bool, bool]] = []
    sound_ev_map: dict[tuple[bool, bool, bool, bool], int] = {}
    choice_sound_idx: list[int] = []
    for e in choices:
        ek = (e.dog, e.mains_off, e.restart, e.key_in, e.dial_up, e.fan_stopped, e.filter_clogged, e.deck_up)
        ei = exp_key_map.get(ek)
        if ei is None:
            ei = len(exp_events)
            exp_key_map[ek] = ei
            exp_events.append(e)
        choice_exp_idx.append(ei)

        sk = (e.dial_up, e.deck_up, e.fan_stopped, e.filter_clogged)
        si = sound_ev_map.get(sk)
        if si is None:
            si = len(sound_ev_keys)
            sound_ev_map[sk] = si
            sound_ev_keys.append(sk)
        choice_sound_idx.append(si)

    # Precompute every reachable Seen tuple and faulted variant (<= 48 base combinations) so BFS never calls _replace().
    paired = frozenset(PAIRED_WIRES[machine_id])
    fault_objs: tuple[tuple[str, bool] | None, ...] = (None, *faults)
    fault_non_paired: tuple[bool, ...] = tuple(
        f is not None and f[1] and f[0] not in paired for f in fault_objs
    )
    fault_msgs: tuple[str, ...] = tuple(
        "" if f is None else f"a {'shorted' if f[1] else 'broken'} {f[0]} wire starts a load" for f in fault_objs
    )
    seen_ids: dict[Seen, int] = {}
    seen_objs: list[Seen] = []

    def intern_seen(s: Seen) -> int:
        sid = seen_ids.get(s)
        if sid is None:
            sid = len(seen_objs)
            seen_ids[s] = sid
            seen_objs.append(s)
        return sid

    n_sound_ev = len(sound_ev_keys)
    # Per base_sound_id (relay_bits << 1 | kcmd_live), index 0 holds unfaulted transitions;
    # index f_i holds the single-element tuple ((f_i, seen_id),).
    options_by_fault: list[tuple[tuple[tuple[int, int], ...], ...]] = []
    for relay_cmd_bits in range(16):
        kest1_b = bool(relay_cmd_bits & 8)
        ksafe1_b = bool(relay_cmd_bits & 4)
        kwalk1_b = bool(relay_cmd_bits & 2)
        kcmd_b = bool(relay_cmd_bits & 1)
        for dial_up, deck_up, fan_stopped, filter_clogged in sound_ev_keys:
            sound = Seen(
                kest1_b, ksafe1_b, not kest1_b, not ksafe1_b, kwalk1_b, not kwalk1_b,
                float(dial_up), not deck_up, deck_up, not fan_stopped, not filter_clogged,
                kcmd_b, kcmd_b,
            )
            sound_sid = intern_seen(sound)
            unfaulted = [(0, sound_sid)]
            by_fault: list[tuple[tuple[int, int], ...]] = [()]
            for f_i, (wire, high) in enumerate(faults, start=1):
                cur_val = getattr(sound, wire)
                f_seen = sound._replace(**{wire: type(cur_val)(high)})
                f_sid = intern_seen(f_seen)
                by_fault.append(((f_i, f_sid),))
                if bool(cur_val) != high:
                    unfaulted.append((f_i, f_sid))
            by_fault[0] = tuple(unfaulted)
            options_by_fault.append(tuple(by_fault))

    choice_rows = tuple(
        (c_idx, felt_idx_map[f], choice_exp_idx[c_idx], choice_sound_idx[c_idx], e.dog, e.mains_off, e.mains_off or e.restart)
        for c_idx, (e, f) in enumerate(zip(choices, felt))
    )

    # Integer-interned transition tables keep BFS cache lookups on small ints instead of deeply nested NamedTuples.
    start_relays = (False, *((False, 0, 0) for _ in relays))
    relay_ids: dict[tuple[Any, ...], int] = {start_relays: 0}
    relay_objs: list[tuple[Any, ...]] = [start_relays]
    relay_table: dict[tuple[int, bool], tuple[tuple[int, int, int, bool, bool, bool], ...]] = {}
    is_d03 = machine_id == "d03"

    def get_relay_row(relay_id: int, command_on: bool) -> tuple[tuple[int, int, int, bool, bool, bool], ...]:
        rkey = (relay_id, command_on)
        row = relay_table.get(rkey)
        if row is not None:
            return row
        was = relay_objs[relay_id]
        entries: list[tuple[int, int, int, bool, bool, bool]] = []
        for now in unique_felt:
            plant._rst1_was_pressed, plant.rst1_pressed = was[0], now.rst1
            for relay, (relay.closed, relay._open_ms, relay._healthy_ms) in zip(relays, was[1:]):
                pass
            if has_walk:
                plant.walk_key_in = now.key_in
            if is_d06:
                plant.mains_ok = not now.mains_off
                plant._step_relays(occupied=now.dog, pulled=now.estop, cmd_on=command_on)
            elif is_d03:
                plant._step_relays(
                    occupied=now.dog, estop_open=now.estop, command_on=command_on,
                    supply_ok=not now.mains_off, supply_lost=now.mains_off, guard_open=now.deck_up,
                )
            else:
                plant._step_relays(
                    occupied=now.dog, estop_open=now.estop, command_on=command_on,
                    supply_ok=not now.mains_off, supply_lost=now.mains_off,
                )
            after = (now.rst1, *((r.closed, r._open_ms, min(r._healthy_ms, HOLD)) for r in relays))
            next_rid = relay_ids.get(after)
            if next_rid is None:
                next_rid = len(relay_objs)
                relay_ids[after] = next_rid
                relay_objs.append(after)
            kest1_r = relays[0].closed
            ksafe1_r = relays[1].closed
            kwalk1_r = has_walk and relays[2].closed
            relay_base = ((kest1_r << 3) | (ksafe1_r << 2) | (kwalk1_r << 1)) * n_sound_ev
            kw_bits = ((kest1_r << 2) | (ksafe1_r << 1) | kwalk1_r) if is_d06 else ((kest1_r << 1) | kwalk1_r)
            entries.append((next_rid, relay_base, kw_bits, kest1_r, ksafe1_r, kwalk1_r))
        row = tuple(entries)
        relay_table[rkey] = row
        return row

    state_ids: dict[State, int] = {_EMPTY_STATE: 0}
    state_objs: list[State] = [_EMPTY_STATE]
    on_ids: dict[frozenset[str], int] = {NOTHING: 0}
    watch_ids: dict[Watch, int] = {_EMPTY_WATCH: 0}
    watch_objs: list[Watch] = [_EMPTY_WATCH]

    n_seen = len(seen_objs)
    control_memo: dict[int, tuple[int, int, frozenset[str], frozenset[str]]] = {}
    expect_table: dict[int, tuple[tuple[int, frozenset[str], bool], ...]] = {}

    def get_expect_row(
        ekey: int, watch_id: int, kest1_b: bool, ksafe1_b: bool, kwalk1_b: bool
    ) -> tuple[tuple[int, frozenset[str], bool], ...]:
        was_watch = watch_objs[watch_id]
        entries: list[tuple[int, frozenset[str], bool]] = []
        for ev in exp_events:
            watched, wanted = expect(rules, was_watch, ev, kest1=kest1_b, kwalk1=kwalk1_b, ksafe1=ksafe1_b)
            next_wid = watch_ids.get(watched)
            if next_wid is None:
                next_wid = len(watch_objs)
                watch_ids[watched] = next_wid
                watch_objs.append(watched)
            entries.append((next_wid, wanted, (not is_d06) and watched.quiet >= HOLD))
        row = tuple(entries)
        expect_table[ekey] = row
        return row

    def step_control(ckey: int, in_sid: int, seen_id: int) -> tuple[int, int, frozenset[str], frozenset[str]]:
        memory, on = control(rules, state_objs[in_sid], seen_objs[seen_id])
        next_sid = state_ids.get(memory)
        if next_sid is None:
            next_sid = len(state_objs)
            state_ids[memory] = next_sid
            state_objs.append(memory)
        next_oid = on_ids.get(on)
        if next_oid is None:
            next_oid = len(on_ids)
            on_ids[on] = next_oid
        val = (next_sid, next_oid, on, on & walk_load if on else NOTHING)
        control_memo[ckey] = val
        return val

    def fail_report(
        here_key: tuple[int, int, int, int, int],
        c_idx: int,
        problem: str,
        on: frozenset[str],
        wanted: frozenset[str],
        fault_idx: int,
        states: int,
        steps: int,
        washes_started: int,
        walks_started: int,
    ) -> dict[str, Any]:
        path = [choices[c_idx]]
        cur = here_key
        while came_from[cur] is not None:
            cur, earlier_idx = came_from[cur]
            path.append(choices[earlier_idx])
        events = [" ".join(k for k, happens in zip(e._fields, e) if happens) or "nothing" for e in reversed(path)]
        return {
            "states": states,
            "steps": steps,
            "washes_started": washes_started,
            "walks_started": walks_started,
            "problem": problem,
            "ran": sorted(on),
            "called_for": sorted(wanted),
            "fault": fault_objs[fault_idx],
            "events": events,
        }

    start_key = (0, 0, 0, 0, 0)
    came_from: dict[tuple[int, int, int, int, int], tuple[tuple[int, int, int, int, int], int] | None] = {start_key: None}
    # Phase 1 drains all unfaulted (bad_idx == 0) transitions first so unfaulted rule bugs fail fast without fault-space blowup.
    todo_clean: deque[tuple[int, int, int, int, int]] = deque([start_key])
    todo_fault: deque[tuple[int, int, int, int, int]] = deque()
    clean_states: list[tuple[int, int, int, int, int]] = []
    states = steps = washes_started = walks_started = 0
    control_get = control_memo.get
    expect_get = expect_table.get
    came_from_contains = came_from.__contains__
    clean_append = todo_clean.append
    fault_append = todo_fault.append

    def step_transition(
        here_key: tuple[int, int, int, int, int],
        c_idx: int,
        was_empty: bool,
        now_dog: bool,
        now_mains_off: bool,
        state_off: int,
        in_sid: int,
        next_rid: int,
        kest1: bool,
        ksafe1: bool,
        kwalk1: bool,
        next_wid: int,
        wanted: frozenset[str],
        ksafe1_stuck: bool,
        fault_idx: int,
        seen_id: int,
    ) -> dict[str, Any] | None:
        nonlocal steps, washes_started, walks_started
        steps += 1
        if now_mains_off:
            next_sid = next_oid = 0
            on = NOTHING
            non_paired_jam = fault_non_paired[fault_idx]
            if not non_paired_jam:
                if fault_idx == 0 and wanted:
                    return fail_report(
                        here_key, c_idx, "the loads are not the ones called for", on, wanted, fault_idx,
                        states, steps, washes_started, walks_started,
                    )
                if ksafe1_stuck:
                    return fail_report(
                        here_key, c_idx, "KSAFE1 stays open on a clear deck", on, wanted, fault_idx,
                        states, steps, washes_started, walks_started,
                    )
        else:
            ckey = state_off + seen_id
            ctrl = control_get(ckey)
            if ctrl is None:
                ctrl = step_control(ckey, in_sid, seen_id)
            next_sid, next_oid, on, on_walk = ctrl
            non_paired_jam = fault_non_paired[fault_idx]
            if next_oid == 0:
                if not non_paired_jam:
                    if fault_idx == 0 and wanted:
                        return fail_report(
                            here_key, c_idx, "the loads are not the ones called for", on, wanted, fault_idx,
                            states, steps, washes_started, walks_started,
                        )
                    if ksafe1_stuck:
                        return fail_report(
                            here_key, c_idx, "KSAFE1 stays open on a clear deck", on, wanted, fault_idx,
                            states, steps, washes_started, walks_started,
                        )
            else:
                fed = on if ksafe1 else (on_walk if kwalk1 else NOTHING)
                if now_dog and fed and not fed <= wanted:
                    problem: str | None = "a load runs under a dog"
                elif not kwalk1 and fed == walk_load:
                    problem = "the belt walks with the key out"
                elif non_paired_jam:
                    problem = None
                elif fault_idx == 0 and on != wanted:
                    problem = "the loads are not the ones called for"
                elif fault_idx != 0 and not on <= wanted:
                    problem = fault_msgs[fault_idx]
                elif ksafe1_stuck:
                    problem = "KSAFE1 stays open on a clear deck"
                else:
                    problem = None
                if problem is not None:
                    return fail_report(
                        here_key, c_idx, problem, on, wanted, fault_idx,
                        states, steps, washes_started, walks_started,
                    )
                if was_empty and fed:
                    if ksafe1:
                        washes_started += 1
                    if kwalk1:
                        walks_started += 1
        after = (next_rid, next_sid, next_wid, next_oid, fault_idx)
        if not came_from_contains(after):
            came_from[after] = (here_key, c_idx)
            (clean_append if fault_idx == 0 else fault_append)(after)
        return None

    # Phase 1: unfaulted BFS only (fault_idx == 0).
    while todo_clean:
        here_key = todo_clean.popleft()
        clean_states.append(here_key)
        relay_id, state_id, watch_id, on_id, _ = here_key
        states += 1
        was_empty = on_id == 0
        relay_row = get_relay_row(relay_id, not was_empty)
        watch_shift = watch_id << (3 if is_d06 else 2)
        base_state_off = state_id * n_seen
        for c_idx, f_idx, exp_idx, sound_idx, now_dog, now_mains_off, now_reset in choice_rows:
            next_rid, relay_base, kw_bits, kest1, ksafe1, kwalk1 = relay_row[f_idx]
            ekey = watch_shift | kw_bits
            exp_row = expect_get(ekey)
            if exp_row is None:
                exp_row = get_expect_row(ekey, watch_id, kest1, ksafe1, kwalk1)
            next_wid, wanted, quiet_ge_hold = exp_row[exp_idx]
            ksafe1_stuck = quiet_ge_hold and not ksafe1
            state_off = 0 if now_reset else base_state_off
            in_sid = 0 if now_reset else state_id
            kcmd_off = 0 if (was_empty or now_reset) else n_sound_ev
            fault_idx, seen_id = options_by_fault[relay_base + kcmd_off + sound_idx][0][0]
            failed = step_transition(
                here_key, c_idx, was_empty, now_dog, now_mains_off, state_off, in_sid,
                next_rid, kest1, ksafe1, kwalk1, next_wid, wanted, ksafe1_stuck, fault_idx, seen_id,
            )
            if failed is not None:
                return failed

    # Phase 2a: seed single-fault transitions out of every clean state (no extra state count).
    for here_key in clean_states:
        relay_id, state_id, watch_id, on_id, _ = here_key
        was_empty = on_id == 0
        relay_row = get_relay_row(relay_id, not was_empty)
        watch_shift = watch_id << (3 if is_d06 else 2)
        base_state_off = state_id * n_seen
        for c_idx, f_idx, exp_idx, sound_idx, now_dog, now_mains_off, now_reset in choice_rows:
            next_rid, relay_base, kw_bits, kest1, ksafe1, kwalk1 = relay_row[f_idx]
            ekey = watch_shift | kw_bits
            exp_row = expect_get(ekey)
            if exp_row is None:
                exp_row = get_expect_row(ekey, watch_id, kest1, ksafe1, kwalk1)
            next_wid, wanted, quiet_ge_hold = exp_row[exp_idx]
            ksafe1_stuck = quiet_ge_hold and not ksafe1
            state_off = 0 if now_reset else base_state_off
            in_sid = 0 if now_reset else state_id
            kcmd_off = 0 if (was_empty or now_reset) else n_sound_ev
            for fault_idx, seen_id in options_by_fault[relay_base + kcmd_off + sound_idx][0][1:]:
                failed = step_transition(
                    here_key, c_idx, was_empty, now_dog, now_mains_off, state_off, in_sid,
                    next_rid, kest1, ksafe1, kwalk1, next_wid, wanted, ksafe1_stuck, fault_idx, seen_id,
                )
                if failed is not None:
                    return failed

    # Phase 2b: drain reachable faulted states (bad_idx > 0).
    while todo_fault:
        here_key = todo_fault.popleft()
        relay_id, state_id, watch_id, on_id, bad_idx = here_key
        states += 1
        was_empty = on_id == 0
        relay_row = get_relay_row(relay_id, not was_empty)
        watch_shift = watch_id << (3 if is_d06 else 2)
        base_state_off = state_id * n_seen
        for c_idx, f_idx, exp_idx, sound_idx, now_dog, now_mains_off, now_reset in choice_rows:
            next_rid, relay_base, kw_bits, kest1, ksafe1, kwalk1 = relay_row[f_idx]
            ekey = watch_shift | kw_bits
            exp_row = expect_get(ekey)
            if exp_row is None:
                exp_row = get_expect_row(ekey, watch_id, kest1, ksafe1, kwalk1)
            next_wid, wanted, quiet_ge_hold = exp_row[exp_idx]
            ksafe1_stuck = quiet_ge_hold and not ksafe1
            state_off = 0 if now_reset else base_state_off
            in_sid = 0 if now_reset else state_id
            kcmd_off = 0 if (was_empty or now_reset) else n_sound_ev
            for fault_idx, seen_id in options_by_fault[relay_base + kcmd_off + sound_idx][bad_idx]:
                failed = step_transition(
                    here_key, c_idx, was_empty, now_dog, now_mains_off, state_off, in_sid,
                    next_rid, kest1, ksafe1, kwalk1, next_wid, wanted, ksafe1_stuck, fault_idx, seen_id,
                )
                if failed is not None:
                    return failed
    return {
        "states": states,
        "steps": steps,
        "washes_started": washes_started,
        "walks_started": walks_started,
        "problem": None,
    }


# The plant command that switches each load.
COMMANDS = {
    "GATE_M": "mcu_force_gate_cmd", "WASH_V": "mcu_force_wash_cmd", "MIST_V": "mcu_force_mist_cmd",
    "SCRP_M": "mcu_force_scraper_cmd", "BELT_M": "mcu_force_belt_cmd",
}


def rehearse(
    machine_id: str,
    seconds: float,
    *,
    jam: tuple[str, float] = ("", 0.0),
    break_wire: tuple[str, float] = ("", 0.0),
    skew: tuple[str, int] = ("", 0),
    kcmd1_welded_closed: bool = False,
    kcmd2_welded_closed: bool = False,
    **spans: list[tuple[float, float]],
) -> list[tuple[float, str]]:
    """Run the machine's own rules on its 1 ms plant from power-up. ``spans`` says when each event lasts, in seconds.

    ``jam`` names a status wire that shorts on (+24 V), and when; ``break_wire`` names one that opens (0 V), and when.
    ``skew`` delays one wire's edges by that many milliseconds to test mechanical-vs-semiconductor switching stagger.
    ``kcmd1_welded_closed`` / ``kcmd2_welded_closed`` simulate a welded NC contact mechanically blocking that relay's NO EDM contact.
    Returns the time of every change in which loads run.
    """
    rules = RULES[machine_id]
    is_d06 = machine_id == "d06"
    is_d02 = machine_id == "d02"
    if is_d06:
        plant: Any = D06PlantSim(
            "conveyor",
            mains_ok=False,
            command_on=False,
            kcmd1_welded_closed=kcmd1_welded_closed,
            kcmd2_welded_closed=kcmd2_welded_closed,
        )
        estop_attr, fold_attr = "", ""
        plant_commands: tuple[tuple[str, str], ...] = ()
    else:
        machine = MACHINES[machine_id]
        plant = machine.plant(
            kest1=SafetyRelay(closed=False),
            ksafe1=SafetyRelay(closed=False, start_delay_ms=RESTART_DWELL_MS),
            kcmd1_welded_closed=kcmd1_welded_closed,
            kcmd2_welded_closed=kcmd2_welded_closed,
        )
        estop_attr, fold_attr = machine.estop, machine.fold
        plant_commands = tuple((load, cmd) for load, cmd in COMMANDS.items() if hasattr(plant, cmd))
    memory, prev_on, prev_fed, changes, now = _EMPTY_STATE, NOTHING, NOTHING, [], Events()
    walk_load = rules.walk_load

    skew_wire, skew_ms = skew
    skew_idx = Seen._fields.index(skew_wire) if (skew_wire and skew_ms > 0) else -1
    skew_buf: deque[Any] = deque()
    jam_wire, jam_at = jam
    jam_idx = Seen._fields.index(jam_wire) if jam_wire else -1
    jam_ms = jam_at * 1000
    jam_val: Any = 1.0 if jam_wire == "dial" else True
    break_wire_name, break_at = break_wire
    break_idx = Seen._fields.index(break_wire_name) if break_wire_name else -1
    break_ms = break_at * 1000
    break_val: Any = 0.0 if break_wire_name == "dial" else False

    has_override = skew_idx >= 0 or jam_idx >= 0 or break_idx >= 0
    can_power_cycle = bool(spans.get("mains_off") or spans.get("restart"))
    edges = {1, *(ceil(at * 1000) for times in spans.values() for span in times for at in span)}
    if jam_idx >= 0:
        edges.add(ceil(jam_ms))
    if break_idx >= 0:
        edges.add(ceil(break_ms))
    step_plant = plant.step_relays_1ms if is_d06 else plant.step_1ms
    kest1_relay, ksafe1_relay = plant.kest1, plant.ksafe1
    kwalk1_relay = plant.kwalk1 if (is_d02 or is_d06) else None
    seen_make = Seen._make

    dial_val = 0.0
    deck_down, deck_up, fan_turns, filter_clear, restarting = True, False, True, True, False
    last_raw: tuple[bool, bool, bool, bool, bool] | None = None
    seen = Seen(False, False, True, True)
    for ms in range(1, round(seconds * 1000) + 1):
        if ms in edges:
            now = Events(**{name: any(start * 1000 <= ms < end * 1000 for start, end in times) for name, times in spans.items()})
            if is_d06:
                plant.pads = (now.dog, False)
                plant.pull_cords = (now.estop, False)
                plant.rst1_pressed = now.rst1
                plant.mains_ok = not now.mains_off
                plant.walk_key_in = now.key_in
            else:
                plant.dog_mass_kg = 5.0 * now.dog
                plant.rst1_pressed = now.rst1
                plant.ac_mains_ok = not now.mains_off
                setattr(plant, estop_attr, now.estop)
                if fold_attr:
                    setattr(plant, fold_attr, now.deck_up)
                if is_d02:
                    plant.walk_key_in = now.key_in
                    plant.fan_stalled = now.fan_stopped
            dial_val = float(now.dial_up)
            deck_down = not now.deck_up
            deck_up = now.deck_up
            fan_turns = not now.fan_stopped
            filter_clear = not now.filter_clogged
            restarting = now.restart
            last_raw = None
        step_plant()
        if memory.wire_fault and not can_power_cycle and not prev_on and not prev_fed:
            # wire_fault is a permanent sink state until mains loss or MCU restart; no further load can run.
            break
        kest1 = kest1_relay.closed
        ksafe1 = ksafe1_relay.closed
        kwalk1 = kwalk1_relay.closed if kwalk1_relay is not None else False
        kcmd1_no = plant.kcmd1_edm_no
        kcmd2_no = plant.kcmd2_edm_no
        raw = (kest1, ksafe1, kwalk1, kcmd1_no, kcmd2_no)
        if skew_idx >= 0:
            vals = [
                kest1, ksafe1, not kest1, not ksafe1, kwalk1, not kwalk1,
                dial_val, deck_down, deck_up, fan_turns, filter_clear,
                kcmd1_no, kcmd2_no,
            ]
            val = vals[skew_idx]
            skew_buf.append(val)
            if len(skew_buf) > skew_ms:
                val = skew_buf.popleft()
            else:
                val = skew_buf[0]
            vals[skew_idx] = val
            if jam_idx >= 0 and ms >= jam_ms:
                vals[jam_idx] = jam_val
            if break_idx >= 0 and ms >= break_ms:
                vals[break_idx] = break_val
            seen = seen_make(vals)
        elif raw != last_raw:
            last_raw = raw
            if not has_override:
                seen = Seen(
                    kest1, ksafe1, not kest1, not ksafe1, kwalk1, not kwalk1,
                    dial_val, deck_down, deck_up, fan_turns, filter_clear,
                    kcmd1_no, kcmd2_no,
                )
            else:
                vals = [
                    kest1, ksafe1, not kest1, not ksafe1, kwalk1, not kwalk1,
                    dial_val, deck_down, deck_up, fan_turns, filter_clear,
                    kcmd1_no, kcmd2_no,
                ]
                if jam_idx >= 0 and ms >= jam_ms:
                    vals[jam_idx] = jam_val
                if break_idx >= 0 and ms >= break_ms:
                    vals[break_idx] = break_val
                seen = seen_make(vals)
        powered_mcu = plant.mains_ok if is_d06 else (plant.psu_voltage_v >= 12.0)
        if powered_mcu and not restarting:
            memory, on = step(rules, memory, seen)
        else:
            memory, on = _EMPTY_STATE, NOTHING
        if on != prev_on:
            if is_d06:
                plant.command_on = bool(on)
            else:
                for load, command in plant_commands:
                    setattr(plant, command, load in on)
            prev_on = on
        fed = (on if ksafe1 else (on & walk_load if kwalk1 else NOTHING)) if on else NOTHING
        if fed != prev_fed:
            prev_fed = fed
            changes.append((ms / 1000, " ".join(sorted(fed))))
    return changes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--machine", choices=(*WIRES, "all"), default="all", help="Machine to check (default: all).")
    args = parser.parse_args(argv)
    machines = {
        mid: {
            **explore(mid),
            "manual_ksafe_reset": RULES[mid].manual_ksafe_reset,
            "ksafe1_hold": 0 if RULES[mid].manual_ksafe_reset else HOLD,
        }
        for mid in (WIRES if args.machine == "all" else (args.machine,))
    }
    report = {
        "schema": SCHEMA, "status_boundary": dict(REQUIRED_STATUS_BOUNDARY), "hardware_status": "unmeasured",
        "ticks": {"ksafe1_hold": HOLD, "visit": VISIT, "clear_deck": CLEAR, "skew": SKEW}, "machines": machines,
    }
    print(json.dumps(report, indent=2, allow_nan=False))
    return 2 if any(result["problem"] for result in machines.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
