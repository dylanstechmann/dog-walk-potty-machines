"""D02 entry point for the shared KSAFE1 timing sweep. Wave 21 commands and case IDs still work."""

from __future__ import annotations

from typing import Any

from dog_machines import hil_sweep
from dog_machines.hil_sweep import FaultCase, Pulse, cases_for

__all__ = ["CASES", "FaultCase", "Pulse", "main"]

CASES = cases_for("d02")


def _run_case(case_id: int, thresholds: dict[str, Any], *, replay: bool = False) -> dict[str, Any]:
    return hil_sweep.run_case("d02", case_id, thresholds, replay=replay)


def main(argv: list[str] | None = None) -> int:
    return hil_sweep.main(argv, machine_id="d02")


if __name__ == "__main__":
    raise SystemExit(main())
