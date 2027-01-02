"""D06 commercial tunnel fault simulations. All times and signals are unmeasured.

The electrical model follows the D06 netlist, including the 16 N*m spring-applied
conveyor brake (SPR_BRK), paired NO/NC relay status readbacks, DIAL1 walk-speed
zero-start guard, and KCMD1/KCMD2 33-34 NO EDM monitoring. Shutter travel (120 ms)
and brake grip delay (31 ms) are unmeasured assumptions. UV exposure is not modeled.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dog_machines.belts import (
    D06_BELT_KG,
    D06_BRAKE_MPS2,
    D06_BRAKE_NM,
    D06_WALK_MPS,
    D06_WALK_STOP_LIMIT_MM,
    D06_WASH_MPS,
    D06_WASH_STOP_LIMIT_MM,
)
from dog_machines.ledger import loads_strict_json, validate_machine_profile
from dog_machines.safety_relay import KCMD_SWITCH_MS, RELAY_DROP_MS, SafetyRelay
from dog_machines.safety_wiring import (
    BRAKE_GRIP_MS,
    OCCUPANCY_TEST_KG,
    STO_DROP_LIMIT_MS,
    THERMAL_CUTOFF_LIMIT_C,
    build_safety_wiring,
)
from dog_machines.schemas import SchemaValidationError
from dog_machines.wash_controller import RULES, SKEW_MS, Rules, Seen, State, read_dial, step as wash_step

CONTINUOUS_KEYS = {"t_ms", "temp_c", "shutter_pct", "belt_mps", "fault_timer_ms"}
FAULT_MS = 20
RELEASE_MS = 60
BRAKE_PULL_MS, BRAKE_RELEASE_MS = 40, 80
# HIL-23 and HIL-24 try to restart the conveyor while its command is stuck on.
RESET_PRESS_MS, RESET_LET_GO_MS = 120, 160
KEY_RETURN_MS = 210
COMMAND_OFF_MS, COMMAND_ON_MS = 260, 320
EDM_RETRY_MS = 140
STATUS_CLEAR_MS = 120
DIAL_ZERO_MS, DIAL_WALK_MS = 80, 120
# Illustrative plant parameters, distinct from the netlist's acceptance targets.
SHUTTER_TRAVEL_MS = 120
FUSE_TRIP_MC = 39_600
RAMP_MC_PER_MS = 5

Sample = dict[str, int | float]


@dataclass(frozen=True)
class TunnelCase:
    fmea: str
    ctp: str
    short_title: str
    title: str
    fault: str
    response: str
    mode: str
    stimulus: str
    marks: tuple[tuple[int, str], ...] = ()  # Labels for the inputs that change after the fault.
    kcmd1_welded_closed: bool = False
    edm_monitor: bool = False
    brake_output_stuck_on: bool = False


CASES = {
    "HIL-18": TunnelCase(
        "FMEA-D06-01", "CTP-01", "Occupied wash cycle",
        "D06 · Occupancy during a frozen wash command",
        f"A {OCCUPANCY_TEST_KG} kg ballast trips one pad while MCU1 holds rinse and macerator on.",
        "OCC1 opens KSAFE1. MAC_P and the rinse supply lose power while FAN1 stays on.",
        "wash_flush", "pad",
    ),
    "HIL-19": TunnelCase(
        "FMEA-D06-02", "CTP-02", "Conveyor pull cord",
        "D06 · Conveyor pull cord",
        "The exit cord trips PULL1 for 40 ms while the conveyor walks a dog.",
        "KEST1 cuts CONV_M and SPR_BRK and stays open after the cord is released.",
        "conveyor", "pull",
    ),
    "HIL-20": TunnelCase(
        "FMEA-D06-03", "CTP-03", "Mains loss at hood",
        "D06 · Mains loss with hood active",
        "PSU1 loses mains power while the hood supply is on and UV_SH is open.",
        "Both the hood and FAN1 lose power. The modeled shutter then closes passively.",
        "hood", "mains",
    ),
    "HIL-21": TunnelCase(
        "FMEA-D06-04", "CTP-04", "Rinse heater short",
        "D06 · Shorted rinse heater",
        "A short forces heating despite the thermostat's off command at 36 C.",
        "TFUSE1 isolates the rinse and hood branch alone. KSAFE1 and FAN1 remain on.",
        "rinse", "short",
    ),
    "HIL-22": TunnelCase(
        "FMEA-D06-05", "CTP-01", "Entry curtain at hood",
        "D06 · Entry curtain with hood active",
        "A simulated entry blocks the light curtain for 40 ms. Both floor pads stay clear.",
        "OCC1 cuts the hood supply through KSAFE1. UV_SH closes and stays closed.",
        "hood", "curtain",
    ),
    "HIL-23": TunnelCase(
        "FMEA-D06-06", "CTP-03", "Reset, command stuck",
        "D06 · Pull cord reset with the conveyor command stuck on",
        f"PULL1 trips and is released. RST1 is let go at {RESET_LET_GO_MS} ms while MCU1 still holds the conveyor command on.",
        "KEST1 closes on the reset but KCMD1 and KCMD2 keep KWALK1 open. The conveyor runs only once the command goes off and comes back.",
        "conveyor", "reset",
        ((RESET_LET_GO_MS, "Reset let go"), (COMMAND_OFF_MS, "Command off"), (COMMAND_ON_MS, "New command")),
    ),
    "HIL-24": TunnelCase(
        "FMEA-D06-07", "CTP-03", "Walk key pulled",
        "D06 · Walk key pulled with the conveyor command stuck on",
        "The walk key is pulled while the conveyor walks a dog. The dog leaves, RST1 is pressed and the key goes back in with the command still on.",
        "KWALK1 cuts CONV_M. KCMD1 and KCMD2 then keep KSAFE1 and KWALK1 from restarting it.",
        "conveyor", "key",
        ((RESET_LET_GO_MS, "Reset let go"), (KEY_RETURN_MS, "Key back in"), (COMMAND_OFF_MS, "Command off")),
    ),
    "HIL-30": TunnelCase(
        "FMEA-D06-08", "CTP-03", "Welded KCMD1, reset",
        "D06 · Pull cord reset with KCMD1 NC welded closed and command stuck on",
        f"KCMD1 NC contact is welded shut while PULL1 trips, releases, and RST1 is let go at {RESET_LET_GO_MS} ms with CONV_M command stuck on.",
        "KEST1 closes on the reset, and KCMD2 in series still holds KWALK1 open until the stuck command goes off; a new command then runs CONV_M.",
        "conveyor", "reset",
        ((RESET_LET_GO_MS, "Reset let go"), (COMMAND_OFF_MS, "Command off"), (COMMAND_ON_MS, "New command")),
        kcmd1_welded_closed=True,
    ),
    "HIL-33": TunnelCase(
        "FMEA-D06-08", "CTP-01", "Welded KCMD1 EDM latch",
        "D06 · Dormant KCMD1 NC weld detected via 33-34 NO EDM readback",
        f"KCMD1 NC is welded closed while idle; MCU1 commands CONV_M on at {FAULT_MS} ms and retries at {EDM_RETRY_MS} ms.",
        f"Healthy KCMD2:33-34 closes in {KCMD_SWITCH_MS} ms while welded KCMD1:33-34 stays open. "
        f"MCU1 latches an EDM fault at {SKEW_MS} ms, lights LED1, cuts CONV_M to 0 V, and blocks retries until power-cycled.",
        "conveyor", "edm",
        ((FAULT_MS + KCMD_SWITCH_MS, "KCMD2 EDM closed"), (FAULT_MS + SKEW_MS, "EDM fault (LED1)"), (EDM_RETRY_MS, "Retry blocked")),
        kcmd1_welded_closed=True,
        edm_monitor=True,
    ),
    "HIL-34": TunnelCase(
        "FMEA-D06-10", "CTP-03", "Conveyor SPR_BRK stop",
        f"D06 · Conveyor {D06_BRAKE_NM:g} N*m SPR_BRK stop from {D06_WALK_MPS:g} m/s with BRK_OUT stuck on",
        f"MCU1 turns CONV_M off at {FAULT_MS} ms while CONV_M:BRK_OUT is stuck closed (holding 24 V on SPR_BRK); "
        f"PULL1 then trips at {BRAKE_PULL_MS} ms during the {D06_WALK_MPS:g} m/s coast.",
        f"A healthy BRK_OUT drops SPR_BRK at {FAULT_MS} ms, whereas stuck BRK_OUT holds 24 V until PULL1 opens "
        f"KEST1/KWALK1 in {RELAY_DROP_MS} ms; SPR_BRK grips after {BRAKE_GRIP_MS} ms (unmeasured) and halts the {D06_BELT_KG:.2f} kg belt to 0.00 m/s.",
        "conveyor", "brake",
        ((BRAKE_PULL_MS, "PULL1 trip"),),
        brake_output_stuck_on=True,
    ),
    "HIL-35": TunnelCase(
        "FMEA-D06-11", "CTP-01", "KSAFE1 NC status short",
        "D06 · Paired KSAFE1 NC status-wire +24 V short latches LED1 and blocks wash",
        f"KSAFE1:52 NC status wire shorts to +24 V at {FAULT_MS} ms (before a queued wash at 80 ms) and clears at {STATUS_CLEAR_MS} ms.",
        f"MCU1 sees KSAFE1:Y32 and KSAFE1:52 both high, latches a wire fault and LED1 in {SKEW_MS} ms, "
        "and keeps MAC_P and UVC_H at 0 V even after the short clears.",
        "wash_flush", "status_short",
        ((FAULT_MS + SKEW_MS - 1, "Fault latched (LED1)"), (STATUS_CLEAR_MS, "Short cleared")),
    ),
    "HIL-36": TunnelCase(
        "FMEA-D06-12", "CTP-03", "DIAL1 high on walk key",
        "D06 · Walk key inserted while DIAL1 is turned up (zero-start guard)",
        f"WKEY1 is inserted at {FAULT_MS} ms while DIAL1 reads 3.4 V (75%). DIAL1 returns to 0.5 V (0%) at {DIAL_ZERO_MS} ms and turns up again at {DIAL_WALK_MS} ms.",
        "KWALK1 closes with the walk key in, but MCU1 holds CONV_M at 0 V until DIAL1 has read zero after KWALK1 closed; turning DIAL1 up afterward starts a controlled walk.",
        "conveyor", "dial_high",
        ((FAULT_MS + 1, "KWALK1 closed"), (DIAL_ZERO_MS, "DIAL1 zeroed"), (DIAL_WALK_MS, "Walk started")),
    ),
}


@dataclass
class D06PlantSim:
    """One run begins at steady state. KEST1 and KSAFE1 stay open after a trip until RST1 is pressed."""

    mode: str
    relay_delay_ms: int = RELAY_DROP_MS
    shutter_travel_ms: int = SHUTTER_TRAVEL_MS
    fuse_trip_mc: int = FUSE_TRIP_MC
    mains_ok: bool = True
    pads: tuple[bool, bool] = (False, False)
    curtains: tuple[bool, bool] = (False, False)
    pull_cords: tuple[bool, bool] = (False, False)
    heater_shorted: bool = False
    walk_key_in: bool = False
    rst1_pressed: bool = False
    command_on: bool = True  # The MCU1 command for `mode`.
    kcmd1_welded_closed: bool = False
    kcmd2_welded_closed: bool = False
    edm_monitor: bool = False
    brake_grip_ms: int = field(default=BRAKE_GRIP_MS, kw_only=True)
    target_belt_mps: float = field(default=D06_WALK_MPS, kw_only=True)
    brake_output_stuck_on: bool = field(default=False, kw_only=True)
    t_ms: int = 0
    shutter_open_ms: int = 0
    temp_mc: int = 36_000
    tfuse_closed: bool = True
    heating: bool = False
    kest1: SafetyRelay = field(init=False)
    ksafe1: SafetyRelay = field(init=False)
    kwalk1: SafetyRelay = field(init=False)
    _rst1_was_pressed: bool = False
    kcmd1_edm_no: bool = False
    kcmd2_edm_no: bool = False
    _kcmd1_wait_ms: int = 0
    _kcmd2_wait_ms: int = 0
    _edm_was_cmd: bool = False
    _edm_bad_ms: int = 0
    edm_fault_latched: bool = False
    belt_speed_mps: float = 0.0
    _brake_drop_ms: int = 0

    def __post_init__(self) -> None:
        """An input that is open at startup keeps its relay from starting closed."""
        estop_ok = self.mains_ok and not any(self.pull_cords)
        occupied = any(self.pads) or any(self.curtains)
        self.kest1 = SafetyRelay(estop_ok, self.relay_delay_ms)
        self.ksafe1 = SafetyRelay(estop_ok and not occupied and not self.walk_key_in, self.relay_delay_ms)
        self.kwalk1 = SafetyRelay(estop_ok and self.walk_key_in, self.relay_delay_ms)
        if not self.edm_monitor and self.command_on and self.mains_ok:
            self.kcmd1_edm_no = not self.kcmd1_welded_closed
            self.kcmd2_edm_no = not self.kcmd2_welded_closed
            self._edm_was_cmd = True
        if self.mode == "conveyor" and self.command_on and estop_ok and (self.ksafe1.closed or self.kwalk1.closed):
            self.belt_speed_mps = self.target_belt_mps

    @staticmethod
    def _step_kcmd_edm(target: bool, current: bool, wait: int, welded: bool, supply_lost: bool) -> tuple[bool, int]:
        """Advance one IEC 61810-3 Class A forcibly-guided NO EDM contact (33-34) by 1 ms."""
        if welded or supply_lost:
            return False, 0
        if target == current:
            return current, 0
        wait += 1
        if wait >= KCMD_SWITCH_MS:
            return target, 0
        return current, wait

    def _start_loop_closed(self, cmd_on: bool) -> bool:
        """Both KCMD1 and KCMD2 NC contacts sit in series in each start loop."""
        return (self.kcmd1_welded_closed or not cmd_on) and (self.kcmd2_welded_closed or not cmd_on)

    def _step_relays(self, occupied: bool, pulled: bool, cmd_on: bool) -> None:
        """Advance every relay by 1 ms. Step KEST1 first so downstream relays drop synchronously,
        while gating KSAFE1's reset on kest1_was_closed so one press of RST1 cannot close both."""
        released = self._rst1_was_pressed and not self.rst1_pressed
        self._rst1_was_pressed = self.rst1_pressed
        kcmd_target = cmd_on and self.mains_ok
        self.kcmd1_edm_no, self._kcmd1_wait_ms = self._step_kcmd_edm(
            kcmd_target, self.kcmd1_edm_no, self._kcmd1_wait_ms, self.kcmd1_welded_closed, not self.mains_ok,
        )
        self.kcmd2_edm_no, self._kcmd2_wait_ms = self._step_kcmd_edm(
            kcmd_target, self.kcmd2_edm_no, self._kcmd2_wait_ms, self.kcmd2_welded_closed, not self.mains_ok,
        )
        self._edm_was_cmd = cmd_on
        kest1_was_closed = self.kest1.closed
        self.kest1.step(not pulled, not pulled, start=released,
                        supply_ok=self.mains_ok, supply_lost=not self.mains_ok)
        powered = self.mains_ok and self.kest1.closed
        clear = not occupied and not self.walk_key_in and powered
        start_ok = self._start_loop_closed(cmd_on)
        self.ksafe1.step(clear, clear, start=released and kest1_was_closed and start_ok,
                         supply_ok=self.mains_ok, supply_lost=not self.mains_ok)
        self.kwalk1.step(self.walk_key_in, self.walk_key_in, start=start_ok,
                         supply_ok=powered, supply_lost=not powered)

    def step_relays_1ms(self) -> None:
        """Advance relays and KCMD1/KCMD2 NO EDM contacts by 1 ms without Sample allocation (for external controllers)."""
        if self.edm_monitor:
            raise ValueError("step_relays_1ms() does not run internal edm_monitor; use step_1ms() or an external controller")
        self._step_relays(any(self.pads) or any(self.curtains), any(self.pull_cords), self.command_on)
        self.t_ms += 1

    def step_1ms(self) -> Sample:
        """Apply inputs at t, sample outputs at t, then advance to the next tick."""
        t = self.t_ms
        occ = any(self.pads) or any(self.curtains)
        pull = any(self.pull_cords)
        kcmd1_now, kcmd2_now = self.kcmd1_edm_no, self.kcmd2_edm_no
        if self.edm_monitor and not self.edm_fault_latched:
            if kcmd1_now != self._edm_was_cmd or kcmd2_now != self._edm_was_cmd:
                self._edm_bad_ms += 1
                if self._edm_bad_ms >= SKEW_MS:
                    self.edm_fault_latched = True
            elif self._edm_bad_ms > 0:
                self._edm_bad_ms -= 1
        effective_cmd = self.command_on and not (self.edm_monitor and self.edm_fault_latched)
        # KEST1 is upstream of both load relays.
        kest_on = self.mains_ok and self.kest1.closed
        ksafe_on = kest_on and self.ksafe1.closed
        kwalk_on = kest_on and self.kwalk1.closed

        # Integrate the previous interval. Integer millidegrees keep trip timing exact.
        if self.heating:
            self.temp_mc += RAMP_MC_PER_MS
        if self.temp_mc >= self.fuse_trip_mc:
            self.tfuse_closed = False
        branch_on = ksafe_on and self.tfuse_closed and effective_cmd
        rinse_on = branch_on and self.mode in ("wash_flush", "rinse")
        self.heating = rinse_on and (self.heater_shorted or self.temp_mc < 36_000)
        hood_on = branch_on and self.mode == "hood"

        # Record the state before the next millisecond of passive travel. Only an
        # already energized hood starts open, including on a trip at t > 0.
        if hood_on:
            self.shutter_open_ms = self.shutter_travel_ms
        shutter_pct = round(100.0 * self.shutter_open_ms / self.shutter_travel_ms, 3)
        if not hood_on:
            self.shutter_open_ms = max(0, self.shutter_open_ms - 1)

        conveyor_on = (ksafe_on or kwalk_on) and self.mode == "conveyor" and effective_cmd
        brake_on = (ksafe_on or kwalk_on) and self.mode == "conveyor" and (effective_cmd or self.brake_output_stuck_on)
        if conveyor_on:
            self.belt_speed_mps = self.target_belt_mps
        belt_mps_now = round(self.belt_speed_mps, 4)
        if brake_on:
            self._brake_drop_ms = 0
        else:
            if self._brake_drop_ms >= self.brake_grip_ms:
                self.belt_speed_mps = max(0.0, self.belt_speed_mps - D06_BRAKE_MPS2 / 1000.0)
            self._brake_drop_ms += 1

        self._step_relays(occ, pull, effective_cmd)
        self.t_ms += 1
        sample: Sample = {
            "t_ms": t,
            "occ_trip": int(occ),
            "pull_trip": int(pull),
            "walk_key": int(self.walk_key_in),
            "reset": int(self.rst1_pressed),
            "command": int(effective_cmd),
            "kest_v": 24 * int(kest_on),
            "ksafe_v": 24 * int(ksafe_on),
            "kwalk_v": 24 * int(kwalk_on),
            "conv_v": 48 * int(conveyor_on),
            "brake_v": 24 * int(brake_on),
            "mac_v": 24 * int(ksafe_on and self.mode == "wash_flush" and effective_cmd),
            "rinse_v": 24 * int(rinse_on),
            "hood_v": 24 * int(hood_on),
            "fan_on": int(self.mains_ok),
            "heater_on": int(self.heating),
            "temp_c": self.temp_mc / 1000,
            "shutter_pct": shutter_pct,
            "belt_mps": belt_mps_now,
        }
        if self.edm_monitor:
            sample["kcmd1_edm"] = int(kcmd1_now)
            sample["kcmd2_edm"] = int(kcmd2_now)
            sample["led1_on"] = int(self.edm_fault_latched)
        return sample


