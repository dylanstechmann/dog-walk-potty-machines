"""A reference for the software on MCU1 (D01-D04, D06): what starts a wash, and what starts D02/D06's belt.

One thing starts a wash: a visit that ends by itself. A reset, a power cut, a lowered deck or a repaired blower
wipes the visit, so nothing a person does to the machine can set it off. One thing starts D02's or D06's belt for a
walk: DIAL1 leaving zero with the walk key already in.

MCU1 reads only what the harness wires to it. Each relay and D03's fold switch report a complementary pair (NO and NC),
so any single status wire that breaks OR shorts to +24 V makes the pair disagree. Each command-off relay (KCMD1, KCMD2)
also reports its mechanically linked NO contact (33-34) for External Device Monitoring (EDM) against MCU1's commanded
state, catching dormant NC welds, broken coils/diode-OR feeds, or stuck-ON drivers. Brief contact stagger or relay
switching (< 50 ms) is tolerated without nuisance trips; a discrepancy lasting 50 ms latches a wire fault until power
is cycled. The relays cut the loads by themselves, whatever this code does. It has never run on hardware.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple

VISIT_MS = 5_000
CLEAR_MS = 10_000
# Tolerates brief mechanical-vs-semiconductor switching stagger (e.g. Y32 vs 41-42 or slow-action STOW1 contacts)
# without nuisance tripping; any persistent disagreement latches a wire fault well inside KSAFE1's 1 s hold.
SKEW_MS = 50
# A resistor at each end of DIAL1 keeps a sound dial inside the first range. A broken or shorted wire reads outside it.
# Below the second range the dial is at zero, and above it at full speed. Both allow for a 20% dial and 5% resistors.
DIAL_SOUND_V, DIAL_TURN_V = (0.25, 4.7), (0.7, 4.3)
NOTHING: frozenset[str] = frozenset()
_WALK_LOAD: frozenset[str] = frozenset({"BELT_M"})
_D06_WALK_LOAD: frozenset[str] = frozenset({"CONV_M"})


class Seen(NamedTuple):
    """What MCU1 reads. Every relay and D03's fold switch report a complementary pair (on, off)."""

    kest1: bool  # KEST1:Y32. High while KEST1 is closed (E-stop reset)
    ksafe1: bool  # KSAFE1:Y32. High while KSAFE1 is closed (deck clear, loads have power)
    kest1_nc: bool = False  # KEST1:41-42 (51-52 on D06) NC aux. High while KEST1 is open
    ksafe1_nc: bool = False  # KSAFE1:41-42 (51-52 on D02/D06) NC aux. High while KSAFE1 is open
    kwalk1: bool = False  # KWALK1:Y32. High while KWALK1 is closed
    kwalk1_nc: bool = True  # KWALK1:41-42 NC aux. High while KWALK1 is open
    dial: float = 0.0  # DIAL1, from 0 to 1
    deck_down: bool = True  # STOW1:AUX_NC. High while D03's deck is down
    deck_up: bool = False  # STOW1:AUX_NO. High while D03's deck is folded up
    fan_turns: bool = True  # FAN1:TACH
    filter_clear: bool = True  # DP1
    kcmd1_no: bool = False  # KCMD1:33-34 forcibly-guided NO EDM contact. High while KCMD1 is energized
    kcmd2_no: bool = False  # KCMD2:33-34 forcibly-guided NO EDM contact. High while KCMD2 is energized


def read_dial(volts: float) -> float:
    """DIAL1 from 0 to 1, or 0 if a wire is broken or shorted."""
    (low, high), (zero, full) = DIAL_SOUND_V, DIAL_TURN_V
    return min(max((volts - zero) / (full - zero), 0.0), 1.0) if low < volts < high else 0.0


