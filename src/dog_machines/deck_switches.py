"""Where the switches under D01-D04's decks sit, and how little weight opens one.

The whole deck rests on sprung pieces, each with a switch under every corner. D01's ramp and the frame beside the deck do
not. While no switch is open, each corner carries less than its trip load, so the whole deck carries less than their sum.
A dog heavier than that opens at least one switch however it stands, sits or lies, if all of its weight is on the deck.
"""

from __future__ import annotations

from typing import NamedTuple

LIGHTEST_DOG_KG = 5.0  # The ballast in CTP-01
TRIP_SUM_LIMIT_KG = 0.9 * LIGHTEST_DOG_KG  # The most that CTP-01 lets the trip loads on a machine add up to
TRAVEL_MM = 2.5  # How far a piece sinks before it rests on the switch blocks
OPENS_MM = 1.0  # A switch has to open within this. Until then nothing but the switches touches the piece, however it tilts


class Piece(NamedTuple):
    name: str
    x_mm: tuple[float, float]  # the rear and the front pair of switches
    y_mm: float  # how far each pair sits from the centreline
    wall_mm: float  # and the face that their angles are bolted to
    trip_kg: float  # added load over a switch that opens it


PIECES: dict[str, tuple[Piece, ...]] = {
    "d01": (Piece("potty dock", (-600.0, -322.0), 291.0, 306.0, 0.4), Piece("belt", (-125.0, 535.0), 290.0, 306.0, 0.6)),
    "d02": (Piece("belt", (-420.0, 550.0), 293.0, 312.0, 0.9),),
    "d03": (Piece("potty dock", (-335.0, -145.0), 267.0, 280.0, 0.4), Piece("belt", (60.0, 520.0), 269.0, 280.0, 0.6)),
    "d04": (Piece("potty dock", (-668.0, -322.0), 293.0, 310.0, 0.4), Piece("belt", (-125.0, 545.0), 298.0, 310.0, 0.6)),
}
ANGLE_LONG_MM, ANGLE_THICK_MM = 22.0, 5.0  # the aluminum angle under each switch
ANGLE_YIELD_MPA = 276.0  # 6061-T6


def switch_count(machine_id: str) -> int:
    return 4 * len(PIECES[machine_id])


def always_seen_kg(machine_id: str) -> float:
    """The trip loads added up. Nothing heavier can rest on the deck with every switch still closed."""
    return round(sum(4 * piece.trip_kg for piece in PIECES[machine_id]), 3)


def angle_limit_n(machine_id: str) -> float:
    """The load on one corner that would bend its angle for good."""
    section_mm3 = ANGLE_LONG_MM * ANGLE_THICK_MM**2 / 6.0
    return min(ANGLE_YIELD_MPA * section_mm3 / (piece.wall_mm - piece.y_mm - ANGLE_THICK_MM) for piece in PIECES[machine_id])


def describe(machine_id: str) -> str:
    """The switches as the wiring diagrams give them."""
    pieces = " and ".join(piece.name for piece in PIECES[machine_id])
    return (
        f"{switch_count(machine_id)}x sprung dual-NC switches, one under each corner of the {pieces}, all in series in both STO "
        f"channels. They hold up the whole deck, so a load above {always_seen_kg(machine_id):g} kg always opens one, wherever it "
        "stands on the deck"
    )