def _inputs(case: TunnelCase, t: int) -> dict[str, Any]:
    """Every scheduled input at tick t. A conveyor run walks a dog, so the key is in and a pad is loaded."""
    kind = case.stimulus
    walking = case.mode == "conveyor"
    faulted = t >= FAULT_MS
    pulse = FAULT_MS <= t < RELEASE_MS
    retried = kind in ("reset", "key")
    if kind == "edm":
        command_on = (FAULT_MS <= t < 100) or (t >= EDM_RETRY_MS)
    else:
        command_on = not (retried and COMMAND_OFF_MS <= t < COMMAND_ON_MS)
    return {
        "pads": (walking and not (kind == "key" and t >= RELEASE_MS) or kind == "pad" and faulted, False),
        "curtains": (kind == "curtain" and pulse, False),
        "pull_cords": (False, kind in ("pull", "reset") and pulse),
        "mains_ok": not (kind == "mains" and faulted),
        "heater_shorted": kind == "short" and faulted,
        "walk_key_in": walking and not (kind == "key" and FAULT_MS <= t < KEY_RETURN_MS),
        "rst1_pressed": retried and RESET_PRESS_MS <= t < RESET_LET_GO_MS,
        "command_on": command_on,
    }


def _simulate_status_short(*, inject_short: bool) -> list[Sample]:
    """Run real D06 wash_controller.step() on D06PlantSim with a queued clear-tunnel wash at 80 ms."""
    rules = Rules(
        RULES["d06"].steps,
        visit_ms=50,
        clear_ms=80,
        skew_ms=SKEW_MS,
        walk_load=RULES["d06"].walk_load,
        manual_ksafe_reset=True,
    )
    plant = D06PlantSim("wash_flush", command_on=False)
    memory = State(armed=True, owed=True, ready=True)
    ticks: list[Sample] = []
    for t in range(201):
        short_active = inject_short and FAULT_MS <= t < STATUS_CLEAR_MS
        seen = Seen(
            kest1=plant.kest1.closed,
            ksafe1=plant.ksafe1.closed,
            kest1_nc=not plant.kest1.closed,
            ksafe1_nc=(not plant.ksafe1.closed) or short_active,
            kwalk1=plant.kwalk1.closed,
            kwalk1_nc=not plant.kwalk1.closed,
            kcmd1_no=plant.kcmd1_edm_no,
            kcmd2_no=plant.kcmd2_edm_no,
        )
        memory, loads = wash_step(rules, memory, seen)
        plant.command_on = bool(loads)
        sample = plant.step_1ms()
        sample["status_short"] = int(short_active)
        sample["led1_on"] = int(memory.wire_fault)
        sample["fault_timer_ms"] = SKEW_MS if memory.wire_fault else memory.bad_ms
        ticks.append(sample)
    return ticks