@dataclass(frozen=True)
class Rules:
    """The wash, step by step, and the times around it. All of them are assumptions until a bench test sets them."""

    steps: tuple[tuple[int, frozenset[str]], ...]  # How long each step lasts, and the loads it runs
    visit_ms: int = VISIT_MS  # KSAFE1 has to be open this long to count as a visit. A reset leaves it open for about 1 s
    clear_ms: int = CLEAR_MS  # Then the deck has to stay clear this long
    skew_ms: int = SKEW_MS  # How long a complementary status pair may disagree before latching wire_fault
    walk_load: frozenset[str] = _WALK_LOAD  # Belt load enabled by KWALK1 + zeroed DIAL1
    manual_ksafe_reset: bool = False  # D06: KSAFE1 waits for RST1, so visits count only after KSAFE1/KWALK1 closed once


def in_words(rules: Rules) -> str:
    """The wash as the documents give it."""
    return ", then ".join(f"{' and '.join(f'`{load}`' for load in sorted(loads))} for `{ms / 1000:g} s`" for ms, loads in rules.steps)


class State(NamedTuple):
    """What MCU1 remembers. A restart wipes it."""

    armed: bool = False  # Every relay has read open since power-up, as each must, so none of their wires is jammed on
    open_ms: int = 0  # How long KSAFE1 has been open, up to a visit
    clear_ms: int = 0  # How long the deck has been clear, up to the wait
    owed: bool = False  # Someone has been on the deck since the last wash
    run_ms: int = 0  # How far the wash has got
    dial_zeroed: bool = False  # DIAL1 has been at zero since KWALK1 closed
    bad_ms: int = 0  # Leaky-bucket fault counter for status-pair & KCMD EDM disagreements (+1 bad, -1 good)
    wire_fault: bool = False  # Latched once bad_ms reaches skew_ms; lights LED1 and holds every load off until restart
    cmd_on: bool = False  # Whether MCU1 drove any load command on the previous tick (expected KCMD1/KCMD2 NO state)
    ready: bool = False  # D06 (manual_ksafe_reset): KSAFE1 or KWALK1 has closed since KEST1 closed, so E-stop pauses never count


_EMPTY_STATE = State()
_WIRE_FAULT_STATE = State(wire_fault=True)


