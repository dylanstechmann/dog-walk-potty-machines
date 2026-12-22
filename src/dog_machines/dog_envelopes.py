"""Parametric canine size envelopes and machine clearance checks."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dog_machines.ledger import loads_strict_json
from dog_machines.schemas import SchemaValidationError, validate_status_boundary


@dataclass(frozen=True)
class DogEnvelope:
    size_id: str
    short_key: str
    label: str
    example_breeds: str
    mass_kg: float
    body_length_mm: float
    shoulder_height_mm: float
    hip_width_mm: float
    tail_length_mm: float
    leg_lift_spray_height_mm: float
    stride_length_mm: float
    required_deck_length_mm: float
    required_deck_width_mm: float
    required_splash_wall_height_mm: float
    required_headroom_mm: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "size_id": self.size_id,
            "short_key": self.short_key,
            "label": self.label,
            "example_breeds": self.example_breeds,
            "mass_kg": self.mass_kg,
            "body_length_mm": self.body_length_mm,
            "shoulder_height_mm": self.shoulder_height_mm,
            "hip_width_mm": self.hip_width_mm,
            "tail_length_mm": self.tail_length_mm,
            "leg_lift_spray_height_mm": self.leg_lift_spray_height_mm,
            "stride_length_mm": self.stride_length_mm,
            "required_deck_length_mm": self.required_deck_length_mm,
            "required_deck_width_mm": self.required_deck_width_mm,
            "required_splash_wall_height_mm": self.required_splash_wall_height_mm,
            "required_headroom_mm": self.required_headroom_mm,
        }


@dataclass(frozen=True)
class DogFitResult:
    size_id: str
    fits: bool
    length_overflow_mm: float
    width_overflow_mm: float
    splash_height_deficit_mm: float
    headroom_deficit_mm: float
    weight_overflow_kg: float
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "size_id": self.size_id,
            "fits": self.fits,
            "length_overflow_mm": round(self.length_overflow_mm, 2),
            "width_overflow_mm": round(self.width_overflow_mm, 2),
            "splash_height_deficit_mm": round(self.splash_height_deficit_mm, 2),
            "headroom_deficit_mm": round(self.headroom_deficit_mm, 2),
            "weight_overflow_kg": round(self.weight_overflow_kg, 2),
            "reasons": list(self.reasons),
        }


def load_dog_envelopes(path: Path) -> dict[str, DogEnvelope]:
    data = loads_strict_json(path)
    if data.get("schema") != "dog-walk-potty-machines/dog-envelopes/1":
        raise SchemaValidationError(f"{path}: unexpected dog envelope schema")
    validate_status_boundary(data.get("status_boundary"), str(path))
    raw_envelopes = data.get("envelopes")
    if not isinstance(raw_envelopes, dict) or not raw_envelopes:
        raise SchemaValidationError(f"{path}: envelopes map missing or empty")
    result: dict[str, DogEnvelope] = {}
    for size_id, item in raw_envelopes.items():
        result[size_id] = DogEnvelope(
            size_id=str(item["size_id"]),
            short_key=str(item["short_key"]),
            label=str(item["label"]),
            example_breeds=str(item["example_breeds"]),
            mass_kg=float(item["mass_kg"]),
            body_length_mm=float(item["body_length_mm"]),
            shoulder_height_mm=float(item["shoulder_height_mm"]),
            hip_width_mm=float(item["hip_width_mm"]),
            tail_length_mm=float(item["tail_length_mm"]),
            leg_lift_spray_height_mm=float(item["leg_lift_spray_height_mm"]),
            stride_length_mm=float(item["stride_length_mm"]),
            required_deck_length_mm=float(item["required_deck_length_mm"]),
            required_deck_width_mm=float(item["required_deck_width_mm"]),
            required_splash_wall_height_mm=float(item["required_splash_wall_height_mm"]),
            required_headroom_mm=float(item["required_headroom_mm"]),
        )
    return result


def check_dog_fit(profile: dict[str, Any], envelope: DogEnvelope) -> DogFitResult:
    """Evaluate whether a dog size envelope fits inside a machine's deck and splash geometry."""
    canine = profile["canine_envelope"]
    deck_len = float(canine["usable_deck_length_mm"])
    deck_wid = float(canine["usable_deck_width_mm"])
    splash_h = float(canine["splash_wall_height_mm"])
    headroom = canine.get("headroom_mm")
    max_mass = float(canine["max_dog_mass_kg"])

    length_overflow = max(0.0, envelope.required_deck_length_mm - deck_len)
    width_overflow = max(0.0, envelope.required_deck_width_mm - deck_wid)
    splash_deficit = max(0.0, envelope.required_splash_wall_height_mm - splash_h)
    headroom_deficit = (
        0.0
        if headroom is None
        else max(0.0, envelope.required_headroom_mm - float(headroom))
    )
    weight_overflow = max(0.0, envelope.mass_kg - max_mass)

    reasons: list[str] = []
    if length_overflow > 0.0:
        reasons.append("deck_length_exceeded")
    if width_overflow > 0.0:
        reasons.append("deck_width_exceeded")
    if splash_deficit > 0.0:
        reasons.append("splash_wall_height_insufficient")
    if headroom_deficit > 0.0:
        reasons.append("headroom_exceeded")
    if weight_overflow > 0.0:
        reasons.append("dog_mass_exceeded")

    return DogFitResult(
        size_id=envelope.size_id,
        fits=(len(reasons) == 0),
        length_overflow_mm=length_overflow,
        width_overflow_mm=width_overflow,
        splash_height_deficit_mm=splash_deficit,
        headroom_deficit_mm=headroom_deficit,
        weight_overflow_kg=weight_overflow,
        reasons=tuple(reasons),
    )