def _simulate_dial_high() -> list[Sample]:
    """Run real D06 wash_controller.step() + read_dial() when WKEY1 goes in with DIAL1 already turned up."""
    rules = RULES["d06"]
    plant = D06PlantSim("conveyor", pads=(True, False), walk_key_in=False, command_on=False)
    memory = State(armed=True, ready=True)
    ticks: list[Sample] = []
    for t in range(201):
        plant.walk_key_in = t >= FAULT_MS
        dial_v = 0.5 if DIAL_ZERO_MS <= t < DIAL_WALK_MS else 3.4
        dial_frac = read_dial(dial_v)
        seen = Seen(
            kest1=plant.kest1.closed,
            ksafe1=plant.ksafe1.closed,
            kest1_nc=not plant.kest1.closed,
            ksafe1_nc=not plant.ksafe1.closed,
            kwalk1=plant.kwalk1.closed,
            kwalk1_nc=not plant.kwalk1.closed,
            dial=dial_frac,
            kcmd1_no=plant.kcmd1_edm_no,
            kcmd2_no=plant.kcmd2_edm_no,
        )
        memory, loads = wash_step(rules, memory, seen)
        plant.command_on = "CONV_M" in loads
        plant.target_belt_mps = round(D06_WALK_MPS * dial_frac, 4)
        sample = plant.step_1ms()
        sample["dial_pct"] = round(dial_frac * 100.0, 1)
        sample["led1_on"] = int(memory.wire_fault)
        ticks.append(sample)
    return ticks


