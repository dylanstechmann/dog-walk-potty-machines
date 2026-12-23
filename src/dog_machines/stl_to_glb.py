"""Zero-dependency binary STL parser and multi-node glTF 2.0 (.glb) assembler.

Transforms OpenSCAD right-handed Z-up millimeters into Godot right-handed Y-up meters
via the pure rotation + uniform scale:
    (x, y, z)_mm -> (x / 1000.0, z / 1000.0, -y / 1000.0)_m
Determinant is +1 (exact -90 deg X rotation), preserving outward CCW winding.
"""

from __future__ import annotations

import json
import math
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

GLB_MAGIC = 0x46546C67
GLB_VERSION = 2
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942
COMPONENT_TYPE_FLOAT = 5126
ARRAY_BUFFER = 34962


@dataclass(frozen=True)
class PartSpec:
    name: str
    stl_path: Path
    rgba: tuple[float, float, float, float]
    metallic: float = 0.25
    roughness: float = 0.55
    pivot_mm: tuple[float, float, float] = (0.0, 0.0, 0.0)
    explode_dir_mm: tuple[float, float, float] = (0.0, 0.0, 0.0)
    double_sided: bool = False
    node_offset_mm: tuple[float, float, float] = (0.0, 0.0, 0.0)


@dataclass(frozen=True)
class StlMesh:
    triangles: tuple[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]], ...]
    bounds_min_mm: tuple[float, float, float]
    bounds_max_mm: tuple[float, float, float]

    @property
    def triangle_count(self) -> int:
        return len(self.triangles)


@dataclass(frozen=True)
class GlbBuildReport:
    output_path: Path
    part_names: tuple[str, ...]
    total_triangles: int
    part_bounds_mm: dict[str, dict[str, list[float]]]
    overall_bounds_mm: dict[str, list[float]]
    file_size_bytes: int


def scad_mm_to_godot_m(pt_mm: tuple[float, float, float]) -> tuple[float, float, float]:
    """Convert OpenSCAD Z-up millimeters to Godot Y-up meters (right-handed, det=+1)."""
    x, y, z = pt_mm
    return (round(x * 0.001, 7) + 0.0, round(z * 0.001, 7) + 0.0, round(-y * 0.001, 7) + 0.0)


def parse_binary_stl(path: Path) -> StlMesh:
    """Parse a binary STL file, failing closed on empty, missing, or truncated data."""
    if not path.exists():
        raise ValueError(f"STL file does not exist: {path}")
    data = path.read_bytes()
    if len(data) < 84:
        raise ValueError(f"Binary STL too short ({len(data)} bytes): {path}")

    tri_count = struct.unpack_from("<I", data, 80)[0]
    if tri_count == 0:
        raise ValueError(f"Binary STL has 0 triangles (empty geometry): {path}")

    expected_len = 84 + tri_count * 50
    if len(data) < expected_len:
        raise ValueError(
            f"Binary STL truncated: expected {expected_len} bytes for {tri_count} triangles, "
            f"got {len(data)} bytes ({path})"
        )

    triangles: list[
        tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]
    ] = []
    min_x = min_y = min_z = math.inf
    max_x = max_y = max_z = -math.inf

    offset = 84
    for _ in range(tri_count):
        # Skip 3-float STL header normal; recompute exact normals from triangle vertices
        v0x, v0y, v0z, v1x, v1y, v1z, v2x, v2y, v2z = struct.unpack_from(
            "<9f", data, offset + 12
        )
        offset += 50
        p0 = (v0x, v0y, v0z)
        p1 = (v1x, v1y, v1z)
        p2 = (v2x, v2y, v2z)
        for px, py, pz in (p0, p1, p2):
            if not (math.isfinite(px) and math.isfinite(py) and math.isfinite(pz)):
                raise ValueError(f"Non-finite vertex coordinate in STL: {path}")
            if px < min_x:
                min_x = px
            if py < min_y:
                min_y = py
            if pz < min_z:
                min_z = pz
            if px > max_x:
                max_x = px
            if py > max_y:
                max_y = py
            if pz > max_z:
                max_z = pz
        triangles.append((p0, p1, p2))

    return StlMesh(
        triangles=tuple(triangles),
        bounds_min_mm=(min_x, min_y, min_z),
        bounds_max_mm=(max_x, max_y, max_z),
    )


