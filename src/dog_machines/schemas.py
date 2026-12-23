"""Zero-dependency schema validation and honest status-boundary rules."""

from __future__ import annotations

from typing import Any


class SchemaValidationError(ValueError):
    """Raised when a machine profile, envelope, or scorecard fails schema checks."""


REQUIRED_STATUS_BOUNDARY: dict[str, bool] = {
    "simulation_only": True,
    "physical_operation_authorized": False,
    "manufacturing_release": False,
    "human_review_required": True,
    "veterinary_or_animal_tested": False,
}

MACHINE_PROFILE_SCHEMA = "dog-walk-potty-machines/machine-profile/1"
HOME_FIT_SCHEMA = "dog-walk-potty-machines/home-fit/1"
GODOT_CATALOG_SCHEMA = "dog-walk-potty-machines/godot-catalog/1"
BENCH_PROTOTYPE_PACK_SCHEMA = "dog-walk-potty-machines/bench-prototype-pack/1"
CTP_TEST_RIG_SCHEMA = "dog-walk-potty-machines/ctp-test-rig/1"


def validate_status_boundary(obj: Any, source: str) -> None:
    """Enforce exact honest simulation-only status flags."""
    if not isinstance(obj, dict):
        raise SchemaValidationError(f"{source}: status_boundary must be an object")
    for key, expected in REQUIRED_STATUS_BOUNDARY.items():
        if key not in obj:
            raise SchemaValidationError(
                f"{source}: status_boundary missing required key {key!r}"
            )
        if obj[key] is not expected:
            raise SchemaValidationError(
                f"{source}: status_boundary[{key!r}] must be {expected!r}, got {obj[key]!r}"
            )
