"""What lifts D03's folding deck, how hard and how fast.

The springs sit above the deck, so they have to pull. The 3D model, cutting plate, parts list, manual and simulator all
use the pins and the spring below. The rod speed and the deck's centre of mass are assumptions to check on the bench.
"""

from __future__ import annotations

import math
from functools import lru_cache

G_ACCEL = 9.80665
HINGE_MM = (-58.0, 152.0)
CABINET_PIN_MM = (-280.0, 550.0)
DECK_PIN_MM = (78.0, 174.0)
FULL_FOLD_DEG = 88.0
WALL_MM = -640.0
FOOT_CORNER_MM = (614.0, 0.0)  # front bottom corner of the deck's feet, which sticks out furthest when folded

SPRINGS = 2
SPRING_N = 300.0  # with the rod pulled in
SPRING_RISE = 0.25  # extra force with the rod pulled right out
SPRING_STROKE_MM = 200.0
SPRING_CLOSED_MM = 324.0  # pin to pin
ROD_SPEED_MPS = 0.05  # speed of an unloaded rod, set by the oil orifice

BUFFER_MM = (-75.6, 690.0)  # middle of a rubber buffer's face, on the splash-pane frames beside the cabinet
BUFFERS = 2
BUFFER_N_MM = 140.0  # 32 x 26 mm, 55 Shore A
BUFFER_MAX_MM = 6.5
BUFFER_MAX_N = 910.0

DECK_CENTRE_M = 0.38  # from the hinge to the deck's centre of mass
DECK_FRONT_M = 0.698  # from the hinge to the deck's front edge
DECK_LENGTH_M = 0.726


@lru_cache(maxsize=1)
def deck_kg() -> float:
    """Weight of everything that folds, from the parts list."""
    from dog_machines.sub_bom import MACHINE_SUB_BOM_DATA

    rows = [row for group in MACHINE_SUB_BOM_DATA["d03"]["parts"].values() for row in group]
    return sum(row["qty"] * row["unit_mass_kg"] for row in rows if row["scad_part"] == "belt")


def folded_depth_mm() -> float:
    """How far the folded machine reaches from the wall. The cabinet alone is 280 mm deep."""
    rx, rz = FOOT_CORNER_MM[0] - HINGE_MM[0], FOOT_CORNER_MM[1] - HINGE_MM[1]
    c, s = math.cos(math.radians(FULL_FOLD_DEG)), math.sin(math.radians(FULL_FOLD_DEG))
    return HINGE_MM[0] + rx * c - rz * s - WALL_MM


def spring(deg: float) -> tuple[float, float, float]:
    """Pin-to-pin length (mm), pull of one spring (N) and its lever arm about the hinge (m). A positive arm lifts."""
    rx, rz = DECK_PIN_MM[0] - HINGE_MM[0], DECK_PIN_MM[1] - HINGE_MM[1]
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    rx, rz = rx * c - rz * s, rx * s + rz * c
    dx, dz = CABINET_PIN_MM[0] - HINGE_MM[0] - rx, CABINET_PIN_MM[1] - HINGE_MM[1] - rz
    length = math.hypot(dx, dz)
    pull = SPRING_N * (1.0 + SPRING_RISE * (length - SPRING_CLOSED_MM) / SPRING_STROKE_MM)
    return length, pull, (rx * dz - rz * dx) / length / 1000.0


def weight_nm(deg: float) -> float:
    """Torque of the deck's weight about the hinge."""
    return deck_kg() * G_ACCEL * DECK_CENTRE_M * math.cos(math.radians(deg))


def springs_nm(deg: float, springs: int = SPRINGS) -> float:
    """Torque with which the springs raise the deck."""
    _, pull, arm = spring(deg)
    return springs * pull * arm


def lift_nm(deg: float, springs: int = SPRINGS) -> float:
    """What the springs have left after carrying the deck. Negative means the deck falls."""
    return springs_nm(deg, springs) - weight_nm(deg)


def push_down_n() -> float:
    """Most force needed at the front edge to lower the deck by hand."""
    return max(lift_nm(deg) for deg in range(int(FULL_FOLD_DEG) + 1)) / DECK_FRONT_M


def drag_nms(deg: float) -> float:
    """Resistance of the springs' oil at this angle, in N*m per rad/s."""
    return SPRINGS * SPRING_N / ROD_SPEED_MPS * spring(deg)[2] ** 2


def _inertia() -> float:
    return deck_kg() * (DECK_CENTRE_M**2 + DECK_LENGTH_M**2 / 12.0)


def step(deg: float, deg_s: float, dt_s: float) -> tuple[float, float]:
    """Move an unlatched deck that nobody is holding: new angle and speed."""
    rate = math.radians(deg_s)
    rate += (lift_nm(deg) - drag_nms(deg) * rate) / _inertia() * dt_s
    deg += math.degrees(rate) * dt_s
    if not 0.0 < deg < FULL_FOLD_DEG:
        return min(max(deg, 0.0), FULL_FOLD_DEG), 0.0
    return deg, math.degrees(rate)


@lru_cache(maxsize=1)
def free_fold() -> tuple[float, float]:
    """Seconds an unlatched deck takes to fold itself, and its top speed (deg/s)."""
    deg = deg_s = top = 0.0
    ms = 0
    while deg < FULL_FOLD_DEG:
        deg, deg_s = step(deg, deg_s, 0.001)
        top = max(top, deg_s)
        ms += 1
        if ms > 60_000:
            raise ValueError("the springs do not lift the deck")
    return ms / 1000.0, top


def landing(speed: float = 1.0, buffers: int = BUFFERS) -> tuple[float, float]:
    """Squeeze (mm) and push (N) of each rubber buffer when the deck lands upright, at a multiple of its own speed."""
    arm_m = (BUFFER_MM[1] - HINGE_MM[1]) / 1000.0
    rate, turn, dt_s = math.radians(free_fold()[1] * speed), 0.0, 0.0001
    while rate > 0.0:
        deg = FULL_FOLD_DEG + math.degrees(turn)
        rubber_nm = buffers * BUFFER_N_MM * 1000.0 * turn * arm_m**2
        rate += (lift_nm(deg) - drag_nms(deg) * rate - rubber_nm) / _inertia() * dt_s
        turn += rate * dt_s
    squeeze_mm = turn * arm_m * 1000.0
    return squeeze_mm, BUFFER_N_MM * squeeze_mm


def one_spring_holds_from_deg() -> int:
    """Lowest angle from which one spring alone still holds the deck up."""
    return next(deg for deg in range(int(FULL_FOLD_DEG) + 1) if lift_nm(deg, springs=1) >= 0.0)
