"""D06 commercial tunnel fault simulations. All times and signals are unmeasured.

The electrical model follows the D06 netlist. A shutter position is an illustrative
mechanical state only. No irradiance, exposure, brake travel or liquid flow is modeled.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dog_machines.ledger import loads_strict_json, validate_machine_profile
from dog_machines.safety_wiring import (
    OCCUPANCY_TEST_KG,
    STO_DROP_LIMIT_MS,
    THERMAL_CUTOFF_LIMIT_C,
    build_safety_wiring,
)
from dog_machines.schemas import SchemaValidationError

CONTINUOUS_KEYS = {"t_ms", "temp_c", "shutter_pct"}
FAULT_MS = 20
RELEASE_MS = 60
# Illustrative plant parameters, distinct from the netlist's acceptance targets.
RELAY_DELAY_MS = 14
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
        "The exit cord trips PULL1 for 40 ms with the conveyor drive enabled.",
        "KSAFE1 cuts CONV_M and stays open after release. Belt coast is outside this model.",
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
}


@dataclass
class D06PlantSim:
    """One run begins at steady state. Trips latch until the run ends, with no reset input."""

    mode: str
    relay_delay_ms: int = RELAY_DELAY_MS
    shutter_travel_ms: int = SHUTTER_TRAVEL_MS
    fuse_trip_mc: int = FUSE_TRIP_MC
    mains_ok: bool = True
    pads: tuple[bool, bool] = (False, False)
    curtains: tuple[bool, bool] = (False, False)
    pull_cords: tuple[bool, bool] = (False, False)
    heater_shorted: bool = False
    t_ms: int = 0
    drop_at_ms: int | None = None
    shutter_open_ms: int = 0
    temp_mc: int = 36_000
    tfuse_closed: bool = True
    heating: bool = False

    def step_1ms(self) -> Sample:
        """Apply inputs at t, sample outputs at t, then advance to the next tick."""
        t = self.t_ms
        occ = any(self.pads) or any(self.curtains)
        pull = any(self.pull_cords)
        if not self.mains_ok:
            self.drop_at_ms = t
        elif (occ or pull) and self.drop_at_ms is None:
            # An interlock already open on startup prevents initial energization.
            self.drop_at_ms = t + self.relay_delay_ms if t else 0
        sto_on = self.mains_ok and (self.drop_at_ms is None or t < self.drop_at_ms)

        # Integrate the previous interval. Integer millidegrees keep trip timing exact.
        if self.heating:
            self.temp_mc += RAMP_MC_PER_MS
        if self.temp_mc >= self.fuse_trip_mc:
            self.tfuse_closed = False
        branch_on = sto_on and self.tfuse_closed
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

        self.t_ms += 1
        return {
            "t_ms": t,
            "occ_trip": int(occ),
            "pull_trip": int(pull),
            "ksafe_v": 24 * int(sto_on),
            "conv_v": 48 * int(sto_on and self.mode == "conveyor"),
            "mac_v": 24 * int(sto_on and self.mode == "wash_flush"),
            "rinse_v": 24 * int(rinse_on),
            "hood_v": 24 * int(hood_on),
            "fan_on": int(self.mains_ok),
            "heater_on": int(self.heating),
            "temp_c": self.temp_mc / 1000,
            "shutter_pct": shutter_pct,
        }


def _simulate(case: TunnelCase) -> list[Sample]:
    plant = D06PlantSim(case.mode)
    ticks = []
    duration_ms = 1000 if case.stimulus == "short" else 200
    for t in range(duration_ms + 1):
        if t >= FAULT_MS:
            if case.stimulus == "pad":
                plant.pads = (True, False)
            elif case.stimulus == "pull":
                plant.pull_cords = (False, t < RELEASE_MS)
            elif case.stimulus == "mains":
                plant.mains_ok = False
            elif case.stimulus == "short":
                plant.heater_shorted = True
            elif case.stimulus == "curtain":
                plant.curtains = (t < RELEASE_MS, False)
        ticks.append(plant.step_1ms())
    return ticks


def _evaluate(case: TunnelCase, ticks: list[Sample]) -> dict[str, int | float]:
    """Check the complete 1 ms run before retaining any downsampled plot points."""
    def check(ok: bool, detail: str) -> None:
        if not ok:
            raise SchemaValidationError(f"{case.fmea}: {detail}")

    check(len(ticks) > FAULT_MS and all(s["t_ms"] == i for i, s in enumerate(ticks)),
          "incomplete tick sequence")
    loaded = {
        "wash_flush": ("mac_v", "rinse_v"),
        "conveyor": ("conv_v",),
        "rinse": ("rinse_v",),
        "hood": ("hood_v",),
    }[case.mode]
    check(all(s["ksafe_v"] == 24 and all(s[k] > 0 for k in loaded) for s in ticks[:FAULT_MS]),
          "missing energized baseline")
    check(all(s["fan_on"] == int(case.stimulus != "mains" or s["t_ms"] < FAULT_MS)
              for s in ticks), "dedicated FAN1 rail mismatch")
    for s in ticks:
        t = s["t_ms"]
        pulse = FAULT_MS <= t < RELEASE_MS
        occupied = (case.stimulus == "pad" and t >= FAULT_MS) or (case.stimulus == "curtain" and pulse)
        check(s["occ_trip"] == int(occupied) and s["pull_trip"] == int(case.stimulus == "pull" and pulse),
              "unexpected interlock input")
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

    drop = next((i for i, s in enumerate(ticks) if s["ksafe_v"] == 0), None)
    if drop is None or not FAULT_MS <= drop <= FAULT_MS + STO_DROP_LIMIT_MS:
        raise SchemaValidationError(f"{case.fmea}: missing or late KSAFE1 drop")
    if case.stimulus == "mains":
        check(drop == FAULT_MS, "mains loss must remove supply immediately")
    check(all(s[k] > 0 for s in ticks[:drop] for k in loaded), "premature actuator cutoff")
    outputs = ("ksafe_v", "conv_v", "mac_v", "rinse_v", "hood_v", "heater_on")
    check(all(s[k] == 0 for s in ticks[drop:] for k in outputs), "actuator powered after trip")
    metrics = {"sto_drop_time_ms": drop - FAULT_MS, "post_drop_ksafe_v": ticks[-1]["ksafe_v"]}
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


def _plot_samples(ticks: list[Sample]) -> list[Sample]:
    # Preserve both sides of every step and the exact end of mechanical travel.
    stride = 20 if len(ticks) > 500 else 5
    keep = set(range(0, len(ticks), stride)) | {len(ticks) - 1}
    discrete = ticks[0].keys() - CONTINUOUS_KEYS
    for i, (a, b) in enumerate(zip(ticks, ticks[1:])):
        if any(a[k] != b[k] for k in discrete) or (a["shutter_pct"] > 0 and b["shutter_pct"] == 0):
            keep.update((i, i + 1))
    # Keep the active inputs and loads plus common rail signals. Omit idle channels.
    keys = {"t_ms", "ksafe_v", "fan_on"}
    keys.update(k for k in discrete if any(s[k] for s in ticks))
    keys.update(k for k in ("shutter_pct", "temp_c") if ticks[0][k] != ticks[-1][k])
    return [{k: v for k, v in ticks[i].items() if k in keys} for i in sorted(keep)]


def run_d06_scenarios(root: Path) -> list[dict[str, Any]]:
    folder = root / "machines" / "d06"
    profile = loads_strict_json(folder / "profile.json")
    validate_machine_profile(profile, "d06", "machines/d06/profile.json")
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
            "measured_sim_metrics": metrics, "trace_samples": _plot_samples(ticks),
            "passed": True, "hardware_status": "unmeasured",
        })
    return scenarios


def _channel(key: str, label: str, unit: str, upper: float, color: str,
             lower: float = 0.0) -> dict[str, Any]:
    thermal = key == "temp_c"
    return {
        "key": key, "label": label, "unit": unit, "min_val": lower, "max_val": upper,
        "limit_val": THERMAL_CUTOFF_LIMIT_C if thermal else 0.0,
        "limit_label": f"{THERMAL_CUTOFF_LIMIT_C} C TFUSE1" if thermal else "",
        "color_hex": color, "step": key not in CONTINUOUS_KEYS,
    }


def d06_console_meta() -> dict[str, dict[str, Any]]:
    """Use identical signals, ranges and step edges in the timing diagram and viewer."""
    blue, amber = "#38bdf8", "#fbbf24"
    hood = _channel("hood_v", "Hood supply", "V", 30, blue)
    shutter = _channel("shutter_pct", "UV_SH open", "%", 105, "#34d399")
    channels = {
        "HIL-18": (["potty_gate", "wash_bar"], _channel("mac_v", "MAC_P", "V", 30, blue),
                   _channel("occ_trip", "Pad trip", "", 1.1, amber)),
        "HIL-19": (["belt", "safety_guard"], _channel("conv_v", "CONV_M", "V", 60, blue),
                   _channel("pull_trip", "Pull cord", "", 1.1, amber)),
        "HIL-20": (["wash_bar", "odor_fan"], hood, shutter),
        "HIL-21": (["wash_bar"], _channel("rinse_v", "Rinse supply", "V", 30, blue),
                   _channel("temp_c", "Heater", "C", 41, "#fb7185", 35)),
        "HIL-22": (["wash_bar", "safety_guard"], hood, shutter),
    }
    return {
        sid: {
            "short_title": CASES[sid].short_title,
            "highlight_parts": parts,
            "fault_onset_x": FAULT_MS,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [first, second],
        }
        for sid, (parts, first, second) in channels.items()
    }


def playback_markers(metrics: dict[str, int | float]) -> dict[str, float]:
    """Absolute event times in ms, relative to the first sample of the trace."""
    events = {}
    if "trip_elapsed_ms" in metrics:
        events["Thermal cutoff"] = FAULT_MS + metrics["trip_elapsed_ms"]
    elif metrics["sto_drop_time_ms"] > 0:
        events["Relay open"] = FAULT_MS + metrics["sto_drop_time_ms"]
    if "shutter_travel_ms" in metrics:
        closed = FAULT_MS + metrics["fault_to_closed_ms"]
        events["Shutter halfway"] = closed - metrics["shutter_travel_ms"] / 2
        events["Shutter closed"] = closed
    return events
