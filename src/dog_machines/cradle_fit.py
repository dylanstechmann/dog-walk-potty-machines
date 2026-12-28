"""Level cradle previews over the upper slats of the deployed, stationary belt meshes."""

from __future__ import annotations

import json
import math
import struct
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from dog_machines.schemas import SchemaValidationError
from dog_machines.stl_to_glb import CHUNK_BIN, CHUNK_JSON, COMPONENT_TYPE_FLOAT, GLB_MAGIC, GLB_VERSION

# cad/test_rig/ctp_test_rig.scad: four circular pads on a 360 × 300 mm rectangle.
PAD_RADIUS_MM = 30.0
PAD_X_MM = 180.0
PAD_Y_MM = 150.0


def _reject_json_constant(val: str) -> Any:
    raise ValueError(f"non-standard JSON constant {val!r}")


def part_vertices(path: Path, name: str) -> Iterator[tuple[float, float, float]]:
    """Read an unindexed, translated part written by this project's STL-to-GLB exporter."""
    data = path.read_bytes()
    try:
        magic, version, length, n, kind = struct.unpack_from("<5I", data)
        if (magic, version, length, kind) != (GLB_MAGIC, GLB_VERSION, len(data), CHUNK_JSON):
            raise ValueError("invalid GLB header")
        doc = json.loads(data[20 : 20 + n], parse_constant=_reject_json_constant)
        if not isinstance(doc, dict):
            raise ValueError("GLB JSON root must be an object")
        size, kind = struct.unpack_from("<II", data, 20 + n)
        if kind != CHUNK_BIN or size != len(data) - 28 - n:
            raise ValueError("invalid binary chunk")
        (node,) = (part for part in doc["nodes"] if part["name"] == name)
        root = doc["nodes"][0]
        if any(k in root for k in ("scale", "rotation", "matrix", "translation")) or any(
            k in node for k in ("scale", "rotation", "matrix")
        ):
            raise ValueError("unexpected node transform")
        dx, dy, dz = node["translation"]
        (prim,) = doc["meshes"][node["mesh"]]["primitives"]
        acc = doc["accessors"][prim["attributes"]["POSITION"]]
        view = doc["bufferViews"][acc["bufferView"]]
        start = view["byteOffset"]
        count = acc["count"]
        if (
            "indices" in prim or prim.get("mode", 4) != 4 or acc["type"] != "VEC3"
            or acc["componentType"] != COMPONENT_TYPE_FLOAT or acc.get("byteOffset", 0) != 0
            or view.get("byteStride", 12) != 12 or view["buffer"] != 0
            or count <= 0 or count % 3 or view["byteLength"] != 12 * count
            or start < 0 or start + 12 * count > size
        ):
            raise ValueError("unexpected vertex layout")
        # Undo the pivot translation and Y-up conversion. Round away float32 noise.
        for i in range(count):
            x, y, z = struct.unpack_from("<3f", data, 28 + n + start + 12 * i)
            if not all(math.isfinite(v) for v in (x + dx, y + dy, z + dz)):
                raise ValueError("non-finite vertex")
            yield round((x + dx) * 1000, 3), round(-(z + dz) * 1000, 3), round((y + dy) * 1000, 3)
    except (IndexError, KeyError, TypeError, ValueError, struct.error) as exc:
        raise SchemaValidationError(f"{path.name}: cannot read {name} mesh ({exc})") from exc


# The OpenSCAD cylinders use $fn = 24. Use that polygon, including its flat edges.
PAD_SIDES = 24
Point = tuple[float, float]
Triangle = tuple[Point, Point, Point]
PAD = [
    (PAD_RADIUS_MM * math.cos(i * math.tau / PAD_SIDES), PAD_RADIUS_MM * math.sin(i * math.tau / PAD_SIDES))
    for i in range(PAD_SIDES)
]


def _area(vertices: list[Point] | Triangle) -> float:
    return abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(vertices, vertices[1:] + vertices[:1]))) / 2


PAD_AREA_MM2 = _area(PAD)


def _top_rectangles(faces: list[Triangle], origin: float) -> list[list[float]]:
    """Cancel shared edges and fill alternating bands of each orthogonal slat, preserving holes.

    Coordinates are [x0, y0, x1, y1] in mm, local to the left edge and belt centerline.
    This removes dependence on the exporter’s choice of triangulation diagonal.
    """
    edges = Counter(
        tuple(sorted((a, b))) for tri in faces for a, b in zip(tri, tri[1:] + tri[:1])
    )
    horizontal = []
    for ((x0, y0), (x1, y1)), count in edges.items():
        if count == 2:
            continue
        if count != 1 or (x0 != x1 and y0 != y1):
            raise SchemaValidationError("Expected a non-overlapping orthogonal slat outline")
        if y0 == y1:
            horizontal.append((x0, x1, y0))

    cuts = sorted({x for x0, x1, _ in horizontal for x in (x0, x1)})
    rects = []
    for left, right in zip(cuts, cuts[1:]):
        ys = sorted(y for x0, x1, y in horizontal if x0 <= left and x1 >= right)
        if len(ys) % 2:
            raise SchemaValidationError("Open slat boundary")
        for low, high in zip(ys[::2], ys[1::2]):
            rects.append([round(left - origin, 3), low, round(right - origin, 3), high])
    area = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in rects)
    if not rects or abs(area - sum(map(_area, faces))) > 1e-5:
        raise SchemaValidationError("Slat outline and upper triangles disagree")
    return rects


