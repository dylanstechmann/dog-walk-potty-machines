"""D02 rigid tip sweeps through the drainage slots of the stationary CAD model."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from dog_machines.cradle_fit import part_vertices
from dog_machines.gauge_approach import CENTERS_X, LENGTHS, START_ABOVE
from dog_machines.opening_fit import BLADES_MM
from dog_machines.schemas import SchemaValidationError

Point = tuple[float, float, float]
Triangle = tuple[Point, Point, Point]
Face = tuple[str, Triangle]


def _faces(path: Path, part: str) -> list[Triangle]:
    vertices = part_vertices(path, part)
    return list(zip(vertices, vertices, vertices, strict=True))


def _underside(belt: list[Triangle], slats: list[list[float]]) -> float:
    """Find the common downward-facing plane beneath every D02 slat.

    End slats merge with the rollers, so their underside can be only partially exposed.
    """
    levels: dict[float, set[int]] = defaultdict(set)
    for a, b, c in belt:
        if not a[2] == b[2] == c[2]:
            continue
        if (b[0] - a[0]) * (c[1] - a[1]) >= (b[1] - a[1]) * (c[0] - a[0]):
            continue
        left, right = min(a[0], b[0], c[0]), max(a[0], b[0], c[0])
        for i, (x0, x1, z) in enumerate(slats):
            if x0 <= left and right <= x1 and a[2] < z:
                levels[a[2]].add(i)
                break
    candidates = [z for z, indices in levels.items() if len(indices) == len(slats)]
    if len(candidates) != 1 or len({s[2] for s in slats}) != 1:
        raise SchemaValidationError("D02 needs a common slat top and underside")
    return candidates[0]


def tip_peak(triangle: Triangle, x0: float, x1: float, y0: float, y1: float) -> float | None:
    """Highest Z under a closed tip rectangle, retaining edge and corner touches.

    Clip in 3D so slopes, vertical faces and partial overlaps survive. The maximum
    of the linear height on the clipped polygon occurs at one of its vertices.
    """
    points = list(triangle)
    for axis, edge, sign in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        clipped = []
        a = points[-1]
        for b in points:
            inside = sign * (b[axis] - edge) >= 0
            if inside != (sign * (a[axis] - edge) >= 0):
                t = (edge - a[axis]) / (b[axis] - a[axis])
                clipped.append((
                    a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2]),
                ))
            if inside:
                clipped.append(b)
            a = b
        if not clipped:
            return None
        points = clipped
    return max(p[2] for p in points)


def depth_stop(
    faces: list[Face], center: Point, selected: int, center_row: bool, thickness: float,
) -> dict[str, Any]:
    """The selected tip moves down until any tip touches or it reaches the underside."""
    x, y, top = center
    back = x + BLADES_MM[selected][0] / 2
    anchor = (CENTERS_X[0] + CENTERS_X[-1]) / 2 if center_row else CENTERS_X[selected]
    stop = thickness
    hits: set[tuple[float, str, float]] = set()
    for i, (blade, span) in enumerate(BLADES_MM):
        cy = y + CENTERS_X[i] - anchor
        for part, triangle in faces:
            peak = tip_peak(triangle, back - blade, back, cy - span / 2, cy + span / 2)
            if peak is None:
                continue
            depth = top - peak + LENGTHS[selected] - LENGTHS[i]
            if depth > stop + 1e-8:
                continue
            if depth < -START_ABOVE:
                raise SchemaValidationError("D02 tip sweep starts below a modeled surface")
            if depth < stop - 1e-8:
                hits.clear()
                stop = depth
            surface = "slat" if part == "belt" and abs(peak - top) < 1e-8 else part
            hits.add((blade, surface, round(top - peak, 3)))
    return {
        "depth_mm": round(stop, 3),
        "contacts": [
            {"blade_mm": blade, "surface": surface, "surface_depth_mm": depth}
            for blade, surface, depth in sorted(hits)
        ],
    }


def slot_depth_report(path: Path, preview: dict[str, Any], screen: dict[str, Any]) -> dict[str, Any]:
    slats = preview["slats_x_min_max_z_mm"]
    belt = _faces(path, "belt")
    bottom = _underside(belt, slats)
    thickness = round(slats[0][2] - bottom, 3)
    # No blade can descend farther than the underside plus the difference in lengths.
    floor = bottom - (max(LENGTHS) - min(LENGTHS))
    faces = []
    for part, triangles in (("belt", belt), ("frame", _faces(path, "frame"))):
        for triangle in triangles:
            xs, ys, zs = zip(*triangle)
            if max(zs) >= floor:
                faces.append((min(xs), max(xs), min(ys), max(ys), part, triangle))

    profiles: list[dict[str, Any]] = []
    profile_ids = []
    extent_x = max(b[0] for b in BLADES_MM)
    extent_y = max(CENTERS_X) - min(CENTERS_X) + max(b[1] for b in BLADES_MM) / 2
    for left, _, top in slats:
        for x0, y0, x1, y1 in screen["slot_rectangles_mm"]:
            x, y = left + (x0 + x1) / 2, (y0 + y1) / 2
            nearby = [
                (part, tri) for xl, xr, yl, yr, part, tri in faces
                if xl <= x + extent_x and xr >= x - extent_x and yl <= y + extent_y and yr >= y - extent_y
            ]
            profile = {
                mode: [depth_stop(nearby, (x, y, top), i, mode == "row", thickness) for i in range(len(BLADES_MM))]
                for mode in ("tip", "row")
            }
            if profile not in profiles:
                profiles.append(profile)
            profile_ids.append(profiles.index(profile))
    if not profiles or len(profile_ids) != screen["slots"]["count"]:
        raise SchemaValidationError("D02 drainage slot count disagrees with the depth sweep")
    return {"slat_thickness_mm": thickness, "profiles": profiles, "profile_by_slot": profile_ids}