def step(rules: Rules, was: State, seen: Seen) -> tuple[State, frozenset[str]]:
    """One pass, made every millisecond. Returns what to remember, and the loads that get a command."""
    if was.wire_fault:
        return _WIRE_FAULT_STATE, NOTHING

    if (
        seen.kest1 == seen.kest1_nc
        or seen.ksafe1 == seen.ksafe1_nc
        or seen.kwalk1 == seen.kwalk1_nc
        or seen.deck_down == seen.deck_up
    ):
        bad_ms = was.bad_ms + 1
        if bad_ms >= rules.skew_ms:
            return _WIRE_FAULT_STATE, NOTHING
        # Any E-stop or deck-fold disagreement wipes pending visits immediately so a brief bounce cannot preserve owed.
        if not seen.kest1 or seen.kest1_nc or not seen.deck_down or seen.deck_up:
            return State(was.armed, 0, 0, False, 0, False, bad_ms, False, False, False), NOTHING
        # Any KSAFE1/KWALK1 pair disagreement resets clear_ms and run_ms so a brief drop with a broken wire cannot shorten clear wait.
        return State(was.armed, was.open_ms, 0, was.owed, 0, False, bad_ms, False, False, was.ready), NOTHING

    if seen.kcmd1_no != was.cmd_on or seen.kcmd2_no != was.cmd_on:
        bad_ms = was.bad_ms + 1
        if bad_ms >= rules.skew_ms:
            return _WIRE_FAULT_STATE, NOTHING
        if not was.cmd_on:
            # Relays still dropping out (< skew_ms) or shorted EDM / stuck driver: hold off starting any load.
            if not seen.kest1:
                return State(not (seen.ksafe1 or seen.kwalk1), 0, 0, False, 0, False, bad_ms, False, False, False), NOTHING
            if not (was.armed and seen.deck_down):
                return State(was.armed, 0, 0, False, 0, False, bad_ms, False, False, was.ready), NOTHING
            if not seen.ksafe1:
                return State(True, was.open_ms, 0, was.owed, 0, False, bad_ms, False, False, was.ready), NOTHING
            return State(was.armed, was.open_ms, was.clear_ms, was.owed, was.run_ms, False, bad_ms, False, False, was.ready), NOTHING
        # was.cmd_on is True: relays may still be picking up (< skew_ms); fall through so healthy relays finish
        # picking up while any dog entry, E-stop, or deck fold still cuts outputs immediately.
    else:
        bad_ms = was.bad_ms - 1 if was.bad_ms > 0 else 0

    if not seen.kest1:  # It feeds the other relays, so they must read open too
        return State(not (seen.ksafe1 or seen.kwalk1), 0, 0, False, 0, False, bad_ms, False, False, False), NOTHING
    if not (was.armed and seen.deck_down):
        return State(was.armed, 0, 0, False, 0, False, bad_ms, False, False, was.ready), NOTHING

    if seen.ksafe1 and seen.kwalk1:  # The walk key opens one as it closes the other; wait for KSAFE1 to finish dropping
        return State(was.armed, was.open_ms, was.clear_ms, was.owed, was.run_ms, False, bad_ms, False, False, was.ready), NOTHING

    if not seen.ksafe1:  # Someone is on the deck or has just left it, or the walk key is in (or D06 awaits RST1 #2)
        dial_zeroed = seen.kwalk1 and (was.dial_zeroed or seen.dial == 0.0)
        walking = dial_zeroed and seen.dial > 0.0
        if rules.manual_ksafe_reset:
            ready = was.ready or seen.kwalk1
            open_ms = (was.open_ms + 1 if was.open_ms < rules.visit_ms else rules.visit_ms) if ready else 0
            owed = was.owed or (ready and open_ms == rules.visit_ms)
        else:
            ready = False
            open_ms = was.open_ms + 1 if was.open_ms < rules.visit_ms else rules.visit_ms
            owed = was.owed or open_ms == rules.visit_ms
        now = State(True, open_ms, 0, owed, 0, dial_zeroed, bad_ms, False, walking, ready)
        return now, rules.walk_load if walking else NOTHING

    ready = rules.manual_ksafe_reset
    clear_ms = was.clear_ms + 1 if was.clear_ms < rules.clear_ms else rules.clear_ms
    owed = was.owed and (was.run_ms > 0 or (seen.fan_turns and seen.filter_clear))  # A wash under way finishes
    if owed and clear_ms == rules.clear_ms:
        run_ms, ends_ms = was.run_ms + 1, 0
        for length_ms, loads in rules.steps:
            ends_ms += length_ms
            if run_ms <= ends_ms:
                return State(True, 0, clear_ms, True, run_ms, False, bad_ms, False, True, ready), loads
        owed = False
    return State(True, 0, clear_ms, owed, 0, False, bad_ms, False, False, ready), NOTHING


def _steps(*steps: tuple[int, str]) -> tuple[tuple[int, frozenset[str]], ...]:
    return tuple((seconds * 1000, frozenset(loads.split())) for seconds, loads in steps)


# No machine runs its scraper, drum or macerator motor together with its rinse heater. On D02 and D06 that would overload the supply.
RULES = {
    "d01": Rules(_steps((5, "GATE_M"), (20, "WASH_V"))),
    "d02": Rules(_steps((12, "BELT_M SCRP_M"), (22, "BELT_M WASH_V"))),  # Two turns of the belt, then four
    "d03": Rules(_steps((5, "GATE_M"), (20, "MIST_V"))),
    "d04": Rules(_steps((5, "GATE_M"), (20, "WASH_V"))),
    "d06": Rules(
        _steps((15, "CONV_M MAC_P"), (25, "CONV_M UVC_H")),
        walk_load=_D06_WALK_LOAD,
        manual_ksafe_reset=True,
    ),
}