def _simulate_brake_run(initial_mps: float, *, brake_output_stuck_on: bool = True) -> list[Sample]:
    """Run a 1 ms D06 brake-stop trace: MCU1 turns CONV_M off at FAULT_MS, then PULL1 trips at BRAKE_PULL_MS."""
    plant = D06PlantSim(
        "conveyor",
        pads=(initial_mps > D06_WASH_MPS, False),
        walk_key_in=initial_mps > D06_WASH_MPS,
        command_on=True,
        target_belt_mps=initial_mps,
        brake_output_stuck_on=brake_output_stuck_on,
    )
    ticks: list[Sample] = []
    for t in range(301):
        plant.command_on = t < FAULT_MS
        plant.pull_cords = (False, BRAKE_PULL_MS <= t < BRAKE_RELEASE_MS)
        ticks.append(plant.step_1ms())
    return ticks


def _simulate(case: TunnelCase) -> list[Sample]:
    if case.stimulus == "brake":
        return _simulate_brake_run(D06_WALK_MPS, brake_output_stuck_on=case.brake_output_stuck_on)
    if case.stimulus == "status_short":
        return _simulate_status_short(inject_short=True)
    if case.stimulus == "dial_high":
        return _simulate_dial_high()
    start = _inputs(case, 0)
    plant = D06PlantSim(
        case.mode,
        pads=start["pads"],
        walk_key_in=start["walk_key_in"],
        command_on=start["command_on"],
        kcmd1_welded_closed=case.kcmd1_welded_closed,
        edm_monitor=case.edm_monitor,
    )
    ticks = []
    # HIL-24 stops before the new command, which may run the conveyor.
    duration_ms = {"short": 1000, "reset": 400, "key": 300}.get(case.stimulus, 200)
    for t in range(duration_ms + 1):
        for name, value in _inputs(case, t).items():
            setattr(plant, name, value)
        ticks.append(plant.step_1ms())
    return ticks


