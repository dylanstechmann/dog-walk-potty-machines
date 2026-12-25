"""Vertical CTP-02 approach of the rigid blade row to stationary upper slat faces."""

from collections import Counter
from typing import Any

from dog_machines.opening_fit import BLADES_MM
from dog_machines.schemas import SchemaValidationError

# CAD millimeters from the gauge's lower corner. The blades share a flat back at Z=0.
CENTERS_X = (27.0, 73.0, 119.0)
LENGTHS = (46.0, 40.0, 34.0)
SHOULDER_Y = 34.0
START_ABOVE = 24.0


def gauge_geometry() -> dict[str, Any]:
    return {
        "blade_centers_x_mm": list(CENTERS_X),
        "blade_lengths_mm": list(LENGTHS),
        "shoulder_y_mm": SHOULDER_Y,
        "start_above_mm": START_ABOVE,
    }


def first_contact(
    preview: dict[str, Any], center: tuple[float, float, float], selected: int, center_row: bool,
) -> tuple[float, tuple[float, ...]]:
    """Return height above the opening and thicknesses of all blades at first contact.

    The gauge's +X runs along deck +Y, +Y down, and +Z along deck -X.
    Compare closed rectangles so even contact at a shared edge stops the approach.
    A result of (0, ()) means the selected tip reached the plane without touching.
    """
    x, y, plane = center
    anchor = (CENTERS_X[0] + CENTERS_X[-1]) / 2 if center_row else CENTERS_X[selected]
    back = x + BLADES_MM[selected][0] / 2
    widest = max(b[0] for b in BLADES_MM)
    stop = 0.0
    hits: set[float] = set()
    for left, right, top in preview["slats_x_min_max_z_mm"]:
        if left > back + 1e-8 or right < back - widest - 1e-8:
            continue
        for i, (thickness, span) in enumerate(BLADES_MM):
            # At this height of the selected tip, blade i is level with this slat.
            height = round(top - plane + LENGTHS[i] - LENGTHS[selected], 3)
            if height < stop:
                continue
            cy = y + CENTERS_X[i] - anchor
            for x0, y0, x1, y1 in preview["slat_top_rectangles_mm"]:
                # A midpoint can fall halfway between two 0.001 mm mesh coordinates.
                dx = min(left + x1, back) - max(left + x0, back - thickness)
                dy = min(y1, cy + span / 2) - max(y0, cy - span / 2)
                if round(dx * 2000) < 0 or round(dy * 2000) < 0:
                    continue
                if height > START_ABOVE:
                    raise SchemaValidationError("Gauge would start below a slat top")
                if height > stop:
                    hits.clear()
                    stop = height
                hits.add(thickness)
                break
    return stop, tuple(sorted(hits))


def approach_report(preview: dict[str, Any], screen: dict[str, Any]) -> dict[str, Any]:
    """Group identical stops without duplicating the entire belt for each blade."""
    slats = preview["slats_x_min_max_z_mm"]
    centers = {
        "gaps": [((a[1] + b[0]) / 2, 0.0, max(a[2], b[2])) for a, b in zip(slats, slats[1:])],
        "slots": [
            (left + (x0 + x1) / 2, (y0 + y1) / 2, top)
            for left, _, top in slats
            for x0, y0, x1, y1 in screen["slot_rectangles_mm"]
        ],
    }
    report = {}
    for kind, points in centers.items():
        if not points:
            continue
        rows = []
        for i, (thickness, _) in enumerate(BLADES_MM):
            row: dict[str, Any] = {"selected_mm": thickness}
            for alignment in ("tip", "row"):
                counts = Counter(first_contact(preview, point, i, alignment == "row") for point in points)
                row[alignment] = [
                    {"above_mm": height, "touching_blades_mm": list(hits), "count": count}
                    for (height, hits), count in sorted(counts.items())
                ]
            rows.append(row)
        report[kind] = rows
    return report
