"""Zero-dependency profile ledger validator and hygiene checks."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

from dog_machines.schemas import (
    MACHINE_PROFILE_SCHEMA,
    SchemaValidationError,
    validate_status_boundary,
)

EXPECTED_MACHINE_IDS: tuple[str, ...] = ("d01", "d02", "d03", "d04", "d05", "d06")

FORBIDDEN_HOST_PATH_RE = re.compile(
    r"(/workspace/|/home/[a-zA-Z0-9._-]+/|C:\\Users\\|/Users/[a-zA-Z0-9._-]+/)"
)
FORBIDDEN_CURRENCY_RE = re.compile(
    r"([\$€£¥][0-9]|\bUSD\b|\bEUR\b|\bGBP\b)", re.IGNORECASE
)

VALID_ODOR_TIERS = frozenset({"high", "medium", "low"})
VALID_POWER_CLASSES = frozenset(
    {"120v_household", "none_zero_electronics", "commercial_plumbed_240v"}
)
VALID_WALKING_MODES = frozenset(
    {"dog_paced_slat_mill", "soft_start_drain_belt", "commercial_conveyor_slat"}
)


def repo_root_from_module() -> Path:
    return Path(__file__).resolve().parents[2]


def loads_strict_json(path: Path) -> Any:
    def _reject_constants(val: str) -> Any:
        raise SchemaValidationError(f"{path}: non-standard JSON constant {val!r}")

    return json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_constants)


def write_json_clean(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, sort_keys=False) + "\n"
    path.write_text(text, encoding="utf-8")


_CRITERIA_SNAKE_TOKEN_RE = re.compile(r"\(([a-z0-9]+_[a-z0-9_]+)\)")


def humanize_criteria_text(raw: str) -> str:
    """Replace parenthesized lowercase snake_case tags with spaces while leaving hardware IDs intact."""
    return _CRITERIA_SNAKE_TOKEN_RE.sub(lambda m: f"({m.group(1).replace('_', ' ')})", raw)


def _short_repr(val: Any, limit: int = 160) -> str:
    txt = repr(val)
    return txt if len(txt) <= limit else txt[: limit - 3] + "..."


def _find_first_mismatch(actual: Any, expected: Any, path: str) -> str | None:
    if type(actual) is not type(expected):
        return (
            f"{path}: type {type(actual).__name__} ({_short_repr(actual)}) "
            f"!= {type(expected).__name__} ({_short_repr(expected)})"
        )
    if isinstance(actual, dict):
        if set(actual.keys()) != set(expected.keys()):
            missing = sorted(set(expected.keys()) - set(actual.keys()))
            extra = sorted(set(actual.keys()) - set(expected.keys()))
            return f"{path}: key mismatch (missing={missing}, extra={extra})"
        for k in sorted(actual.keys()):
            diff = _find_first_mismatch(actual[k], expected[k], f"{path}.{k}")
            if diff is not None:
                return diff
        return None
    if isinstance(actual, list):
        if len(actual) != len(expected):
            return f"{path}: length {len(actual)} != {len(expected)}"
        for i, (a, e) in enumerate(zip(actual, expected)):
            diff = _find_first_mismatch(a, e, f"{path}[{i}]")
            if diff is not None:
                return diff
        return None
    if isinstance(actual, float):
        if actual != expected or math.copysign(1.0, actual) != math.copysign(1.0, expected):
            return f"{path}: {_short_repr(actual)} != {_short_repr(expected)}"
        return None
    if actual != expected:
        return f"{path}: {_short_repr(actual)} != {_short_repr(expected)}"
    return None


def first_json_mismatch(actual: Any, expected: Any, path: str = "$") -> str:
    """Locate the first nested key/index/type/sign mismatch between two JSON-compatible payloads."""
    diff = _find_first_mismatch(actual, expected, path)
    return diff if diff is not None else f"{path}: {_short_repr(actual)} != {_short_repr(expected)}"


def validate_no_host_paths(obj: Any, source: str) -> None:
    if isinstance(obj, str):
        m = FORBIDDEN_HOST_PATH_RE.search(obj)
        if m:
            raise SchemaValidationError(
                f"{source}: host filesystem path forbidden ({m.group(0)!r})"
            )
    elif isinstance(obj, dict):
        for k, v in obj.items():
            validate_no_host_paths(v, f"{source}.{k}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            validate_no_host_paths(item, f"{source}[{i}]")


def validate_no_currency(obj: Any, source: str) -> None:
    if isinstance(obj, str):
        m = FORBIDDEN_CURRENCY_RE.search(obj)
        if m:
            raise SchemaValidationError(
                f"{source}: currency/pricing string forbidden ({m.group(0)!r})"
            )
    elif isinstance(obj, dict):
        for k, v in obj.items():
            validate_no_currency(v, f"{source}.{k}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            validate_no_currency(item, f"{source}[{i}]")


def _validate_footprint(arr: Any, source: str) -> None:
    if not isinstance(arr, list) or len(arr) != 3:
        raise SchemaValidationError(f"{source}: footprint must be [L, W, H] in mm")
    for idx, val in enumerate(arr):
        if isinstance(val, bool) or not isinstance(val, (int, float)) or val <= 0:
            raise SchemaValidationError(f"{source}[{idx}]: must be > 0 mm")


def validate_machine_profile(profile: dict[str, Any], expected_id: str, source: str) -> None:
    if profile.get("schema") != MACHINE_PROFILE_SCHEMA:
        raise SchemaValidationError(f"{source}: unexpected schema {profile.get('schema')!r}")
    if profile.get("machine_id") != expected_id:
        raise SchemaValidationError(
            f"{source}: machine_id {profile.get('machine_id')!r} != {expected_id!r}"
        )
    validate_status_boundary(profile.get("status_boundary"), source)
    validate_no_host_paths(profile, source)
    validate_no_currency(profile, source)

    dims = profile.get("dimensions")
    if not isinstance(dims, dict):
        raise SchemaValidationError(f"{source}: missing dimensions object")
    _validate_footprint(dims.get("stowed_footprint_mm"), f"{source}.dimensions.stowed_footprint_mm")
    _validate_footprint(
        dims.get("deployed_footprint_mm"), f"{source}.dimensions.deployed_footprint_mm"
    )
    if float(dims.get("estimated_mass_kg", -1)) <= 0:
        raise SchemaValidationError(f"{source}: estimated_mass_kg must be > 0")
    if float(dims.get("overhead_moving_mass_kg", -1)) < 0:
        raise SchemaValidationError(f"{source}: overhead_moving_mass_kg must be >= 0")

    canine = profile.get("canine_envelope")
    if not isinstance(canine, dict):
        raise SchemaValidationError(f"{source}: missing canine_envelope")
    for field in (
        "usable_deck_length_mm",
        "usable_deck_width_mm",
        "splash_wall_height_mm",
        "max_dog_mass_kg",
    ):
        if float(canine.get(field, -1)) <= 0:
            raise SchemaValidationError(f"{source}.canine_envelope.{field}: must be > 0")

    mech = profile.get("mechanics")
    if not isinstance(mech, dict):
        raise SchemaValidationError(f"{source}: missing mechanics")
    if mech.get("walking_mode") not in VALID_WALKING_MODES:
        raise SchemaValidationError(f"{source}: invalid walking_mode {mech.get('walking_mode')!r}")
    if mech.get("power_class") not in VALID_POWER_CLASSES:
        raise SchemaValidationError(f"{source}: invalid power_class {mech.get('power_class')!r}")
    if float(mech.get("estimated_noise_dba", -1)) <= 0:
        raise SchemaValidationError(f"{source}: estimated_noise_dba must be > 0")

    odor = profile.get("odor_and_hygiene")
    if not isinstance(odor, dict):
        raise SchemaValidationError(f"{source}: missing odor_and_hygiene")
    if odor.get("odor_control_tier") not in VALID_ODOR_TIERS:
        raise SchemaValidationError(
            f"{source}: invalid odor_control_tier {odor.get('odor_control_tier')!r}"
        )

    safety = profile.get("safety_architecture")
    if not isinstance(safety, dict):
        raise SchemaValidationError(f"{source}: missing safety_architecture")
    if safety.get("hardware_verification_status") != "unmeasured":
        raise SchemaValidationError(
            f"{source}: hardware_verification_status must remain 'unmeasured'"
        )
    if not safety.get("occupancy_interlock_required", False):
        raise SchemaValidationError(f"{source}: occupancy_interlock_required must be true")


def validate_all_profiles(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    profiles: dict[str, dict[str, Any]] = {}
    for mid in EXPECTED_MACHINE_IDS:
        profile_path = root / "machines" / mid / "profile.json"
        if not profile_path.exists():
            raise SchemaValidationError(f"missing machine profile: machines/{mid}/profile.json")
        readme_path = root / "machines" / mid / "README.md"
        if not readme_path.exists():
            raise SchemaValidationError(f"missing machine dossier: machines/{mid}/README.md")
        profile = loads_strict_json(profile_path)
        validate_machine_profile(profile, mid, f"machines/{mid}/profile.json")
        profiles[mid] = profile
    return profiles


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate dog-walk-potty-machines profile ledgers.")
    parser.add_argument("--check", action="store_true", help="Validate all machine profiles.")
    args = parser.parse_args(argv)
    profiles = validate_all_profiles()
    print(f"Validated {len(profiles)} machine profiles: {', '.join(sorted(profiles))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