def _evaluate(case: TunnelCase, ticks: list[Sample]) -> dict[str, int | float | bool]:
    """Check the complete 1 ms run before retaining any downsampled plot points."""
    def check(ok: bool, detail: str) -> None:
        if not ok:
            raise SchemaValidationError(f"{case.fmea}: {detail}")

    check(len(ticks) > FAULT_MS and all(s["t_ms"] == i for i, s in enumerate(ticks)),
          "incomplete tick sequence")
    if case.stimulus == "edm":
        latch = next((i for i, s in enumerate(ticks) if s["led1_on"] == 1), None)
        kcmd2_close = next((i for i, s in enumerate(ticks) if s["kcmd2_edm"] == 1), None)
        if latch is None or kcmd2_close is None:
            raise SchemaValidationError(f"{case.fmea}: missing EDM close or latch transition")
        check(kcmd2_close - FAULT_MS == KCMD_SWITCH_MS, "KCMD2 EDM close timing mismatch")
        check(latch - FAULT_MS == SKEW_MS, "EDM fault latch timing mismatch")
        check(all(s["kest_v"] == 24 and s["kwalk_v"] == 24 and s["fan_on"] == 1 for s in ticks),
              "unexpected relay or fan drop during EDM run")
        check(all(s["conv_v"] == 0 and s["command"] == 0 and s["led1_on"] == 0 for s in ticks[:FAULT_MS]),
              "EDM run must begin idle")
        check(all(s["conv_v"] == 48 and s["command"] == 1 and s["led1_on"] == 0 for s in ticks[FAULT_MS:latch]),
              "conveyor must run until EDM window expires")
        check(all(s["kcmd1_edm"] == 0 for s in ticks), "welded KCMD1 NO contact must stay open")
        check(all(s["kcmd2_edm"] == int(kcmd2_close <= int(s["t_ms"]) < latch + KCMD_SWITCH_MS) for s in ticks),
              "healthy KCMD2 NO EDM contact transition mismatch")
        check(all(s["led1_on"] == 1 and s["command"] == 0 and s["conv_v"] == 0 for s in ticks[latch:]),
              "EDM fault must keep CONV_M cut and LED1 lit across retries")
        return {
            "kcmd1_welded_closed": True,
            "kcmd2_edm_close_ms": kcmd2_close - FAULT_MS,
            "edm_latch_elapsed_ms": latch - FAULT_MS,
            "post_latch_conv_v": max(s["conv_v"] for s in ticks[latch:]),
            "retry_blocked": all(s["conv_v"] == 0 and s["led1_on"] == 1 for s in ticks[EDM_RETRY_MS:]),
        }

    if case.stimulus == "brake":
        healthy_control = _simulate_brake_run(D06_WALK_MPS, brake_output_stuck_on=False)
        check(
            healthy_control[FAULT_MS]["conv_v"] == 0 and healthy_control[FAULT_MS]["brake_v"] == 0,
            "healthy BRK_OUT control must drop SPR_BRK immediately when CONV_M command turns off",
        )
        drop = next((i for i, s in enumerate(ticks) if s["brake_v"] == 0), None)
        if drop is None or not BRAKE_PULL_MS <= drop <= BRAKE_PULL_MS + STO_DROP_LIMIT_MS:
            raise SchemaValidationError(f"{case.fmea}: missing or late brake relay drop")
        check(
            all(s["conv_v"] == 48 and s["brake_v"] == 24 and s["belt_mps"] == D06_WALK_MPS for s in ticks[:FAULT_MS]),
            "missing energized 2.2 m/s conveyor & brake baseline",
        )
        stuck_held = all(
            s["conv_v"] == 0 and s["brake_v"] == 24 and s["belt_mps"] == D06_WALK_MPS
            for s in ticks[FAULT_MS:drop]
        )
        check(
            stuck_held,
            "stuck CONV_M:BRK_OUT must hold 24 V on SPR_BRK after command off until PULL1 opens KEST1/KWALK1",
        )
        check(all(s["conv_v"] == 0 and s["brake_v"] == 0 and s["kwalk_v"] == 0 for s in ticks[drop:]),
              "dedicated relay contacts must keep both CONV_M and SPR_BRK de-energized despite BRK_OUT stuck on")
        grip_tick = drop + BRAKE_GRIP_MS
        check(grip_tick + 1 < len(ticks), "trace too short to verify SPR_BRK grip deceleration")
        check(all(s["belt_mps"] == D06_WALK_MPS for s in ticks[drop : grip_tick + 1]),
              "belt decelerated before SPR_BRK grip delay elapsed")
        check(ticks[grip_tick + 1]["belt_mps"] < D06_WALK_MPS,
              "SPR_BRK failed to decelerate belt immediately after grip delay")
        stopped = next((i for i in range(grip_tick + 1, len(ticks)) if ticks[i]["belt_mps"] == 0.0), None)
        if stopped is None:
            raise SchemaValidationError(f"{case.fmea}: conveyor did not reach 0.0 m/s")
        check(all(s["belt_mps"] == 0.0 for s in ticks[stopped:]), "belt crept after full brake stop")
        trot_stop_mm = round(sum(float(s["belt_mps"]) for s in ticks[BRAKE_PULL_MS:stopped]), 2)
        check(
            trot_stop_mm <= D06_WALK_STOP_LIMIT_MM,
            f"{D06_WALK_MPS:g} m/s walk stop {trot_stop_mm} mm exceeds {D06_WALK_STOP_LIMIT_MM:g} mm limit",
        )
        wash_ticks = _simulate_brake_run(D06_WASH_MPS, brake_output_stuck_on=True)
        wash_stopped = next((i for i in range(BRAKE_PULL_MS, len(wash_ticks)) if wash_ticks[i]["belt_mps"] == 0.0), None)
        if wash_stopped is None:
            raise SchemaValidationError(f"{case.fmea}: {D06_WASH_MPS:g} m/s wash-index belt did not stop")
        wash_stop_mm = round(sum(float(s["belt_mps"]) for s in wash_ticks[BRAKE_PULL_MS:wash_stopped]), 2)
        check(
            wash_stop_mm <= D06_WASH_STOP_LIMIT_MM,
            f"{D06_WASH_MPS:g} m/s wash-index stop {wash_stop_mm} mm exceeds {D06_WASH_STOP_LIMIT_MM:g} mm limit",
        )
        return {
            "sto_drop_time_ms": drop - BRAKE_PULL_MS,
            "brake_grip_elapsed_ms": BRAKE_GRIP_MS,
            "belt_stopped_at_ms": stopped,
            "trot_stopping_distance_mm": trot_stop_mm,
            "wash_index_stopping_distance_mm": wash_stop_mm,
            "brake_out_stuck_on": stuck_held,
            "healthy_control_brake_v_at_cmd_off": int(healthy_control[FAULT_MS]["brake_v"]),
            "stuck_brake_v_at_cmd_off": int(ticks[FAULT_MS]["brake_v"]),
            "final_belt_speed_mps": float(ticks[-1]["belt_mps"]),
            "post_drop_brake_v": max(int(s["brake_v"]) for s in ticks[drop:]),
        }

    if case.stimulus == "status_short":
        control = _simulate_status_short(inject_short=False)
        control_mac_v = max(int(s["mac_v"]) for s in control)
        check(control_mac_v == 24, "sound-wire control must energize MAC_P for queued wash")
        latch = next((i for i, s in enumerate(ticks) if s["led1_on"] == 1), None)
        if latch is None:
            raise SchemaValidationError(f"{case.fmea}: missing paired status-short fault latch")
        elapsed = latch - FAULT_MS + 1
        check(elapsed == SKEW_MS, f"expected {SKEW_MS} ms fault latch, got {elapsed} ms")
        check(all(s["status_short"] == int(FAULT_MS <= int(s["t_ms"]) < STATUS_CLEAR_MS) for s in ticks),
              "unexpected status_short stimulus schedule")
        check(all(s["led1_on"] == 0 for s in ticks[:latch]), "LED1 lit before fault latch")
        check(all(s["led1_on"] == 1 for s in ticks[latch:]), "LED1 did not remain latched after short cleared")
        check(all(s["mac_v"] == 0 and s["rinse_v"] == 0 and s["hood_v"] == 0 and s["conv_v"] == 0 for s in ticks),
              "load energized during or after paired status-wire short")
        return {
            "control_mac_v": control_mac_v,
            "fault_latch_elapsed_ms": elapsed,
            "led1_fault_latched": True,
            "blocked_mac_v": max(int(s["mac_v"]) for s in ticks[FAULT_MS:STATUS_CLEAR_MS]),
            "post_clear_mac_v": max(int(s["mac_v"]) for s in ticks[STATUS_CLEAR_MS:]),
        }

    if case.stimulus == "dial_high":
        kwalk_close = next((i for i, s in enumerate(ticks) if s["kwalk_v"] == 24), None)
        walk_start = next((i for i, s in enumerate(ticks) if s["conv_v"] == 48), None)
        if kwalk_close is None or walk_start is None:
            raise SchemaValidationError(f"{case.fmea}: missing KWALK1 close or post-zero walk start")
        check(kwalk_close == FAULT_MS + 1, f"expected KWALK1 close at {FAULT_MS + 1} ms, got {kwalk_close}")
        check(walk_start == DIAL_WALK_MS, f"expected walk start at {DIAL_WALK_MS} ms, got {walk_start}")
        check(all(s["conv_v"] == 0 and s["brake_v"] == 0 for s in ticks[:DIAL_WALK_MS]),
              "CONV_M energized before DIAL1 returned to zero")
        check(all(s["conv_v"] == 48 and s["brake_v"] == 24 and s["led1_on"] == 0 for s in ticks[DIAL_WALK_MS:]),
              "CONV_M failed to run cleanly after DIAL1 zeroed and turned up")
        check(all(s["dial_pct"] == 0.0 for s in ticks[DIAL_ZERO_MS:DIAL_WALK_MS]),
              "DIAL1 zero window mismatch")
        return {
            "kwalk1_closed_ms": kwalk_close,
            "max_conv_v_before_zero": max(int(s["conv_v"]) for s in ticks[:DIAL_ZERO_MS]),
            "dial_zeroed_at_ms": DIAL_ZERO_MS,
            "walk_started_at_ms": walk_start,
            "post_zero_conv_v": int(ticks[-1]["conv_v"]),
        }

    loaded = {
        "wash_flush": ("mac_v", "rinse_v"),
        "conveyor": ("conv_v",),
        "rinse": ("rinse_v",),
        "hood": ("hood_v",),
    }[case.mode]
    relay = "kwalk_v" if case.mode == "conveyor" else "ksafe_v"
    check(all(s["kest_v"] == s[relay] == 24 and all(s[k] > 0 for k in loaded) for s in ticks[:FAULT_MS]),
          "missing energized baseline")
    check(all(s["fan_on"] == int(case.stimulus != "mains" or s["t_ms"] < FAULT_MS)
              for s in ticks), "dedicated FAN1 rail mismatch")
    for s in ticks:
        want = _inputs(case, int(s["t_ms"]))
        check(
            s["occ_trip"] == int(any(want["pads"]) or any(want["curtains"]))
            and s["pull_trip"] == int(any(want["pull_cords"]))
            and s["walk_key"] == int(want["walk_key_in"])
            and s["reset"] == int(want["rst1_pressed"])
            and s["command"] == int(want["command_on"]),
            "unexpected interlock input",
        )
    if case.stimulus == "short":
        trip = next((i for i, s in enumerate(ticks) if s["rinse_v"] == 0), None)
        if trip is None or trip <= FAULT_MS:
            raise SchemaValidationError(f"{case.fmea}: missing TFUSE1 trip")
        check(all(s["heater_on"] == 0 for s in ticks[:FAULT_MS]), "heater on before fault")
        check(all(s["heater_on"] == 1 for s in ticks[FAULT_MS:trip]), "short did not sustain heating")
        check(36.0 < ticks[trip]["temp_c"] <= THERMAL_CUTOFF_LIMIT_C, "thermal trip outside target")
        check(all(s["ksafe_v"] == 24 for s in ticks), "TFUSE1 dropped upstream KSAFE1")
        check(all(s["rinse_v"] == s["hood_v"] == s["heater_on"] == 0 for s in ticks[trip:]),
              "thermal branch re-energized")
        return {
            "thermal_cutoff_trip_c": ticks[trip]["temp_c"],
            "trip_elapsed_ms": trip - FAULT_MS,
            "post_trip_rinse_v": ticks[-1]["rinse_v"],
        }

    drop = next((i for i, s in enumerate(ticks) if s[relay] == 0), None)
    if drop is None or not FAULT_MS <= drop <= FAULT_MS + STO_DROP_LIMIT_MS:
        raise SchemaValidationError(f"{case.fmea}: missing or late relay drop")
    if case.stimulus == "mains":
        check(drop == FAULT_MS, "mains loss must remove supply immediately")
    check(all(s[k] > 0 for s in ticks[:drop] for k in loaded), "premature actuator cutoff")
    outputs = ("ksafe_v", "conv_v", "mac_v", "rinse_v", "hood_v", "heater_on", "brake_v")
    # Only a command given after the reset may start a load again.
    restart = COMMAND_ON_MS if case.stimulus == "reset" else len(ticks)
    check(all(s[k] == 0 for s in ticks[drop:restart] for k in outputs), "actuator powered after trip")
    if case.stimulus in ("reset", "key"):
        # KWALK1 closes the tick after the stuck command goes off, so the block is not a dead machine.
        check(all(s["kwalk_v"] == 24 * int(s["t_ms"] > COMMAND_OFF_MS) for s in ticks[drop:]),
              "KWALK1 must stay open until the command is off")
        cut_by_estop = case.stimulus == "reset"
        check(all(s["kest_v"] == 24 * int(not cut_by_estop or s["t_ms"] > RESET_LET_GO_MS) for s in ticks[drop:]),
              "KEST1 must close only when RST1 is let go")
        check(all(s["conv_v"] == 48 for s in ticks[restart:]), "a new command must run the conveyor")
        metrics = {
            "sto_drop_time_ms": drop - FAULT_MS,
            "stuck_command_max_conv_v": max(s["conv_v"] for s in ticks[drop:COMMAND_OFF_MS]),
            "kwalk1_closed_after_command_off_ms": next(
                i for i, s in enumerate(ticks) if i > drop and s["kwalk_v"] > 0) - COMMAND_OFF_MS,
        }
        if cut_by_estop:
            metrics["new_command_conv_v"] = ticks[-1]["conv_v"]
        if case.kcmd1_welded_closed:
            metrics["kcmd1_welded_closed"] = True
        return metrics
    check(all(s[relay] == 0 for s in ticks[drop:]), "relay closed again without a reset")
    metrics = {"sto_drop_time_ms": drop - FAULT_MS, f"post_drop_{relay}": ticks[-1][relay]}
    if case.mode == "conveyor":
        metrics["post_drop_brake_v"] = ticks[-1]["brake_v"]
    if case.mode == "hood":
        positions = [s["shutter_pct"] for s in ticks]
        check(all(s["hood_v"] == 24 and s["shutter_pct"] == 100 for s in ticks[:drop]),
              "hood must be energized and open until cutoff")
        check(positions[drop] == 100 and positions[-1] == 0
              and all(a >= b >= 0 for a, b in zip(positions, positions[1:])), "invalid shutter return")
        closed = positions.index(0)
        metrics["shutter_travel_ms"] = closed - drop
        metrics["fault_to_closed_ms"] = closed - FAULT_MS
    return metrics


