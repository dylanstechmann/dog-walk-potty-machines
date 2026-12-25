"""Level cradle previews over the upper slats of the deployed, stationary belt meshes."""

from __future__ import annotations

import json
import math
import struct
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from dog_machines.schemas import SchemaValidationError
from dog_machines.stl_to_glb import CHUNK_BIN, CHUNK_JSON, COMPONENT_TYPE_FLOAT, GLB_MAGIC, GLB_VERSION

# cad/test_rig/ctp_test_rig.scad: four circular pads on a 360 × 300 mm rectangle.
PAD_RADIUS_MM = 30.0
PAD_X_MM = 180.0
PAD_Y_MM = 150.0


def _belt_vertices(path: Path) -> Iterator[tuple[float, float, float]]:
    """Read only the unindexed, translated belt written by this project's STL-to-GLB exporter."""
    data = path.read_bytes()
    try:
        magic, version, length, n, kind = struct.unpack_from("<5I", data)
        if (magic, version, length, kind) != (GLB_MAGIC, GLB_VERSION, len(data), CHUNK_JSON):
            raise ValueError("invalid GLB header")
        doc = json.loads(data[20 : 20 + n])
        size, kind = struct.unpack_from("<II", data, 20 + n)
        if kind != CHUNK_BIN or size != len(data) - 28 - n:
            raise ValueError("invalid binary chunk")
        (node,) = (part for part in doc["nodes"] if part["name"] == "belt")
        root = doc["nodes"][0]
        if any(k in root for k in ("scale", "rotation", "matrix", "translation")) or any(
            k in node for k in ("scale", "rotation", "matrix")
        ):
            raise ValueError("unexpected belt transform")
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
            raise ValueError("unexpected belt vertex layout")
        # Undo the pivot translation and Y-up conversion. Round away float32 noise.
        for i in range(count):
            x, y, z = struct.unpack_from("<3f", data, 28 + n + start + 12 * i)
            if not all(math.isfinite(v) for v in (x + dx, y + dy, z + dz)):
                raise ValueError("non-finite belt vertex")
            yield round((x + dx) * 1000, 3), round(-(z + dz) * 1000, 3), round((y + dy) * 1000, 3)
    except (IndexError, KeyError, TypeError, ValueError, struct.error) as exc:
        raise SchemaValidationError(f"{path.name}: cannot read belt mesh ({exc})") from exc


def belt_preview(path: Path, height_mm: float, width_mm: float) -> dict[str, Any]:
    """Extract horizontal top faces. Project across the slat width, bridging drainage slots."""
    vertices = _belt_vertices(path)
    spans = []
    for a, b, c in zip(vertices, vertices, vertices, strict=True):
        if a[2] < height_mm or not a[2] == b[2] == c[2]:
            continue
        if (b[0] - a[0]) * (c[1] - a[1]) <= (b[1] - a[1]) * (c[0] - a[0]):
            continue  # downward face
        xs, ys, _ = zip(a, b, c)
        spans.append((min(xs), max(xs), min(ys), max(ys), a[2]))

    # Merge triangulated or perforated slats, preserving gaps between adjacent slats.
    slats: list[list[float]] = []
    for left, right, low, high, top in sorted(spans):
        if slats and left <= slats[-1][1]:
            prev = slats[-1]
            if prev[4] != top:
                raise SchemaValidationError(f"{path.name}: overlapping belt surfaces")
            prev[1:4] = max(prev[1], right), min(prev[2], low), max(prev[3], high)
        else:
            slats.append([left, right, low, high, top])
    if not slats or slats[0][4] != height_mm or any(
        s[2] != -width_mm / 2 or s[3] != width_mm / 2 for s in slats
    ):
        raise SchemaValidationError(f"{path.name}: slat surface disagrees with deck profile")

    half_len = PAD_X_MM + PAD_RADIUS_MM
    start = slats[0][0] + half_len
    end = slats[-1][1] - half_len
    if end < start or width_mm < 2 * (PAD_Y_MM + PAD_RADIUS_MM):
        raise SchemaValidationError(f"{path.name}: cradle outside slat span")
    poses = {}
    for name, fraction in (("rear", 0.1), ("center", 0.5), ("front", 0.9)):
        x = round(start + fraction * (end - start), 3)
        tops = []
        for pad_x in (x - PAD_X_MM, x + PAD_X_MM):
            hits = [
                top for left, right, _, _, top in slats
                if left < pad_x + PAD_RADIUS_MM and right > pad_x - PAD_RADIUS_MM
            ]
            if not hits:
                raise SchemaValidationError(f"{path.name}: no slat under {name} pads")
            tops.append(max(hits))
        poses[name] = {
            "center_x_mm": x,
            "base_z_mm": max(tops),
            "rear_gap_mm": round(max(tops) - tops[0], 3),
            "front_gap_mm": round(max(tops) - tops[1], 3),
        }
    return {
        "slat_span_mm": round(slats[-1][1] - slats[0][0], 3),
        "slats_x_min_max_z_mm": [[s[0], s[1], s[4]] for s in slats],
        "pad_offset_x_mm": PAD_X_MM,
        "pad_radius_mm": PAD_RADIUS_MM,
        "poses": poses,
        "contact_verified": False,
    }
