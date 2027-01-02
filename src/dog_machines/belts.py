"""One set of belt numbers per machine.

The parts lists, cutting plates, engineering packs and manuals take their slat counts, slat weights and roller sizes
from here. The tests compare the cut plates and the 3D models with the same numbers.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

BIRCH_KG_M3 = 680.0
TPE_KG_M3 = 1150.0
POM_KG_M3 = 1410.0


@dataclass(frozen=True)
class Belt:
    """Two rollers on one level with slats all the way round. The slats' mid-plane runs on the roller surface."""

    rear_x_mm: float
    front_x_mm: float
    axis_z_mm: float
    roller_dia_mm: float
    slat_pitch_mm: float
    slat_width_mm: float
    slat_length_mm: float
    slat_kg: float  # the slat itself, without the links that join it to the next one

    @property
    def spacing_mm(self) -> float:
        return self.front_x_mm - self.rear_x_mm

    @property
    def gap_mm(self) -> float:
        return round(self.slat_pitch_mm - self.slat_width_mm, 3)

    @property
    def path_mm(self) -> float:
        return 2.0 * self.spacing_mm + math.pi * self.roller_dia_mm

    @property
    def slats(self) -> int:
        """Fewest slats that close the loop."""
        return math.ceil(self.path_mm / self.slat_pitch_mm)

    @property
    def slack_mm(self) -> float:
        """How much longer the closed loop is than the path. A tensioner has to take this up."""
        return self.slats * self.slat_pitch_mm - self.path_mm


def _birch_slat(length_mm: float, width_mm: float) -> dict[str, float]:
    """12 mm birch core with a 2 mm TPE tread."""
    kg_per_m2 = 0.012 * BIRCH_KG_M3 + 0.002 * TPE_KG_M3
    return {
        "slat_length_mm": length_mm,
        "slat_width_mm": width_mm,
        "slat_kg": round(length_mm * width_mm * 1e-6 * kg_per_m2, 3),
    }


def _pom_slat(length_mm: float, width_mm: float, slot_mm: tuple[float, float]) -> dict[str, float]:
    """14 mm POM-C slat with three drain slots."""
    area_m2 = (length_mm * width_mm - 3.0 * slot_mm[0] * slot_mm[1]) * 1e-6
    return {
        "slat_length_mm": length_mm,
        "slat_width_mm": width_mm,
        "slat_kg": round(area_m2 * 0.014 * POM_KG_M3, 3),
    }


BELTS: dict[str, Belt] = {
    "d01": Belt(-181.0, 591.0, 179.0, 68.0, 42.0, **_birch_slat(560.0, 38.5)),
    "d02": Belt(-494.0, 624.0, 217.0, 72.0, 38.0, **_pom_slat(560.0, 35.0, (122.0, 14.0))),
    "d03": Belt(22.0, 562.0, 149.0, 68.0, 38.1, **_birch_slat(480.0, 35.0)),
    "d04": Belt(-186.0, 606.0, 179.0, 68.0, 42.0, **_birch_slat(580.0, 38.5)),
    "d05": Belt(-176.0, 596.0, 169.0, 68.0, 42.0, **_birch_slat(540.0, 38.5)),
    "d06": Belt(-354.0, 874.0, 237.0, 72.0, 42.0, **_pom_slat(720.0, 39.0, (158.4, 16.38))),
}

# D02's belt brake works on one roller. It has to stop the slats and 7.6 kg of rollers and drive.
D02_BRAKE_NM = 8.0
D02_ROLLERS_KG = 7.6
D02_BELT_KG = round(BELTS["d02"].slats * BELTS["d02"].slat_kg + D02_ROLLERS_KG, 2)
D02_BRAKE_MPS2 = round(D02_BRAKE_NM / (BELTS["d02"].roller_dia_mm / 2000.0) / D02_BELT_KG, 3)

# D06's conveyor brake works on one roller. It has to stop 64 heavy POM-C slats and 9.8 kg of rollers and drive.
D06_BRAKE_NM = 16.0
D06_ROLLERS_KG = 9.8
D06_BELT_KG = round(BELTS["d06"].slats * BELTS["d06"].slat_kg + D06_ROLLERS_KG, 2)
D06_BRAKE_MPS2 = round(D06_BRAKE_NM / (BELTS["d06"].roller_dia_mm / 2000.0) / D06_BELT_KG, 3)
D06_WASH_MPS = 0.45
D06_WALK_MPS = 2.2
D06_WASH_STOP_LIMIT_MM = 50.0
D06_WALK_STOP_LIMIT_MM = 350.0


def brake_stop_mm(speed_mps: float, decel_mps2: float, delay_ms: int) -> float:
    """Analytical stopping distance (mm) after ``delay_ms`` free-run plus uniform braking at ``decel_mps2``."""
    return round((speed_mps * delay_ms / 1000.0 + speed_mps * speed_mps / (2.0 * decel_mps2)) * 1000.0, 1)