def _plot_samples(ticks: list[Sample], *, include_belt_mps: bool = False) -> list[Sample]:
    # Preserve both sides of every step and the exact end of mechanical travel.
    stride = 20 if len(ticks) > 500 else 5
    keep = set(range(0, len(ticks), stride)) | {len(ticks) - 1}
    discrete = ticks[0].keys() - CONTINUOUS_KEYS
    for i, (a, b) in enumerate(zip(ticks, ticks[1:])):
        if (
            any(a[k] != b[k] for k in discrete)
            or (a["shutter_pct"] > 0 and b["shutter_pct"] == 0)
            or (include_belt_mps and a["belt_mps"] > 0 and b["belt_mps"] == 0)
            or (include_belt_mps and a["belt_mps"] == D06_WALK_MPS and b["belt_mps"] < D06_WALK_MPS)
        ):
            keep.update((i, i + 1))
    # Keep the active inputs and loads plus common rail signals. Omit idle channels (and brake_v outside HIL-34).
    keys = {"t_ms", "ksafe_v", "fan_on"}
    keys.update(k for k in discrete if any(s[k] for s in ticks))
    if not include_belt_mps:
        keys.discard("brake_v")
    keys.update(k for k in ("kcmd1_edm", "led1_on", "status_short", "dial_pct") if k in ticks[0])
    if "status_short" in ticks[0] and "mac_v" in ticks[0]:
        keys.add("mac_v")
    if all(s["command"] for s in ticks):
        keys.discard("command")
    keys.update(k for k in ("shutter_pct", "temp_c", "fault_timer_ms") if k in ticks[0] and ticks[0][k] != ticks[-1][k])
    if include_belt_mps:
        keys.add("belt_mps")
    return [{k: v for k, v in ticks[i].items() if k in keys} for i in sorted(keep)]


