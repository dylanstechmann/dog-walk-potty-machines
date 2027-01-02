"""Safety relay model shared by the D01-D04 and D06 simulations. All times are unmeasured."""

from __future__ import annotations

from dataclasses import dataclass

# Simulated behavior. The 25 ms drop limit is a bench target (CTP-01); 10 ms KCMD switch time is unmeasured.
RELAY_DROP_MS = 14
CROSS_FAULT_DETECT_MS = 2
KCMD_SWITCH_MS = 10


@dataclass
class SafetyRelay:
    """Dual-channel relay. The first open input commits the drop. Closing also needs `start`."""

    closed: bool = True
    drop_ms: int = RELAY_DROP_MS
    start_delay_ms: int = 0
    cross_fault_latched: bool = False
    _open_ms: int = 0
    _healthy_ms: int = 0
    _mismatch_ms: int = 0

    def step(
        self, ch1: bool, ch2: bool, *, start: bool, supply_ok: bool = True, supply_lost: bool = False
    ) -> None:
        """Advance by 1 ms. Each channel is True while its input contacts are closed."""
        self._mismatch_ms = self._mismatch_ms + 1 if ch1 != ch2 else 0
        if self._mismatch_ms >= CROSS_FAULT_DETECT_MS:
            self.cross_fault_latched = True

        healthy = supply_ok and ch1 and ch2 and not self.cross_fault_latched
        self._healthy_ms = self._healthy_ms + 1 if healthy else 0
        if self.closed:
            # A contact bounce can neither cancel nor restart a drop.
            if self._open_ms or not healthy:
                self._open_ms += 1
                self.closed = self._open_ms < self.drop_ms and not supply_lost
        elif healthy and start and self._healthy_ms >= self.start_delay_ms:
            self.closed = True
            self._open_ms = 0