def _pad_overlap(x0: float, y0: float, x1: float, y1: float) -> float:
    """Clip the pad to a material rectangle in pad-local coordinates."""
    if x0 >= PAD_RADIUS_MM or y0 >= PAD_RADIUS_MM or x1 <= -PAD_RADIUS_MM or y1 <= -PAD_RADIUS_MM:
        return 0.0
    points = PAD
    for axis, edge, sign in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        if sign * edge <= -PAD_RADIUS_MM:
            continue
        clipped = []
        a = points[-1]
        for b in points:
            inside = sign * (b[axis] - edge) >= 0
            if inside != (sign * (a[axis] - edge) >= 0):
                t = (edge - a[axis]) / (b[axis] - a[axis])
                clipped.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            if inside:
                clipped.append(b)
            a = b
        if len(clipped) < 3:
            return 0.0
        points = clipped
    return _area(points)


def project_pads(slats: list[list[float]], rectangles: list[list[float]], x: float) -> dict[str, Any]:
    """Compute four footprint partitions at one rigid, horizontal pose. No pressure model."""
    overlaps: dict[str, dict[float, float]] = {}
    for end, dx in (("rear", -PAD_X_MM), ("front", PAD_X_MM)):
        for side, y in (("left", PAD_Y_MM), ("right", -PAD_Y_MM)):
            by_height: dict[float, float] = {}
            for left, right, top in slats:
                if left >= x + dx + PAD_RADIUS_MM or right <= x + dx - PAD_RADIUS_MM:
                    continue
                offset = left - (x + dx)
                for x0, y0, x1, y1 in rectangles:
                    area = _pad_overlap(x0 + offset, y0 - y, x1 + offset, y1 - y)
                    if area > 1e-8:
                        by_height[top] = by_height.get(top, 0.0) + area
            if not by_height or sum(by_height.values()) > PAD_AREA_MM2 + 1e-6:
                raise SchemaValidationError(f"Invalid slat coverage beneath {end} {side} pad at {x} mm")
            overlaps[f"{end}_{side}"] = by_height

    base = max(max(hits) for hits in overlaps.values())
    pads = {}
    for key, hits in overlaps.items():
        at_plane = hits.get(base, 0.0)
        total = sum(hits.values())
        pads[key] = {
            "gap_mm": round(base - max(hits), 3),
            "at_plane_mm2": round(at_plane, 4),
            "below_mm2": round(total - at_plane, 4),
            "opening_mm2": round(max(0.0, PAD_AREA_MM2 - total), 4),
        }
    return {
        "center_x_mm": x,
        "base_z_mm": base,
        "rear_gap_mm": min(pads["rear_left"]["gap_mm"], pads["rear_right"]["gap_mm"]),
        "front_gap_mm": min(pads["front_left"]["gap_mm"], pads["front_right"]["gap_mm"]),
        "pads": pads,
        "at_plane_pct": round(100 * sum(h.get(base, 0.0) for h in overlaps.values()) / (4 * PAD_AREA_MM2), 4),
    }


def belt_preview(path: Path, height_mm: float, width_mm: float) -> dict[str, Any]:
    """Extract deployed top slats and project each pad at 1% steps across the available travel."""
    vertices = part_vertices(path, "belt")
    spans = []
    for a, b, c in zip(vertices, vertices, vertices, strict=True):
        if a[2] < height_mm or not a[2] == b[2] == c[2]:
            continue
        if (b[0] - a[0]) * (c[1] - a[1]) <= (b[1] - a[1]) * (c[0] - a[0]):
            continue
        xs, ys, _ = zip(a, b, c)
        spans.append((min(xs), max(xs), min(ys), max(ys), a[2], (a[:2], b[:2], c[:2])))

    slats: list[list[float]] = []
    groups: list[list[Triangle]] = []
    for left, right, low, high, top, face in sorted(spans):
        if slats and left <= slats[-1][1]:
            prev = slats[-1]
            if prev[4] != top:
                raise SchemaValidationError(f"{path.name}: overlapping belt surfaces")
            prev[1:4] = max(prev[1], right), min(prev[2], low), max(prev[3], high)
        else:
            slats.append([left, right, low, high, top])
            groups.append([])
        groups[-1].append(face)
    if not slats or slats[0][4] != height_mm or any(
        s[2] != -width_mm / 2 or s[3] != width_mm / 2 for s in slats
    ):
        raise SchemaValidationError(f"{path.name}: slat surface disagrees with deck profile")

    # Store the common top pattern once, only after checking every slat.
    patterns = [_top_rectangles(group, s[0]) for group, s in zip(groups, slats, strict=True)]
    if any(pattern != patterns[0] for pattern in patterns):
        raise SchemaValidationError(f"{path.name}: inconsistent slat top patterns")
    half_len = PAD_X_MM + PAD_RADIUS_MM
    start = slats[0][0] + half_len
    end = slats[-1][1] - half_len
    if end < start or width_mm < 2 * (PAD_Y_MM + PAD_RADIUS_MM):
        raise SchemaValidationError(f"{path.name}: cradle outside slat span")

    tops = [[s[0], s[1], s[4]] for s in slats]
    sweep = [project_pads(tops, patterns[0], round(start + i * (end - start) / 100, 3)) for i in range(101)]
    return {
        "slat_span_mm": round(slats[-1][1] - slats[0][0], 3),
        "slats_x_min_max_z_mm": tops,
        "slat_top_rectangles_mm": patterns[0],
        "pad_offset_x_mm": PAD_X_MM,
        "pad_offset_y_mm": PAD_Y_MM,
        "pad_radius_mm": PAD_RADIUS_MM,
        "pad_sides": PAD_SIDES,
        "pad_area_mm2": round(PAD_AREA_MM2, 4),
        "travel_x_mm": [start, end],
        "sweep_at_plane_pct": [pose["at_plane_pct"] for pose in sweep],
        "poses": {"rear": sweep[10], "center": sweep[50], "front": sweep[90]},
        "contact_verified": False,
    }