def run_d06_scenarios(root: Path) -> list[dict[str, Any]]:
    folder = root / "machines" / "d06"
    profile = loads_strict_json(folder / "profile.json")
    validate_machine_profile(profile, "d06", "machines/d06/profile.json")
    if abs(float(profile["mechanics"]["max_belt_speed_mps"]) - D06_WALK_MPS) > 1e-6:
        raise SchemaValidationError(
            f"D06 profile max_belt_speed_mps ({profile['mechanics']['max_belt_speed_mps']}) != belts.D06_WALK_MPS ({D06_WALK_MPS})"
        )
    wiring = loads_strict_json(folder / "safety-wiring.json")
    if wiring != build_safety_wiring("d06", profile):
        raise SchemaValidationError("D06 HIL requires the tracked D06 netlist and FMEA to match the blueprint")
    scenarios = []
    for sid, case in CASES.items():
        ticks = _simulate(case)
        metrics = _evaluate(case, ticks)
        scenarios.append({
            "scenario_id": sid, "machine_id": "d06", "fmea_ref": case.fmea, "ctp_ref": case.ctp,
            "title": case.title, "fault_injected": case.fault, "expected_safe_behavior": case.response,
            "measured_sim_metrics": metrics, "trace_samples": _plot_samples(ticks, include_belt_mps=case.stimulus == "brake"),
            "passed": True, "hardware_status": "unmeasured",
        })
    return scenarios


def _channel(
    key: str,
    label: str,
    unit: str,
    upper: float,
    color: str,
    lower: float = 0.0,
    limit_val: float = 0.0,
    limit_label: str = "",
) -> dict[str, Any]:
    thermal = key == "temp_c"
    return {
        "key": key, "label": label, "unit": unit, "min_val": lower, "max_val": upper,
        "limit_val": THERMAL_CUTOFF_LIMIT_C if thermal else limit_val,
        "limit_label": f"{THERMAL_CUTOFF_LIMIT_C} C TFUSE1" if thermal else limit_label,
        "color_hex": color, "step": key not in CONTINUOUS_KEYS,
    }


