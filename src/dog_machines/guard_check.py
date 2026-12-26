"""Side interference of the integral CTP-02 rod at D02 drainage slots."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dog_machines.cradle_fit import part_vertices
from dog_machines.gauge_approach import CENTERS_X, LENGTHS, SHOULDER_Y, START_ABOVE
from dog_machines.opening_fit import BLADES_MM
from dog_machines.schemas import SchemaValidationError


def rod_geometry(path: Path) -> dict[str, float]:
    """Read the terminal extrusion from the gauge GLB in its print coordinates."""
    points = list(part_vertices(path, "paw_pinch_go_nogo_gauge"))
    xs = sorted({x for x, _, _ in points})
    if len(xs) < 3:
        raise SchemaValidationError("Missing gauge handle or rod")
    start, end = xs[-2:]
    base = min(y for _, y, _ in points)
    tip = {(y, z) for x, y, z in points if x == end}
    root = {(y, z) for x, y, z in points if x == start}
    # The whole width is present at the axis, including the rounded side
    # beyond the flat print spine. Both ends must have this same section.
    ys, zs = zip(*tip)
    axis = (min(ys) + max(ys)) / 2
    width = max(zs)
    if (not tip.issubset(root) or min(zs) != 0 or max(ys) - min(ys) != width
            or (axis, width) not in tip or (min(ys), 0) not in tip or (max(ys), 0) not in tip):
        raise SchemaValidationError("Unexpected gauge rod section")
    return {
        "start_mm": start - xs[0], "end_mm": end - xs[0], "width_mm": width,
        "axis_mm": axis - base,
    }


def side_rectangles(
    path: Path, part: str, xmin: float, xmax: float, low: float, high: float,
) -> list[list[float]]:
    """Slice orthogonal walls in the rod height band, clipping to the sampled X window."""
    vertices = part_vertices(path, part)
    middle = (low + high) / 2
    spans = []
    for tri in zip(vertices, vertices, vertices, strict=True):
        xs, ys, zs = zip(*tri)
        if max(xs) < xmin or min(xs) > xmax or max(zs) < low or min(zs) > high:
            continue
        # Any change of section in this band invalidates a single plan projection.
        if any(low <= z <= high for z in zs) or (len(set(xs)) > 1 and len(set(ys)) > 1):
            raise SchemaValidationError(f"D02 {part} varies inside the rod height band")
        if min(ys) != max(ys):
            continue
        # Intersect each side triangle with a horizontal plane. A diagonal
        # shared by two triangles must split a span, not duplicate it.
        cuts = []
        for a, b in zip(tri, tri[1:] + tri[:1]):
            if (a[2] < middle) != (b[2] < middle):
                t = (middle - a[2]) / (b[2] - a[2])
                cuts.append(round(a[0] + t * (b[0] - a[0]), 6))
        left, right = max(xmin, min(cuts)), min(xmax, max(cuts))
        if left < right:
            spans.append((left, right, ys[0]))

    edges = sorted({x for left, right, _ in spans for x in (left, right)})
    rectangles: list[list[float]] = []
    for left, right in zip(edges, edges[1:]):
        ys = sorted(y for a, b, y in spans if a <= left and b >= right)
        if len(ys) % 2 or len(ys) != len(set(ys)):
            raise SchemaValidationError(f"Open or duplicate D02 {part} side boundary")
        for near, far in zip(ys[::2], ys[1::2]):
            prev = next((r for r in rectangles if r[1:] == [near, left, far]), None)
            if prev is None:
                rectangles.append([left, near, right, far])
            else:
                prev[2] = right
    # The plan compares one guard and one post on the chosen side.
    if len(rectangles) != 2 or not rectangles[0][3] < 0 < rectangles[1][1]:
        raise SchemaValidationError(f"Expected a single D02 {part} section on each side")
    return rectangles


def rod_contacts(
    obstacles: dict[str, list[list[float]]], rod: dict[str, float], x: float, y: float,
    blade: int, mode: str, direction: int,
) -> list[str]:
    """Rotate the entire tool around the selected alignment, including its shared back."""
    back = x + direction * BLADES_MM[blade][0] / 2
    x0, x1 = sorted((back, back - direction * rod["width_mm"]))
    anchor = CENTERS_X[blade] if mode == "tip" else (CENTERS_X[0] + CENTERS_X[-1]) / 2
    y0, y1 = sorted(y + direction * (rod[key] - anchor) for key in ("start_mm", "end_mm"))
    return [
        part for part, rectangles in obstacles.items()
        if any(x0 <= right and x1 >= left and y0 <= high and y1 >= low
               for left, low, right, high in rectangles)
    ]


def guard_report(model: Path, gauge: Path, fit: dict[str, Any]) -> dict[str, Any]:
    rod = rod_geometry(gauge)
    slats = fit["preview"]["slats_x_min_max_z_mm"]
    screen = fit["opening_screen"]
    centers = [
        (left + (x0 + x1) / 2, (y0 + y1) / 2)
        for left, _, _ in slats for x0, y0, x1, y1 in screen["slot_rectangles_mm"]
    ]
    if not centers or len(centers) != screen["slots"]["count"]:
        raise SchemaValidationError("D02 slot map missing or incomplete")
    # Enclose all rod heights, even if a blade would stop before the underside.
    datum = slats[0][2] + SHOULDER_Y - rod["axis_mm"]
    half = rod["width_mm"] / 2
    low = datum + min(LENGTHS) - fit["slot_depth"]["slat_thickness_mm"] - half
    high = datum + max(LENGTHS) + START_ABOVE + half
    xmin = min(x for x, _ in centers) - rod["width_mm"]
    xmax = max(x for x, _ in centers) + rod["width_mm"]
    obstacles = {
        part: side_rectangles(model, part, xmin, xmax, low, high) for part in ("safety_guard", "frame")
    }
    cases = []
    for direction in (1, -1):
        for mode in ("tip", "row"):
            for blade, (width, _) in enumerate(BLADES_MM):
                contacts: dict[str, list[int]] = {part: [] for part in obstacles}
                for slot, (x, y) in enumerate(centers, 1):
                    for part in rod_contacts(obstacles, rod, x, y, blade, mode, direction):
                        contacts[part].append(slot)
                cases.append({
                    "direction_y": direction, "mode": mode, "blade_mm": width,
                    "slots_by_part": contacts,
                })
    return {
        "rod": rod, "height_band_mm": [low, high], "side_rectangles_mm": obstacles,
        "placements": len(cases) * len(centers), "cases": cases,
    }