def _pad4(buf: bytearray, pad_byte: bytes) -> None:
    rem = len(buf) % 4
    if rem:
        buf.extend(pad_byte * (4 - rem))


def build_glb_from_parts(
    parts: list[PartSpec],
    output_glb: Path,
    root_name: str = "machine_root",
) -> GlbBuildReport:
    """Pack one or more binary STL subassemblies into a single valid glTF 2.0 .glb file."""
    if not parts:
        raise ValueError("build_glb_from_parts requires at least one PartSpec")

    bin_buf = bytearray()
    buffer_views: list[dict[str, Any]] = []
    accessors: list[dict[str, Any]] = []
    materials: list[dict[str, Any]] = []
    meshes: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = [
        {"name": root_name, "children": list(range(1, len(parts) + 1))}
    ]

    total_triangles = 0
    part_bounds_mm: dict[str, dict[str, list[float]]] = {}
    overall_min = [math.inf, math.inf, math.inf]
    overall_max = [-math.inf, -math.inf, -math.inf]

    for idx, spec in enumerate(parts):
        stl = parse_binary_stl(spec.stl_path)
        total_triangles += stl.triangle_count
        ox, oy, oz = spec.node_offset_mm
        world_min_mm = (
            stl.bounds_min_mm[0] + ox,
            stl.bounds_min_mm[1] + oy,
            stl.bounds_min_mm[2] + oz,
        )
        world_max_mm = (
            stl.bounds_max_mm[0] + ox,
            stl.bounds_max_mm[1] + oy,
            stl.bounds_max_mm[2] + oz,
        )
        part_bounds_mm[spec.name] = {
            "min": [round(v, 3) for v in world_min_mm],
            "max": [round(v, 3) for v in world_max_mm],
        }
        for axis in range(3):
            if world_min_mm[axis] < overall_min[axis]:
                overall_min[axis] = world_min_mm[axis]
            if world_max_mm[axis] > overall_max[axis]:
                overall_max[axis] = world_max_mm[axis]

        pivot_m = scad_mm_to_godot_m(spec.pivot_mm)
        offset_m = scad_mm_to_godot_m(spec.node_offset_mm)
        node_trans_m = (
            round(pivot_m[0] + offset_m[0], 7) + 0.0,
            round(pivot_m[1] + offset_m[1], 7) + 0.0,
            round(pivot_m[2] + offset_m[2], 7) + 0.0,
        )
        explode_m = scad_mm_to_godot_m(spec.explode_dir_mm)

        pos_bytes = bytearray()
        norm_bytes = bytearray()
        pos_min = [math.inf, math.inf, math.inf]
        pos_max = [-math.inf, -math.inf, -math.inf]

        for p0_mm, p1_mm, p2_mm in stl.triangles:
            g0 = (
                p0_mm[0] * 0.001 - pivot_m[0],
                p0_mm[2] * 0.001 - pivot_m[1],
                -p0_mm[1] * 0.001 - pivot_m[2],
            )
            g1 = (
                p1_mm[0] * 0.001 - pivot_m[0],
                p1_mm[2] * 0.001 - pivot_m[1],
                -p1_mm[1] * 0.001 - pivot_m[2],
            )
            g2 = (
                p2_mm[0] * 0.001 - pivot_m[0],
                p2_mm[2] * 0.001 - pivot_m[1],
                -p2_mm[1] * 0.001 - pivot_m[2],
            )
            ux, uy, uz = g1[0] - g0[0], g1[1] - g0[1], g1[2] - g0[2]
            vx, vy, vz = g2[0] - g0[0], g2[1] - g0[1], g2[2] - g0[2]
            nx = uy * vz - uz * vy
            ny = uz * vx - ux * vz
            nz = ux * vy - uy * vx
            mag = math.sqrt(nx * nx + ny * ny + nz * nz)
            if mag > 1e-12:
                nx, ny, nz = nx / mag, ny / mag, nz / mag
            else:
                nx, ny, nz = 0.0, 1.0, 0.0

            for gx, gy, gz in (g0, g1, g2):
                packed_pos = struct.pack("<3f", gx, gy, gz)
                qx, qy, qz = struct.unpack("<3f", packed_pos)
                pos_bytes += packed_pos
                norm_bytes += struct.pack("<3f", nx, ny, nz)
                if qx < pos_min[0]:
                    pos_min[0] = qx
                if qy < pos_min[1]:
                    pos_min[1] = qy
                if qz < pos_min[2]:
                    pos_min[2] = qz
                if qx > pos_max[0]:
                    pos_max[0] = qx
                if qy > pos_max[1]:
                    pos_max[1] = qy
                if qz > pos_max[2]:
                    pos_max[2] = qz

        vert_count = stl.triangle_count * 3

        _pad4(bin_buf, b"\x00")
        pos_bv_idx = len(buffer_views)
        pos_offset = len(bin_buf)
        bin_buf.extend(pos_bytes)
        buffer_views.append(
            {
                "buffer": 0,
                "byteOffset": pos_offset,
                "byteLength": len(pos_bytes),
                "target": ARRAY_BUFFER,
            }
        )
        pos_acc_idx = len(accessors)
        accessors.append(
            {
                "bufferView": pos_bv_idx,
                "componentType": COMPONENT_TYPE_FLOAT,
                "count": vert_count,
                "type": "VEC3",
                "min": [float(v) for v in pos_min],
                "max": [float(v) for v in pos_max],
            }
        )

        _pad4(bin_buf, b"\x00")
        norm_bv_idx = len(buffer_views)
        norm_offset = len(bin_buf)
        bin_buf.extend(norm_bytes)
        buffer_views.append(
            {
                "buffer": 0,
                "byteOffset": norm_offset,
                "byteLength": len(norm_bytes),
                "target": ARRAY_BUFFER,
            }
        )
        norm_acc_idx = len(accessors)
        accessors.append(
            {
                "bufferView": norm_bv_idx,
                "componentType": COMPONENT_TYPE_FLOAT,
                "count": vert_count,
                "type": "VEC3",
            }
        )

        r, g, b, a = spec.rgba
        mat: dict[str, Any] = {
            "name": f"mat_{spec.name}",
            "pbrMetallicRoughness": {
                "baseColorFactor": [float(r), float(g), float(b), float(a)],
                "metallicFactor": float(spec.metallic),
                "roughnessFactor": float(spec.roughness),
            },
        }
        if a < 0.999:
            mat["alphaMode"] = "BLEND"
            mat["doubleSided"] = True
        elif spec.double_sided:
            mat["doubleSided"] = True
        mat_idx = len(materials)
        materials.append(mat)

        mesh_idx = len(meshes)
        meshes.append(
            {
                "name": f"mesh_{spec.name}",
                "primitives": [
                    {
                        "attributes": {
                            "POSITION": pos_acc_idx,
                            "NORMAL": norm_acc_idx,
                        },
                        "material": mat_idx,
                    }
                ],
            }
        )

        node_obj: dict[str, Any] = {
            "name": spec.name,
            "mesh": mesh_idx,
            "translation": [float(node_trans_m[0]), float(node_trans_m[1]), float(node_trans_m[2])],
            "extras": {
                "explode_offset_m": [float(explode_m[0]), float(explode_m[1]), float(explode_m[2])],
                "bounds_mm": part_bounds_mm[spec.name],
            },
        }
        nodes.append(node_obj)

    _pad4(bin_buf, b"\x00")

    gltf_doc: dict[str, Any] = {
        "asset": {
            "version": "2.0",
            "generator": "dog-walk-potty-machines/stl_to_glb.py",
        },
        "scene": 0,
        "scenes": [{"name": "machine_scene", "nodes": [0]}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materials,
        "buffers": [{"byteLength": len(bin_buf)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }

    json_bytes = bytearray(json.dumps(gltf_doc, separators=(",", ":")).encode("utf-8"))
    _pad4(json_bytes, b" ")

    total_length = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    header = struct.pack("<III", GLB_MAGIC, GLB_VERSION, total_length)
    json_hdr = struct.pack("<II", len(json_bytes), CHUNK_JSON)
    bin_hdr = struct.pack("<II", len(bin_buf), CHUNK_BIN)

    output_glb.parent.mkdir(parents=True, exist_ok=True)
    output_glb.write_bytes(header + json_hdr + bytes(json_bytes) + bin_hdr + bytes(bin_buf))

    return GlbBuildReport(
        output_path=output_glb,
        part_names=tuple(p.name for p in parts),
        total_triangles=total_triangles,
        part_bounds_mm=part_bounds_mm,
        overall_bounds_mm={
            "min": [round(v, 3) for v in overall_min],
            "max": [round(v, 3) for v in overall_max],
        },
        file_size_bytes=total_length,
    )
