"""Zero-dependency schema validation and honest status-boundary rules."""

from __future__ import annotations

import math
from typing import Any


class SchemaValidationError(ValueError):
    """Raised when a machine profile, envelope, or scorecard fails schema checks."""


def require_finite_num(val: Any, label: str) -> float:
    """Reject bool, non-numeric, NaN, and Inf values; return finite float."""
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise SchemaValidationError(f"{label}: expected finite number, got {val!r}")
    f = float(val)
    if not math.isfinite(f):
        raise SchemaValidationError(f"{label}: expected finite number, got {val!r}")
    return f


def require_strict_int(val: Any, label: str) -> int:
    """Reject bool and non-int values; return strict int."""
    if isinstance(val, bool) or not isinstance(val, int):
        raise SchemaValidationError(f"{label}: expected integer, got {val!r}")
    return val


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
PRINTABLE_STL_PACK_SCHEMA = "dog-walk-potty-machines/printable-stl-pack/1"
BENCH_INTAKE_SCHEMA = "dog-walk-potty-machines/bench-measurement-intake/1"
BUILD_MANUAL_SCHEMA = "dog-walk-potty-machines/build-manual/1"
SHEET_NESTING_SCHEMA = "dog-walk-potty-machines/sheet-nesting/1"
SAFETY_HIL_SCHEMA = "dog-walk-potty-machines/safety-hil/1"


def validate_status_boundary(obj: Any, source: str) -> None:
    """Enforce exact honest simulation-only status flags."""
    if not isinstance(obj, dict):
        raise SchemaValidationError(f"{source}: status_boundary must be an object")
    extra = sorted(set(obj.keys()) - set(REQUIRED_STATUS_BOUNDARY.keys()))
    if extra:
        raise SchemaValidationError(
            f"{source}: status_boundary contains unexpected keys {extra!r}"
        )
    for key, expected in REQUIRED_STATUS_BOUNDARY.items():
        if key not in obj:
            raise SchemaValidationError(
                f"{source}: status_boundary missing required key {key!r}"
            )
        if obj[key] is not expected:
            raise SchemaValidationError(
                f"{source}: status_boundary[{key!r}] must be {expected!r}, got {obj[key]!r}"
            )