def d06_console_meta() -> dict[str, dict[str, Any]]:
    """Use identical signals, ranges and step edges in the timing diagram and viewer."""
    blue, amber, green, red = "#38bdf8", "#fbbf24", "#34d399", "#ef4444"
    conveyor = _channel("conv_v", "CONV_M", "V", 60, blue)
    hood = _channel("hood_v", "Hood supply", "V", 30, blue)
    shutter = _channel("shutter_pct", "UV_SH open", "%", 105, green)
    channels = {
        "HIL-18": (["potty_gate", "wash_bar"], _channel("mac_v", "MAC_P", "V", 30, blue),
                   _channel("occ_trip", "Pad trip", "", 1.1, amber)),
        "HIL-19": (["belt", "safety_guard"], conveyor, _channel("pull_trip", "Pull cord", "", 1.1, amber)),
        "HIL-20": (["wash_bar", "odor_fan"], hood, shutter),
        "HIL-21": (["wash_bar"], _channel("rinse_v", "Rinse supply", "V", 30, blue),
                   _channel("temp_c", "Heater", "C", 41, "#fb7185", 35)),
        "HIL-22": (["wash_bar", "safety_guard"], hood, shutter),
        "HIL-23": (["belt", "safety_guard"], conveyor, _channel("command", "Command", "", 1.1, amber)),
        "HIL-24": (["belt"], conveyor, _channel("walk_key", "Walk key", "", 1.1, amber)),
        "HIL-30": (["belt", "safety_guard"], conveyor, _channel("command", "Command", "", 1.1, amber)),
        "HIL-33": (["belt", "safety_guard"], conveyor, _channel("led1_on", "LED1 fault", "", 1.1, red)),
        "HIL-34": (["belt", "safety_guard"], _channel("brake_v", "SPR_BRK", "V", 30, blue),
                   _channel("belt_mps", "Belt speed", "m/s", 2.5, green)),
        "HIL-35": (["potty_gate", "wash_bar"],
                   _channel("fault_timer_ms", "Fault timer", "ms", 75, amber, limit_val=float(SKEW_MS), limit_label=f"{SKEW_MS} ms SKEW_MS"),
                   _channel("led1_on", "LED1 fault", "", 1.1, red)),
        "HIL-36": (["belt"], conveyor, _channel("dial_pct", "DIAL1", "%", 110, amber)),
    }
    onset_labels = {"HIL-33": "Command on", "HIL-34": "Cmd off (BRK stuck)", "HIL-36": "Walk key in"}
    return {
        sid: {
            "short_title": CASES[sid].short_title,
            "highlight_parts": parts,
            "fault_onset_x": FAULT_MS,
            "fault_onset_label": onset_labels.get(sid, "Fault injected"),
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [first, second],
        }
        for sid, (parts, first, second) in channels.items()
    }


def playback_markers(sid: str, metrics: dict[str, int | float | bool]) -> dict[str, float]:
    """Absolute event times in ms, relative to the first sample of the trace."""
    events: dict[str, float] = {}
    if "brake_grip_elapsed_ms" in metrics:
        events.update((label, t) for t, label in CASES[sid].marks)
        events["Relay open"] = BRAKE_PULL_MS + metrics["sto_drop_time_ms"]
        events["SPR_BRK grips"] = BRAKE_PULL_MS + metrics["sto_drop_time_ms"] + metrics["brake_grip_elapsed_ms"]
        events["Belt stopped"] = metrics["belt_stopped_at_ms"]
        return events
    if "trip_elapsed_ms" in metrics:
        events["Thermal cutoff"] = FAULT_MS + metrics["trip_elapsed_ms"]
    elif "sto_drop_time_ms" in metrics and metrics["sto_drop_time_ms"] > 0:
        events["Relay open"] = FAULT_MS + metrics["sto_drop_time_ms"]
    if "shutter_travel_ms" in metrics:
        closed = FAULT_MS + metrics["fault_to_closed_ms"]
        events["Shutter halfway"] = closed - metrics["shutter_travel_ms"] / 2
        events["Shutter closed"] = closed
    events.update((label, t) for t, label in CASES[sid].marks)
    return events


def d06_diagram_marks(sid: str, metrics: dict[str, int | float | bool]) -> list[tuple[float, str, int | None]]:
    """Diagram event markers `(t_ms, label, y_offset_override)` derived from CASES and playback_markers."""
    if "brake_grip_elapsed_ms" in metrics:
        pb = playback_markers(sid, metrics)
        return [
            (pb["PULL1 trip"], "PULL1 trip", None),
            (pb["SPR_BRK grips"], "SPR_BRK grips", None),
            (pb["Belt stopped"], "Belt stopped", 38),
        ]
    return [(float(t), label, None) for t, label in CASES[sid].marks]


def d06_diagram_summary(metrics: dict[str, int | float | bool]) -> tuple[tuple[str, int, str], tuple[str, int, str]]:
    """Two right-column summary lines `((text, font_size, color), ...)` for one D06 timing panel."""
    if "trip_elapsed_ms" in metrics:
        return (f'TFUSE1 at {metrics["thermal_cutoff_trip_c"]} °C', 16, "#e2e8f0"), (
            f'{metrics["trip_elapsed_ms"]} ms after short', 14, "#e2e8f0",
        )
    if "edm_latch_elapsed_ms" in metrics:
        return (f'EDM latch in {metrics["edm_latch_elapsed_ms"]} ms', 16, "#e2e8f0"), (
            "LED1 on · retry blocked", 14, "#34d399",
        )
    if "trot_stopping_distance_mm" in metrics:
        return (f'Stop {metrics["trot_stopping_distance_mm"]} mm ({D06_WALK_MPS:g} m/s)', 15, "#e2e8f0"), (
            f'Wash {metrics["wash_index_stopping_distance_mm"]} mm · SPR_BRK', 14, "#34d399",
        )
    if "fault_latch_elapsed_ms" in metrics:
        return (f'Status latch in {metrics["fault_latch_elapsed_ms"]} ms', 15, "#e2e8f0"), (
            "LED1 on · wash blocked", 14, "#34d399",
        )
    if "walk_started_at_ms" in metrics:
        return (f'Blocked until {metrics["dial_zeroed_at_ms"]} ms', 15, "#e2e8f0"), (
            f'Walks at {metrics["walk_started_at_ms"]} ms (48 V)', 14, "#34d399",
        )
    first = (f'Power off in {metrics["sto_drop_time_ms"]} ms', 16, "#e2e8f0")
    if "fault_to_closed_ms" in metrics:
        return first, (f'Closed in {metrics["fault_to_closed_ms"]} ms', 14, "#34d399")
    if "stuck_command_max_conv_v" in metrics:
        return first, ("Stuck command cannot restart it", 14, "#34d399")
    return first, ("FAN1 stays on", 14, "#e2e8f0")
