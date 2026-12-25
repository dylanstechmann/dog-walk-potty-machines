"""CTP-02 plan views of stationary upper slats. No physical probe result is inferred."""

from __future__ import annotations

from typing import Any

from dog_machines.schemas import SchemaValidationError

# Thickness across the opening (X), blade span along it (Y). Verified against the CAD tips.
BLADES_MM = ((3.0, 18.0), (3.5, 18.0), (4.0, 18.0))


def slot_rectangles(material: list[list[float]], length: float, width: float) -> list[list[float]]:
    """Complement the slat's top rectangles in local X and deck-centered Y.

    Extend a hole through adjacent X bands only while its Y limits are identical.
    Reject edge cutouts and stepped holes, which a rectangular blade test cannot describe.
    """
    half = width / 2
    cuts = sorted({0.0, length, *(x for x0, _, x1, _ in material for x in (x0, x1))})
    if any(not (0 <= a < b <= length and -half <= c < d <= half) for a, c, b, d in material):
        raise SchemaValidationError("Invalid slat material bounds")
    slots: list[list[float]] = []
    active: dict[tuple[float, float], list[float]] = {}
    for left, right in zip(cuts, cuts[1:]):
        bands = sorted((y0, y1) for x0, y0, x1, y1 in material if x0 <= left and x1 >= right)
        if not bands or bands[0][0] != -half or bands[-1][1] != half:
            raise SchemaValidationError("Open slat edge in CTP-02 plan")
        current = {}
        for (_, low), (high, _) in zip(bands, bands[1:]):
            if low > high:
                raise SchemaValidationError("Overlapping slat material")
            if low == high:
                continue
            if left == 0 or right == length:
                raise SchemaValidationError("Open slat edge in CTP-02 plan")
            rect = active.get((low, high))
            if rect is None:
                if any(y0 <= high and y1 >= low for y0, y1 in active):
                    raise SchemaValidationError("Nonrectangular slot in CTP-02 plan")
                rect = [left, low, right, high]
                slots.append(rect)
            rect[2] = right
            current[low, high] = rect
        active = current
    return slots


def blade_relation(width: float, span: float, blade: tuple[float, float]) -> str:
    """Compare the centered rectangles at the belt export's 0.001 mm precision."""
    dx = round(width * 1000) - round(blade[0] * 1000)
    dy = round(span * 1000) - round(blade[1] * 1000)
    margin = min(dx, dy)
    return "overlap" if margin < 0 else "touch" if margin == 0 else "clear"


def _counts(sizes: list[tuple[float, float]]) -> dict[str, Any]:
    by_blade = []
    for blade in BLADES_MM:
        totals = {"clear": 0, "touch": 0, "overlap": 0}
        for width, span in sizes:
            totals[blade_relation(width, span, blade)] += 1
        by_blade.append(totals)
    return {"count": len(sizes), "by_blade": by_blade}


def opening_screen(preview: dict[str, Any], width: float, limit: float) -> dict[str, Any]:
    """Keep inter-slat widths, internal slots and slat height changes distinct."""
    slats = preview["slats_x_min_max_z_mm"]
    lengths = {round(end - start, 3) for start, end, _ in slats}
    if len(slats) < 2 or len(lengths) != 1:
        raise SchemaValidationError("CTP-02 needs at least two slats with a common top pattern")
    slots = slot_rectangles(preview["slat_top_rectangles_mm"], lengths.pop(), width)
    sizes = [(round(x1 - x0, 3), round(y1 - y0, 3)) for x0, y0, x1, y1 in slots]
    gaps = [round(b[0] - a[1], 3) for a, b in zip(slats, slats[1:])]
    if min(gaps) <= 0:
        raise SchemaValidationError("CTP-02 requires ordered, separate upper slats")
    return {
        "slat_gap_limit_mm": limit,
        "max_gap_width_mm": max(gaps),
        "gaps_above_limit": sum(gap > limit for gap in gaps),
        "max_height_step_mm": round(max(abs(b[2] - a[2]) for a, b in zip(slats, slats[1:])), 3),
        "slot_rectangles_mm": slots,
        "gaps": _counts([(gap, width) for gap in gaps]),
        "slots": _counts(sizes * len(slats)),
        "probe_access_verified": False,
    }
