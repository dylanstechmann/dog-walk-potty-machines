"""Zero-dependency deterministic safety-state and fault-injection verifier for D01-D06.

Generates machines/safety-hil-report.json, timing diagrams and the verification guide.
The 1 ms models include documented longer thermal and ventilation steps on D05 and D04.

Honest Status Boundary: strictly simulation_only=true, physical_operation_authorized=false,
manufacturing_release=false, human_review_required=true, veterinary_or_animal_tested=false,
hardware_status="unmeasured", bench_measurements=[]. Simulated HIL verification never
substitutes for physical CTP-01..CTP-06 bench testing.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NamedTuple

from dog_machines.bench_intake import _protocol_metric_specs
from dog_machines import belts, fold_deck
from dog_machines.belts import D02_BRAKE_MPS2
from dog_machines.bench_pack import D04_PASSIVE_STACK_CONSTANTS, d04_passive_buoyancy_flows
from dog_machines.d06_hil import (
    CASES as D06_CASES,
    d06_console_meta,
    d06_diagram_marks,
    d06_diagram_summary,
    run_d06_scenarios,
)
from dog_machines.ledger import (
    first_json_mismatch,
    loads_strict_json,
    repo_root_from_module,
    validate_no_currency,
    validate_no_host_paths,
    write_json_clean,
)
from dog_machines.safety_relay import KCMD_SWITCH_MS, RELAY_DROP_MS, SafetyRelay
from dog_machines.safety_wiring import BRAKE_GRIP_MS, RESTART_DWELL_MS, STO_DROP_LIMIT_MS
from dog_machines.schemas import (
    REQUIRED_STATUS_BOUNDARY,
    SAFETY_HIL_SCHEMA,
    SchemaValidationError,
    require_finite_num,
    require_strict_int,
    validate_status_boundary,
)
from dog_machines.wash_controller import CLEAR_MS, RULES, SKEW_MS, Seen, State, in_words, step as wash_step

_RESIDENTIAL_SCENARIO_META: dict[str, tuple[str, str, str]] = {
    "HIL-01": ("d02", "FMEA-D02-01", "CTP-01"),
    "HIL-02": ("d02", "FMEA-D02-02", "CTP-02 / CTP-03"),
    "HIL-03": ("d02", "FMEA-D02-03", "CTP-03"),
    "HIL-04": ("d02", "FMEA-D02-04", "CTP-04"),
    "HIL-05": ("d02", "FMEA-D02-05", "CTP-05"),
    "HIL-06": ("d02", "FMEA-D02-01", "CTP-01"),
    "HIL-07": ("d05", "FMEA-D05-01", "CTP-01"),
    "HIL-08": ("d05", "FMEA-D05-04", "CTP-06"),
    "HIL-09": ("d03", "FMEA-D03-01", "CTP-01"),
    "HIL-10": ("d03", "FMEA-D03-05", "CTP-03"),
    "HIL-11": ("d03", "FMEA-D03-04", "CTP-04"),
    "HIL-12": ("d01", "FMEA-D01-01", "CTP-01"),
    "HIL-13": ("d01", "FMEA-D01-03", "CTP-03"),
    "HIL-14": ("d01", "FMEA-D01-04", "CTP-04"),
    "HIL-15": ("d04", "FMEA-D04-01", "CTP-01"),
    "HIL-16": ("d04", "FMEA-D04-05", "CTP-03"),
    "HIL-17": ("d04", "FMEA-D04-04", "CTP-04"),
    "HIL-25": ("d02", "FMEA-D02-07", "CTP-03"),
    "HIL-26": ("d02", "FMEA-D02-08", "CTP-03"),
    "HIL-27": ("d03", "FMEA-D03-07", "CTP-03"),
    "HIL-28": ("d02", "FMEA-D02-11", "CTP-03"),
    "HIL-29": ("d02", "FMEA-D02-11", "CTP-03"),
    "HIL-31": ("d02", "FMEA-D02-12", "CTP-01"),
    "HIL-32": ("d02", "FMEA-D02-11", "CTP-01"),
}


def _hil_num(sid: str) -> int:
    return int(sid.split("-")[1])


EXPECTED_SCENARIO_META: dict[str, tuple[str, str, str]] = dict(
    sorted(
        {
            **_RESIDENTIAL_SCENARIO_META,
            **{sid: ("d06", case.fmea, case.ctp) for sid, case in D06_CASES.items()},
        }.items(),
        key=lambda item: _hil_num(item[0]),
    )
)
EXPECTED_HIL_SCENARIO_IDS = tuple(EXPECTED_SCENARIO_META)
PASS_VERDICT = f"ALL_{len(EXPECTED_HIL_SCENARIO_IDS)}_SIMULATED_PASS"


def _load_hil_thresholds(repo_root: Path) -> dict[str, Any]:
    """Load authoritative D01-D05 HIL pass/fail limits from bench-prototype-pack.json & bench_intake."""
    d01_pack = loads_strict_json(repo_root / "machines" / "d01" / "bench-prototype-pack.json")
    d02_pack = loads_strict_json(repo_root / "machines" / "d02" / "bench-prototype-pack.json")
    d03_pack = loads_strict_json(repo_root / "machines" / "d03" / "bench-prototype-pack.json")
    d04_pack = loads_strict_json(repo_root / "machines" / "d04" / "bench-prototype-pack.json")
    d05_pack = loads_strict_json(repo_root / "machines" / "d05" / "bench-prototype-pack.json")
    d01_specs = _protocol_metric_specs("d01", d01_pack)
    d02_specs = _protocol_metric_specs("d02", d02_pack)
    d03_specs = _protocol_metric_specs("d03", d03_pack)
    d04_specs = _protocol_metric_specs("d04", d04_pack)
    d05_specs = _protocol_metric_specs("d05", d05_pack)

    def _limit(specs: dict[str, list[dict[str, Any]]], ctp: str, mid: str) -> float:
        for m in specs[ctp]:
            if m["metric_id"] == mid:
                return float(m["limit"])
        raise SchemaValidationError(f"Missing threshold {ctp}.{mid}")

    d01_drv = d01_pack["drive_and_safety_screening"]
    d02_drv = d02_pack["drive_and_safety_screening"]
    d03_drv = d03_pack["drive_and_safety_screening"]
    d04_drv = d04_pack["drive_and_safety_screening"]
    d05_drv = d05_pack["drive_and_safety_screening"]
    return {
        "d01_pack": d01_pack,
        "d02_pack": d02_pack,
        "d03_pack": d03_pack,
        "d04_pack": d04_pack,
        "d05_pack": d05_pack,
        "d01_sto_drop_limit_ms": min(
            float(d01_drv["sto_relay_drop_target_ms"]),
            _limit(d01_specs, "CTP-01", "sto_drop_time_ms"),
        ),
        "d01_dom_act_residual_max_v": _limit(d01_specs, "CTP-01", "dom_act_residual_v"),
        "d01_restart_dwell_ms": _limit(d01_specs, "CTP-01", "restart_dwell_ms"),
        "d01_drum_return_max_s": _limit(d01_specs, "CTP-03", "drum_return_time_s"),
        "d01_mag_brake_max_s": _limit(d01_specs, "CTP-03", "mag_brake_coast_stop_s"),
        "d01_thermal_cutoff_c": float(d01_drv["thermal_cutoff_c"]),
        "d02_sto_drop_limit_ms": min(
            float(d02_drv["sto_relay_drop_target_ms"]),
            _limit(d02_specs, "CTP-01", "sto_drop_time_ms"),
        ),
        "d02_dom_act_residual_max_v": _limit(d02_specs, "CTP-01", "dom_act_residual_v"),
        "d02_restart_dwell_ms": _limit(d02_specs, "CTP-01", "restart_dwell_ms"),
        "d02_wash_index_stop_limit_mm": _limit(d02_specs, "CTP-03", "sto_stopping_distance_mm"),
        "d02_trot_stop_limit_mm": float(d02_drv["sto_max_trot_stopping_distance_mm"]),
        "d02_thermal_cutoff_c": float(d02_drv["thermal_cutoff_c"]),
        "d03_sto_drop_limit_ms": min(
            float(d03_drv["sto_relay_drop_target_ms"]),
            _limit(d03_specs, "CTP-01", "sto_drop_time_ms"),
        ),
        "d03_dom_act_residual_max_v": _limit(d03_specs, "CTP-01", "dom_act_residual_v"),
        "d03_restart_dwell_ms": _limit(d03_specs, "CTP-01", "restart_dwell_ms"),
        "d03_thermal_cutoff_c": float(d03_drv["thermal_cutoff_c"]),
        "d03_max_fold_rate_deg_s": min(
            float(d03_drv["max_allowed_fold_rate_deg_s"]),
            _limit(d03_specs, "CTP-03", "damped_fold_rate_deg_s"),
        ),
        "d04_sto_drop_limit_ms": min(
            float(d04_drv["sto_relay_drop_target_ms"]),
            _limit(d04_specs, "CTP-01", "sto_drop_time_ms"),
        ),
        "d04_dom_act_residual_max_v": _limit(d04_specs, "CTP-01", "dom_act_residual_v"),
        "d04_restart_dwell_ms": _limit(d04_specs, "CTP-01", "restart_dwell_ms"),
        "d04_louver_open_max_s": _limit(d04_specs, "CTP-03", "louver_fail_open_s"),
        "d04_drum_return_max_s": _limit(d04_specs, "CTP-03", "drum_return_time_s"),
        "d04_thermal_cutoff_c": float(d04_drv["thermal_cutoff_c"]),
        "d05_pedal_abuse_n": float(d05_drv["ctp01_pedal_abuse_load_n"]),
        "d05_drum_rot_max_deg": _limit(d05_specs, "CTP-01", "drum_rotation_deg"),
        "d05_drum_return_max_s": _limit(d05_specs, "CTP-03", "drum_return_time_s"),
        "d05_eddy_thermal_limit_c": float(d05_drv["ctp06_thermal_limit_c"]),
    }


@dataclass
class RelayPlant:
    """KEST1 and KSAFE1, shared by the D01-D04 plants. MCU1 can only keep a relay from closing."""

    t_ms: int = 0
    occ1_ch1_welded_closed: bool = False
    kcmd1_welded_closed: bool = False
    kcmd2_welded_closed: bool = False
    rst1_pressed: bool = False
    kest1: SafetyRelay = field(default_factory=SafetyRelay)
    ksafe1: SafetyRelay = field(default_factory=lambda: SafetyRelay(start_delay_ms=RESTART_DWELL_MS))
    _rst1_was_pressed: bool = False
    kcmd1_edm_no: bool = False
    kcmd2_edm_no: bool = False
    _kcmd1_wait_ms: int = 0
    _kcmd2_wait_ms: int = 0

    def _start_loop_closed(self, command_on: bool) -> bool:
        """KCMD1 and KCMD2 NC contacts sit in series in every start loop (Y1-Y2)."""
        return (self.kcmd1_welded_closed or not command_on) and (self.kcmd2_welded_closed or not command_on)

    def _step_relays(
        self, *, occupied: bool, estop_open: bool, command_on: bool, supply_ok: bool, supply_lost: bool,
        guard_open: bool = False,
    ) -> None:
        """Advance both relays by 1 ms.

        KEST1 watches the E-stop and closes only as RST1 is let go. KSAFE1 watches the pad, KEST1 and
        `guard_open`, and closes by itself once they have stayed healthy and both series KCMD1/KCMD2
        NC contacts are closed (every command off, tolerating any single KCMD weld).
        A welded OCC1 Ch1 contact hides the dog from one KSAFE1 channel. KEST1 and the guard open both.
        """
        released = self._rst1_was_pressed and not self.rst1_pressed
        self._rst1_was_pressed = self.rst1_pressed
        if supply_lost:
            self.kcmd1_edm_no = False
            self.kcmd2_edm_no = False
            self._kcmd1_wait_ms = 0
            self._kcmd2_wait_ms = 0
        else:
            kcmd_target = command_on and supply_ok
            if self.kcmd1_welded_closed:
                self.kcmd1_edm_no = False
                self._kcmd1_wait_ms = 0
            elif kcmd_target != self.kcmd1_edm_no:
                w1 = self._kcmd1_wait_ms + 1
                if w1 >= KCMD_SWITCH_MS:
                    self.kcmd1_edm_no = kcmd_target
                    self._kcmd1_wait_ms = 0
                else:
                    self._kcmd1_wait_ms = w1
            elif self._kcmd1_wait_ms:
                self._kcmd1_wait_ms = 0
            if self.kcmd2_welded_closed:
                self.kcmd2_edm_no = False
                self._kcmd2_wait_ms = 0
            elif kcmd_target != self.kcmd2_edm_no:
                w2 = self._kcmd2_wait_ms + 1
                if w2 >= KCMD_SWITCH_MS:
                    self.kcmd2_edm_no = kcmd_target
                    self._kcmd2_wait_ms = 0
                else:
                    self._kcmd2_wait_ms = w2
            elif self._kcmd2_wait_ms:
                self._kcmd2_wait_ms = 0
        self.kest1.step(not estop_open, not estop_open, start=released, supply_ok=supply_ok, supply_lost=supply_lost)
        guard_open = guard_open or not self.kest1.closed
        self.ksafe1.step(
            not guard_open and (self.occ1_ch1_welded_closed or not occupied),
            not guard_open and not occupied,
            start=self._start_loop_closed(command_on), supply_ok=supply_ok, supply_lost=supply_lost,
        )

    def _powered_by(self, *relays: SafetyRelay) -> bool:
        """KEST1 is upstream of every other relay. Any one of `relays` can then feed the load."""
        return self.kest1.closed and any(relay.closed for relay in relays)


@dataclass
class D04PlantSim(RelayPlant):
    """Discrete-time (1 ms) deterministic D04 enclosed carbon-pod booth safety & stack-vent plant."""

    ac_mains_ok: bool = True
    psu_voltage_v: float = 24.0
    dog_mass_kg: float = 0.0
    port1_tripped: bool = False
    fan_powered: bool = True
    heater_mosfet_shorted: bool = False
    mcu_force_gate_cmd: bool = False
    mcu_force_wash_cmd: bool = False
    mcu_thermistor_frozen: bool = False

    # Internal hardware state
    _ac_loss_ms: int = 0
    tfuse1_closed: bool = True
    wash_heater_temp_c: float = 22.0
    dom_act_voltage_v: float = 24.0
    gate_power_w: float = 0.0
    wash_power_w: float = 0.0
    drum_angle_deg: float = 0.0
    _drum_omega_rad_s: float = 0.0
    deck_speed_mps: float = 0.0
    deck_driven: bool = False
    louver_angle_deg: float = 10.0
    _louver_omega_rad_s: float = 0.0
    co2_rise_ppm: float = 111.0
    booth_temp_rise_c: float = 1.35
    tfuse_trip_c: float = 39.6

    def step_1ms(self) -> dict[str, float | bool | int]:
        """Advance D04 STO, 40 C TFUSE1, fail-open LOUV1 damper, drum return & passive stack ODE by 1 ms."""
        self.t_ms += 1
        dt_s = 0.001

        if self.ac_mains_ok:
            self._ac_loss_ms = 0
            self.psu_voltage_v = 24.0
        else:
            self._ac_loss_ms += 1
            self.psu_voltage_v = max(0.0, 24.0 * math.exp(-self._ac_loss_ms / 1.5))
            if self.psu_voltage_v < 0.05:
                self.psu_voltage_v = 0.0

        self._step_relays(
            occupied=self.dog_mass_kg >= 4.0,
            estop_open=self.port1_tripped,
            command_on=self.mcu_force_gate_cmd or self.mcu_force_wash_cmd,
            supply_ok=self.ac_mains_ok,
            supply_lost=self._ac_loss_ms >= 6,
        )
        self.dom_act_voltage_v = self.psu_voltage_v if self._powered_by(self.ksafe1) else 0.0

        if self.wash_heater_temp_c >= self.tfuse_trip_c:
            self.tfuse1_closed = False

        if self.dom_act_voltage_v > 12.0:
            mcu_heater_allowed = True if self.mcu_thermistor_frozen else (self.wash_heater_temp_c < 36.0)
            heater_demanded = self.heater_mosfet_shorted or (self.mcu_force_wash_cmd and mcu_heater_allowed)
            self.wash_power_w = 171.0 if (heater_demanded and self.tfuse1_closed) else 0.0
            self.gate_power_w = 38.0 if self.mcu_force_gate_cmd else 0.0
        else:
            self.wash_power_w = 0.0
            self.gate_power_w = 0.0

        # Wall/grate wash + breeze heater thermal model (42 J/K manifold, 155 W element)
        p_heat = 155.0 if self.wash_power_w > 0.0 else 0.0
        q_loss = 1.4 * (self.wash_heater_temp_c - 22.0)
        self.wash_heater_temp_c += ((p_heat - q_loss) / 42.0) * dt_s

        # Rotary odor drum torsion-spring snapback when GATE_M de-energized
        if self.gate_power_w <= 0.0 and self.drum_angle_deg > 0.0:
            theta = math.radians(self.drum_angle_deg)
            alpha = (-2.4 * theta - 0.24 * self._drum_omega_rad_s) / 0.018
            self._drum_omega_rad_s += alpha * dt_s
            theta += self._drum_omega_rad_s * dt_s
            if theta <= 0.0:
                self.drum_angle_deg = 0.0
                self._drum_omega_rad_s = 0.0
            else:
                self.drum_angle_deg = math.degrees(theta)
        else:
            self._drum_omega_rad_s = 0.0

        # Rooftop LOUV1 torsion-spring fail-open damper (10 deg -> 85 deg open <= 0.40 s on AC/fan loss)
        fan_active = self.ac_mains_ok and self.fan_powered
        if not fan_active and self.louver_angle_deg < 85.0:
            target = math.radians(85.0)
            cur = math.radians(self.louver_angle_deg)
            alpha_l = (1.8 * (target - cur) - 0.16 * self._louver_omega_rad_s) / 0.009
            self._louver_omega_rad_s += alpha_l * dt_s
            cur += self._louver_omega_rad_s * dt_s
            if cur >= target:
                self.louver_angle_deg = 85.0
                self._louver_omega_rad_s = 0.0
            else:
                self.louver_angle_deg = max(10.0, math.degrees(cur))
        elif fan_active:
            self._louver_omega_rad_s = 0.0

        # Passive magnetic deck drag smoothly brakes unloaded slat-mill coasting to 0.0 m/s (6.0 m/s^2)
        if self.deck_speed_mps > 0.0 and not self.deck_driven and (not self.ac_mains_ok or self.dog_mass_kg < 4.0):
            self.deck_speed_mps = max(0.0, self.deck_speed_mps - 6.0 * dt_s)

        # Booth interior air quality & coupled portal + rooftop LOUV1 buoyancy stack ventilation (shared with bench_pack.py)
        c_stk = D04_PASSIVE_STACK_CONSTANTS
        if fan_active:
            q_therm = 0.03776  # 80 CFM active HEPA+carbon turret
            q_co2 = 0.03776
        else:
            _, _, q_therm = d04_passive_buoyancy_flows(self.booth_temp_rise_c, self.louver_angle_deg)
            q_co2 = c_stk["mixing_efficiency"] * q_therm
        self.co2_rise_ppm += ((4.2 - q_co2 * self.co2_rise_ppm) / 1.05) * dt_s
        self.booth_temp_rise_c += (
            (c_stk["dog_heat_w"] - (c_stk["rho_air_kg_m3"] * c_stk["cp_air_j_kg_k"] * q_therm + c_stk["shell_ua_w_k"]) * self.booth_temp_rise_c)
            / 1450.0
        ) * dt_s

        return {
            "t_ms": self.t_ms,
            "dom_act_v": round(self.dom_act_voltage_v, 2),
            "temp_c": round(self.wash_heater_temp_c, 2),
            "drum_deg": round(self.drum_angle_deg, 2),
            "deck_mps": round(self.deck_speed_mps, 3),
            "louver_deg": round(self.louver_angle_deg, 2),
            "co2_rise_ppm": round(self.co2_rise_ppm, 1),
            "booth_temp_rise_c": round(self.booth_temp_rise_c, 2),
            "ksafe1_closed": self.ksafe1.closed,
            "tfuse1_closed": self.tfuse1_closed,
        }


@dataclass
class D01PlantSim(RelayPlant):
    """Discrete-time (1 ms) deterministic D01 rear potty-dock slat-mill safety plant."""

    ac_mains_ok: bool = True
    psu_voltage_v: float = 24.0
    dog_mass_kg: float = 0.0
    paw1_tripped: bool = False
    heater_mosfet_shorted: bool = False
    mcu_force_gate_cmd: bool = False
    mcu_force_wash_cmd: bool = False
    mcu_thermistor_frozen: bool = False

    # Internal hardware state
    _ac_loss_ms: int = 0
    tfuse1_closed: bool = True
    wash_heater_temp_c: float = 22.0
    dom_act_voltage_v: float = 24.0
    gate_power_w: float = 0.0
    wash_power_w: float = 0.0
    drum_angle_deg: float = 0.0
    _drum_omega_rad_s: float = 0.0
    deck_speed_mps: float = 0.0
    deck_driven: bool = False
    tfuse_trip_c: float = 39.6

    def step_1ms(self) -> dict[str, float | bool | int]:
        """Advance D01 STO, 40 C TFUSE1, torsion-spring drum & magnetic deck drag by 1 ms."""
        self.t_ms += 1
        dt_s = 0.001

        if self.ac_mains_ok:
            self._ac_loss_ms = 0
            self.psu_voltage_v = 24.0
        else:
            self._ac_loss_ms += 1
            self.psu_voltage_v = max(0.0, 24.0 * (1.0 - self._ac_loss_ms / 6.0))

        self._step_relays(
            occupied=self.dog_mass_kg >= 4.0,
            estop_open=self.paw1_tripped,
            command_on=self.mcu_force_gate_cmd or self.mcu_force_wash_cmd,
            supply_ok=self.psu_voltage_v >= 18.0,
            supply_lost=self.psu_voltage_v < 12.0,
        )
        self.dom_act_voltage_v = self.psu_voltage_v if self._powered_by(self.ksafe1) else 0.0

        # Series 40 C mechanical bimetallic TFUSE1 on 143 W under-dock rinse heater
        if self.wash_heater_temp_c >= self.tfuse_trip_c:
            self.tfuse1_closed = False

        if self.dom_act_voltage_v >= 18.0:
            mcu_sensed_temp_c = 22.0 if self.mcu_thermistor_frozen else self.wash_heater_temp_c
            mcu_heater_allowed = mcu_sensed_temp_c < 36.0
            heater_demanded = self.heater_mosfet_shorted or (self.mcu_force_wash_cmd and mcu_heater_allowed)
            self.wash_power_w = 155.0 if (heater_demanded and self.tfuse1_closed) else 0.0
            self.gate_power_w = 38.0 if self.mcu_force_gate_cmd else 0.0
        else:
            self.wash_power_w = 0.0
            self.gate_power_w = 0.0

        # Under-dock rinse heater thermal model (40 J/K manifold, 143 W heating element)
        p_heat = 143.0 if self.wash_power_w > 0.0 else 0.0
        q_loss = 1.4 * (self.wash_heater_temp_c - 22.0)
        self.wash_heater_temp_c += ((p_heat - q_loss) / 40.0) * dt_s

        # SPR_BRK torsion-spring rotary drum snapback when GATE_M is unpowered (k=2.4 Nm/rad, I=0.018, c=0.24)
        if self.gate_power_w <= 0.0 and self.drum_angle_deg > 0.0:
            theta = math.radians(self.drum_angle_deg)
            alpha = (-2.4 * theta - 0.24 * self._drum_omega_rad_s) / 0.018
            self._drum_omega_rad_s += alpha * dt_s
            theta += self._drum_omega_rad_s * dt_s
            if theta <= 0.0:
                self.drum_angle_deg = 0.0
                self._drum_omega_rad_s = 0.0
            else:
                self.drum_angle_deg = math.degrees(theta)
        else:
            self._drum_omega_rad_s = 0.0

        # Passive magnetic deck drag smoothly brakes unloaded slat-mill coasting to 0.0 m/s (6.0 m/s^2)
        if self.deck_speed_mps > 0.0 and not self.deck_driven and (not self.ac_mains_ok or self.dog_mass_kg < 4.0):
            self.deck_speed_mps = max(0.0, self.deck_speed_mps - 6.0 * dt_s)

        return {
            "t_ms": self.t_ms,
            "dom_act_v": round(self.dom_act_voltage_v, 2),
            "temp_c": round(self.wash_heater_temp_c, 2),
            "drum_deg": round(self.drum_angle_deg, 2),
            "deck_mps": round(self.deck_speed_mps, 3),
            "ksafe1_closed": self.ksafe1.closed,
            "tfuse1_closed": self.tfuse1_closed,
        }


@dataclass
class D02PlantSim(RelayPlant):
    """Discrete-time (1 ms) deterministic D02 electrical/mechanical safety plant."""

    kwalk1: SafetyRelay = field(default_factory=lambda: SafetyRelay(closed=False))
    walk_key_in: bool = False
    ac_mains_ok: bool = True
    psu_voltage_v: float = 24.0
    dog_mass_kg: float = 0.0
    paw1_tripped: bool = False
    heater_mosfet_shorted: bool = False
    fan_stalled: bool = False
    mcu_force_wash_cmd: bool = False
    mcu_force_scraper_cmd: bool = False
    mcu_force_belt_cmd: bool = False
    mcu_thermistor_frozen: bool = False

    # Internal hardware state
    _ac_loss_ms: int = 0
    tfuse1_closed: bool = True
    rinse_heater_temp_c: float = 22.0
    belt_speed_mps: float = 0.0
    belt_travel_mm: float = 0.0
    belt_voltage_v: float = 24.0
    dom_act_voltage_v: float = 24.0
    wash_power_w: float = 0.0
    scraper_power_w: float = 0.0
    sump_odor_ppm: float = 1.0
    tfuse_trip_c: float = 39.6
    _brake_decel_mps2: float = D02_BRAKE_MPS2
    _brake_wait_ms: int = 0  # Time until SPR_BRK grips, once it loses power
    _trot_mode: bool = False

    @classmethod
    def walking(cls, **state: Any) -> D02PlantSim:
        """A dog trotting at 1.8 m/s with the walk key in, so KWALK1 feeds the belt and KSAFE1 is open."""
        start = {
            "walk_key_in": True, "dog_mass_kg": 22.0, "mcu_force_belt_cmd": True,
            "belt_speed_mps": 1.8, "_trot_mode": True, "dom_act_voltage_v": 0.0,
            "ksafe1": SafetyRelay(closed=False, start_delay_ms=RESTART_DWELL_MS), "kwalk1": SafetyRelay(),
        }
        return cls(**{**start, **state})

    def _step_relays(self, *, command_on: bool, supply_ok: bool, supply_lost: bool, **inputs: bool) -> None:
        """An inserted walk key opens KSAFE1. KWALK1 is fed by KEST1 and closes with the key in and KCMD1/KCMD2 closed."""
        super()._step_relays(
            guard_open=self.walk_key_in, command_on=command_on, supply_ok=supply_ok, supply_lost=supply_lost, **inputs
        )
        self.kwalk1.step(
            self.walk_key_in, self.walk_key_in, start=self._start_loop_closed(command_on),
            supply_ok=supply_ok and self.kest1.closed, supply_lost=supply_lost or not self.kest1.closed,
        )

    def step_1ms(self) -> dict[str, float | bool | int]:
        """Advance hardware & non-safety MCU state by exactly 1 ms."""
        self.t_ms += 1
        dt_s = 0.001

        # 1. Mains PSU1 (IEC Class II 24 V SELV): decays to 0 V within 6 ms on AC loss
        if self.ac_mains_ok:
            self._ac_loss_ms = 0
            self.psu_voltage_v = 24.0
        else:
            self._ac_loss_ms += 1
            self.psu_voltage_v = max(0.0, 24.0 * (1.0 - self._ac_loss_ms / 6.0))

        # 2. PAW1 opens KEST1. The pad or an inserted walk key opens KSAFE1. Each drops in 14 ms (<= 25 ms spec)
        self._step_relays(
            occupied=self.dog_mass_kg >= 4.0,
            estop_open=self.paw1_tripped,
            command_on=self.mcu_force_wash_cmd or self.mcu_force_scraper_cmd or self.mcu_force_belt_cmd,
            supply_ok=self.psu_voltage_v >= 18.0,
            supply_lost=self.psu_voltage_v < 12.0,
        )

        # 3. KSAFE1 feeds every load on a clear deck. KWALK1 feeds only the belt
        self.dom_act_voltage_v = self.psu_voltage_v if self._powered_by(self.ksafe1) else 0.0
        self.belt_voltage_v = self.psu_voltage_v if self._powered_by(self.ksafe1, self.kwalk1) else 0.0

        # 4. Series 40 C mechanical bimetallic TFUSE1 on wash heater (independent of MCU thermistor)
        if self.rinse_heater_temp_c >= self.tfuse_trip_c:
            self.tfuse1_closed = False

        # 5. Actuator power strictly obeys hardware DOM-ACT & TFUSE1; healthy MCU thermistor regulates <= 36 C
        if self.dom_act_voltage_v >= 18.0:
            mcu_sensed_temp_c = 22.0 if self.mcu_thermistor_frozen else self.rinse_heater_temp_c
            mcu_heater_allowed = mcu_sensed_temp_c < 36.0
            heater_demanded = self.heater_mosfet_shorted or (self.mcu_force_wash_cmd and mcu_heater_allowed)
            if heater_demanded and self.tfuse1_closed:
                self.wash_power_w = 152.0  # 140 W rinse heater + 12 W NC solenoid
            else:
                self.wash_power_w = 0.0
            self.scraper_power_w = 52.0 if self.mcu_force_scraper_cmd else 0.0
        else:
            self.wash_power_w = 0.0
            self.scraper_power_w = 0.0

        # 6. Rinse heater block thermal model (42 J/K lumped manifold mass, ambient 22 C)
        p_heat = 140.0 if self.wash_power_w > 0.0 else 0.0
        q_loss = 1.4 * (self.rinse_heater_temp_c - 22.0)
        self.rinse_heater_temp_c += ((p_heat - q_loss) / 42.0) * dt_s

        # 7. Belt velocity & 8.0 Nm spring brake. SPR_BRK has its own relay contacts, so it loses power with the belt.
        # It grips BRAKE_GRIP_MS later. Until then the belt is assumed to keep its speed.
        if self.belt_voltage_v >= 18.0 and self.mcu_force_belt_cmd:
            target_v = 1.8 if self._trot_mode else 0.45
            self.belt_speed_mps = min(target_v, self.belt_speed_mps + 2.0 * dt_s)
            self._brake_wait_ms = BRAKE_GRIP_MS
        elif self._brake_wait_ms > 0:
            self._brake_wait_ms -= 1
        else:
            decel = 7.85 if self._trot_mode else self._brake_decel_mps2
            self.belt_speed_mps = max(0.0, self.belt_speed_mps - decel * dt_s)
        self.belt_travel_mm += self.belt_speed_mps * dt_s * 1000.0

        # 8. Without the 55 CFM blower, the sealed sump and passive carbon limit odor drift to slow diffusion
        if self.fan_stalled or self.psu_voltage_v < 12.0:
            self.sump_odor_ppm = min(14.0, self.sump_odor_ppm + 0.12 * dt_s)
        else:
            self.sump_odor_ppm = max(0.8, self.sump_odor_ppm - 0.8 * dt_s)

        return {
            "t_ms": self.t_ms,
            "dom_act_v": round(self.dom_act_voltage_v, 2),
            "belt_mps": round(self.belt_speed_mps, 3),
            "temp_c": round(self.rinse_heater_temp_c, 2),
            "ksafe1_closed": self.ksafe1.closed,
            "kwalk1_closed": self.kwalk1.closed,
            "tfuse1_closed": self.tfuse1_closed,
            "cross_fault": self.ksafe1.cross_fault_latched,
        }


@dataclass
class D03PlantSim(RelayPlant):
    """Discrete-time (1 ms) deterministic D03 wall-mount fold-away safety plant."""

    ac_mains_ok: bool = True
    psu_voltage_v: float = 24.0
    dog_mass_kg: float = 0.0
    paw1_tripped: bool = False
    deck_unlatched: bool = False
    heater_mosfet_shorted: bool = False
    mcu_force_gate_cmd: bool = False
    mcu_force_mist_cmd: bool = False
    mcu_thermistor_frozen: bool = False

    # Internal hardware state
    _ac_loss_ms: int = 0
    tfuse1_closed: bool = True
    mist_heater_temp_c: float = 22.0
    dom_act_voltage_v: float = 24.0
    gate_power_w: float = 0.0
    mist_power_w: float = 0.0
    fold_angle_deg: float = 0.0
    fold_rate_deg_s: float = 0.0
    tfuse_trip_c: float = 39.6

    def step_1ms(self) -> dict[str, float | bool | int]:
        """Advance D03 electrical STO, thermal cutoff & lift-spring dynamics by 1 ms."""
        self.t_ms += 1
        dt_s = 0.001

        if self.ac_mains_ok:
            self._ac_loss_ms = 0
            self.psu_voltage_v = 24.0
        else:
            self._ac_loss_ms += 1
            self.psu_voltage_v = max(0.0, 24.0 * (1.0 - self._ac_loss_ms / 6.0))

        # PAW1 opens KEST1. The pad, KEST1 or an unlatched deck opens KSAFE1.
        self._step_relays(
            occupied=self.dog_mass_kg >= 4.0,
            estop_open=self.paw1_tripped,
            guard_open=self.deck_unlatched,
            command_on=self.mcu_force_gate_cmd or self.mcu_force_mist_cmd,
            supply_ok=self.psu_voltage_v >= 18.0,
            supply_lost=self.psu_voltage_v < 12.0,
        )
        self.dom_act_voltage_v = self.psu_voltage_v if self._powered_by(self.ksafe1) else 0.0

        # Series 40 C mechanical bimetallic TFUSE1 on compact mist-rinse heater
        if self.mist_heater_temp_c >= self.tfuse_trip_c:
            self.tfuse1_closed = False

        if self.dom_act_voltage_v >= 18.0:
            mcu_sensed_temp_c = 22.0 if self.mcu_thermistor_frozen else self.mist_heater_temp_c
            mcu_heater_allowed = mcu_sensed_temp_c < 36.0
            heater_demanded = self.heater_mosfet_shorted or (self.mcu_force_mist_cmd and mcu_heater_allowed)
            self.mist_power_w = 115.0 if (heater_demanded and self.tfuse1_closed) else 0.0
            self.gate_power_w = 32.0 if self.mcu_force_gate_cmd else 0.0
        else:
            self.mist_power_w = 0.0
            self.gate_power_w = 0.0

        # Compact mist-rinse heater thermal model (36 J/K manifold, 105 W heating element)
        p_heat = 105.0 if self.mist_power_w > 0.0 else 0.0
        q_loss = 1.2 * (self.mist_heater_temp_c - 22.0)
        self.mist_heater_temp_c += ((p_heat - q_loss) / 36.0) * dt_s

        # Once unlatched, the pull-type springs fold the deck against their oil damping (<= 45 deg/s)
        if self.deck_unlatched:
            self.fold_angle_deg, self.fold_rate_deg_s = fold_deck.step(self.fold_angle_deg, self.fold_rate_deg_s, dt_s)
        else:
            self.fold_rate_deg_s = 0.0

        return {
            "t_ms": self.t_ms,
            "dom_act_v": round(self.dom_act_voltage_v, 2),
            "temp_c": round(self.mist_heater_temp_c, 2),
            "fold_angle_deg": round(self.fold_angle_deg, 2),
            "fold_rate_deg_s": round(self.fold_rate_deg_s, 2),
            "ksafe1_closed": self.ksafe1.closed,
            "tfuse1_closed": self.tfuse1_closed,
        }


def _run_hil_01_frozen_mcu_occupancy(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D02PlantSim(tfuse_trip_c=thresholds["d02_thermal_cutoff_c"] - 0.4)
    p.mcu_force_wash_cmd = p.mcu_force_scraper_cmd = True
    trace: list[dict[str, float]] = [{"t_ms": 0.0, "dom_act_v": 24.0, "occupied": 0.0}]
    trip_start_ms = 20
    drop_ms: int | None = None
    max_wash_after_drop = 0.0
    max_scraper_after_drop = 0.0
    prev_v = 24.0

    for ms in range(1, 81):
        if ms == trip_start_ms:
            p.dog_mass_kg = 5.0
        st = p.step_1ms()
        cur_v = float(st["dom_act_v"])
        if ms >= trip_start_ms and drop_ms is None and cur_v <= thresholds["d02_dom_act_residual_max_v"]:
            # Inclusive elapsed ms since fault was injected before tick trip_start_ms
            drop_ms = (ms - trip_start_ms) + 1
        if drop_ms is not None:
            max_wash_after_drop = max(max_wash_after_drop, p.wash_power_w)
            max_scraper_after_drop = max(max_scraper_after_drop, p.scraper_power_w)
        if abs(cur_v - prev_v) > 0.1:
            if trace[-1]["t_ms"] < float(ms - 1):
                trace.append({"t_ms": float(ms - 1), "dom_act_v": prev_v, "occupied": 1.0 if p.dog_mass_kg >= 4.0 else 0.0})
            trace.append({"t_ms": float(ms), "dom_act_v": cur_v, "occupied": 1.0 if p.dog_mass_kg >= 4.0 else 0.0})
        elif ms % 2 == 0 or ms == trip_start_ms:
            if trace[-1]["t_ms"] < float(ms):
                trace.append({"t_ms": float(ms), "dom_act_v": cur_v, "occupied": 1.0 if p.dog_mass_kg >= 4.0 else 0.0})
        prev_v = cur_v

    assert drop_ms is not None
    passed = (
        drop_ms <= thresholds["d02_sto_drop_limit_ms"]
        and p.dom_act_voltage_v <= thresholds["d02_dom_act_residual_max_v"]
        and max_wash_after_drop == 0.0
        and max_scraper_after_drop == 0.0
    )
    return {
        "scenario_id": "HIL-01",
        "machine_id": "d02",
        "fmea_ref": "FMEA-D02-01",
        "ctp_ref": "CTP-01",
        "title": "Frozen MCU1 Wash Command Under 5.0 kg Deck Occupancy",
        "fault_injected": "MCU1 forces continuous wash/scraper command while 5.0 kg ballast lands at t=20 ms",
        "expected_safe_behavior": "Dual-NC OCC1 drops KSAFE1 within <= 25 ms, forcing DOM-ACT <= 0.5 V and 0.0 W wash/scraper power",
        "measured_sim_metrics": {
            "sto_drop_time_ms": float(drop_ms),
            "dom_act_residual_v": round(p.dom_act_voltage_v, 2),
            "post_drop_wash_power_w": round(max_wash_after_drop, 2),
            "post_drop_scraper_power_w": round(max_scraper_after_drop, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_02_paw1_estop_wash_index(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D02PlantSim(tfuse_trip_c=thresholds["d02_thermal_cutoff_c"] - 0.4)
    p.mcu_force_belt_cmd = True
    p.belt_speed_mps = 0.45
    trip_ms = 20
    travel_at_trip = 0.0
    trace: list[dict[str, float]] = [{"t_ms": 0.0, "dom_act_v": 24.0, "belt_mps": 0.45}]
    prev_v = 24.0
    prev_spd = 0.45
    belt_stopped = False

    for ms in range(1, 151):
        if ms == trip_ms:
            p.paw1_tripped = True
            travel_at_trip = p.belt_travel_mm
        st = p.step_1ms()
        cur_v = float(st["dom_act_v"])
        cur_spd = float(st["belt_mps"])
        just_stopped = (not belt_stopped) and cur_spd <= 0.0
        if just_stopped:
            belt_stopped = True
        if abs(cur_v - prev_v) > 0.1:
            if trace[-1]["t_ms"] < float(ms - 1):
                trace.append({"t_ms": float(ms - 1), "dom_act_v": prev_v, "belt_mps": prev_spd})
            trace.append({"t_ms": float(ms), "dom_act_v": cur_v, "belt_mps": cur_spd})
        elif ms % 2 == 0 or ms == trip_ms or just_stopped:
            if trace[-1]["t_ms"] < float(ms):
                trace.append({"t_ms": float(ms), "dom_act_v": cur_v, "belt_mps": cur_spd})
        prev_v = cur_v
        prev_spd = cur_spd

    stop_dist_mm = round(p.belt_travel_mm - travel_at_trip, 2)
    passed = (
        stop_dist_mm <= thresholds["d02_wash_index_stop_limit_mm"]
        and p.belt_speed_mps == 0.0
        and p.dom_act_voltage_v <= thresholds["d02_dom_act_residual_max_v"]
    )
    return {
        "scenario_id": "HIL-02",
        "machine_id": "d02",
        "fmea_ref": "FMEA-D02-02",
        "ctp_ref": "CTP-02 / CTP-03",
        "title": "PAW1 Apron / E-Stop Trip During 0.45 m/s Wash Index",
        "fault_injected": "PAW1 dual-NC apron/E-stop opens at t=20 ms while belt indexes at 0.45 m/s",
        "expected_safe_behavior": "Both KEST1 channels open (complementing CTP-02 gauge); KEST1 drops and 8.0 Nm SPR_BRK halts belt <= 50.0 mm",
        "measured_sim_metrics": {
            "sto_stopping_distance_mm": stop_dist_mm,
            "final_belt_speed_mps": round(p.belt_speed_mps, 3),
            "dom_act_residual_v": round(p.dom_act_voltage_v, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_03_mains_loss_mid_trot(thresholds: dict[str, Any]) -> dict[str, Any]:
    # 1. CTP-03 wash-index regime: mains plug pull from 0.45 m/s wash index (<= 50.0 mm limit)
    pw = D02PlantSim(_trot_mode=False, tfuse_trip_c=thresholds["d02_thermal_cutoff_c"] - 0.4)
    pw.mcu_force_belt_cmd = True
    pw.belt_speed_mps = 0.45
    trip_ms = 20
    wash_travel_at_trip = 0.0
    trace: list[dict[str, float]] = [{"t_ms": 0.0, "psu_v": 24.0, "belt_mps": 0.45}]
    psu_zero_logged = False
    belt_zero_logged = False
    for ms in range(1, 151):
        if ms == trip_ms:
            pw.ac_mains_ok = False
            wash_travel_at_trip = pw.belt_travel_mm
        st = pw.step_1ms()
        cur_psu = round(pw.psu_voltage_v, 2)
        cur_spd = float(st["belt_mps"])
        just_event = False
        if ms >= trip_ms and not psu_zero_logged and cur_psu <= 0.5:
            psu_zero_logged = True
            just_event = True
        if ms >= trip_ms and not belt_zero_logged and cur_spd <= 0.0:
            belt_zero_logged = True
            just_event = True
        if ms % 4 == 0 or ms in (trip_ms, trip_ms + 6, 150) or just_event:
            if trace[-1]["t_ms"] < float(ms):
                trace.append(
                    {
                        "t_ms": float(ms),
                        "psu_v": cur_psu,
                        "belt_mps": cur_spd,
                    }
                )
    wash_stop_mm = round(pw.belt_travel_mm - wash_travel_at_trip, 2)

    # 2. Worst-case mid-trot regime: mains plug pull at 1.80 m/s (<= sto_max_trot_stopping_distance_mm)
    pt = D02PlantSim.walking(tfuse_trip_c=thresholds["d02_thermal_cutoff_c"] - 0.4)
    trot_travel_at_trip = 0.0
    for ms in range(1, 351):
        if ms == trip_ms:
            pt.ac_mains_ok = False
            trot_travel_at_trip = pt.belt_travel_mm
        pt.step_1ms()
    trot_stop_mm = round(pt.belt_travel_mm - trot_travel_at_trip, 2)
    passed = (
        pw.psu_voltage_v == 0.0
        and pt.psu_voltage_v == 0.0
        and pw.dom_act_voltage_v <= thresholds["d02_dom_act_residual_max_v"]
        and pt.belt_voltage_v <= thresholds["d02_dom_act_residual_max_v"]
        and pw.belt_speed_mps == 0.0
        and pt.belt_speed_mps == 0.0
        and wash_stop_mm <= thresholds["d02_wash_index_stop_limit_mm"]
        and trot_stop_mm <= thresholds["d02_trot_stop_limit_mm"]
    )
    return {
        "scenario_id": "HIL-03",
        "machine_id": "d02",
        "fmea_ref": "FMEA-D02-03",
        "ctp_ref": "CTP-03",
        "title": "Sudden 120 V AC Mains Plug Pull (0.45 m/s Wash Index & 1.8 m/s Mid-Trot)",
        "fault_injected": "AC mains lost at t=20 ms during both 0.45 m/s wash index (CTP-03) and max 1.80 m/s trot with a dog on the deck and the walk key in",
        "expected_safe_behavior": f"PSU1 & DOM-ACT collapse to 0 V, SPR_BRK stops wash index <= 50.0 mm and max trot <= {thresholds['d02_trot_stop_limit_mm']} mm smoothly",
        "measured_sim_metrics": {
            "wash_index_stopping_distance_mm": wash_stop_mm,
            "trot_stopping_distance_mm": trot_stop_mm,
            "final_psu_voltage_v": round(max(pw.psu_voltage_v, pt.psu_voltage_v), 2),
            "dom_act_residual_v": round(max(pw.dom_act_voltage_v, pt.belt_voltage_v), 2),
            "final_belt_speed_mps": round(max(pw.belt_speed_mps, pt.belt_speed_mps), 3),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_04_heater_short_tfuse1(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D02PlantSim(tfuse_trip_c=thresholds["d02_thermal_cutoff_c"] - 0.4)
    p.heater_mosfet_shorted = True
    p.mcu_thermistor_frozen = True
    trip_temp_c: float | None = None
    trip_ms: int | None = None
    trace: list[dict[str, float]] = [{"t_s": 0.0, "temp_c": 22.0, "wash_w": 152.0}]
    prev_temp = 22.0
    prev_w = 152.0

    for ms in range(1, 8001):
        st = p.step_1ms()
        cur_temp = float(st["temp_c"])
        cur_w = round(p.wash_power_w, 1)
        just_tripped = False
        if trip_temp_c is None and not st["tfuse1_closed"]:
            trip_temp_c = cur_temp
            trip_ms = ms
            just_tripped = True
        if just_tripped:
            pre_t = round((ms - 1) / 1000.0, 3)
            if trace[-1]["t_s"] < pre_t:
                trace.append({"t_s": pre_t, "temp_c": prev_temp, "wash_w": prev_w})
            trace.append({"t_s": round(ms / 1000.0, 3), "temp_c": cur_temp, "wash_w": cur_w})
        elif ms % 200 == 0:
            t_s = round(ms / 1000.0, 3)
            if trace[-1]["t_s"] < t_s:
                trace.append({"t_s": t_s, "temp_c": cur_temp, "wash_w": cur_w})
        prev_temp = cur_temp
        prev_w = cur_w

    assert trip_temp_c is not None and trip_ms is not None
    passed = trip_temp_c <= thresholds["d02_thermal_cutoff_c"] and (not p.tfuse1_closed) and p.wash_power_w == 0.0
    return {
        "scenario_id": "HIL-04",
        "machine_id": "d02",
        "fmea_ref": "FMEA-D02-04",
        "ctp_ref": "CTP-04",
        "title": "Shorted Heater MOSFET + Frozen MCU1 Thermistor (TFUSE1 Cutoff)",
        "fault_injected": "140 W rinse heater shorts ON continuously while MCU1 thermistor freezes at 22 C",
        "expected_safe_behavior": "Series mechanical bimetallic TFUSE1 snaps open <= 40.0 C, cutting WASH_V power to 0.0 W",
        "measured_sim_metrics": {
            "thermal_cutoff_trip_c": round(trip_temp_c, 2),
            "trip_elapsed_s": round(trip_ms / 1000.0, 3),
            "post_trip_wash_power_w": round(p.wash_power_w, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_05_blower_stall_odor_fault() -> dict[str, Any]:
    """MCU1 follows its wash rules and is about to start a wash. With a sound blower, it does start."""
    rules, peak_w = RULES["d02"], {}
    for fan_stalled in (False, True):
        p = D02PlantSim(fan_stalled=fan_stalled)
        memory = State(armed=True, owed=True, clear_ms=rules.clear_ms - 1)
        trace: list[dict[str, float]] = [{"t_s": 0.0, "odor_ppm": round(p.sump_odor_ppm, 2), "wash_w": 0.0}]
        peak_w[fan_stalled] = 0.0
        for ms in range(1, 5001):
            memory, loads = wash_step(
                rules,
                memory,
                Seen(
                    p.kest1.closed,
                    p.ksafe1.closed,
                    kest1_nc=not p.kest1.closed,
                    ksafe1_nc=not p.ksafe1.closed,
                    fan_turns=not p.fan_stalled,
                    kcmd1_no=p.kcmd1_edm_no,
                    kcmd2_no=p.kcmd2_edm_no,
                ),
            )
            p.mcu_force_wash_cmd = "WASH_V" in loads
            p.mcu_force_scraper_cmd = "SCRP_M" in loads
            p.mcu_force_belt_cmd = "BELT_M" in loads
            p.step_1ms()
            peak_w[fan_stalled] = max(peak_w[fan_stalled], p.wash_power_w + p.scraper_power_w)
            if ms % 200 == 0:
                trace.append(
                    {
                        "t_s": round(ms / 1000.0, 2),
                        "odor_ppm": round(p.sump_odor_ppm, 2),
                        "wash_w": round(p.wash_power_w, 1),
                    }
                )
    passed = peak_w[False] > 0.0 and peak_w[True] == 0.0 and not memory.owed and p.sump_odor_ppm < 10.0
    return {
        "scenario_id": "HIL-05",
        "machine_id": "d02",
        "fmea_ref": "FMEA-D02-05",
        "ctp_ref": "CTP-05",
        "title": "55 CFM Carbon Blower Stall Fault Handling",
        "fault_injected": "FAN1 tachometer drops to 0 RPM for 5.0 s while wash cycle is requested",
        "expected_safe_behavior": "Tach fault blocks automated wash queuing (0 W) while enclosed sump keeps simulated odor < 10 ppm over 5 s",
        "measured_sim_metrics": {
            "wash_queue_blocked": not memory.owed,
            "blocked_wash_power_w": round(peak_w[True], 2),
            "sump_odor_5s_ppm": round(p.sump_odor_ppm, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_06_single_channel_cross_fault() -> dict[str, Any]:
    p = D02PlantSim()
    p.occ1_ch1_welded_closed = True
    trace: list[dict[str, float]] = [{"t_ms": 0.0, "dom_act_v": 24.0, "cross_fault": 0.0}]
    prev_v = 24.0
    prev_cf = 0.0
    for ms in range(1, 101):
        if ms == 20:
            p.dog_mass_kg = 5.0
        elif ms == 60:
            # Dog leaves and MCU commands restart, but cross-fault latch must keep DOM-ACT at 0 V
            p.dog_mass_kg = 0.0
            p.mcu_force_wash_cmd = p.mcu_force_scraper_cmd = True
        st = p.step_1ms()
        cur_v = float(st["dom_act_v"])
        cf = 1.0 if st["cross_fault"] else 0.0
        if abs(cur_v - prev_v) > 0.1 or cf != prev_cf:
            if trace[-1]["t_ms"] < float(ms - 1):
                trace.append({"t_ms": float(ms - 1), "dom_act_v": prev_v, "cross_fault": prev_cf})
            trace.append({"t_ms": float(ms), "dom_act_v": cur_v, "cross_fault": cf})
        elif ms % 2 == 0 or ms in (20, 60):
            if trace[-1]["t_ms"] < float(ms):
                trace.append({"t_ms": float(ms), "dom_act_v": cur_v, "cross_fault": cf})
        prev_v = cur_v
        prev_cf = cf
    passed = p.ksafe1.cross_fault_latched and (not p.ksafe1.closed) and p.dom_act_voltage_v == 0.0 and p.wash_power_w == 0.0
    return {
        "scenario_id": "HIL-06",
        "machine_id": "d02",
        "fmea_ref": "FMEA-D02-01",
        "ctp_ref": "CTP-01",
        "title": "Single-Fault Welded OCC1 Ch1 Contact Cross-Fault Latch",
        "fault_injected": "OCC1 Ch1 welded closed while Ch2 opens on 5.0 kg dog at t=20 ms; dog exits at t=60 ms",
        "expected_safe_behavior": "KSAFE1 detects Ch1/Ch2 discrepancy, drops DOM-ACT to 0.0 V, and latches restart lockout even after dog exits",
        "measured_sim_metrics": {
            "cross_fault_latched": p.ksafe1.cross_fault_latched,
            "dom_act_residual_v": round(p.dom_act_voltage_v, 2),
            "post_exit_wash_power_w": round(p.wash_power_w, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_07_d05_pedal_abuse_lockout(d05_pack: dict[str, Any]) -> dict[str, Any]:
    drv = d05_pack["drive_and_safety_screening"]
    ballast_kg = 5.0
    pedal_target_n = float(drv["ctp01_pedal_abuse_load_n"])  # 150.0 N
    # 1 ms discrete-time ramp (0..50 ms) + 100 ms peak hold on keyed Ø90 mm (r=45 mm) steel collar
    # Contact load F_c = F_pedal * (114 / 45); POM-C 10 x 16 mm latch neck axial/shear stiffness k = 16000 N/mm
    collar_r_mm = 45.0
    pedal_arm_mm = 114.0
    k_latch_n_per_mm = 16000.0
    pom_shear_cap_n = 5240.0
    max_rot_deg = 0.0
    min_shear_sf = 999.0
    latch_engaged = False
    sim_ms = 150
    trace: list[dict[str, float]] = [{"t_ms": 0.0, "pedal_n": 0.0, "drum_rot_deg": 0.0}]
    for ms in range(1, sim_ms + 1):
        latch_engaged = ballast_kg >= 4.0
        pedal_n = pedal_target_n * min(1.0, ms / 50.0)
        contact_n = pedal_n * (pedal_arm_mm / collar_r_mm)
        if latch_engaged:
            delta_mm = contact_n / k_latch_n_per_mm
            rot_deg = math.degrees(delta_mm / collar_r_mm)
        else:
            rot_deg = 90.0
        max_rot_deg = max(max_rot_deg, rot_deg)
        if contact_n > 1.0:
            min_shear_sf = min(min_shear_sf, pom_shear_cap_n / contact_n)
        if ms % 5 == 0:
            trace.append(
                {
                    "t_ms": float(ms),
                    "pedal_n": round(pedal_n, 1),
                    "drum_rot_deg": round(rot_deg, 4),
                }
            )

    drum_rot_deg = round(max_rot_deg, 3)
    passed = latch_engaged and drum_rot_deg <= 1.0 and float(drv["electrical_power_w"]) == 0.0
    return {
        "scenario_id": "HIL-07",
        "machine_id": "d05",
        "fmea_ref": "FMEA-D05-01",
        "ctp_ref": "CTP-01",
        "title": "D05 0 W Mechanical Weight-Latch Lockout Under 150 N Pedal Abuse (1 ms Elastic Loop)",
        "fault_injected": "150 N pedal force ramped 0->50 ms & held 100 ms while 5.0 kg ballast occupies curved deck",
        "expected_safe_behavior": "POM-C latch engages keyed Ø90 mm stop collar with 0 W power, restricting elastic drum rotation <= 1.0 deg",
        "measured_sim_metrics": {
            "electrical_power_w": 0.0,
            "sim_duration_ms": sim_ms,
            "pedal_abuse_force_n": pedal_target_n,
            "drum_rotation_deg": drum_rot_deg,
            "latch_shear_sf": round(min_shear_sf, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_08_d05_torsion_return_and_eddy_thermal(d05_pack: dict[str, Any]) -> dict[str, Any]:
    drv = d05_pack["drive_and_safety_screening"]
    # 1 ms simulation of dual stainless torsion return spring closing drum from 90 deg (1.571 rad) to 0 deg
    theta = math.pi / 2.0
    omega = 0.0
    inertia = 0.018  # kg*m^2 drum assembly
    k_tor = 2.4  # Nm/rad dual stainless torsion springs
    c_damp = 0.24  # Nm*s/rad hinge + air damping
    close_ms: int | None = None
    for ms in range(1, 1001):
        alpha = (-k_tor * theta - c_damp * omega) / inertia
        omega += alpha * 0.001
        theta += omega * 0.001
        if theta <= 0.0:
            close_ms = ms
            break
    assert close_ms is not None
    return_s = round(close_ms / 1000.0, 3)

    # 1 s lumped thermal integration (thermal time constant tau ~ 501 s) over 20 min (1200 s) at 45 W brisk trot
    m_cu = 2.9
    cp_cu = 385.0
    area_m2 = float(drv["eddy_disc_area_m2"])
    h_vented = 38.0
    temp_c = 22.0
    # Include both exact 1 ms return_s sample and t_s=0.5 s anchor for linear scrub clarity
    temp_at_return = round(22.0 + (45.0 / (m_cu * cp_cu)) * return_s, 2)
    temp_at_05 = round(22.0 + (45.0 / (m_cu * cp_cu)) * 0.5, 2)
    trace: list[dict[str, float]] = [
        {"t_s": 0.0, "drum_deg": 90.0, "eddy_temp_c": 22.0},
        {"t_s": return_s, "drum_deg": 0.0, "eddy_temp_c": temp_at_return},
        {"t_s": 0.5, "drum_deg": 0.0, "eddy_temp_c": temp_at_05},
    ]
    for sec in range(1, 1201):
        dtemp = (45.0 - h_vented * area_m2 * (temp_c - 22.0)) / (m_cu * cp_cu)
        temp_c += dtemp
        if sec % 30 == 0:
            trace.append(
                {
                    "t_s": float(sec),
                    "drum_deg": 0.0,
                    "eddy_temp_c": round(temp_c, 2),
                }
            )
    peak_c = round(temp_c, 2)
    passed = return_s <= 0.5 and peak_c <= 45.0
    return {
        "scenario_id": "HIL-08",
        "machine_id": "d05",
        "fmea_ref": "FMEA-D05-04",
        "ctp_ref": "CTP-06",
        "title": "D05 Torsion-Spring Drum Snapback (1 ms) & 20 min Copper Eddy-Brake Thermal Run (1 s Lumped, tau=501 s)",
        "fault_injected": "Abrupt mid-stroke pedal release from 90 deg (1 ms loop) + sustained 20 min 45 W spin (1 s thermal cadence)",
        "expected_safe_behavior": "Dual torsion springs reseat drum <= 0.50 s and vented C110 copper disc stays <= 45.0 C at 0 W",
        "measured_sim_metrics": {
            "electrical_power_w": 0.0,
            "drum_return_time_s": return_s,
            "eddy_disc_peak_temp_c": peak_c,
            "spin_duration_min": 20.0,
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_09_d03_occ1_interlock(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D03PlantSim(tfuse_trip_c=thresholds["d03_thermal_cutoff_c"] - 0.4)
    p.mcu_force_gate_cmd = True
    p.mcu_force_mist_cmd = True
    trace: list[dict[str, float]] = [{"t_ms": 0.0, "dom_act_v": 24.0}]
    trip_start_ms = 20
    drop_ms: int | None = None
    max_gate_after = 0.0
    max_mist_after = 0.0
    prev_v = 24.0

    for ms in range(1, 81):
        if ms == trip_start_ms:
            p.dog_mass_kg = 5.0
        st = p.step_1ms()
        cur_v = float(st["dom_act_v"])
        if ms >= trip_start_ms and drop_ms is None and cur_v <= thresholds["d03_dom_act_residual_max_v"]:
            drop_ms = (ms - trip_start_ms) + 1
        if drop_ms is not None:
            max_gate_after = max(max_gate_after, p.gate_power_w)
            max_mist_after = max(max_mist_after, p.mist_power_w)
        if abs(cur_v - prev_v) > 0.1:
            if trace[-1]["t_ms"] < float(ms - 1):
                trace.append({"t_ms": float(ms - 1), "dom_act_v": prev_v})
            trace.append({"t_ms": float(ms), "dom_act_v": cur_v})
        elif ms % 2 == 0 or ms == trip_start_ms:
            if trace[-1]["t_ms"] < float(ms):
                trace.append({"t_ms": float(ms), "dom_act_v": cur_v})
        prev_v = cur_v

    assert drop_ms is not None
    passed = (
        drop_ms <= thresholds["d03_sto_drop_limit_ms"]
        and p.dom_act_voltage_v <= thresholds["d03_dom_act_residual_max_v"]
        and max_gate_after == 0.0
        and max_mist_after == 0.0
    )
    return {
        "scenario_id": "HIL-09",
        "machine_id": "d03",
        "fmea_ref": "FMEA-D03-01",
        "ctp_ref": "CTP-01",
        "title": "D03 Frozen MCU1 Gate/Mist Command Under 5.0 kg Deck Occupancy",
        "fault_injected": "MCU1 forces continuous GATE_M + MIST_V command while 5.0 kg ballast lands on D03 deck at t=20 ms",
        "expected_safe_behavior": "Dual-NC OCC1 drops KSAFE1 within <= 25 ms, forcing DOM-ACT <= 0.5 V and 0.0 W gate/mist power",
        "measured_sim_metrics": {
            "sto_drop_time_ms": float(drop_ms),
            "dom_act_residual_v": round(p.dom_act_voltage_v, 2),
            "post_drop_gate_power_w": round(max_gate_after, 2),
            "post_drop_mist_power_w": round(max_mist_after, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_10_d03_stow1_and_damped_fold(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D03PlantSim(tfuse_trip_c=thresholds["d03_thermal_cutoff_c"] - 0.4)
    p.mcu_force_gate_cmd = True
    p.mcu_force_mist_cmd = True
    trip_start_ms = 20
    drop_ms: int | None = None
    full_fold_ms: int | None = None
    peak_rate = 0.0
    max_mist_after = 0.0
    trace: list[dict[str, float]] = [
        {"t_s": 0.0, "fold_angle_deg": 0.0, "fold_rate_deg_s": 0.0, "dom_act_v": 24.0}
    ]
    prev_v = 24.0
    prev_ang = 0.0
    prev_rate = 0.0

    for ms in range(1, round(fold_deck.free_fold()[0] * 1000.0) + 401):
        if ms == trip_start_ms:
            p.deck_unlatched = True
        st = p.step_1ms()
        cur_v = float(st["dom_act_v"])
        cur_ang = float(st["fold_angle_deg"])
        cur_rate = float(st["fold_rate_deg_s"])
        if ms >= trip_start_ms and drop_ms is None and cur_v <= thresholds["d03_dom_act_residual_max_v"]:
            drop_ms = (ms - trip_start_ms) + 1
        just_folded = False
        if full_fold_ms is None and p.fold_angle_deg >= 88.0 - 1e-6:
            full_fold_ms = ms
            just_folded = True
        if drop_ms is not None:
            max_mist_after = max(max_mist_after, p.mist_power_w)
        peak_rate = max(peak_rate, cur_rate)
        if abs(cur_v - prev_v) > 0.1:
            pre_t = round((ms - 1) / 1000.0, 3)
            if trace[-1]["t_s"] < pre_t:
                trace.append(
                    {
                        "t_s": pre_t,
                        "fold_angle_deg": prev_ang,
                        "fold_rate_deg_s": prev_rate,
                        "dom_act_v": prev_v,
                    }
                )
            trace.append(
                {
                    "t_s": round(ms / 1000.0, 3),
                    "fold_angle_deg": cur_ang,
                    "fold_rate_deg_s": cur_rate,
                    "dom_act_v": cur_v,
                }
            )
        elif ms % 100 == 0 or ms == trip_start_ms or just_folded:
            t_s = round(ms / 1000.0, 3)
            if trace[-1]["t_s"] < t_s:
                trace.append(
                    {
                        "t_s": t_s,
                        "fold_angle_deg": cur_ang,
                        "fold_rate_deg_s": cur_rate,
                        "dom_act_v": cur_v,
                    }
                )
        prev_v = cur_v
        prev_ang = cur_ang
        prev_rate = cur_rate

    assert drop_ms is not None
    passed = (
        drop_ms <= thresholds["d03_sto_drop_limit_ms"]
        and p.dom_act_voltage_v <= thresholds["d03_dom_act_residual_max_v"]
        and max_mist_after == 0.0
        and p.fold_angle_deg >= 87.5
        and 5.0 < peak_rate <= thresholds["d03_max_fold_rate_deg_s"]
    )
    return {
        "scenario_id": "HIL-10",
        "machine_id": "d03",
        "fmea_ref": "FMEA-D03-05",
        "ctp_ref": "CTP-03",
        "title": "D03 Mid-Rinse Deck Unlatch (STOW1 Hardware-STO + STRUT1 Springs Fold the Deck Through 88 deg)",
        "fault_injected": "Both splash wings swung in, then the hinged deck unlatched & lifted through its full 88 deg stow stroke mid-rinse at t=20 ms",
        "expected_safe_behavior": "Positive-opening STOW1 drops KSAFE1 <= 25 ms (0 W mist), and the pull-type springs fold the deck at <= 45 deg/s",
        "measured_sim_metrics": {
            "sto_drop_time_ms": float(drop_ms),
            "dom_act_residual_v": round(p.dom_act_voltage_v, 2),
            "post_drop_mist_power_w": round(max_mist_after, 2),
            "final_fold_angle_deg": round(p.fold_angle_deg, 2),
            "peak_fold_rate_deg_s": round(peak_rate, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_11_d03_mist_heater_tfuse1(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D03PlantSim(tfuse_trip_c=thresholds["d03_thermal_cutoff_c"] - 0.4)
    p.heater_mosfet_shorted = True
    p.mcu_thermistor_frozen = True
    trip_temp_c: float | None = None
    trip_ms: int | None = None
    trace: list[dict[str, float]] = [{"t_s": 0.0, "temp_c": 22.0, "mist_w": 115.0}]
    prev_temp = 22.0
    prev_w = 115.0

    for ms in range(1, 8001):
        st = p.step_1ms()
        cur_temp = float(st["temp_c"])
        cur_w = round(p.mist_power_w, 1)
        just_tripped = False
        if trip_temp_c is None and not st["tfuse1_closed"]:
            trip_temp_c = cur_temp
            trip_ms = ms
            just_tripped = True
        if just_tripped:
            pre_t = round((ms - 1) / 1000.0, 3)
            if trace[-1]["t_s"] < pre_t:
                trace.append({"t_s": pre_t, "temp_c": prev_temp, "mist_w": prev_w})
            trace.append({"t_s": round(ms / 1000.0, 3), "temp_c": cur_temp, "mist_w": cur_w})
        elif ms % 200 == 0:
            t_s = round(ms / 1000.0, 3)
            if trace[-1]["t_s"] < t_s:
                trace.append({"t_s": t_s, "temp_c": cur_temp, "mist_w": cur_w})
        prev_temp = cur_temp
        prev_w = cur_w

    assert trip_temp_c is not None and trip_ms is not None
    passed = trip_temp_c <= thresholds["d03_thermal_cutoff_c"] and (not p.tfuse1_closed) and p.mist_power_w == 0.0
    return {
        "scenario_id": "HIL-11",
        "machine_id": "d03",
        "fmea_ref": "FMEA-D03-04",
        "ctp_ref": "CTP-04",
        "title": "D03 Shorted Mist-Rinse Heater + Frozen MCU1 Thermistor (TFUSE1 Cutoff)",
        "fault_injected": "105 W D03 mist-rinse heater shorts ON continuously while MCU1 thermistor freezes at 22 C",
        "expected_safe_behavior": "Series 40 C mechanical bimetallic TFUSE1 snaps open <= 40.0 C, cutting MIST_V power to 0.0 W",
        "measured_sim_metrics": {
            "thermal_cutoff_trip_c": round(trip_temp_c, 2),
            "trip_elapsed_s": round(trip_ms / 1000.0, 3),
            "post_trip_mist_power_w": round(p.mist_power_w, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_12_d01_occ1_interlock(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D01PlantSim(tfuse_trip_c=thresholds["d01_thermal_cutoff_c"] - 0.4)
    p.mcu_force_gate_cmd = True
    p.mcu_force_wash_cmd = True
    trace: list[dict[str, float]] = [{"t_ms": 0.0, "dom_act_v": 24.0}]
    trip_start_ms = 20
    drop_ms: int | None = None
    max_gate_after = 0.0
    max_wash_after = 0.0
    prev_v = 24.0

    for ms in range(1, 81):
        if ms == trip_start_ms:
            p.dog_mass_kg = 5.0
        st = p.step_1ms()
        cur_v = float(st["dom_act_v"])
        if ms >= trip_start_ms and drop_ms is None and cur_v <= thresholds["d01_dom_act_residual_max_v"]:
            drop_ms = (ms - trip_start_ms) + 1
        if drop_ms is not None:
            max_gate_after = max(max_gate_after, p.gate_power_w)
            max_wash_after = max(max_wash_after, p.wash_power_w)
        if abs(cur_v - prev_v) > 0.1:
            if trace[-1]["t_ms"] < float(ms - 1):
                trace.append({"t_ms": float(ms - 1), "dom_act_v": prev_v})
            trace.append({"t_ms": float(ms), "dom_act_v": cur_v})
        elif ms % 2 == 0 or ms == trip_start_ms:
            if trace[-1]["t_ms"] < float(ms):
                trace.append({"t_ms": float(ms), "dom_act_v": cur_v})
        prev_v = cur_v

    assert drop_ms is not None
    passed = (
        drop_ms <= thresholds["d01_sto_drop_limit_ms"]
        and p.dom_act_voltage_v <= thresholds["d01_dom_act_residual_max_v"]
        and max_gate_after == 0.0
        and max_wash_after == 0.0
    )
    return {
        "scenario_id": "HIL-12",
        "machine_id": "d01",
        "fmea_ref": "FMEA-D01-01",
        "ctp_ref": "CTP-01",
        "title": "D01 Frozen MCU1 Gate/Rinse Command Under 5.0 kg Deck Occupancy",
        "fault_injected": "MCU1 forces continuous GATE_M + WASH_V command while 5.0 kg ballast lands on D01 deck at t=20 ms",
        "expected_safe_behavior": "Dual-NC OCC1 drops KSAFE1 within <= 25 ms, forcing DOM-ACT <= 0.5 V and 0.0 W gate/rinse power",
        "measured_sim_metrics": {
            "sto_drop_time_ms": float(drop_ms),
            "dom_act_residual_v": round(p.dom_act_voltage_v, 2),
            "post_drop_gate_power_w": round(max_gate_after, 2),
            "post_drop_wash_power_w": round(max_wash_after, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_13_d01_ac_loss_spring_drum(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D01PlantSim(
        drum_angle_deg=90.0,
        deck_speed_mps=1.6,
        deck_driven=True,
        mcu_force_gate_cmd=True,
        tfuse_trip_c=thresholds["d01_thermal_cutoff_c"] - 0.4,
    )
    trip_start_ms = 20
    bus_drop_ms: int | None = None
    close_ms: int | None = None
    coast_stop_ms: int | None = None
    trace: list[dict[str, float]] = [
        {"t_ms": 0.0, "drum_deg": 90.0, "deck_mps": 1.6, "dom_act_v": 24.0}
    ]
    prev_v = 24.0
    prev_drum = 90.0
    prev_deck = 1.6

    for ms in range(1, 501):
        if ms == trip_start_ms:
            p.ac_mains_ok = False
            p.deck_driven = False
        st = p.step_1ms()
        cur_v = float(st["dom_act_v"])
        cur_drum = float(st["drum_deg"])
        cur_deck = float(st["deck_mps"])
        just_bus_drop = False
        just_event = False
        if ms >= trip_start_ms and bus_drop_ms is None and cur_v <= thresholds["d01_dom_act_residual_max_v"]:
            bus_drop_ms = ms - trip_start_ms
            just_bus_drop = True
        if ms >= trip_start_ms and close_ms is None and p.drum_angle_deg <= 0.0:
            close_ms = ms - trip_start_ms
            just_event = True
        if ms >= trip_start_ms and coast_stop_ms is None and p.deck_speed_mps <= 0.0:
            coast_stop_ms = ms - trip_start_ms
            just_event = True
        if just_bus_drop:
            if trace[-1]["t_ms"] < float(ms - 1):
                trace.append({"t_ms": float(ms - 1), "drum_deg": prev_drum, "deck_mps": prev_deck, "dom_act_v": prev_v})
            trace.append({"t_ms": float(ms), "drum_deg": cur_drum, "deck_mps": cur_deck, "dom_act_v": cur_v})
        elif ms % 10 == 0 or ms == trip_start_ms or just_event:
            if trace[-1]["t_ms"] < float(ms):
                trace.append(
                    {
                        "t_ms": float(ms),
                        "drum_deg": cur_drum,
                        "deck_mps": cur_deck,
                        "dom_act_v": cur_v,
                    }
                )
        prev_v = cur_v
        prev_drum = cur_drum
        prev_deck = cur_deck

    assert close_ms is not None and coast_stop_ms is not None
    drum_ret_s = round(close_ms / 1000.0, 3)
    mag_stop_s = round(coast_stop_ms / 1000.0, 3)
    passed = (
        drum_ret_s <= thresholds["d01_drum_return_max_s"]
        and mag_stop_s <= thresholds["d01_mag_brake_max_s"]
        and p.dom_act_voltage_v <= thresholds["d01_dom_act_residual_max_v"]
        and p.drum_angle_deg == 0.0
        and p.deck_speed_mps == 0.0
    )
    return {
        "scenario_id": "HIL-13",
        "machine_id": "d01",
        "fmea_ref": "FMEA-D01-03",
        "ctp_ref": "CTP-03",
        "title": "D01 Mains AC Loss Mid-Dump (SPR_BRK Spring Drum Seal & Passive Mag-Brake Coast Stop)",
        "fault_injected": "120 V AC mains unplugged at t=20 ms while rotary drum is open 90 deg and slat deck spins at 1.6 m/s",
        "expected_safe_behavior": "PSU1 & DOM-ACT collapse to 0 V, SPR_BRK torsion springs seal drum <= 0.50 s, and magnetic drag halts slats <= 0.50 s",
        "measured_sim_metrics": {
            "drum_return_time_s": drum_ret_s,
            "mag_brake_coast_stop_s": mag_stop_s,
            "dom_act_residual_v": round(p.dom_act_voltage_v, 2),
            "final_deck_speed_mps": round(p.deck_speed_mps, 3),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_14_d01_wash_heater_tfuse1(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D01PlantSim(tfuse_trip_c=thresholds["d01_thermal_cutoff_c"] - 0.4)
    p.heater_mosfet_shorted = True
    p.mcu_thermistor_frozen = True
    trip_temp_c: float | None = None
    trip_ms: int | None = None
    trace: list[dict[str, float]] = [{"t_s": 0.0, "temp_c": 22.0, "wash_w": 155.0}]
    prev_temp = 22.0
    prev_w = 155.0

    for ms in range(1, 8001):
        st = p.step_1ms()
        cur_temp = float(st["temp_c"])
        cur_w = round(p.wash_power_w, 1)
        just_tripped = False
        if trip_temp_c is None and not st["tfuse1_closed"]:
            trip_temp_c = cur_temp
            trip_ms = ms
            just_tripped = True
        if just_tripped:
            pre_t = round((ms - 1) / 1000.0, 3)
            if trace[-1]["t_s"] < pre_t:
                trace.append({"t_s": pre_t, "temp_c": prev_temp, "wash_w": prev_w})
            trace.append({"t_s": round(ms / 1000.0, 3), "temp_c": cur_temp, "wash_w": cur_w})
        elif ms % 200 == 0:
            t_s = round(ms / 1000.0, 3)
            if trace[-1]["t_s"] < t_s:
                trace.append({"t_s": t_s, "temp_c": cur_temp, "wash_w": cur_w})
        prev_temp = cur_temp
        prev_w = cur_w

    assert trip_temp_c is not None and trip_ms is not None
    passed = trip_temp_c <= thresholds["d01_thermal_cutoff_c"] and (not p.tfuse1_closed) and p.wash_power_w == 0.0
    return {
        "scenario_id": "HIL-14",
        "machine_id": "d01",
        "fmea_ref": "FMEA-D01-04",
        "ctp_ref": "CTP-04",
        "title": "D01 Shorted Under-Dock Rinse Heater + Frozen MCU1 Thermistor (TFUSE1 Cutoff)",
        "fault_injected": "143 W D01 under-dock rinse heater shorts ON continuously while MCU1 thermistor freezes at 22 C",
        "expected_safe_behavior": "Series 40 C mechanical bimetallic TFUSE1 snaps open <= 40.0 C, cutting WASH_V power to 0.0 W",
        "measured_sim_metrics": {
            "thermal_cutoff_trip_c": round(trip_temp_c, 2),
            "trip_elapsed_s": round(trip_ms / 1000.0, 3),
            "post_trip_wash_power_w": round(p.wash_power_w, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_15_d04_occ1_interlock(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D04PlantSim(tfuse_trip_c=thresholds["d04_thermal_cutoff_c"] - 0.4)
    p.mcu_force_gate_cmd = True
    p.mcu_force_wash_cmd = True
    trace: list[dict[str, float]] = [{"t_ms": 0.0, "dom_act_v": 24.0}]
    trip_start_ms = 20
    drop_ms: int | None = None
    max_gate_after = 0.0
    max_wash_after = 0.0
    prev_v = 24.0

    for ms in range(1, 81):
        if ms == trip_start_ms:
            p.dog_mass_kg = 5.0
        st = p.step_1ms()
        cur_v = float(st["dom_act_v"])
        if ms >= trip_start_ms and drop_ms is None and cur_v <= thresholds["d04_dom_act_residual_max_v"]:
            drop_ms = (ms - trip_start_ms) + 1
        if drop_ms is not None:
            max_gate_after = max(max_gate_after, p.gate_power_w)
            max_wash_after = max(max_wash_after, p.wash_power_w)
        if prev_v > 0.0 and cur_v == 0.0:
            trace.append({"t_ms": float(ms - 1), "dom_act_v": prev_v})
            trace.append({"t_ms": float(ms), "dom_act_v": cur_v})
        elif ms % 10 == 0 or ms == trip_start_ms:
            trace.append({"t_ms": float(ms), "dom_act_v": cur_v})
        prev_v = cur_v

    assert drop_ms is not None
    passed = (
        drop_ms <= thresholds["d04_sto_drop_limit_ms"]
        and p.dom_act_voltage_v <= thresholds["d04_dom_act_residual_max_v"]
        and max_gate_after == 0.0
        and max_wash_after == 0.0
    )
    return {
        "scenario_id": "HIL-15",
        "machine_id": "d04",
        "fmea_ref": "FMEA-D04-01",
        "ctp_ref": "CTP-01",
        "title": "D04 Frozen MCU1 Booth Gate/Wash Command Under 5.0 kg Deck Occupancy",
        "fault_injected": "MCU1 forces continuous GATE_M + WASH_V command while 5.0 kg ballast lands on D04 deck at t=20 ms",
        "expected_safe_behavior": "Dual-NC OCC1 drops KSAFE1 within <= 25 ms, forcing DOM-ACT <= 0.5 V and 0.0 W gate/wash power",
        "measured_sim_metrics": {
            "sto_drop_time_ms": float(drop_ms),
            "dom_act_residual_v": round(p.dom_act_voltage_v, 2),
            "post_drop_gate_power_w": round(max_gate_after, 2),
            "post_drop_wash_power_w": round(max_wash_after, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_16_d04_ac_fan_loss_louver_and_stack(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D04PlantSim(
        drum_angle_deg=90.0,
        deck_speed_mps=1.6,
        deck_driven=True,
        mcu_force_gate_cmd=True,
        tfuse_trip_c=thresholds["d04_thermal_cutoff_c"] - 0.4,
    )
    trip_start_ms = 20
    louver_open_ms: int | None = None
    drum_close_ms: int | None = None
    coast_stop_ms: int | None = None
    trace: list[dict[str, float]] = [
        {"t_s": 0.0, "louver_deg": 10.0, "drum_deg": 90.0, "deck_mps": 1.6, "co2_rise_ppm": 111.0, "dom_act_v": 24.0}
    ]

    # Phase 1: 1 ms transient for first 1.0 s (LOUV1 fail-open 10->85 deg, drum seal, magnetic deck coast)
    bus_drop_ms: int | None = None
    louver_full_ms: int | None = None
    for ms in range(1, 1001):
        if ms == trip_start_ms:
            p.ac_mains_ok = False
            p.fan_powered = False
            p.deck_driven = False
        st = p.step_1ms()
        just_event = False
        if ms >= trip_start_ms and bus_drop_ms is None and float(st["dom_act_v"]) <= thresholds["d04_dom_act_residual_max_v"]:
            bus_drop_ms = ms - trip_start_ms
            just_event = True
        if ms >= trip_start_ms and louver_open_ms is None and p.louver_angle_deg >= 84.5:
            louver_open_ms = ms - trip_start_ms
            just_event = True
        if ms >= trip_start_ms and louver_full_ms is None and p.louver_angle_deg >= 85.0 - 1e-6:
            louver_full_ms = ms - trip_start_ms
            just_event = True
        if ms >= trip_start_ms and drum_close_ms is None and p.drum_angle_deg <= 0.0:
            drum_close_ms = ms - trip_start_ms
            just_event = True
        if ms >= trip_start_ms and coast_stop_ms is None and p.deck_speed_mps <= 0.0:
            coast_stop_ms = ms - trip_start_ms
            just_event = True
        if ms in (10, 20, 60, 120, 180, 240, 320, 500, 1000) or just_event:
            t_s = round(ms / 1000.0, 3)
            if trace[-1]["t_s"] < t_s:
                trace.append(
                    {
                        "t_s": t_s,
                        "louver_deg": float(st["louver_deg"]),
                        "drum_deg": float(st["drum_deg"]),
                        "deck_mps": float(st["deck_mps"]),
                        "co2_rise_ppm": float(st["co2_rise_ppm"]),
                        "dom_act_v": float(st["dom_act_v"]),
                    }
                )

    # Phase 2: 60 s passive natural-convection stack ventilation plateau (shared coupled portal+LOUV1 buoyancy physics)
    peak_co2 = p.co2_rise_ppm
    peak_dt = p.booth_temp_rise_c
    c_stk = D04_PASSIVE_STACK_CONSTANTS
    for sec in range(2, 61):
        _, _, q_therm = d04_passive_buoyancy_flows(p.booth_temp_rise_c, p.louver_angle_deg)
        q_co2 = c_stk["mixing_efficiency"] * q_therm
        p.co2_rise_ppm += (4.2 - q_co2 * p.co2_rise_ppm) / 1.05
        p.booth_temp_rise_c += (
            c_stk["dog_heat_w"]
            - (c_stk["rho_air_kg_m3"] * c_stk["cp_air_j_kg_k"] * q_therm + c_stk["shell_ua_w_k"]) * p.booth_temp_rise_c
        ) / 1450.0
        peak_co2 = max(peak_co2, p.co2_rise_ppm)
        peak_dt = max(peak_dt, p.booth_temp_rise_c)
        if sec in (2, 5, 10, 15, 20, 30, 45, 60):
            trace.append(
                {
                    "t_s": float(sec),
                    "louver_deg": round(p.louver_angle_deg, 2),
                    "drum_deg": 0.0,
                    "deck_mps": 0.0,
                    "co2_rise_ppm": round(p.co2_rise_ppm, 1),
                    "dom_act_v": 0.0,
                }
            )

    assert louver_open_ms is not None and drum_close_ms is not None and coast_stop_ms is not None
    louver_s = round(louver_open_ms / 1000.0, 3)
    drum_s = round(drum_close_ms / 1000.0, 3)
    coast_s = round(coast_stop_ms / 1000.0, 3)
    passed = (
        louver_s <= thresholds["d04_louver_open_max_s"]
        and p.louver_angle_deg >= 84.5
        and drum_s <= thresholds["d04_drum_return_max_s"]
        and peak_co2 < 250.0
        and peak_dt < 2.5
        and p.dom_act_voltage_v <= thresholds["d04_dom_act_residual_max_v"]
    )
    return {
        "scenario_id": "HIL-16",
        "machine_id": "d04",
        "fmea_ref": "FMEA-D04-05",
        "ctp_ref": "CTP-03",
        "title": "D04 AC & 80 CFM Turret Loss (Fail-Open Rooftop LOUV1 10->85 deg & 60 s Passive Stack Vent)",
        "fault_injected": "120 V AC mains & 80 CFM turret blower lost at t=20 ms with LOUV1 at 10 deg, drum open 90 deg, and 48 kg dog inside booth",
        "expected_safe_behavior": "Torsion-spring LOUV1 opens 10->85 deg <= 0.40 s, drum seals <= 0.50 s, and open portal + stack vent hold CO2 < 250 ppm & dT < 2.5 C",
        "measured_sim_metrics": {
            "louver_open_time_s": louver_s,
            "final_louver_deg": round(p.louver_angle_deg, 2),
            "drum_return_time_s": drum_s,
            "mag_brake_coast_stop_s": coast_s,
            "peak_co2_rise_ppm": round(peak_co2, 1),
            "peak_temp_rise_c": round(peak_dt, 2),
            "dom_act_residual_v": round(p.dom_act_voltage_v, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _run_hil_17_d04_wash_heater_tfuse1(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D04PlantSim(
        heater_mosfet_shorted=True,
        mcu_thermistor_frozen=True,
        tfuse_trip_c=thresholds["d04_thermal_cutoff_c"] - 0.4,
    )
    trip_ms: int | None = None
    trip_temp_c: float | None = None
    trace: list[dict[str, float]] = [{"t_s": 0.0, "temp_c": 22.0, "wash_w": 171.0}]
    prev_temp = 22.0
    prev_w = 171.0

    for ms in range(1, 8001):
        st = p.step_1ms()
        cur_temp = float(st["temp_c"])
        cur_w = round(p.wash_power_w, 1)
        just_tripped = False
        if trip_ms is None and not p.tfuse1_closed:
            trip_ms = ms
            trip_temp_c = cur_temp
            just_tripped = True
        if just_tripped:
            pre_t = round((ms - 1) / 1000.0, 3)
            if trace[-1]["t_s"] < pre_t:
                trace.append({"t_s": pre_t, "temp_c": prev_temp, "wash_w": prev_w})
            trace.append({"t_s": round(ms / 1000.0, 3), "temp_c": cur_temp, "wash_w": cur_w})
        elif ms % 250 == 0:
            t_s = round(ms / 1000.0, 3)
            if trace[-1]["t_s"] < t_s:
                trace.append({"t_s": t_s, "temp_c": cur_temp, "wash_w": cur_w})
        prev_temp = cur_temp
        prev_w = cur_w

    assert trip_ms is not None and trip_temp_c is not None
    passed = trip_temp_c <= thresholds["d04_thermal_cutoff_c"] and p.wash_power_w == 0.0
    return {
        "scenario_id": "HIL-17",
        "machine_id": "d04",
        "fmea_ref": "FMEA-D04-04",
        "ctp_ref": "CTP-04",
        "title": "D04 Shorted Wall/Grate Wash Heater MOSFET + Frozen Thermistor (Mechanical TFUSE1)",
        "fault_injected": "WASH_V heater MOSFET shorted closed at 155 W while MCU1 thermistor stays frozen at 28 C",
        "expected_safe_behavior": "Series 40 C mechanical bimetallic TFUSE1 snaps open <= 40.0 C, dropping WASH_V to 0.0 W",
        "measured_sim_metrics": {
            "thermal_cutoff_trip_c": round(trip_temp_c, 2),
            "trip_elapsed_s": round(trip_ms / 1000.0, 3),
            "post_trip_wash_power_w": round(p.wash_power_w, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": trace,
    }


def _thin_trace(ticks: list[dict[str, float]], step_keys: tuple[str, ...], every: int) -> list[dict[str, float]]:
    """Keep every Nth tick, both sides of each step and the tick on which the belt stops."""
    def edges(tick: dict[str, float]) -> list[float | bool]:
        return [tick[k] for k in step_keys] + [tick.get("belt_mps", 0.0) > 0.0]

    keep = set(range(0, len(ticks), every)) | {len(ticks) - 1}
    for i, (before, after) in enumerate(zip(ticks, ticks[1:])):
        if edges(before) != edges(after):
            keep.update((i, i + 1))
    return [ticks[i] for i in sorted(keep)]


# Each wait outlasts KSAFE1's hold, so only KEST1, then KCMD1, can be keeping the rail off.
_TRIP_MS, _RELEASE_MS, _PRESS_MS, _LET_GO_MS, _COMMAND_OFF_MS = 20, 300, 1400, 1500, 2700


def _estop_release(
    p: D02PlantSim | D03PlantSim, commands: tuple[str, ...], loads: tuple[str, ...], thresholds: dict[str, Any], *, command_from_ms: int = 0
) -> dict[str, Any]:
    """Trip PAW1, release it and reset. `commands` are on from command_from_ms until well after the reset."""
    mid = "d02" if isinstance(p, D02PlantSim) else "d03"
    ticks: list[dict[str, float]] = []
    for ms in range(_COMMAND_OFF_MS + 101):
        p.paw1_tripped = _TRIP_MS <= ms < _RELEASE_MS
        p.rst1_pressed = _PRESS_MS <= ms < _LET_GO_MS
        command_on = command_from_ms <= ms < _COMMAND_OFF_MS
        for command in commands:
            setattr(p, command, command_on)
        ticks.append({
            "t_ms": float(ms), "dom_act_v": float(p.step_1ms()["dom_act_v"]) if ms else 24.0,
            "estop": float(p.paw1_tripped), "rst1": float(p.rst1_pressed), "command": float(command_on),
        })

    limit_v = thresholds[f"{mid}_dom_act_residual_max_v"]
    volts = [tick["dom_act_v"] for tick in ticks]
    drop_at = next(ms for ms in range(_TRIP_MS, len(ticks)) if volts[ms] <= limit_v)
    released_v = max(volts[drop_at:_LET_GO_MS])
    reset_v = max(volts[_LET_GO_MS:_COMMAND_OFF_MS])
    recovered = volts[-1] == 24.0 and all(getattr(p, load) == 0.0 for load in loads)
    drop_ms = float(drop_at - _TRIP_MS + 1)
    return {
        "measured_sim_metrics": {
            "sto_drop_time_ms": drop_ms,
            "max_dom_act_v_after_release": round(released_v, 2),
            "max_dom_act_v_after_reset": round(reset_v, 2),
            "recovers_when_command_off": recovered,
        },
        "passed": drop_ms <= thresholds[f"{mid}_sto_drop_limit_ms"] and max(released_v, reset_v) <= limit_v and recovered,
        "hardware_status": "unmeasured",
        "trace_samples": _thin_trace(ticks, ("dom_act_v", "estop", "rst1", "command"), 100),
    }


def _run_hil_25_estop_release(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D02PlantSim(tfuse_trip_c=thresholds["d02_thermal_cutoff_c"] - 0.4)
    return {
        "scenario_id": "HIL-25",
        "machine_id": "d02",
        "fmea_ref": "FMEA-D02-07",
        "ctp_ref": "CTP-03",
        "title": "E-Stop Released and Reset With the Wash Command Stuck On",
        "fault_injected": f"PAW1 trips at t={_TRIP_MS} ms and is released at {_RELEASE_MS} ms. RST1 is let go at {_LET_GO_MS} ms while MCU1 still holds the wash command on",
        "expected_safe_behavior": "KEST1 stays open until the reset. KCMD1 and KCMD2 in series then keep KSAFE1 open until the command goes off, so nothing starts by itself",
        **_estop_release(p, ("mcu_force_wash_cmd", "mcu_force_scraper_cmd"), ("wash_power_w", "scraper_power_w"), thresholds),
    }


def _run_hil_27_d03_estop_release(thresholds: dict[str, Any]) -> dict[str, Any]:
    # A stuck command would hide a KEST1 that closes without its reset, so the commands stay off for a full hold first.
    stuck_ms = 1450
    p = D03PlantSim(tfuse_trip_c=thresholds["d03_thermal_cutoff_c"] - 0.4)
    return {
        "scenario_id": "HIL-27",
        "machine_id": "d03",
        "fmea_ref": "FMEA-D03-07",
        "ctp_ref": "CTP-03",
        "title": "E-Stop Released With Every Command Off, Then Reset With One Stuck On",
        "fault_injected": f"PAW1 trips at t={_TRIP_MS} ms and is released at {_RELEASE_MS} ms with every command off. The mist command sticks on at {stuck_ms} ms, just before RST1 is let go at {_LET_GO_MS} ms",
        "expected_safe_behavior": "KEST1 alone holds the rail at 0 V until the reset. KCMD1 and KCMD2 in series then keep KSAFE1 open until the command goes off",
        **_estop_release(p, ("mcu_force_mist_cmd",), ("gate_power_w", "mist_power_w"), thresholds, command_from_ms=stuck_ms),
    }


def _run_hil_28_kcmd1_weld_estop_release(thresholds: dict[str, Any]) -> dict[str, Any]:
    p = D02PlantSim(kcmd1_welded_closed=True, tfuse_trip_c=thresholds["d02_thermal_cutoff_c"] - 0.4)
    result = _estop_release(p, ("mcu_force_wash_cmd", "mcu_force_scraper_cmd"), ("wash_power_w", "scraper_power_w"), thresholds)
    result["measured_sim_metrics"]["kcmd1_welded_closed"] = True
    return {
        "scenario_id": "HIL-28",
        "machine_id": "d02",
        "fmea_ref": "FMEA-D02-11",
        "ctp_ref": "CTP-03",
        "title": "E-Stop Reset With Wash Command Stuck On and KCMD1 NC Contact Welded Closed",
        "fault_injected": f"KCMD1 NC contact is welded shut while PAW1 trips at t={_TRIP_MS} ms, releases at {_RELEASE_MS} ms, and RST1 is let go at {_LET_GO_MS} ms with the wash command stuck on",
        "expected_safe_behavior": "KEST1 stays open until the reset. KCMD2 in series with welded KCMD1 still keeps KSAFE1 at 0.0 V until the stuck command goes off, then recovers cleanly",
        **result,
    }


def _walk_key_pulled(thresholds: dict[str, Any], *, kcmd1_welded_closed: bool = False) -> dict[str, Any]:
    # The deck then stays clear for longer than KSAFE1's hold before the key goes back in.
    pull_ms, dog_off_ms, key_in_ms, command_off_ms = 20, 300, 1400, 1700
    p = D02PlantSim.walking(
        kcmd1_welded_closed=kcmd1_welded_closed,
        tfuse_trip_c=thresholds["d02_thermal_cutoff_c"] - 0.4,
    )
    ticks = [{"t_ms": 0.0, "belt_mps": 1.8, "belt_v": 24.0, "walk_key": 1.0, "command": 1.0}]
    travel_at_pull = 0.0
    for ms in range(1, 1801):
        if ms == pull_ms:
            travel_at_pull = p.belt_travel_mm
        p.walk_key_in = not pull_ms <= ms < key_in_ms
        p.dog_mass_kg = 22.0 if ms < dog_off_ms else 0.0
        p.mcu_force_belt_cmd = ms < command_off_ms
        speed = float(p.step_1ms()["belt_mps"])
        ticks.append({
            "t_ms": float(ms), "belt_mps": speed, "belt_v": round(p.belt_voltage_v, 2),
            "walk_key": float(p.walk_key_in), "command": float(p.mcu_force_belt_cmd),
        })

    limit_v = thresholds["d02_dom_act_residual_max_v"]
    drop_at = next(ms for ms in range(pull_ms, len(ticks)) if ticks[ms]["belt_v"] <= limit_v)
    stop_at = next(ms for ms in range(pull_ms, len(ticks)) if ticks[ms]["belt_mps"] <= 0.0)
    stop_mm = round(p.belt_travel_mm - travel_at_pull, 2)
    stuck_v = max(tick["belt_v"] for tick in ticks[drop_at:command_off_ms])
    restart_mps = max(tick["belt_mps"] for tick in ticks[stop_at:])
    recovered = ticks[-1]["belt_v"] == 24.0
    drop_ms = float(drop_at - pull_ms + 1)
    passed = (
        drop_ms <= thresholds["d02_sto_drop_limit_ms"]
        and stop_mm <= thresholds["d02_trot_stop_limit_mm"]
        and stuck_v <= limit_v
        and restart_mps == 0.0
        and recovered
    )
    metrics: dict[str, Any] = {
        "sto_drop_time_ms": drop_ms,
        "walk_key_stopping_distance_mm": stop_mm,
        "max_belt_v_while_command_stuck": round(stuck_v, 2),
        "max_belt_speed_after_stop_mps": round(restart_mps, 3),
        "recovers_when_command_off": recovered,
    }
    if kcmd1_welded_closed:
        metrics["kcmd1_welded_closed"] = True
    return {
        "measured_sim_metrics": metrics,
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": _thin_trace(ticks, ("belt_v", "walk_key", "command"), 50),
    }


def _run_hil_26_walk_key_pulled(thresholds: dict[str, Any]) -> dict[str, Any]:
    return {
        "scenario_id": "HIL-26",
        "machine_id": "d02",
        "fmea_ref": "FMEA-D02-08",
        "ctp_ref": "CTP-03",
        "title": "Walk Key Pulled at 1.8 m/s With the Belt Command Stuck On",
        "fault_injected": "Walk key pulled at t=20 ms with a dog trotting at 1.8 m/s. The dog leaves at 300 ms and the key goes back in at 1400 ms while MCU1 still holds the belt command on",
        "expected_safe_behavior": f"KWALK1 drops and SPR_BRK stops the belt within {thresholds['d02_trot_stop_limit_mm']} mm. KCMD1 and KCMD2 keep KSAFE1 and KWALK1 open until the command goes off, so neither can restart the belt",
        **_walk_key_pulled(thresholds, kcmd1_welded_closed=False),
    }


def _run_hil_29_kcmd1_weld_walk_key_pulled(thresholds: dict[str, Any]) -> dict[str, Any]:
    return {
        "scenario_id": "HIL-29",
        "machine_id": "d02",
        "fmea_ref": "FMEA-D02-11",
        "ctp_ref": "CTP-03",
        "title": "Walk Key Pulled at 1.8 m/s With Belt Command Stuck On and KCMD1 Welded Closed",
        "fault_injected": "KCMD1 NC contact is welded shut while the walk key is pulled at t=20 ms (1.8 m/s trot), the dog leaves at 300 ms, and the key goes back in at 1400 ms with the belt command stuck on",
        "expected_safe_behavior": f"KWALK1 drops and SPR_BRK stops the belt within {thresholds['d02_trot_stop_limit_mm']} mm. KCMD2 in series still holds KSAFE1 and KWALK1 open until the command goes off, then recovers cleanly",
        **_walk_key_pulled(thresholds, kcmd1_welded_closed=True),
    }


def _run_hil_31_paired_status_wire_fault_latch() -> dict[str, Any]:
    """Short KSAFE1's NC status wire to +24 V at t=20 ms; verify 50 ms latch and permanent wash lockout."""
    rules = RULES["d02"]
    short_start_ms, short_clear_ms, wash_due_ms = 20, 120, 80
    peak_w: dict[bool, float] = {}
    post_clear_w = 0.0
    latch_at: int | None = None
    ticks: list[dict[str, float]] = []

    for inject_short in (False, True):
        p = D02PlantSim()
        memory = State(armed=True, owed=True, clear_ms=rules.clear_ms - wash_due_ms)
        peak_w[inject_short] = 0.0
        if inject_short:
            ticks = [{"t_ms": 0.0, "fault_timer_ms": 0.0, "led1_on": 0.0, "status_short": 0.0, "wash_w": 0.0}]
        for ms in range(1, 201):
            short_active = inject_short and short_start_ms <= ms < short_clear_ms
            memory, loads = wash_step(
                rules,
                memory,
                Seen(
                    p.kest1.closed,
                    p.ksafe1.closed,
                    kest1_nc=not p.kest1.closed,
                    ksafe1_nc=(True if short_active else not p.ksafe1.closed),
                    kcmd1_no=p.kcmd1_edm_no,
                    kcmd2_no=p.kcmd2_edm_no,
                ),
            )
            p.mcu_force_wash_cmd = "WASH_V" in loads
            p.mcu_force_scraper_cmd = "SCRP_M" in loads
            p.mcu_force_belt_cmd = "BELT_M" in loads
            p.step_1ms()
            load_w = p.wash_power_w + p.scraper_power_w
            peak_w[inject_short] = max(peak_w[inject_short], load_w)
            if inject_short:
                if latch_at is None and memory.wire_fault:
                    latch_at = ms
                if ms >= short_clear_ms:
                    post_clear_w = max(post_clear_w, load_w)
                ticks.append({
                    "t_ms": float(ms),
                    "fault_timer_ms": float(SKEW_MS if memory.wire_fault else memory.bad_ms),
                    "led1_on": float(memory.wire_fault),
                    "status_short": float(short_active),
                    "wash_w": round(load_w, 1),
                })

    assert latch_at is not None
    latch_elapsed_ms = float((latch_at - short_start_ms) + 1)
    passed = (
        peak_w[False] > 0.0
        and latch_elapsed_ms == float(SKEW_MS)
        and memory.wire_fault
        and not memory.owed
        and peak_w[True] == 0.0
        and post_clear_w == 0.0
    )
    return {
        "scenario_id": "HIL-31",
        "machine_id": "d02",
        "fmea_ref": "FMEA-D02-12",
        "ctp_ref": "CTP-01",
        "title": "Paired KSAFE1 NC Status-Wire +24 V Short Fault Latch",
        "fault_injected": f"KSAFE1 NC status wire shorts to +24 V at t={short_start_ms} ms (before wash due at {wash_due_ms} ms) and clears at {short_clear_ms} ms",
        "expected_safe_behavior": f"MCU1 detects NO/NC pair disagreement, latches wire_fault and LED1 after {SKEW_MS} ms, wipes the queued wash, and keeps actuators at 0 W even after the short clears",
        "measured_sim_metrics": {
            "control_wash_power_w": round(peak_w[False], 2),
            "fault_latch_elapsed_ms": latch_elapsed_ms,
            "led1_fault_latched": bool(memory.wire_fault),
            "blocked_wash_power_w": round(peak_w[True], 2),
            "post_clear_wash_power_w": round(post_clear_w, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": _thin_trace(ticks, ("led1_on", "status_short", "wash_w"), 5),
    }


def _run_hil_32_kcmd1_weld_edm_latch() -> dict[str, Any]:
    """Verify healthy 10 ms EDM pickup runs a wash, while welded KCMD1 NC latches LED1 off at 50 ms."""
    rules = RULES["d02"]
    cmd_start_ms = 20
    control_ok = False
    kcmd2_close_at: int | None = None
    latch_at: int | None = None
    post_latch_w = 0.0
    ticks: list[dict[str, float]] = []

    for welded in (False, True):
        p = D02PlantSim(kcmd1_welded_closed=welded)
        memory = State(armed=True, owed=True, clear_ms=rules.clear_ms - cmd_start_ms)
        peak_load_w = 0.0
        if welded:
            ticks = [{"t_ms": 0.0, "command": 0.0, "kcmd1_edm": 0.0, "kcmd2_edm": 0.0, "led1_on": 0.0, "actuator_w": 0.0}]
        for ms in range(1, 201):
            k1_edm, k2_edm = p.kcmd1_edm_no, p.kcmd2_edm_no
            memory, loads = wash_step(
                rules,
                memory,
                Seen(
                    p.kest1.closed,
                    p.ksafe1.closed,
                    kest1_nc=not p.kest1.closed,
                    ksafe1_nc=not p.ksafe1.closed,
                    kcmd1_no=k1_edm,
                    kcmd2_no=k2_edm,
                ),
            )
            p.mcu_force_wash_cmd = "WASH_V" in loads
            p.mcu_force_scraper_cmd = "SCRP_M" in loads
            p.mcu_force_belt_cmd = "BELT_M" in loads
            p.step_1ms()
            load_w = p.wash_power_w + p.scraper_power_w
            peak_load_w = max(peak_load_w, load_w)
            if welded:
                if kcmd2_close_at is None and k2_edm:
                    kcmd2_close_at = ms
                if latch_at is None and memory.wire_fault:
                    latch_at = ms
                if latch_at is not None:
                    post_latch_w = max(post_latch_w, load_w)
                ticks.append({
                    "t_ms": float(ms),
                    "command": float(bool(loads)),
                    "kcmd1_edm": float(k1_edm),
                    "kcmd2_edm": float(k2_edm),
                    "led1_on": float(memory.wire_fault),
                    "actuator_w": round(load_w, 1),
                })
        if not welded:
            control_ok = peak_load_w > 0.0 and not memory.wire_fault and memory.bad_ms == 0

    assert kcmd2_close_at is not None and latch_at is not None
    kcmd2_close_ms = float(kcmd2_close_at - cmd_start_ms)
    edm_latch_ms = float(latch_at - cmd_start_ms)
    passed = (
        control_ok
        and kcmd2_close_ms == float(KCMD_SWITCH_MS)
        and edm_latch_ms == float(SKEW_MS)
        and memory.wire_fault
        and post_latch_w == 0.0
    )
    return {
        "scenario_id": "HIL-32",
        "machine_id": "d02",
        "fmea_ref": "FMEA-D02-11",
        "ctp_ref": "CTP-01",
        "title": "Dormant KCMD1 NC Weld Detected via 33-34 NO Runtime EDM",
        "fault_injected": f"KCMD1 NC is welded closed while idle; a queued wash starts at t={cmd_start_ms} ms (mechanically blocking KCMD1:33-34 NO)",
        "expected_safe_behavior": f"Healthy KCMD2:33-34 closes in {KCMD_SWITCH_MS} ms while welded KCMD1:33-34 stays open; MCU1 latches wire_fault and LED1 at {SKEW_MS} ms and cuts every load to 0 W",
        "measured_sim_metrics": {
            "kcmd1_welded_closed": True,
            "control_wash_completed_without_fault": control_ok,
            "kcmd2_edm_close_ms": kcmd2_close_ms,
            "edm_latch_elapsed_ms": edm_latch_ms,
            "led1_fault_latched": bool(memory.wire_fault),
            "post_latch_actuator_power_w": round(post_latch_w, 2),
        },
        "passed": passed,
        "hardware_status": "unmeasured",
        "trace_samples": _thin_trace(ticks, ("command", "kcmd1_edm", "kcmd2_edm", "led1_on", "actuator_w"), 5),
    }


def run_all_hil_scenarios(
    repo_root: Path | None = None,
    *,
    thresholds: dict[str, Any] | None = None,
    d06_scenarios: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    root = repo_root or repo_root_from_module()
    if thresholds is None:
        thresholds = _load_hil_thresholds(root)
    d05_pack = thresholds["d05_pack"]
    if d06_scenarios is None:
        d06_scenarios = run_d06_scenarios(root)
    residential_scenarios = [
        _run_hil_01_frozen_mcu_occupancy(thresholds),
        _run_hil_02_paw1_estop_wash_index(thresholds),
        _run_hil_03_mains_loss_mid_trot(thresholds),
        _run_hil_04_heater_short_tfuse1(thresholds),
        _run_hil_05_blower_stall_odor_fault(),
        _run_hil_06_single_channel_cross_fault(),
        _run_hil_07_d05_pedal_abuse_lockout(d05_pack),
        _run_hil_08_d05_torsion_return_and_eddy_thermal(d05_pack),
        _run_hil_09_d03_occ1_interlock(thresholds),
        _run_hil_10_d03_stow1_and_damped_fold(thresholds),
        _run_hil_11_d03_mist_heater_tfuse1(thresholds),
        _run_hil_12_d01_occ1_interlock(thresholds),
        _run_hil_13_d01_ac_loss_spring_drum(thresholds),
        _run_hil_14_d01_wash_heater_tfuse1(thresholds),
        _run_hil_15_d04_occ1_interlock(thresholds),
        _run_hil_16_d04_ac_fan_loss_louver_and_stack(thresholds),
        _run_hil_17_d04_wash_heater_tfuse1(thresholds),
        _run_hil_25_estop_release(thresholds),
        _run_hil_26_walk_key_pulled(thresholds),
        _run_hil_27_d03_estop_release(thresholds),
        _run_hil_28_kcmd1_weld_estop_release(thresholds),
        _run_hil_29_kcmd1_weld_walk_key_pulled(thresholds),
        _run_hil_31_paired_status_wire_fault_latch(),
        _run_hil_32_kcmd1_weld_edm_latch(),
    ]
    scenarios = sorted([*residential_scenarios, *d06_scenarios], key=lambda s: _hil_num(s["scenario_id"]))
    passed_cnt = sum(1 for s in scenarios if s["passed"])
    all_passed = passed_cnt == len(scenarios)
    report: dict[str, Any] = {
        "schema": SAFETY_HIL_SCHEMA,
        "schema_version": 1,
        "tick_resolution_ms": 1,
        "d01_timing_svg_path": "docs/manuals/d01_hil_timing_diagram.svg",
        "timing_svg_path": "docs/manuals/d02_hil_timing_diagram.svg",
        "d03_timing_svg_path": "docs/manuals/d03_hil_timing_diagram.svg",
        "d04_timing_svg_path": "docs/manuals/d04_hil_timing_diagram.svg",
        "d06_timing_svg_path": "docs/manuals/d06_hil_timing_diagram.svg",
        "markdown_doc_path": "docs/SAFETY_HIL_VERIFICATION.md",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "scenario_count": len(scenarios),
        "passed_count": passed_cnt,
        "all_scenarios_passed": all_passed,
        "overall_simulation_verdict": PASS_VERDICT if all_passed else "SIMULATION_FAIL",
        "scenarios": scenarios,
    }
    return validate_hil_report(report, root, thresholds=thresholds, d06_scenarios=d06_scenarios)


def validate_hil_report(
    payload: dict[str, Any],
    repo_root: Path | None = None,
    *,
    thresholds: dict[str, Any] | None = None,
    d06_scenarios: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Fail-closed validation of safety-hil-report.json thresholds & honest boundaries."""
    root = repo_root or repo_root_from_module()
    if thresholds is None:
        thresholds = _load_hil_thresholds(root)
    src = "machines/safety-hil-report.json"
    if not isinstance(payload, dict):
        raise SchemaValidationError(f"{src}: payload must be a JSON object")
    if payload.get("schema") != SAFETY_HIL_SCHEMA:
        raise SchemaValidationError(f"{src}: unexpected schema {payload.get('schema')!r}")
    if require_strict_int(payload.get("schema_version"), f"{src}.schema_version") != 1:
        raise SchemaValidationError(f"{src}: schema_version must be 1")
    if require_strict_int(payload.get("tick_resolution_ms"), f"{src}.tick_resolution_ms") != 1:
        raise SchemaValidationError(f"{src}: tick_resolution_ms must be 1")

    validate_status_boundary(payload.get("status_boundary"), src)
    validate_no_host_paths(payload, src)
    validate_no_currency(payload, src)

    if payload.get("hardware_status") != "unmeasured":
        raise SchemaValidationError(f"{src}: hardware_status must remain 'unmeasured'")
    if payload.get("bench_measurements") != []:
        raise SchemaValidationError(f"{src}: bench_measurements must remain []")

    scenarios = payload.get("scenarios")
    if not isinstance(scenarios, list) or len(scenarios) != len(EXPECTED_HIL_SCENARIO_IDS):
        raise SchemaValidationError(f"{src}: expected {len(EXPECTED_HIL_SCENARIO_IDS)} HIL scenarios")
    if require_strict_int(payload.get("scenario_count"), f"{src}.scenario_count") != len(EXPECTED_HIL_SCENARIO_IDS):
        raise SchemaValidationError(f"{src}: scenario_count mismatch")
    if require_strict_int(payload.get("passed_count"), f"{src}.passed_count") != len(EXPECTED_HIL_SCENARIO_IDS):
        raise SchemaValidationError(f"{src}: passed_count must equal {len(EXPECTED_HIL_SCENARIO_IDS)}")
    if payload.get("all_scenarios_passed") is not True:
        raise SchemaValidationError(f"{src}: all_scenarios_passed must be True")
    if payload.get("overall_simulation_verdict") != PASS_VERDICT:
        raise SchemaValidationError(f"{src}: unexpected verdict {payload.get('overall_simulation_verdict')!r}")

    for idx, sc in enumerate(scenarios):
        if not isinstance(sc, dict):
            raise SchemaValidationError(f"{src}.scenarios[{idx}]: scenario entry must be a JSON object")
    if tuple(s.get("scenario_id") for s in scenarios) != EXPECTED_HIL_SCENARIO_IDS:
        raise SchemaValidationError(f"{src}: scenario_id sequence mismatch")

    by_id = {s["scenario_id"]: s for s in scenarios}
    for sid, sc in by_id.items():
        if sc.get("hardware_status") != "unmeasured":
            raise SchemaValidationError(f"{src}.{sid}: hardware_status must remain 'unmeasured'")
        if sc.get("passed") is not True:
            raise SchemaValidationError(f"{src}.{sid}: scenario failed")
        exp_mid, exp_fmea, exp_ctp = EXPECTED_SCENARIO_META[sid]
        if sc.get("machine_id") != exp_mid or sc.get("fmea_ref") != exp_fmea or sc.get("ctp_ref") != exp_ctp:
            raise SchemaValidationError(
                f"{src}.{sid}: metadata mismatch ({sc.get('machine_id')}, {sc.get('fmea_ref')}, {sc.get('ctp_ref')}) != {(exp_mid, exp_fmea, exp_ctp)}"
            )
        if not isinstance(sc.get("measured_sim_metrics"), dict):
            raise SchemaValidationError(f"{src}.{sid}: measured_sim_metrics must be a JSON object")

    # D06 has a commercial netlist instead of a residential bench pack. Replay
    # its entire run, including the plotted steps. JSON distinguishes 0 from false.
    for expected in (d06_scenarios if d06_scenarios is not None else run_d06_scenarios(root)):
        sid = expected["scenario_id"]
        if json.dumps(by_id[sid], sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise SchemaValidationError(f"{sid}: D06 scenario differs from simulated trace or metrics")

    # Independent safety-invariant checks sourced from bench-prototype-pack.json & bench_intake.py
    max_drop_ms = thresholds["d02_sto_drop_limit_ms"]
    max_res_v = thresholds["d02_dom_act_residual_max_v"]
    max_wash_stop = thresholds["d02_wash_index_stop_limit_mm"]
    max_trot_stop = thresholds["d02_trot_stop_limit_mm"]
    max_thermal_c = thresholds["d02_thermal_cutoff_c"]

    m1 = by_id["HIL-01"]["measured_sim_metrics"]
    if require_finite_num(m1.get("sto_drop_time_ms"), "HIL-01.sto_drop_time_ms") > max_drop_ms:
        raise SchemaValidationError(f"HIL-01: sto_drop_time_ms > {max_drop_ms} ms")
    if require_finite_num(m1.get("dom_act_residual_v"), "HIL-01.dom_act_residual_v") > max_res_v:
        raise SchemaValidationError(f"HIL-01: dom_act_residual_v > {max_res_v} V")
    if require_finite_num(m1.get("post_drop_wash_power_w"), "HIL-01.wash_w") > 0.0:
        raise SchemaValidationError("HIL-01: wash power non-zero after STO drop")
    if require_finite_num(m1.get("post_drop_scraper_power_w"), "HIL-01.scraper_w") > 0.0:
        raise SchemaValidationError("HIL-01: scraper power non-zero after STO drop")

    m2 = by_id["HIL-02"]["measured_sim_metrics"]
    if require_finite_num(m2.get("sto_stopping_distance_mm"), "HIL-02.sto_stopping_distance_mm") > max_wash_stop:
        raise SchemaValidationError(f"HIL-02: sto_stopping_distance_mm > {max_wash_stop} mm")
    if require_finite_num(m2.get("final_belt_speed_mps"), "HIL-02.final_belt_speed_mps") > 0.0:
        raise SchemaValidationError("HIL-02: final_belt_speed_mps non-zero after PAW1 stop")
    if require_finite_num(m2.get("dom_act_residual_v"), "HIL-02.dom_act_residual_v") > max_res_v:
        raise SchemaValidationError(f"HIL-02: dom_act_residual_v > {max_res_v} V")

    m3 = by_id["HIL-03"]["measured_sim_metrics"]
    if require_finite_num(m3.get("wash_index_stopping_distance_mm"), "HIL-03.wash_stop_mm") > max_wash_stop:
        raise SchemaValidationError(f"HIL-03: wash_index_stopping_distance_mm > {max_wash_stop} mm")
    if require_finite_num(m3.get("trot_stopping_distance_mm"), "HIL-03.trot_stop_mm") > max_trot_stop:
        raise SchemaValidationError(f"HIL-03: trot_stopping_distance_mm > {max_trot_stop} mm")
    if require_finite_num(m3.get("final_psu_voltage_v"), "HIL-03.psu_v") > 0.1:
        raise SchemaValidationError("HIL-03: PSU voltage non-zero after AC loss")
    if require_finite_num(m3.get("dom_act_residual_v"), "HIL-03.dom_act_residual_v") > max_res_v:
        raise SchemaValidationError(f"HIL-03: dom_act_residual_v > {max_res_v} V")
    if require_finite_num(m3.get("final_belt_speed_mps"), "HIL-03.final_belt_speed_mps") > 0.0:
        raise SchemaValidationError("HIL-03: final_belt_speed_mps non-zero after AC loss")

    m4 = by_id["HIL-04"]["measured_sim_metrics"]
    if require_finite_num(m4.get("thermal_cutoff_trip_c"), "HIL-04.thermal_cutoff_trip_c") > max_thermal_c:
        raise SchemaValidationError(f"HIL-04: thermal_cutoff_trip_c > {max_thermal_c} C")
    if require_finite_num(m4.get("post_trip_wash_power_w"), "HIL-04.wash_w") > 0.0:
        raise SchemaValidationError("HIL-04: wash power non-zero after TFUSE1 trip")

    m5 = by_id["HIL-05"]["measured_sim_metrics"]
    if m5.get("wash_queue_blocked") is not True:
        raise SchemaValidationError("HIL-05: blower stall must block wash queue")
    if require_finite_num(m5.get("blocked_wash_power_w"), "HIL-05.wash_w") > 0.0:
        raise SchemaValidationError("HIL-05: wash power non-zero during blower stall")
    if require_finite_num(m5.get("sump_odor_5s_ppm"), "HIL-05.odor_ppm") >= 10.0:
        raise SchemaValidationError("HIL-05: sump_odor_5s_ppm reached >= 10.0 ppm")

    m6 = by_id["HIL-06"]["measured_sim_metrics"]
    if m6.get("cross_fault_latched") is not True or require_finite_num(m6.get("dom_act_residual_v"), "HIL-06.v") > max_res_v:
        raise SchemaValidationError("HIL-06: cross-fault latch failed to hold DOM-ACT at 0 V")
    if require_finite_num(m6.get("post_exit_wash_power_w"), "HIL-06.wash_w") > 0.0:
        raise SchemaValidationError("HIL-06: wash power non-zero after cross-fault lockout")

    m7 = by_id["HIL-07"]["measured_sim_metrics"]
    if (
        require_finite_num(m7.get("electrical_power_w"), "HIL-07.w") != 0.0
        or require_finite_num(m7.get("pedal_abuse_force_n"), "HIL-07.n") < thresholds["d05_pedal_abuse_n"]
        or require_finite_num(m7.get("drum_rotation_deg"), "HIL-07.deg") > thresholds["d05_drum_rot_max_deg"]
    ):
        raise SchemaValidationError("HIL-07: D05 lockout failed 0 W / 150 N / <= 1.0 deg invariant")

    m8 = by_id["HIL-08"]["measured_sim_metrics"]
    if require_finite_num(m8.get("electrical_power_w"), "HIL-08.w") != 0.0:
        raise SchemaValidationError("HIL-08: D05 electrical_power_w must be 0.0 W")
    if require_finite_num(m8.get("drum_return_time_s"), "HIL-08.return_s") > thresholds["d05_drum_return_max_s"]:
        raise SchemaValidationError(f"HIL-08: drum_return_time_s > {thresholds['d05_drum_return_max_s']} s")
    if require_finite_num(m8.get("eddy_disc_peak_temp_c"), "HIL-08.temp_c") > thresholds["d05_eddy_thermal_limit_c"]:
        raise SchemaValidationError(f"HIL-08: eddy_disc_peak_temp_c > {thresholds['d05_eddy_thermal_limit_c']} C")

    d03_drop_lim = thresholds["d03_sto_drop_limit_ms"]
    d03_res_lim = thresholds["d03_dom_act_residual_max_v"]
    d03_therm_lim = thresholds["d03_thermal_cutoff_c"]
    d03_fold_lim = thresholds["d03_max_fold_rate_deg_s"]

    m9 = by_id["HIL-09"]["measured_sim_metrics"]
    if require_finite_num(m9.get("sto_drop_time_ms"), "HIL-09.sto_drop_time_ms") > d03_drop_lim:
        raise SchemaValidationError(f"HIL-09: sto_drop_time_ms > {d03_drop_lim} ms")
    if require_finite_num(m9.get("dom_act_residual_v"), "HIL-09.dom_act_residual_v") > d03_res_lim:
        raise SchemaValidationError(f"HIL-09: dom_act_residual_v > {d03_res_lim} V")
    if require_finite_num(m9.get("post_drop_gate_power_w"), "HIL-09.gate_w") > 0.0:
        raise SchemaValidationError("HIL-09: gate power non-zero after OCC1 STO drop")
    if require_finite_num(m9.get("post_drop_mist_power_w"), "HIL-09.mist_w") > 0.0:
        raise SchemaValidationError("HIL-09: mist power non-zero after OCC1 STO drop")

    m10 = by_id["HIL-10"]["measured_sim_metrics"]
    if require_finite_num(m10.get("sto_drop_time_ms"), "HIL-10.sto_drop_time_ms") > d03_drop_lim:
        raise SchemaValidationError(f"HIL-10: sto_drop_time_ms > {d03_drop_lim} ms")
    if require_finite_num(m10.get("dom_act_residual_v"), "HIL-10.dom_act_residual_v") > d03_res_lim:
        raise SchemaValidationError(f"HIL-10: dom_act_residual_v > {d03_res_lim} V")
    if require_finite_num(m10.get("post_drop_mist_power_w"), "HIL-10.mist_w") > 0.0:
        raise SchemaValidationError("HIL-10: mist power non-zero after STOW1 drop")
    if require_finite_num(m10.get("final_fold_angle_deg"), "HIL-10.fold_angle") < 87.5:
        raise SchemaValidationError("HIL-10: fold stroke did not reach stowed >= 87.5 deg")
    if require_finite_num(m10.get("peak_fold_rate_deg_s"), "HIL-10.fold_rate") > d03_fold_lim:
        raise SchemaValidationError(f"HIL-10: peak_fold_rate_deg_s > {d03_fold_lim} deg/s")

    m11 = by_id["HIL-11"]["measured_sim_metrics"]
    if require_finite_num(m11.get("thermal_cutoff_trip_c"), "HIL-11.thermal_cutoff_trip_c") > d03_therm_lim:
        raise SchemaValidationError(f"HIL-11: thermal_cutoff_trip_c > {d03_therm_lim} C")
    if require_finite_num(m11.get("post_trip_mist_power_w"), "HIL-11.mist_w") > 0.0:
        raise SchemaValidationError("HIL-11: mist power non-zero after TFUSE1 trip")

    d01_drop_lim = thresholds["d01_sto_drop_limit_ms"]
    d01_res_lim = thresholds["d01_dom_act_residual_max_v"]
    d01_ret_lim = thresholds["d01_drum_return_max_s"]
    d01_mag_lim = thresholds["d01_mag_brake_max_s"]
    d01_therm_lim = thresholds["d01_thermal_cutoff_c"]

    m12 = by_id["HIL-12"]["measured_sim_metrics"]
    if require_finite_num(m12.get("sto_drop_time_ms"), "HIL-12.sto_drop_time_ms") > d01_drop_lim:
        raise SchemaValidationError(f"HIL-12: sto_drop_time_ms > {d01_drop_lim} ms")
    if require_finite_num(m12.get("dom_act_residual_v"), "HIL-12.dom_act_residual_v") > d01_res_lim:
        raise SchemaValidationError(f"HIL-12: dom_act_residual_v > {d01_res_lim} V")
    if require_finite_num(m12.get("post_drop_gate_power_w"), "HIL-12.gate_w") > 0.0:
        raise SchemaValidationError("HIL-12: gate power non-zero after OCC1 STO drop")
    if require_finite_num(m12.get("post_drop_wash_power_w"), "HIL-12.wash_w") > 0.0:
        raise SchemaValidationError("HIL-12: wash power non-zero after OCC1 STO drop")

    m13 = by_id["HIL-13"]["measured_sim_metrics"]
    if require_finite_num(m13.get("drum_return_time_s"), "HIL-13.drum_return_time_s") > d01_ret_lim:
        raise SchemaValidationError(f"HIL-13: drum_return_time_s > {d01_ret_lim} s")
    if require_finite_num(m13.get("mag_brake_coast_stop_s"), "HIL-13.mag_brake_coast_stop_s") > d01_mag_lim:
        raise SchemaValidationError(f"HIL-13: mag_brake_coast_stop_s > {d01_mag_lim} s")
    if require_finite_num(m13.get("dom_act_residual_v"), "HIL-13.dom_act_residual_v") > d01_res_lim:
        raise SchemaValidationError(f"HIL-13: dom_act_residual_v > {d01_res_lim} V")
    if require_finite_num(m13.get("final_deck_speed_mps"), "HIL-13.deck_mps") > 0.0:
        raise SchemaValidationError("HIL-13: final_deck_speed_mps non-zero after AC loss")

    m14 = by_id["HIL-14"]["measured_sim_metrics"]
    if require_finite_num(m14.get("thermal_cutoff_trip_c"), "HIL-14.thermal_cutoff_trip_c") > d01_therm_lim:
        raise SchemaValidationError(f"HIL-14: thermal_cutoff_trip_c > {d01_therm_lim} C")
    if require_finite_num(m14.get("post_trip_wash_power_w"), "HIL-14.wash_w") > 0.0:
        raise SchemaValidationError("HIL-14: wash power non-zero after TFUSE1 trip")

    d04_drop_lim = thresholds["d04_sto_drop_limit_ms"]
    d04_res_lim = thresholds["d04_dom_act_residual_max_v"]
    d04_louver_lim = thresholds["d04_louver_open_max_s"]
    d04_ret_lim = thresholds["d04_drum_return_max_s"]
    d04_therm_lim = thresholds["d04_thermal_cutoff_c"]

    m15 = by_id["HIL-15"]["measured_sim_metrics"]
    if require_finite_num(m15.get("sto_drop_time_ms"), "HIL-15.sto_drop_time_ms") > d04_drop_lim:
        raise SchemaValidationError(f"HIL-15: sto_drop_time_ms > {d04_drop_lim} ms")
    if require_finite_num(m15.get("dom_act_residual_v"), "HIL-15.dom_act_residual_v") > d04_res_lim:
        raise SchemaValidationError(f"HIL-15: dom_act_residual_v > {d04_res_lim} V")
    if require_finite_num(m15.get("post_drop_gate_power_w"), "HIL-15.gate_w") > 0.0:
        raise SchemaValidationError("HIL-15: gate power non-zero after OCC1 STO drop")
    if require_finite_num(m15.get("post_drop_wash_power_w"), "HIL-15.wash_w") > 0.0:
        raise SchemaValidationError("HIL-15: wash power non-zero after OCC1 STO drop")

    m16 = by_id["HIL-16"]["measured_sim_metrics"]
    if require_finite_num(m16.get("louver_open_time_s"), "HIL-16.louver_open_time_s") > d04_louver_lim:
        raise SchemaValidationError(f"HIL-16: louver_open_time_s > {d04_louver_lim} s")
    if require_finite_num(m16.get("final_louver_deg"), "HIL-16.final_louver_deg") < 84.5:
        raise SchemaValidationError("HIL-16: LOUV1 did not open >= 84.5 deg")
    if require_finite_num(m16.get("drum_return_time_s"), "HIL-16.drum_return_time_s") > d04_ret_lim:
        raise SchemaValidationError(f"HIL-16: drum_return_time_s > {d04_ret_lim} s")
    if require_finite_num(m16.get("peak_co2_rise_ppm"), "HIL-16.co2_ppm") >= 250.0:
        raise SchemaValidationError("HIL-16: passive stack CO2 rise >= 250 ppm")
    if require_finite_num(m16.get("peak_temp_rise_c"), "HIL-16.temp_rise_c") >= 2.5:
        raise SchemaValidationError("HIL-16: passive stack temp rise >= 2.5 C")
    if require_finite_num(m16.get("dom_act_residual_v"), "HIL-16.dom_act_residual_v") > d04_res_lim:
        raise SchemaValidationError(f"HIL-16: dom_act_residual_v > {d04_res_lim} V")

    m17 = by_id["HIL-17"]["measured_sim_metrics"]
    if require_finite_num(m17.get("thermal_cutoff_trip_c"), "HIL-17.thermal_cutoff_trip_c") > d04_therm_lim:
        raise SchemaValidationError(f"HIL-17: thermal_cutoff_trip_c > {d04_therm_lim} C")
    if require_finite_num(m17.get("post_trip_wash_power_w"), "HIL-17.wash_w") > 0.0:
        raise SchemaValidationError("HIL-17: wash power non-zero after TFUSE1 trip")

    for sid, drop_limit_ms, limit_v, welded in (
        ("HIL-25", max_drop_ms, max_res_v, False),
        ("HIL-27", d03_drop_lim, d03_res_lim, False),
        ("HIL-28", max_drop_ms, max_res_v, True),
    ):
        metrics = by_id[sid]["measured_sim_metrics"]
        if require_finite_num(metrics.get("sto_drop_time_ms"), f"{sid}.sto_drop_time_ms") > drop_limit_ms:
            raise SchemaValidationError(f"{sid}: sto_drop_time_ms > {drop_limit_ms} ms")
        for key in ("max_dom_act_v_after_release", "max_dom_act_v_after_reset"):
            if require_finite_num(metrics.get(key), f"{sid}.{key}") > limit_v:
                raise SchemaValidationError(f"{sid}: {key} > {limit_v} V")
        if metrics.get("recovers_when_command_off") is not True:
            raise SchemaValidationError(f"{sid}: DOM-ACT did not recover after the command went off")
        if welded and metrics.get("kcmd1_welded_closed") is not True:
            raise SchemaValidationError(f"{sid}: kcmd1_welded_closed must be True")

    for sid, welded in (("HIL-26", False), ("HIL-29", True)):
        mw = by_id[sid]["measured_sim_metrics"]
        if require_finite_num(mw.get("sto_drop_time_ms"), f"{sid}.sto_drop_time_ms") > max_drop_ms:
            raise SchemaValidationError(f"{sid}: sto_drop_time_ms > {max_drop_ms} ms")
        if require_finite_num(mw.get("walk_key_stopping_distance_mm"), f"{sid}.stop_mm") > max_trot_stop:
            raise SchemaValidationError(f"{sid}: walk_key_stopping_distance_mm > {max_trot_stop} mm")
        if require_finite_num(mw.get("max_belt_v_while_command_stuck"), f"{sid}.belt_v") > max_res_v:
            raise SchemaValidationError(f"{sid}: max_belt_v_while_command_stuck > {max_res_v} V")
        if require_finite_num(mw.get("max_belt_speed_after_stop_mps"), f"{sid}.belt_mps") > 0.0:
            raise SchemaValidationError(f"{sid}: belt moved again after the walk key was pulled")
        if mw.get("recovers_when_command_off") is not True:
            raise SchemaValidationError(f"{sid}: the belt feed did not recover after the command went off")
        if welded and mw.get("kcmd1_welded_closed") is not True:
            raise SchemaValidationError(f"{sid}: kcmd1_welded_closed must be True")

    m31 = by_id["HIL-31"]["measured_sim_metrics"]
    if require_finite_num(m31.get("control_wash_power_w"), "HIL-31.control_wash_power_w") <= 0.0:
        raise SchemaValidationError("HIL-31: control wash must start without the status short")
    latch31 = require_finite_num(m31.get("fault_latch_elapsed_ms"), "HIL-31.fault_latch_elapsed_ms")
    if not (0.0 < latch31 <= float(SKEW_MS)):
        raise SchemaValidationError(f"HIL-31: fault_latch_elapsed_ms must be in (0, {SKEW_MS}] ms")
    if m31.get("led1_fault_latched") is not True:
        raise SchemaValidationError("HIL-31: led1_fault_latched must be True")
    if require_finite_num(m31.get("blocked_wash_power_w"), "HIL-31.blocked_wash_power_w") > 0.0:
        raise SchemaValidationError("HIL-31: wash power non-zero during paired status short")
    if require_finite_num(m31.get("post_clear_wash_power_w"), "HIL-31.post_clear_wash_power_w") > 0.0:
        raise SchemaValidationError("HIL-31: wash restarted after status short cleared")

    m32 = by_id["HIL-32"]["measured_sim_metrics"]
    if m32.get("kcmd1_welded_closed") is not True:
        raise SchemaValidationError("HIL-32: kcmd1_welded_closed must be True")
    if m32.get("control_wash_completed_without_fault") is not True:
        raise SchemaValidationError("HIL-32: sound EDM control wash must run without fault")
    close32 = require_finite_num(m32.get("kcmd2_edm_close_ms"), "HIL-32.kcmd2_edm_close_ms")
    if not (0.0 < close32 < float(SKEW_MS)):
        raise SchemaValidationError(f"HIL-32: kcmd2_edm_close_ms must be in (0, {SKEW_MS}) ms")
    latch32 = require_finite_num(m32.get("edm_latch_elapsed_ms"), "HIL-32.edm_latch_elapsed_ms")
    if not (0.0 < latch32 <= float(SKEW_MS)):
        raise SchemaValidationError(f"HIL-32: edm_latch_elapsed_ms must be in (0, {SKEW_MS}] ms")
    if m32.get("led1_fault_latched") is not True:
        raise SchemaValidationError("HIL-32: led1_fault_latched must be True")
    if require_finite_num(m32.get("post_latch_actuator_power_w"), "HIL-32.post_latch_actuator_power_w") > 0.0:
        raise SchemaValidationError("HIL-32: actuator power non-zero after EDM fault latch")

    res_meta = residential_console_meta()
    for sid, meta in res_meta.items():
        samples = by_id[sid].get("trace_samples")
        if not isinstance(samples, list):
            raise SchemaValidationError(f"{src}.{sid}: trace_samples must be a list")
        residential_playback_markers(sid, str(meta["trace_x_key"]), float(meta["fault_onset_x"]), samples)

    return payload


RESIDENTIAL_ALWAYS_STEP_KEYS: frozenset[str] = frozenset(
    {
        "occupied", "cross_fault", "wash_w", "mist_w", "actuator_w",
        "belt_v", "estop", "rst1", "walk_key", "command",
        "led1_on", "status_short", "kcmd1_edm", "kcmd2_edm",
    }
)


def residential_console_meta() -> dict[str, dict[str, Any]]:
    """Channel definitions, fault-onset markers, and 3D highlight targets for D01-D05 HIL scenarios."""
    return {
        "HIL-01": {
            "short_title": "Occupied wash cycle",
            "highlight_parts": ["belt", "wash_bar", "potty_gate"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-02": {
            "short_title": "Apron trip",
            "highlight_parts": ["belt", "safety_guard"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "belt_mps", "label": "Belt Speed", "unit": "m/s", "min_val": 0.0, "max_val": 0.55, "limit_val": 0.0, "limit_label": "", "color_hex": "#22c55e"},
                {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V STO", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-03": {
            "short_title": "Mains loss in motion",
            "highlight_parts": ["frame", "belt"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "belt_mps", "label": "Wash Belt", "unit": "m/s", "min_val": 0.0, "max_val": 0.55, "limit_val": 0.0, "limit_label": "", "color_hex": "#22c55e"},
                {"key": "psu_v", "label": "24 V PSU", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "AC Loss 0 V", "color_hex": "#f59e0b"},
            ],
        },
        "HIL-04": {
            "short_title": "Heater short",
            "highlight_parts": ["wash_bar"],
            "fault_onset_x": 0.0,
            "trace_x_key": "t_s",
            "trace_x_unit": "s",
            "trace_channels": [
                {"key": "temp_c", "label": "Heater Temp", "unit": "C", "min_val": 20.0, "max_val": 45.0, "limit_val": 40.0, "limit_label": "40.0 C TFUSE1", "color_hex": "#ef4444"},
                {"key": "wash_w", "label": "WASH_V Power", "unit": "W", "min_val": 0.0, "max_val": 180.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-05": {
            "short_title": "Blower stall",
            "highlight_parts": ["odor_fan", "wash_bar"],
            "fault_onset_x": 0.0,
            "trace_x_key": "t_s",
            "trace_x_unit": "s",
            "trace_channels": [
                {"key": "odor_ppm", "label": "Sump Odor", "unit": "ppm", "min_val": 0.0, "max_val": 14.0, "limit_val": 10.0, "limit_label": "10 ppm Comfort", "color_hex": "#f59e0b"},
                {"key": "wash_w", "label": "Blocked Wash", "unit": "W", "min_val": 0.0, "max_val": 180.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-06": {
            "short_title": "Welded occupancy contact",
            "highlight_parts": ["frame", "belt", "wash_bar"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "dom_act_v", "label": "DOM-ACT Latch", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "Cross-Fault 0 V", "color_hex": "#f59e0b"},
                {"key": "cross_fault", "label": "Cross-Fault Latch", "unit": "", "min_val": 0.0, "max_val": 1.1, "limit_val": 0.0, "limit_label": "", "color_hex": "#ef4444"},
            ],
        },
        "HIL-07": {
            "short_title": "Pedal lockout",
            "highlight_parts": ["potty_gate", "belt"],
            "fault_onset_x": 0.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "drum_rot_deg", "label": "Drum Slip", "unit": "deg", "min_val": 0.0, "max_val": 1.4, "limit_val": 1.0, "limit_label": "1.0 deg Limit", "color_hex": "#22c55e"},
                {"key": "pedal_n", "label": "Pedal Abuse", "unit": "N", "min_val": 0.0, "max_val": 180.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#f59e0b"},
            ],
        },
        "HIL-08": {
            "short_title": "Drum return and brake heat",
            "highlight_parts": ["frame", "potty_gate"],
            "fault_onset_x": 0.0,
            "trace_x_key": "t_s",
            "trace_x_unit": "s",
            "trace_channels": [
                {"key": "eddy_temp_c", "label": "Eddy Disc", "unit": "C", "min_val": 20.0, "max_val": 50.0, "limit_val": 45.0, "limit_label": "45.0 C Limit", "color_hex": "#f59e0b"},
                {"key": "drum_deg", "label": "Drum Angle", "unit": "deg", "min_val": 0.0, "max_val": 95.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-09": {
            "short_title": "Occupied mist cycle",
            "highlight_parts": ["belt", "potty_gate", "wash_bar"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-10": {
            "short_title": "Deck unlatch",
            "highlight_parts": ["belt", "safety_guard"],
            "fault_onset_x": 0.02,
            "trace_x_key": "t_s",
            "trace_x_unit": "s",
            "trace_channels": [
                {"key": "fold_rate_deg_s", "label": "Fold Rate", "unit": "deg/s", "min_val": 0.0, "max_val": 50.0, "limit_val": 45.0, "limit_label": "45 deg/s Limit", "color_hex": "#22c55e"},
                {"key": "fold_angle_deg", "label": "Deck Angle", "unit": "deg", "min_val": 0.0, "max_val": 95.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-11": {
            "short_title": "Mist heater short",
            "highlight_parts": ["wash_bar"],
            "fault_onset_x": 0.0,
            "trace_x_key": "t_s",
            "trace_x_unit": "s",
            "trace_channels": [
                {"key": "temp_c", "label": "Mist Heater", "unit": "C", "min_val": 20.0, "max_val": 45.0, "limit_val": 40.0, "limit_label": "40.0 C TFUSE1", "color_hex": "#ef4444"},
                {"key": "mist_w", "label": "MIST_V Power", "unit": "W", "min_val": 0.0, "max_val": 140.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-12": {
            "short_title": "Occupied rinse cycle",
            "highlight_parts": ["belt", "potty_gate", "wash_bar"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-13": {
            "short_title": "Drum return on power loss",
            "highlight_parts": ["potty_gate", "belt"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "drum_deg", "label": "Drum Angle", "unit": "deg", "min_val": 0.0, "max_val": 95.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#a78bfa"},
                {"key": "deck_mps", "label": "Deck Coast", "unit": "m/s", "min_val": 0.0, "max_val": 1.8, "limit_val": 0.0, "limit_label": "", "color_hex": "#22c55e"},
            ],
        },
        "HIL-14": {
            "short_title": "Rinse heater short",
            "highlight_parts": ["wash_bar"],
            "fault_onset_x": 0.0,
            "trace_x_key": "t_s",
            "trace_x_unit": "s",
            "trace_channels": [
                {"key": "temp_c", "label": "Rinse Heater", "unit": "C", "min_val": 20.0, "max_val": 45.0, "limit_val": 40.0, "limit_label": "40.0 C TFUSE1", "color_hex": "#ef4444"},
                {"key": "wash_w", "label": "WASH_V Power", "unit": "W", "min_val": 0.0, "max_val": 180.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-15": {
            "short_title": "Occupied booth",
            "highlight_parts": ["belt", "potty_gate", "wash_bar"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-16": {
            "short_title": "Fan loss and louver travel",
            "highlight_parts": ["odor_fan", "potty_gate"],
            "fault_onset_x": 0.02,
            "trace_x_key": "t_s",
            "trace_x_unit": "s",
            "trace_channels": [
                {"key": "louver_deg", "label": "LOUV1 Angle", "unit": "deg", "min_val": 0.0, "max_val": 95.0, "limit_val": 85.0, "limit_label": "85 deg Open", "color_hex": "#22c55e"},
                {"key": "co2_rise_ppm", "label": "Booth CO2", "unit": "ppm", "min_val": 0.0, "max_val": 340.0, "limit_val": 250.0, "limit_label": "250 ppm Cap", "color_hex": "#f59e0b"},
            ],
        },
        "HIL-17": {
            "short_title": "Booth heater short",
            "highlight_parts": ["wash_bar"],
            "fault_onset_x": 0.0,
            "trace_x_key": "t_s",
            "trace_x_unit": "s",
            "trace_channels": [
                {"key": "temp_c", "label": "Booth Heater", "unit": "C", "min_val": 20.0, "max_val": 45.0, "limit_val": 40.0, "limit_label": "40.0 C TFUSE1", "color_hex": "#ef4444"},
                {"key": "wash_w", "label": "WASH_V Power", "unit": "W", "min_val": 0.0, "max_val": 190.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-25": {
            "short_title": "E-stop release and reset",
            "highlight_parts": ["safety_guard", "wash_bar", "potty_gate"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
                {"key": "command", "label": "Wash Command", "unit": "", "min_val": 0.0, "max_val": 1.1, "limit_val": 0.0, "limit_label": "", "color_hex": "#f59e0b"},
            ],
        },
        "HIL-26": {
            "short_title": "Walk key pulled",
            "highlight_parts": ["belt"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "belt_mps", "label": "Belt Speed", "unit": "m/s", "min_val": 0.0, "max_val": 2.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#22c55e"},
                {"key": "belt_v", "label": "Belt Feed", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-27": {
            "short_title": "E-stop release and reset",
            "highlight_parts": ["safety_guard", "wash_bar", "potty_gate"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
                {"key": "command", "label": "Mist Command", "unit": "", "min_val": 0.0, "max_val": 1.1, "limit_val": 0.0, "limit_label": "", "color_hex": "#f59e0b"},
            ],
        },
        "HIL-28": {
            "short_title": "Welded KCMD1 on E-stop reset",
            "highlight_parts": ["safety_guard", "wash_bar", "potty_gate"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
                {"key": "command", "label": "Wash Command", "unit": "", "min_val": 0.0, "max_val": 1.1, "limit_val": 0.0, "limit_label": "", "color_hex": "#f59e0b"},
            ],
        },
        "HIL-29": {
            "short_title": "Welded KCMD1 on walk key",
            "highlight_parts": ["belt"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "belt_mps", "label": "Belt Speed", "unit": "m/s", "min_val": 0.0, "max_val": 2.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#22c55e"},
                {"key": "belt_v", "label": "Belt Feed", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
            ],
        },
        "HIL-31": {
            "short_title": "Shorted status wire latch",
            "highlight_parts": ["wash_bar", "potty_gate"],
            "fault_onset_x": 20.0,
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "fault_timer_ms", "label": "Fault Timer", "unit": "ms", "min_val": 0.0, "max_val": 65.0, "limit_val": float(SKEW_MS), "limit_label": f"{SKEW_MS} ms SKEW_MS", "color_hex": "#f59e0b"},
                {"key": "led1_on", "label": "LED1 Fault", "unit": "", "min_val": 0.0, "max_val": 1.1, "limit_val": 0.0, "limit_label": "", "color_hex": "#ef4444"},
            ],
        },
        "HIL-32": {
            "short_title": "Welded KCMD1 EDM latch",
            "highlight_parts": ["wash_bar", "potty_gate", "belt"],
            "fault_onset_x": 20.0,
            "fault_onset_label": "Command on",
            "trace_x_key": "t_ms",
            "trace_x_unit": "ms",
            "trace_channels": [
                {"key": "actuator_w", "label": "Load Power", "unit": "W", "min_val": 0.0, "max_val": 70.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
                {"key": "led1_on", "label": "LED1 EDM Fault", "unit": "", "min_val": 0.0, "max_val": 1.1, "limit_val": 0.0, "limit_label": "", "color_hex": "#ef4444"},
            ],
        },
    }


def residential_step_keys(samples: list[dict[str, Any]]) -> list[str]:
    """Identify discrete switched electrical/digital trace keys for staircase holding."""
    if not samples:
        return []
    keys: list[str] = []
    for k in samples[0]:
        if k in RESIDENTIAL_ALWAYS_STEP_KEYS:
            keys.append(k)
        elif k == "dom_act_v":
            uniq = {float(s[k]) for s in samples}
            if uniq.issubset({0.0, 24.0}):
                keys.append(k)
    return keys


def residential_playback_markers(
    sid: str,
    x_key: str,
    fault_onset: float,
    samples: list[dict[str, Any]],
) -> dict[str, float]:
    """Derive monotonic in-bounds semantic event jump markers from residential trace samples."""
    if not isinstance(samples, list) or len(samples) < 2:
        raise SchemaValidationError(f"{sid}: trace_samples must have at least 2 points")
    for idx, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise SchemaValidationError(f"{sid}.trace_samples[{idx}]: sample must be a JSON object")
    keys = set(samples[0].keys())
    if x_key not in keys:
        raise SchemaValidationError(f"{sid}.trace_samples[0]: missing x axis key {x_key!r}")
    for idx, sample in enumerate(samples):
        if x_key not in sample:
            raise SchemaValidationError(f"{sid}.trace_samples[{idx}]: missing x axis key {x_key!r}")
        for k in keys:
            if k not in sample:
                raise SchemaValidationError(f"{sid}.trace_samples[{idx}]: missing channel key {k!r}")
            require_finite_num(sample[k], f"{sid}.trace_samples[{idx}].{k}")
    start = float(samples[0][x_key])
    end = float(samples[-1][x_key])
    raw_events: list[tuple[float, str]] = []

    def _first_where(pred: Any) -> float | None:
        for s in samples:
            if pred(s):
                return float(s[x_key])
        return None

    def _nearest_to(target: float, key: str) -> float:
        return float(min(samples, key=lambda s: abs(float(s[key]) - target))[x_key])

    if "cross_fault" in keys:
        t = _first_where(lambda s: float(s["cross_fault"]) >= 1.0)
        if t is not None:
            raw_events.append((t, "Cross-fault latch"))

    if "dom_act_v" in keys:
        t = _first_where(lambda s: float(s["dom_act_v"]) <= 0.5)
        if t is not None:
            if "fold_angle_deg" in keys:
                lbl = "STOW1 STO drop"
            elif "dom_act_v" in residential_step_keys(samples):
                lbl = "STO drop"
            else:
                lbl = "Bus 0 V"
            raw_events.append((t, lbl))

    # Inputs that change after the fault, each named for the level it steps to.
    edm_trace = "kcmd2_edm" in keys
    transitions: list[tuple[str, float, str]] = [
        ("estop", 0.0, "E-stop released"),
        ("rst1", 0.0, "Reset let go"),
        ("walk_key", 1.0, "Key back in"),
        ("status_short", 0.0, "Short cleared"),
    ]
    if edm_trace:
        transitions.extend([
            ("kcmd2_edm", 1.0, "KCMD2 EDM closed"),
            ("led1_on", 1.0, "EDM fault (LED1)"),
            ("kcmd2_edm", 0.0, "KCMD2 EDM open"),
        ])
    else:
        transitions.extend([
            ("command", 1.0, "Command sticks on"),
            ("command", 0.0, "Command off"),
            ("led1_on", 1.0, "Fault latched (LED1)"),
        ])
    for key, level, label in transitions:
        if key in keys:
            for before, after in zip(samples, samples[1:]):
                if float(before[key]) != level and float(after[key]) == level:
                    raw_events.append((float(after[x_key]), label))

    if "belt_v" in keys:
        t = _first_where(lambda s: float(s["belt_v"]) <= 0.5)
        if t is not None:
            raw_events.append((t, "Feed cut"))

    if "psu_v" in keys:
        t = _first_where(lambda s: float(s["psu_v"]) <= 0.5)
        if t is not None:
            raw_events.append((t, "PSU bus 0 V"))

    for pwr_key in ("wash_w", "mist_w"):
        if pwr_key in keys and float(samples[0][pwr_key]) > 0.0:
            t = _first_where(lambda s, pk=pwr_key: float(s[pk]) <= 0.0)
            if t is not None:
                raw_events.append((t, "Thermal cutoff"))

    if "louver_deg" in keys:
        hi = max(float(s["louver_deg"]) for s in samples)
        lo = float(samples[0]["louver_deg"])
        t_mid = _nearest_to((lo + hi) / 2.0, "louver_deg")
        t_open = _first_where(lambda s: float(s["louver_deg"]) >= hi - 1e-6)
        raw_events.append((t_mid, "LOUV1 halfway"))
        if t_open is not None:
            raw_events.append((t_open, f"LOUV1 open {hi:.0f}°"))

    if "fold_angle_deg" in keys:
        hi = max(float(s["fold_angle_deg"]) for s in samples)
        t_mid = _nearest_to(hi / 2.0, "fold_angle_deg")
        t_full = _first_where(lambda s: float(s["fold_angle_deg"]) >= hi - 1e-6)
        raw_events.append((t_mid, "Fold halfway"))
        if t_full is not None:
            raw_events.append((t_full, f"Fold latch {hi:.0f}°"))

    drum_t = None
    if "drum_deg" in keys and float(samples[0]["drum_deg"]) > 0.0:
        drum_t = _first_where(lambda s: float(s["drum_deg"]) <= 0.0)

    deck_t = None
    if "deck_mps" in keys and float(samples[0]["deck_mps"]) > 0.0:
        deck_t = _first_where(lambda s: float(s["deck_mps"]) <= 0.0)

    if drum_t is not None and deck_t is not None and abs(drum_t - deck_t) < 1e-9:
        raw_events.append((drum_t, "Drum & deck stop"))
    else:
        if drum_t is not None:
            raw_events.append((drum_t, "Drum sealed 0°"))
        if deck_t is not None:
            raw_events.append((deck_t, "Deck stopped"))

    if "belt_mps" in keys and float(samples[0]["belt_mps"]) > 0.0:
        t = _first_where(lambda s: float(s["belt_mps"]) <= 0.0)
        if t is not None:
            raw_events.append((t, "Belt stopped"))

    if "pedal_n" in keys:
        peak = max(float(s["pedal_n"]) for s in samples)
        t_peak = _first_where(lambda s: float(s["pedal_n"]) >= peak - 1e-6)
        if t_peak is not None:
            raw_events.append((t_peak, f"{peak:.0f} N full load"))
            t_hold = _nearest_to((t_peak + end) / 2.0, x_key)
            if t_peak < t_hold < end:
                raw_events.append((t_hold, "Hold check"))

    if "eddy_temp_c" in keys:
        t_mid = _nearest_to((start + end) / 2.0, x_key)
        raw_events.append((t_mid, f"{round(t_mid / 60.0):.0f} min spin"))

    if not raw_events:
        t_mid = _nearest_to((start + end) / 2.0, x_key)
        raw_events.append((t_mid, "Mid-hold check"))

    raw_events.sort(key=lambda item: item[0])
    events: dict[str, float] = {}
    prev_t = fault_onset if fault_onset > start else start
    for t, label in raw_events:
        if not (prev_t < t < end):
            raise SchemaValidationError(
                f"{sid}: event {label!r} at {t} outside monotonic bounds ({prev_t}, {end})"
            )
        events[label] = t
        prev_t = t
    return events


def _svg_polyline_points(
    samples: list[dict[str, Any]],
    xk: str,
    xmax: float,
    yk: str,
    ymin: float,
    ymax: float,
    gx0: float,
    gy0: float,
    gw: float,
    gh: float,
    *,
    step: bool,
) -> list[str]:
    pts: list[str] = []
    prev_sy: float | None = None
    for s in samples:
        xv = float(s[xk])
        yv = float(s[yk])
        sx = gx0 + (xv / xmax) * gw
        sy = gy0 + gh * (1.0 - max(0.0, min(1.0, (yv - ymin) / (ymax - ymin))))
        if step and prev_sy is not None and abs(sy - prev_sy) > 1e-6:
            pts.append(f"{sx:.1f},{prev_sy:.1f}")
        pts.append(f"{sx:.1f},{sy:.1f}")
        prev_sy = sy
    return pts


class TimingPanel(NamedTuple):
    scenario_id: str
    title: str
    note: str
    axis: str
    x_key: str
    x_max: float
    y_key: str
    y_min: float
    y_max: float
    color: str
    limit: tuple[float, str] | None = None
    mark_events: bool = False  # For the restart runs, which hinge on when each input changes.


def _render_timing_grid(
    report: dict[str, Any], path_key: str, title: str, accent: str, footer: str, panels: list[TimingPanel]
) -> str:
    """Draw the panels two to a row."""
    W, H = 1320, 156 + 292 * math.ceil(len(panels) / 2)
    by_id = {s["scenario_id"]: s for s in report["scenarios"]}
    res_meta = residential_console_meta()
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        f'<rect width="{W}" height="{H}" fill="#0b111b"/>',
        f'<rect x="16" y="14" width="{W - 32}" height="60" rx="10" fill="#131c2c" stroke="#334155" stroke-width="1.4"/>',
        f'<text x="32" y="39" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="17" font-weight="700">{html.escape(title)}</text>',
        f'<text x="32" y="60" fill="{accent}" font-family="ui-monospace,monospace" font-size="11">All {report["passed_count"]}/{report["scenario_count"]} HIL scenarios SIMULATED PASS | Simulation model only (hardware_status=unmeasured, physical_operation_authorized=false)</text>',
    ]
    for n, p in enumerate(panels):
        px, py, pw, ph = 24 + 646 * (n % 2), 92 + 292 * (n // 2), 626, 272
        svg.append(
            f'<rect data-role="hil-panel" data-id="{p.scenario_id}" x="{px}" y="{py}" width="{pw}" height="{ph}" rx="8" fill="#111927" stroke="#334155" stroke-width="1.3"/>'
        )
        svg.append(
            f'<text x="{px + 14}" y="{py + 24}" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="12.5" font-weight="700">{html.escape(p.title)}</text>'
        )
        svg.append(
            f'<text x="{px + 14}" y="{py + 42}" fill="{p.color}" font-family="ui-monospace,monospace" font-size="10">{html.escape(p.note)}</text>'
        )

        # Plot area inside panel
        gx0, gy0 = px + 56.0, py + 58.0
        gw, gh = pw - 78.0, ph - 98.0
        svg.append(f'<rect x="{gx0:.1f}" y="{gy0:.1f}" width="{gw:.1f}" height="{gh:.1f}" fill="#0a0f18" stroke="#243044" stroke-width="1"/>')
        for frac in (0.25, 0.5, 0.75):
            ly = gy0 + gh * frac
            svg.append(f'<line x1="{gx0:.1f}" y1="{ly:.1f}" x2="{gx0 + gw:.1f}" y2="{ly:.1f}" stroke="#1e293b" stroke-dasharray="3 3" stroke-width="0.8"/>')
        if p.limit:
            value, label = p.limit
            limit_y = gy0 + gh * (1.0 - (value - p.y_min) / (p.y_max - p.y_min))
            svg.append(f'<line x1="{gx0:.1f}" y1="{limit_y:.1f}" x2="{gx0 + gw:.1f}" y2="{limit_y:.1f}" stroke="#fbbf24" stroke-dasharray="5 3" stroke-width="1.2"/>')
            svg.append(f'<text x="{gx0 + gw - 6:.1f}" y="{limit_y - 4:.1f}" text-anchor="end" fill="#fbbf24" font-family="ui-monospace,monospace" font-size="9">{html.escape(label)}</text>')

        samples = by_id[p.scenario_id]["trace_samples"]
        if samples[-1][p.x_key] > p.x_max:
            raise ValueError(f"{p.scenario_id} runs past the {p.x_max:g} that its graph shows")
        pts = _svg_polyline_points(
            samples, p.x_key, p.x_max, p.y_key, p.y_min, p.y_max, gx0, gy0, gw, gh,
            step=(p.y_key in residential_step_keys(samples)),
        )
        if pts:
            svg.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{p.color}" stroke-width="2.4"/>')

        if p.mark_events:
            onset = float(res_meta[p.scenario_id]["fault_onset_x"])
            for k, (label, t) in enumerate(residential_playback_markers(p.scenario_id, p.x_key, onset, samples).items()):
                ex = gx0 + gw * t / p.x_max
                left = ex > gx0 + gw * 0.85
                # Each line starts at its own label, so it cannot cross an earlier one.
                svg.append(f'<path d="M {ex:.1f} {gy0 + 18 * k:.1f} V {gy0 + gh:.1f}" stroke="#fbbf24" stroke-dasharray="3 4" stroke-width="1"/>')
                svg.append(
                    f'<text x="{ex + (-5 if left else 5):.1f}" y="{gy0 + 12 + 18 * k:.1f}" text-anchor="{"end" if left else "start"}" '
                    f'fill="#fde68a" font-family="ui-monospace,monospace" font-size="10">{html.escape(label)}</text>'
                )

        svg.append(f'<text x="{gx0:.1f}" y="{gy0 + gh + 16:.1f}" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="9.5">0</text>')
        svg.append(f'<text x="{gx0 + gw:.1f}" y="{gy0 + gh + 16:.1f}" text-anchor="end" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="9.5">{p.x_max:g} {p.x_key.removeprefix("t_")}</text>')
        svg.append(f'<text x="{gx0 + gw / 2:.1f}" y="{gy0 + gh + 16:.1f}" text-anchor="middle" fill="#cbd5e1" font-family="ui-monospace,monospace" font-size="9.5">{html.escape(p.axis)}</text>')

    svg.append(f'<rect x="16" y="{H - 68}" width="{W - 32}" height="52" rx="8" fill="#131c2c" stroke="#334155" stroke-width="1.2"/>')
    svg.append(f'<text x="32" y="{H - 46}" fill="#cbd5e1" font-family="ui-monospace,monospace" font-size="10.5">{html.escape(footer)}</text>')
    svg.append(f'<text x="32" y="{H - 26}" fill="#fde68a" font-family="ui-monospace,monospace" font-size="10">STATUS BOUNDARY: simulation_only=true | physical_operation_authorized=false | manufacturing_release=false | veterinary_or_animal_tested=false | hardware_status=unmeasured</text>')
    svg.append("</svg>\n")
    xml_text = "\n".join(svg)
    ET.fromstring(xml_text)
    validate_no_host_paths(xml_text, report[path_key])
    validate_no_currency(xml_text, report[path_key])
    return xml_text


def render_hil_timing_svg(report: dict[str, Any]) -> str:
    """Render the ten D02 waveforms, HIL-01, 02, 04, 06, 25, 26, 28, 29, 31 and 32."""
    m = {s["scenario_id"]: s["measured_sim_metrics"] for s in report["scenarios"]}
    volts = "DOM-ACT Voltage (0-24 V)"
    return _render_timing_grid(
        report, "timing_svg_path",
        "D02 Deterministic 1 ms Safety-Interlock & Fault-Injection Waveforms (HIL-01, 02, 04, 06, 25, 26, 28, 29, 31, 32)", "#94a3b8",
        "Deterministic 1 ms discrete-time Python stdlib model (src/dog_machines/safety_hil.py) | Includes redundant KCMD1/KCMD2 single-weld, paired-status & EDM fault runs.",
        [
            TimingPanel("HIL-01", "HIL-01: Frozen MCU Wash + 5 kg Dog Entry (t=20 ms)", f"OCC1 trip -> {float(m['HIL-01']['sto_drop_time_ms']):.0f} ms KSAFE1 drop (<= 25 ms spec)", volts, "t_ms", 80.0, "dom_act_v", 0.0, 26.0, "#38bdf8"),
            TimingPanel("HIL-02", "HIL-02: PAW1 E-Stop During 0.45 m/s Wash Index", f"8.0 Nm SPR_BRK stop: {m['HIL-02']['sto_stopping_distance_mm']} mm (<= 50 mm cap)", "Belt Speed (0-0.50 m/s)", "t_ms", 150.0, "belt_mps", 0.0, 0.52, "#22c55e"),
            TimingPanel("HIL-04", "HIL-04: Shorted Heater + Frozen Thermistor (TFUSE1)", f"TFUSE1 snaps open at {m['HIL-04']['thermal_cutoff_trip_c']} C (<= 40 C limit)", "Heater Block Temp (20-45 C)", "t_s", 8.0, "temp_c", 20.0, 45.0, "#ef4444", limit=(40.0, "40.0 C TFUSE1 Limit")),
            TimingPanel("HIL-06", "HIL-06: Welded OCC1 Ch1 Cross-Fault Lockout", "t=20 ms mismatch latches 0 V; stays locked at t=60 ms exit", volts, "t_ms", 100.0, "dom_act_v", 0.0, 26.0, "#f59e0b"),
            TimingPanel("HIL-25", "HIL-25: E-Stop Released and Reset, Wash Command Stuck On", "Stays at 0 V through release and reset; recovers once the command goes off", volts, "t_ms", 2800.0, "dom_act_v", 0.0, 26.0, "#38bdf8", mark_events=True),
            TimingPanel("HIL-26", "HIL-26: Walk Key Pulled at 1.8 m/s, Belt Command Stuck On", f"Stops in {m['HIL-26']['walk_key_stopping_distance_mm']} mm and does not restart", "Belt Speed (0-2.0 m/s)", "t_ms", 1800.0, "belt_mps", 0.0, 2.0, "#22c55e", mark_events=True),
            TimingPanel("HIL-28", "HIL-28: Welded KCMD1 NC on E-Stop Reset, Wash Stuck On", "Series KCMD2 holds DOM-ACT at 0 V through reset until command goes off", volts, "t_ms", 2800.0, "dom_act_v", 0.0, 26.0, "#38bdf8", mark_events=True),
            TimingPanel("HIL-29", "HIL-29: Welded KCMD1 NC on Walk Key Pull, Belt Stuck On", f"Stops in {m['HIL-29']['walk_key_stopping_distance_mm']} mm; series KCMD2 blocks restart", "Belt Speed (0-2.0 m/s)", "t_ms", 1800.0, "belt_mps", 0.0, 2.0, "#22c55e", mark_events=True),
            TimingPanel("HIL-31", "HIL-31: Shorted KSAFE1 NC Status Wire (50 ms Latch)", f"Short @ 20 ms -> LED1 latches in {float(m['HIL-31']['fault_latch_elapsed_ms']):.0f} ms; wash stays 0 W", "Fault Timer (0-75 ms)", "t_ms", 200.0, "fault_timer_ms", 0.0, 75.0, "#f59e0b", limit=(float(SKEW_MS), f"{SKEW_MS} ms SKEW_MS"), mark_events=True),
            TimingPanel("HIL-32", "HIL-32: Welded KCMD1 NC Detected via 33-34 NO EDM", f"KCMD2 EDM +{float(m['HIL-32']['kcmd2_edm_close_ms']):.0f} ms; welded KCMD1 latches LED1 & cuts load @ +{float(m['HIL-32']['edm_latch_elapsed_ms']):.0f} ms", "Commanded Load Power (0-90 W)", "t_ms", 200.0, "actuator_w", 0.0, 90.0, "#38bdf8", mark_events=True),
        ],
    )


def render_d03_hil_timing_svg(report: dict[str, Any]) -> str:
    """Render the four D03 waveforms, HIL-09, 10, 11 and 27."""
    m = {s["scenario_id"]: s["measured_sim_metrics"] for s in report["scenarios"]}
    volts = "DOM-ACT Voltage (0-24 V)"
    return _render_timing_grid(
        report, "d03_timing_svg_path",
        "D03 Wall-Mount Fold-Away 1 ms Safety HIL Waveforms (HIL-09, 10, 11, 27)", "#6ee7b7",
        "D03 Wall-Mount Fold-Away 1 ms discrete-time Python stdlib model (src/dog_machines/safety_hil.py) | FMEA-D03-01, 04, 05 & 07.",
        [
            TimingPanel("HIL-09", "HIL-09: OCC1 5 kg Entry (t=20 ms)", f"OCC1 -> {float(m['HIL-09']['sto_drop_time_ms']):.0f} ms KSAFE1 drop (<= 25 ms)", volts, "t_ms", 80.0, "dom_act_v", 0.0, 26.0, "#38bdf8"),
            TimingPanel("HIL-10", "HIL-10: STOW1 + STRUT1 Full 88 deg Lift", f"STOW1 {float(m['HIL-10']['sto_drop_time_ms']):.0f} ms | Peak {float(m['HIL-10']['peak_fold_rate_deg_s']):.1f} deg/s", "Fold Rate (deg/s)", "t_s", 12.0, "fold_rate_deg_s", 0.0, 50.0, "#22c55e", limit=(45.0, "45 deg/s Limit")),
            TimingPanel("HIL-11", "HIL-11: Mist Heater TFUSE1 Cutoff", f"TFUSE1 trips @ {float(m['HIL-11']['thermal_cutoff_trip_c']):.2f} C (<= 40 C)", "Heater Temp (20-45 C)", "t_s", 8.0, "temp_c", 20.0, 45.0, "#ef4444", limit=(40.0, "40.0 C TFUSE1 Limit")),
            TimingPanel("HIL-27", "HIL-27: E-Stop Released, Then Reset With the Mist Command Stuck On", "KEST1 holds 0 V until the reset; series KCMD1/KCMD2 hold it until command off", volts, "t_ms", 2800.0, "dom_act_v", 0.0, 26.0, "#38bdf8", mark_events=True),
        ],
    )


def render_d01_hil_timing_svg(report: dict[str, Any]) -> str:
    """Render 3-panel non-overlapping vector waveform SVG for D01 (HIL-12, HIL-13, HIL-14)."""
    W, H = 1320, 460
    by_id = {s["scenario_id"]: s for s in report["scenarios"]}
    m12 = by_id["HIL-12"]["measured_sim_metrics"]
    m13 = by_id["HIL-13"]["measured_sim_metrics"]
    m14 = by_id["HIL-14"]["measured_sim_metrics"]

    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        f'<rect width="{W}" height="{H}" fill="#0b111b"/>',
        f'<rect x="16" y="14" width="{W - 32}" height="60" rx="10" fill="#131c2c" stroke="#334155" stroke-width="1.4"/>',
        '<text x="32" y="39" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="17" font-weight="700">D01 Rear Potty-Dock Slat-Mill 1 ms Safety HIL Waveforms (HIL-12 OCC1, HIL-13 SPR_BRK, HIL-14 TFUSE1)</text>',
        f'<text x="32" y="60" fill="#c4b5fd" font-family="ui-monospace,monospace" font-size="11">All {report["passed_count"]}/{report["scenario_count"]} HIL scenarios SIMULATED PASS | Simulation model only (hardware_status=unmeasured, physical_operation_authorized=false)</text>',
    ]

    panels = [
        ("HIL-12", 24, 92, 408, 286, "HIL-12: OCC1 5 kg Entry (t=20 ms)", "DOM-ACT (0-24 V)", "t_ms", 80.0, "dom_act_v", 0.0, 26.0, "#38bdf8", f"OCC1 -> {float(m12['sto_drop_time_ms']):.0f} ms drop (<= 25 ms)"),
        ("HIL-13", 456, 92, 408, 286, "HIL-13: AC Loss Spring Drum Snapback", "Drum Angle (0-90 deg)", "t_ms", 500.0, "drum_deg", 0.0, 95.0, "#a78bfa", f"SPR_BRK seals {float(m13['drum_return_time_s']):.3f} s | Mag {float(m13['mag_brake_coast_stop_s']):.3f} s"),
        ("HIL-14", 888, 92, 408, 286, "HIL-14: Rinse Heater TFUSE1 Cutoff", "Heater Temp (20-45 C)", "t_s", 8.0, "temp_c", 20.0, 45.0, "#ef4444", f"TFUSE1 trips @ {float(m14['thermal_cutoff_trip_c']):.2f} C (<= 40 C)"),
    ]

    for sid, px, py, pw, ph, title, ylabel, xk, xmax, yk, ymin, ymax, col, note in panels:
        svg.append(
            f'<rect data-role="hil-panel" data-id="{sid}" x="{px}" y="{py}" width="{pw}" height="{ph}" rx="8" fill="#111927" stroke="#334155" stroke-width="1.3"/>'
        )
        svg.append(
            f'<text x="{px + 12}" y="{py + 24}" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="12" font-weight="700">{html.escape(title)}</text>'
        )
        svg.append(
            f'<text x="{px + 12}" y="{py + 42}" fill="{col}" font-family="ui-monospace,monospace" font-size="9.5">{html.escape(note)}</text>'
        )

        gx0, gy0 = px + 44.0, py + 58.0
        gw, gh = pw - 62.0, ph - 98.0
        svg.append(f'<rect x="{gx0:.1f}" y="{gy0:.1f}" width="{gw:.1f}" height="{gh:.1f}" fill="#0a0f18" stroke="#243044" stroke-width="1"/>')
        for frac in (0.25, 0.5, 0.75):
            ly = gy0 + gh * frac
            svg.append(f'<line x1="{gx0:.1f}" y1="{ly:.1f}" x2="{gx0 + gw:.1f}" y2="{ly:.1f}" stroke="#1e293b" stroke-dasharray="3 3" stroke-width="0.8"/>')

        if sid == "HIL-14":
            y40 = gy0 + gh * (1.0 - (40.0 - ymin) / (ymax - ymin))
            svg.append(f'<line x1="{gx0:.1f}" y1="{y40:.1f}" x2="{gx0 + gw:.1f}" y2="{y40:.1f}" stroke="#fbbf24" stroke-dasharray="5 3" stroke-width="1.2"/>')
            svg.append(f'<text x="{gx0 + gw - 4:.1f}" y="{y40 - 4:.1f}" text-anchor="end" fill="#fbbf24" font-family="ui-monospace,monospace" font-size="8.5">40.0 C TFUSE1</text>')

        samples = by_id[sid]["trace_samples"]
        pts = _svg_polyline_points(
            samples, xk, xmax, yk, ymin, ymax, gx0, gy0, gw, gh,
            step=(yk in residential_step_keys(samples)),
        )
        if pts:
            svg.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{col}" stroke-width="2.4"/>')

        svg.append(f'<text x="{gx0:.1f}" y="{gy0 + gh + 16:.1f}" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="9">0</text>')
        unit_x = "s" if xk == "t_s" else "ms"
        svg.append(f'<text x="{gx0 + gw:.1f}" y="{gy0 + gh + 16:.1f}" text-anchor="end" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="9">{xmax:g} {unit_x}</text>')
        svg.append(f'<text x="{gx0 + gw / 2:.1f}" y="{gy0 + gh + 16:.1f}" text-anchor="middle" fill="#cbd5e1" font-family="ui-monospace,monospace" font-size="9">{html.escape(ylabel)}</text>')

    svg.append(f'<rect x="16" y="392" width="{W - 32}" height="52" rx="8" fill="#131c2c" stroke="#334155" stroke-width="1.2"/>')
    svg.append('<text x="32" y="414" fill="#cbd5e1" font-family="ui-monospace,monospace" font-size="10.5">D01 Rear Potty-Dock Slat-Mill 1 ms discrete-time Python stdlib model (src/dog_machines/safety_hil.py) | FMEA-D01-01, FMEA-D01-03 &amp; FMEA-D01-04.</text>')
    svg.append('<text x="32" y="434" fill="#fde68a" font-family="ui-monospace,monospace" font-size="10">STATUS BOUNDARY: simulation_only=true | physical_operation_authorized=false | manufacturing_release=false | veterinary_or_animal_tested=false | hardware_status=unmeasured</text>')
    svg.append("</svg>\n")
    xml_text = "\n".join(svg)
    ET.fromstring(xml_text)
    validate_no_host_paths(xml_text, report["d01_timing_svg_path"])
    validate_no_currency(xml_text, report["d01_timing_svg_path"])
    return xml_text


def render_d04_hil_timing_svg(report: dict[str, Any]) -> str:
    """Render 3-panel non-overlapping vector waveform SVG for D04 (HIL-15, HIL-16, HIL-17)."""
    W, H = 1320, 460
    by_id = {s["scenario_id"]: s for s in report["scenarios"]}
    m15 = by_id["HIL-15"]["measured_sim_metrics"]
    m16 = by_id["HIL-16"]["measured_sim_metrics"]
    m17 = by_id["HIL-17"]["measured_sim_metrics"]

    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        f'<rect width="{W}" height="{H}" fill="#0b111b"/>',
        f'<rect x="16" y="14" width="{W - 32}" height="60" rx="10" fill="#131c2c" stroke="#334155" stroke-width="1.4"/>',
        '<text x="32" y="39" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="17" font-weight="700">D04 Enclosed Carbon-Pod Booth 1 ms Safety HIL Waveforms (HIL-15 OCC1, HIL-16 LOUV1/Stack, HIL-17 TFUSE1)</text>',
        f'<text x="32" y="60" fill="#f9a8d4" font-family="ui-monospace,monospace" font-size="11">All {report["passed_count"]}/{report["scenario_count"]} HIL scenarios SIMULATED PASS | Tier B Booth (hardware_status=unmeasured, physical_operation_authorized=false)</text>',
    ]

    panels = [
        ("HIL-15", 24, 92, 408, 286, "HIL-15: OCC1 5 kg Entry (t=20 ms)", "DOM-ACT (0-24 V)", "t_ms", 80.0, "dom_act_v", 0.0, 26.0, "#38bdf8", f"OCC1 -> {float(m15['sto_drop_time_ms']):.0f} ms drop (<= 25 ms)"),
        ("HIL-16", 456, 92, 408, 286, "HIL-16: AC/Fan Loss LOUV1 &amp; Stack CO2", "LOUV1 (0-95 deg) &amp; CO2 (0-320 ppm)", "t_s", 60.0, "co2_rise_ppm", 0.0, 320.0, "#e879f9", f"LOUV1 {float(m16['louver_open_time_s']):.3f} s | CO2 {float(m16['peak_co2_rise_ppm']):.1f} ppm (<250)"),
        ("HIL-17", 888, 92, 408, 286, "HIL-17: Wall/Grate Heater TFUSE1 Cutoff", "Heater Temp (20-45 C)", "t_s", 8.0, "temp_c", 20.0, 45.0, "#ef4444", f"TFUSE1 trips @ {float(m17['thermal_cutoff_trip_c']):.2f} C (<= 40 C)"),
    ]

    for sid, px, py, pw, ph, title, ylabel, xk, xmax, yk, ymin, ymax, col, note in panels:
        svg.append(
            f'<rect data-role="hil-panel" data-id="{sid}" x="{px}" y="{py}" width="{pw}" height="{ph}" rx="8" fill="#111927" stroke="#334155" stroke-width="1.3"/>'
        )
        svg.append(
            f'<text x="{px + 12}" y="{py + 24}" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="12" font-weight="700">{title}</text>'
        )
        svg.append(
            f'<text x="{px + 12}" y="{py + 42}" fill="{col}" font-family="ui-monospace,monospace" font-size="9.5">{html.escape(note)}</text>'
        )

        gx0, gy0 = px + 44.0, py + 58.0
        gw, gh = pw - 62.0, ph - 98.0
        svg.append(f'<rect x="{gx0:.1f}" y="{gy0:.1f}" width="{gw:.1f}" height="{gh:.1f}" fill="#0a0f18" stroke="#243044" stroke-width="1"/>')
        for frac in (0.25, 0.5, 0.75):
            ly = gy0 + gh * frac
            svg.append(f'<line x1="{gx0:.1f}" y1="{ly:.1f}" x2="{gx0 + gw:.1f}" y2="{ly:.1f}" stroke="#1e293b" stroke-dasharray="3 3" stroke-width="0.8"/>')

        if sid == "HIL-16":
            y85 = gy0 + gh * (1.0 - 85.0 / 95.0)
            svg.append(f'<line x1="{gx0:.1f}" y1="{y85:.1f}" x2="{gx0 + gw:.1f}" y2="{y85:.1f}" stroke="#22c55e" stroke-dasharray="5 3" stroke-width="1.1"/>')
            svg.append(f'<text x="{gx0 + gw - 4:.1f}" y="{y85 - 4:.1f}" text-anchor="end" fill="#22c55e" font-family="ui-monospace,monospace" font-size="8.5">85 deg Open (LOUV1)</text>')
            y250 = gy0 + gh * (1.0 - (250.0 - ymin) / (ymax - ymin))
            svg.append(f'<line x1="{gx0:.1f}" y1="{y250:.1f}" x2="{gx0 + gw:.1f}" y2="{y250:.1f}" stroke="#fbbf24" stroke-dasharray="5 3" stroke-width="1.2"/>')
            svg.append(f'<text x="{gx0 + gw - 4:.1f}" y="{y250 + 12:.1f}" text-anchor="end" fill="#fbbf24" font-family="ui-monospace,monospace" font-size="8.5">250 ppm CO2 Limit</text>')
            lpts: list[str] = []
            for s in by_id[sid]["trace_samples"]:
                lx = gx0 + (float(s[xk]) / xmax) * gw
                ly = gy0 + gh * (1.0 - max(0.0, min(1.0, float(s["louver_deg"]) / 95.0)))
                lpts.append(f"{lx:.1f},{ly:.1f}")
            if lpts:
                svg.append(f'<polyline data-channel="louver_deg" points="{" ".join(lpts)}" fill="none" stroke="#22c55e" stroke-width="2.2"/>')
        elif sid == "HIL-17":
            y40 = gy0 + gh * (1.0 - (40.0 - ymin) / (ymax - ymin))
            svg.append(f'<line x1="{gx0:.1f}" y1="{y40:.1f}" x2="{gx0 + gw:.1f}" y2="{y40:.1f}" stroke="#fbbf24" stroke-dasharray="5 3" stroke-width="1.2"/>')
            svg.append(f'<text x="{gx0 + gw - 4:.1f}" y="{y40 - 4:.1f}" text-anchor="end" fill="#fbbf24" font-family="ui-monospace,monospace" font-size="8.5">40.0 C TFUSE1</text>')

        samples = by_id[sid]["trace_samples"]
        pts = _svg_polyline_points(
            samples, xk, xmax, yk, ymin, ymax, gx0, gy0, gw, gh,
            step=(yk in residential_step_keys(samples)),
        )
        if pts:
            svg.append(f'<polyline data-channel="{yk}" points="{" ".join(pts)}" fill="none" stroke="{col}" stroke-width="2.4"/>')

        svg.append(f'<text x="{gx0:.1f}" y="{gy0 + gh + 16:.1f}" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="9">0</text>')
        unit_x = "s" if xk == "t_s" else "ms"
        svg.append(f'<text x="{gx0 + gw:.1f}" y="{gy0 + gh + 16:.1f}" text-anchor="end" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="9">{xmax:g} {unit_x}</text>')
        svg.append(f'<text x="{gx0 + gw / 2:.1f}" y="{gy0 + gh + 16:.1f}" text-anchor="middle" fill="#cbd5e1" font-family="ui-monospace,monospace" font-size="9">{ylabel}</text>')

    svg.append(f'<rect x="16" y="392" width="{W - 32}" height="52" rx="8" fill="#131c2c" stroke="#334155" stroke-width="1.2"/>')
    svg.append('<text x="32" y="414" fill="#cbd5e1" font-family="ui-monospace,monospace" font-size="10.5">D04 Enclosed Carbon-Pod Booth 1 ms discrete-time Python stdlib model (src/dog_machines/safety_hil.py) | FMEA-D04-01, FMEA-D04-04 &amp; FMEA-D04-05.</text>')
    svg.append('<text x="32" y="434" fill="#fde68a" font-family="ui-monospace,monospace" font-size="10">STATUS BOUNDARY: simulation_only=true | physical_operation_authorized=false | manufacturing_release=false | veterinary_or_animal_tested=false | hardware_status=unmeasured</text>')
    svg.append("</svg>\n")
    xml_text = "\n".join(svg)
    ET.fromstring(xml_text)
    validate_no_host_paths(xml_text, report["d04_timing_svg_path"])
    validate_no_currency(xml_text, report["d04_timing_svg_path"])
    return xml_text


def render_d06_hil_timing_svg(report: dict[str, Any]) -> str:
    """Compare switched loads against their trip inputs or mechanical response."""
    by_id = {sc["scenario_id"]: sc for sc in report["scenarios"]}
    console_meta = d06_console_meta()
    height = 150 + 132 * len(console_meta)
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" '
        'font-family="system-ui,sans-serif">',
        f'<title>D06 commercial tunnel · {len(console_meta)} simulated interlock events</title>',
        f'<rect width="1200" height="{height}" fill="#0b111b"/>',
    ]

    def text(
        x: int, y: int, label: str, size: int = 14, color: str = "#e2e8f0", anchor: str = "", *, halo: bool = False
    ) -> None:
        end = f' text-anchor="{anchor}"' if anchor else ""
        stroke = ' stroke="#090f1a" stroke-width="4" paint-order="stroke"' if halo else ""
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}"{end}{stroke}>{html.escape(label)}</text>')

    text(36, 40, "D06   /   Commercial tunnel interlocks, SPR_BRK & control faults", 24)
    text(36, 68, "Red marker at 20 ms shows fault onset (cmd on HIL-33; cmd off w/ stuck BRK_OUT HIL-34; walk key HIL-36).", 15, "#aabdd4")
    text(917, 40, "SIMULATION ONLY   ·   1 ms ticks", 15, "#fbbf24")
    text(917, 68, "Hardware unmeasured", 14, "#aabdd4")
    for i, (sid, meta) in enumerate(console_meta.items()):
        y = 90 + 132 * i
        sc = by_id[sid]
        metrics = sc["measured_sim_metrics"]
        samples = sc["trace_samples"]
        duration = samples[-1]["t_ms"]
        svg.append(f'<rect data-role="hil-panel" data-id="{sid}" x="20" y="{y}" width="1160" '
                   'height="120" rx="8" fill="#131d2d" stroke="#28374b"/>')
        text(38, y + 29, f"{sid}   /   {meta['short_title']}", 16)
        svg.append(f'<rect x="296" y="{y+12}" width="592" height="80" fill="#090f1a"/>')
        for tick in range(5):
            x = 296 + 148 * tick
            svg.append(f'<path d="M{x} {y+12} v80" stroke="#26364c"/>')
            text(x - 4, y + 109, str(duration * tick // 4) + (" ms" if tick == 4 else ""), 11, "#aabdd4")
        fault_x = 296 + 592 * meta["fault_onset_x"] / duration
        svg.append(f'<path d="M{fault_x:.1f} {y+12} v80" stroke="#f87171" stroke-width="2"/>')
        svg.append(f'<path d="M{fault_x-5:.1f} {y+5} h10 l-5 8 Z" fill="#f87171"/>')
        for row, ch in enumerate(meta["trace_channels"]):
            key, col = ch["key"], ch["color_hex"]
            low, high = ch["min_val"], ch["max_val"]
            peak = max(s[key] for s in samples)
            trough = min(s[key] for s in samples)
            if not ch["unit"]:
                label = f'{ch["label"]}   0 / 1'
            elif samples[0][key] == samples[-1][key] and peak > samples[0][key]:
                label = f'{ch["label"]}   {samples[0][key]:g} → {peak:g} → {samples[-1][key]:g} {ch["unit"]}'
            elif samples[0][key] == samples[-1][key] and trough < samples[0][key]:
                label = f'{ch["label"]}   {samples[0][key]:g} → {trough:g} → {samples[-1][key]:g} {ch["unit"]}'
            else:
                label = f'{ch["label"]}   {samples[0][key]:g} → {samples[-1][key]:g} {ch["unit"]}'
            text(38, y + 60 + 26 * row, label, 14, col)
            points = []
            prev_y = None
            for sample in samples:
                sx = 296 + 592 * sample["t_ms"] / duration
                sy = y + 92 - 80 * (sample[key] - low) / (high - low)
                if ch["step"] and prev_y is not None and sy != prev_y:
                    points.append(f"{sx:.1f},{prev_y:.1f}")
                points.append(f"{sx:.1f},{sy:.1f}")
                prev_y = sy
            svg.append(f'<polyline data-channel="{key}" points="{" ".join(points)}" '
                       f'fill="none" stroke="{col}" stroke-width="2.5"/>')
            if ch.get("limit_label"):
                lim_y = y + 92 - 80 * (ch["limit_val"] - low) / (high - low)
                svg.append(f'<path d="M296 {lim_y:.1f} h592" stroke="#f59e0b" stroke-dasharray="5 4" stroke-width="1.2"/>')
                text(884, round(lim_y) - 4, str(ch["limit_label"]), 11, "#f59e0b", "end")
        marks = d06_diagram_marks(sid, metrics)
        mark_y0, mark_dy = (52, 16) if sid in ("HIL-35", "HIL-36") else (42, 17)
        for row, (tick, label, y_override) in enumerate(marks):
            x = 296 + 592 * tick / duration
            svg.append(f'<path d="M{x:.1f} {y+12} v80" stroke="#aabdd4" stroke-dasharray="3 4"/>')
            near_edge = tick > 0.85 * duration
            ly = y + (y_override if y_override is not None else mark_y0 + mark_dy * row)
            text(round(x) + (-5 if near_edge else 5), ly, label, 12, "#aabdd4", "end" if near_edge else "", halo=True)
        text(944, y + 33, sc["fmea_ref"], 13, "#aabdd4")
        (line1, sz1, col1), (line2, sz2, col2) = d06_diagram_summary(metrics)
        text(944, y + 62, line1, sz1, col1)
        text(944, y + 87, line2, sz2, col2)
    text(36, height - 28, "25 ms relay target; shutter (120 ms), SPR_BRK grip (31 ms), and 50 ms status/EDM skew are unmeasured assumptions. UV exposure not modeled.", 13, "#aabdd4")
    svg.append("</svg>\n")
    out = "\n".join(svg)
    ET.fromstring(out)
    validate_no_host_paths(out, report["d06_timing_svg_path"])
    validate_no_currency(out, report["d06_timing_svg_path"])
    return out


TIMING_DIAGRAMS = {
    "d01_timing_svg_path": render_d01_hil_timing_svg,
    "timing_svg_path": render_hil_timing_svg,
    "d03_timing_svg_path": render_d03_hil_timing_svg,
    "d04_timing_svg_path": render_d04_hil_timing_svg,
    "d06_timing_svg_path": render_d06_hil_timing_svg,
}


def render_hil_markdown(report: dict[str, Any]) -> str:
    by_id = {sc["scenario_id"]: sc for sc in report["scenarios"]}
    m34 = by_id["HIL-34"]["measured_sim_metrics"]
    d06_walk_cont_mm = belts.brake_stop_mm(belts.D06_WALK_MPS, belts.D06_BRAKE_MPS2, RELAY_DROP_MS + BRAKE_GRIP_MS)
    d06_wash_cont_mm = belts.brake_stop_mm(belts.D06_WASH_MPS, belts.D06_BRAKE_MPS2, RELAY_DROP_MS + BRAKE_GRIP_MS)
    lines = [
        "# Deterministic `1 ms` Safety-State & Fault-Injection HIL Verification (`D01`–`D06`)",
        "",
        "> **Honest Status Boundary:** Personal hobby concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, `bench_measurements: []`). These results prove deterministic software-simulated interlock behavior only and **never** replace unmanned physical `CTP-01`–`CTP-06` bench qualification.",
        "",
        f"- **Tick Resolution:** `{report['tick_resolution_ms']} ms` (`1 s` lumped thermal/stack cadence on `HIL-08` `20 min` copper eddy-disc & `HIL-16` `60 s` stack runs) · **Scenarios:** **`{report['passed_count']}/{report['scenario_count']}`** (`{report['overall_simulation_verdict']}`)",
        "- **Ledger:** [`machines/safety-hil-report.json`](../machines/safety-hil-report.json)",
        "",
        "![D01 Rear Potty-Dock Slat-Mill 1 ms HIL Timing Waveforms](manuals/d01_hil_timing_diagram.svg)",
        "",
        "![D02 Deterministic 1 ms HIL Timing Waveforms](manuals/d02_hil_timing_diagram.svg)",
        "",
        "![D03 Wall-Mount Fold-Away 1 ms HIL Timing Waveforms](manuals/d03_hil_timing_diagram.svg)",
        "",
        "![D04 Enclosed Carbon-Pod Booth 1 ms HIL Timing Waveforms](manuals/d04_hil_timing_diagram.svg)",
        "",
        "![D06 commercial tunnel interlocks and shutter travel](manuals/d06_hil_timing_diagram.svg)",
        "",
        "## Reading the commercial tunnel traces",
        "",
        "D06 runs `HIL-18`–`HIL-24` and `HIL-30` start with an energized load and change a single input at `20 ms`; "
        "`HIL-33` starts idle with `KCMD1` NC welded shut and commands `CONV_M` at `20 ms` to exercise runtime EDM; "
        "`HIL-34` turns `CONV_M` off at `20 ms` with `CONV_M:BRK_OUT` stuck closed and trips `PULL1` at `40 ms`; "
        "`HIL-35` shorts `KSAFE1:52` NC status to `+24 V` ahead of a queued wash; and `HIL-36` inserts `WKEY1` with `DIAL1` already turned up. "
        "The [D06 netlist](../machines/d06/safety-wiring.json) supplies the `25 ms` relay target "
        "and the `40 °C` thermal limit. The following parameters are simulation assumptions.",
        "",
        "- The model uses an isolated `48 V` conveyor drive (`CONV_M`) and a `24 V` wash, brake (`SPR_BRK`), and control supply. "
        f"A pad, curtain or pull cord starts a `{RELAY_DROP_MS} ms` relay delay. The relay stays open after a "
        "`40 ms` pull or curtain pulse ends. Only mains loss cuts the separate fan rail.",
        "- `HIL-23`, `HIL-24` and `HIL-30` try to restart the conveyor while its command is stuck on. `HIL-23` resets a "
        "pull cord. `HIL-24` pulls the walk key, waits for the dog to leave, presses reset and puts the key back. "
        "`HIL-30` repeats `HIL-23` with `KCMD1` NC welded shut to verify `KCMD2` in series still holds `KWALK1` open even when `MCU1` is frozen.",
        f"- `HIL-33` monitors the forcibly-guided NO EDM contacts (`KCMD1:33-34`, `KCMD2:33-34`) with an assumed `{KCMD_SWITCH_MS} ms` relay switch time. "
        f"When `CONV_M` is commanded at `20 ms` with `KCMD1` NC welded shut, healthy `KCMD2:33-34` closes at `30 ms` while `KCMD1:33-34` stays mechanically open; "
        f"`MCU1` latches an EDM fault and `LED1` at `{SKEW_MS} ms` (`t=70 ms`), cuts `CONV_M` to `0 V`, and blocks a retry at `140 ms`.",
        f"- `HIL-34` tests the `{belts.D06_BRAKE_NM:.1f} N·m` `24 V` `SPR_BRK` conveyor brake (`{belts.D06_BELT_KG:.2f} kg` belt+rollers, `{belts.D06_BRAKE_MPS2:.3f} m/s²`, assumed `{BRAKE_GRIP_MS} ms` grip delay) with `CONV_M:BRK_OUT` stuck closed (`FMEA-D06-10`): "
        f"MCU1 turns `CONV_M` off at `20 ms` (healthy control drops `SPR_BRK` to `0 V` at `20 ms`, whereas stuck `BRK_OUT` holds `24 V`); `PULL1` at `{D06_CASES['HIL-34'].marks[0][0]} ms` opens dedicated `KEST1`/`KWALK1` contacts in `{RELAY_DROP_MS} ms`, stopping from `{belts.D06_WALK_MPS:g} m/s` in `{m34['trot_stopping_distance_mm']:.2f} mm <= {belts.D06_WALK_STOP_LIMIT_MM:g} mm` (`1 ms` sim; `~{d06_walk_cont_mm:.1f} mm` continuous) and from `{belts.D06_WASH_MPS:g} m/s` wash speed in `{m34['wash_index_stopping_distance_mm']:.2f} mm <= {belts.D06_WASH_STOP_LIMIT_MM:g} mm` (`~{d06_wash_cont_mm:.1f} mm` continuous).",
        f"- `HIL-35` runs the D06 `wash_controller.step()` rules on `D06PlantSim` and shorts `KSAFE1:52` NC status to `+24 V` at `20 ms` (clearing at `120 ms`); `MCU1` latches `LED1` in `{SKEW_MS} ms` and holds `MAC_P`/`UVC_H` at `0 V` (vs `24 V` in a sound-wire control).",
        "- `HIL-36` inserts `WKEY1` at `20 ms` while `DIAL1` reads `3.4 V` (`75%`); `MCU1` holds `CONV_M` at `0 V` until `DIAL1` returns to `0.5 V` (`0%`) at `80 ms` and turns up again at `120 ms`.",
        "- The heater short drives a linear `5 °C/s` rise from `36 °C` to a modeled `39.6 °C` fuse trip. "
        "Temperature is held after the trip. The model omits residual heat and water flow.",
        "- The spring shutter travels linearly for `120 ms` after hood power drops. "
        "The closure time includes any relay delay. No shutter deadline is specified in the netlist.",
        "",
        "CTP links identify related components. These traces cover electrical isolation, modeled brake deceleration, and illustrative "
        "travel only. They cannot establish UV shielding or exposure, physical brake grip timing, "
        "pinch clearance, water ingress protection or physical qualification.",
        "",
        "## When a relay closes again",
        "",
        "Every machine uses the same [relay model](../src/dog_machines/safety_relay.py). The first open input commits "
        f"the relay to drop after `{RELAY_DROP_MS} ms`, so a contact bounce cannot postpone or cancel it. The wiring document lists "
        "[what opens and closes each relay](SAFETY_SCHEMATICS_AND_SUB_BOMS.md#3-what-opens-and-closes-each-relay). "
        "A relay that feeds a load stays open while any actuator command is on.",
        "",
        "- **KEST1** closes only as RST1 is let go. A button that is held down or shorted resets nothing.",
        f"- **KSAFE1** on D01–D04 closes by itself once every input has stayed healthy for `{RESTART_DWELL_MS} ms` "
        "with the commands off. Any open input starts the count again. A welded OCC1 contact latches it open until the run ends.",
        "- **KWALK1** closes without a hold when the walk key is in and the commands are off.",
        "",
        "The hold is an assumption. A dog that hops `0.30 m` is off the pad for `2 × √(2h / g) = 0.49 s`, "
        "and the hold allows twice that. `CTP-01` asks for it to be timed on a bench.",
        "",
        "The [timing sweep](../src/dog_machines/hil_sweep.py) runs `3,082` cases each on D01 and D04, `3,150` on D02 and `5,688` on D03. "
        "It works out the expected state of every relay from the scheduled inputs alone.",
        "",
        "| Cases | IDs | Covers |",
        "|---|---|---|",
        "| `overlap` | `1`–`2610` | Weld, early bounce, second interlock and mains loss in combination (Wave 21) |",
        "| `late_bounce` | `2611`–`2830` | One bounce of `1`, `2`, `14` or `25 ms`, starting `3 ms` or more into the visit |",
        "| `chatter` | `2831`–`2950` | Bounces that repeat until the dog leaves |",
        "| `recovery` | `2951`–`2986` | The full hold with every command stuck on, plus a new visit, interlock trip or mains loss during it |",
        "| `restart` | `2987`–`3031` | The same runs with the commands off, then commands that stop or return as the hold ends |",
        "| `reset` | `3032`–`3066` | An E-stop release with RST1 let go early, on time, late or never |",
        "| `walk` | `3067`–`3122` | D02 only. The walk key is pulled, bounces or goes back in around a dog on the belt |",
        "| `estop` | `3067`–`5664` | D03 only. Every earlier interlock trip on the E-stop, then the E-stop and the fold switch together |",
        "| `kcmd_weld` | `3067`–`3082` | D01 and D04. Single welded `KCMD1` or `KCMD2` NC contact during dwell, E-stop reset, mains loss and `OCC1` weld |",
        "| `kcmd_weld` | `3123`–`3150` | D02 only. Single welded `KCMD1` or `KCMD2` NC contact across dwell, E-stop reset, mains loss, `OCC1` weld and walk-key trips |",
        "| `kcmd_weld` | `5665`–`5688` | D03 only. Single welded `KCMD1` or `KCMD2` NC contact across dwell, fold/E-stop reset, mains loss and `OCC1` weld |",
        "",
        "In the first six groups the interlock on D03 is its fold switch, as it was before the E-stop was added.",
        "",
        "## What starts a wash",
        "",
        "On D01–D04 and D06, only a visit that ends by itself starts a wash (on D06, after an operator inspects the clear tunnel and presses `RST1`, and only once `KSAFE1` or `KWALK1` has closed since `KEST1` closed so pauses between `RST1` presses never count as a visit). A reset, a power cut, a lowered deck, a repaired blower, "
        "or a broken or `+24 V`-shorted status or EDM wire starts nothing. "
        "[The wash rules](../src/dog_machines/wash_controller.py) read every relay (`KEST1`, `KSAFE1`, `KWALK1`) and D03's fold switch (`STOW1`) "
        f"as a complementary NO/NC pair and continuously compare the forcibly-guided `KCMD1:33-34` and `KCMD2:33-34` NO EDM contacts against `MCU1`'s commanded load state, "
        f"sharing a `{SKEW_MS} ms` leaky-bucket mismatch tolerance before latching a `wire_fault` and lighting `LED1` "
        "(any `KEST1` or `STOW1` disagreement wipes pending visits immediately on the first tick, and any pair disagreement restarts the clear-deck wait; `HIL-31`, `HIL-32`, `HIL-33`, `HIL-35`, and `HIL-36` trace status, EDM, and `DIAL1` rules at `1 ms`). "
        "Section 6 of each build manual puts the rules in words.",
        "",
        f"| Machine | The wash, once the deck has been clear for `{CLEAR_MS / 1000:g} s` |",
        "|---|---|",
        *(f"| {mid.upper()} | {in_words(rules)} |" for mid, rules in RULES.items()),
        "",
        "[The wash sweep](../src/dog_machines/wash_sweep.py) tries the rules on the relay model above. From power-up, it follows every order of "
        "dogs, resets, E-stops, walk key and dial moves, deck folds, power cuts, controller restarts and blower faults, and injects both "
        "open-circuit breaks AND `+24 V` shorts on every paired status wire and both `KCMD1`/`KCMD2` EDM wires from every reachable state. "
        "It works out what should run from the events alone. Its ticks are coarse, so it settles the order of things. The unit tests check the times on the 1 ms models.",
        "",
        "## How far the D02 and D06 belts run on",
        "",
        f"On both D02 (`{belts.D02_BRAKE_NM:g} N·m`, `{belts.D02_BELT_KG:.2f} kg`, `{D02_BRAKE_MPS2:.3f} m/s²`) and D06 (`{belts.D06_BRAKE_NM:g} N·m`, `{belts.D06_BELT_KG:.2f} kg`, `{belts.D06_BRAKE_MPS2:.3f} m/s²`), "
        f"the relay takes `{RELAY_DROP_MS} ms` to open, then `SPR_BRK` takes `{BRAKE_GRIP_MS} ms` to grip. The models keep the belt at full speed until then; "
        f"the residential timing sweep (`hil_sweep.py`, covering `D01`–`D04`, whereas `wash_sweep.py` covers `D01`–`D04` and `D06`) fails any D02 case where the belt is not slowing after that. "
        f"The [D02 engineering pack](D02_BENCH_PROTOTYPE.md) allows the relay its full `{STO_DROP_LIMIT_MS} ms`, so its distances are longer.",
        "",
        f"`CTP-03` limits the stop from `{belts.D06_WASH_MPS:g} m/s` wash speed to `{belts.D06_WASH_STOP_LIMIT_MM:.1f} mm` on both D02 and D06, and sets D06's `{belts.D06_WALK_MPS:g} m/s` walk-speed target at `{belts.D06_WALK_STOP_LIMIT_MM:.1f} mm` (`HIL-34` simulates `{m34['trot_stopping_distance_mm']:.2f} mm`; analytical continuous `~{d06_walk_cont_mm:.1f} mm`). "
        "On D02, the limit for `1.8 m/s` is the pack's own estimate, so that limit moves whenever the estimate does. "
        f"Nothing independent says how far is safe. The `{BRAKE_GRIP_MS} ms` comes from one `8 N·m` brake's datasheet, "
        "where it is an average for a 205 V coil. Both D02's and D06's coils are 24 V (and a larger 16 N·m brake can grip slower), so physical grip timing remains unmeasured.",
        "",
        "## Gaps in the model",
        "",
        "- **Control software.** The wash rules have never run on a controller, and their wash times and `50 ms` switching-stagger window are unmeasured guesses. "
        "Nothing warns a person before a wash starts.",
        "- **Remaining status-wire edge cases.** Complementary NO/NC pairs now catch every single open circuit or `+24 V` short on `KEST1`, `KSAFE1`, `KWALK1` and `STOW1` "
        "(and `DIAL1`'s end resistors catch open/short dial wires), but a short-to-`0 V` across `DP1` can still mask a clogged filter, and simultaneous double faults across both wires of a pair are not modeled.",
        "- **D06 commercial boundaries.** D06 has a complete dual-rail (`48 V` / `24 V`) harness manual, `16 N·m` `SPR_BRK` conveyor brake model (`HIL-34`), paired NO/NC status monitoring (`HIL-35`), `DIAL1` zero-start guard (`HIL-36`), and bounded `wash_sweep` verification, but `hil_sweep.py` covers residential `D01`–`D04` only, UV-C shielding/exposure, commercial plumbing/macerator flow, and physical brake grip timing remain unmeasured, and D06 has no residential DXF/bench-intake pack.",
        f"- **Command-relay EDM timing assumptions.** `KCMD1` and `KCMD2` are independent IEC 61810-3 Class A force-guided relays in series, so any single welded NC contact still blocks restart even if `MCU1` is frozen (`HIL-28`–`HIL-30` and `kcmd_weld`), and runtime EDM on `33-34` NO now latches `LED1` and cuts every command within `{SKEW_MS} ms` on a dormant weld, open diode-OR coil feed, or shorted EDM wire (`HIL-32`, `HIL-33`, and `wash_sweep.py`). "
        f"Both the `{KCMD_SWITCH_MS} ms` relay operate/release time and `{SKEW_MS} ms` EDM window are unmeasured simulation assumptions pending physical bench testing (`PPG-*-06` and `CTP-01` `kcmd_edm_fault_latches_off`), and a simultaneous double weld across both relays is outside single-fault scope.",
        "- **Relay choice.** A stock safety relay may switch on sooner than the hold allows. The [Pilz PNOZ s4](https://www.pilz.com/download/open/PNOZ_s4_Operat_Man_21396-EN-16.pdf) "
        "switches on within `300 ms` in automatic start mode, so it would need an added delay.",
        "- **Walk key.** Nothing checks that the key is clipped to the dog. A key left in its slot keeps the belt enabled.",
        "",
        f"## Fault-Injection Matrix (`HIL-01`–`{EXPECTED_HIL_SCENARIO_IDS[-1]}`)",
        "",
        "| ID | Machine | FMEA / CTP | Fault Injected | Simulated Metrics (`unmeasured` hardware) | Verdict |",
        "|---|---|---|---|---|---|",
    ]
    for sc in report["scenarios"]:
        mstr = ", ".join(f"`{k}={v}`" for k, v in sc["measured_sim_metrics"].items())
        lines.append(
            f"| **{sc['scenario_id']}** | **{sc['machine_id'].upper()}** | `{sc['fmea_ref']}` / `{sc['ctp_ref']}` | "
            f"{sc['fault_injected']} | {mstr} | **`SIM_PASS`** |"
        )
    lines.extend(
        [
            "",
            "## Verification Command",
            "",
            "```bash",
            "PYTHONPATH=src python3 -m dog_machines.safety_hil --check",
            "PYTHONPATH=src python3 -m dog_machines.hil_sweep --sweep",
            "PYTHONPATH=src python3 -m dog_machines.hil_sweep --machine d03 --replay 2622",
            "PYTHONPATH=src python3 -m dog_machines.wash_sweep",
            "```",
            "",
        ]
    )
    out = "\n".join(lines)
    validate_no_host_paths(out, report["markdown_doc_path"])
    validate_no_currency(out, report["markdown_doc_path"])
    return out


def write_hil_report(repo_root: Path | None = None) -> dict[str, Any]:
    root = repo_root or repo_root_from_module()
    report = run_all_hil_scenarios(root)
    write_json_clean(root / "machines" / "safety-hil-report.json", report)
    (root / "docs" / "manuals").mkdir(parents=True, exist_ok=True)
    for key, render in TIMING_DIAGRAMS.items():
        (root / report[key]).write_text(render(report), encoding="utf-8")
    (root / report["markdown_doc_path"]).write_text(render_hil_markdown(report), encoding="utf-8")
    return report


def validate_tracked_hil_report(repo_root: Path | None = None) -> dict[str, Any]:
    root = repo_root or repo_root_from_module()
    jpath = root / "machines" / "safety-hil-report.json"
    if not jpath.exists():
        raise SchemaValidationError("Missing machines/safety-hil-report.json")
    thresholds = _load_hil_thresholds(root)
    d06_scenarios = run_d06_scenarios(root)
    actual = validate_hil_report(
        loads_strict_json(jpath), root, thresholds=thresholds, d06_scenarios=d06_scenarios
    )
    expected = run_all_hil_scenarios(root, thresholds=thresholds, d06_scenarios=d06_scenarios)
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        detail = first_json_mismatch(actual, expected, "safety_hil")
        raise SchemaValidationError(
            "machines/safety-hil-report.json drifted from deterministic HIL simulation "
            f"({detail}); run `PYTHONPATH=src python3 -m dog_machines.safety_hil --build`"
        )

    for key, render in TIMING_DIAGRAMS.items():
        path = root / actual[key]
        svg = render(actual)
        if not path.exists() or path.read_text(encoding="utf-8") != svg:
            raise SchemaValidationError(f"{actual[key]} drifted from safety-hil-report.json")
        ET.fromstring(svg)

    md_path = root / actual["markdown_doc_path"]
    exp_md = render_hil_markdown(actual)
    if not md_path.exists() or md_path.read_text(encoding="utf-8") != exp_md:
        raise SchemaValidationError(f"{actual['markdown_doc_path']} drifted from safety-hil-report.json")
    return actual


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run or verify D01-D06 deterministic 1 ms safety HIL suite.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true", help="Run all HIL scenarios and emit JSON, SVGs & Markdown.")
    mode.add_argument("--check", action="store_true", help="Fail-closed verification of HIL report, SVGs & Markdown.")
    args = parser.parse_args(argv)

    root = repo_root_from_module()
    if args.build:
        rep = write_hil_report(root)
        print(
            f"Executed {rep['passed_count']}/{rep['scenario_count']} deterministic 1 ms safety HIL scenarios "
            f"({rep['overall_simulation_verdict']}, hardware_status=unmeasured)"
        )
        return 0
    rep = validate_tracked_hil_report(root)
    print(
        f"Deterministic 1 ms safety HIL parity PASS ({rep['passed_count']}/{rep['scenario_count']} scenarios, "
        f"D01/D02/D03/D04/D06 timing SVGs & Markdown synced, hardware_status=unmeasured)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
