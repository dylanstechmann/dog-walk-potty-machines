"""Unit tests for pure-Python binary STL parsing and glTF 2.0 (.glb) packing."""

from __future__ import annotations

import json
import re
import struct
import tempfile
import unittest
from pathlib import Path

from dog_machines.stl_to_glb import (
    PartSpec,
    build_glb_from_parts,
    parse_binary_stl,
    scad_mm_to_godot_m,
)


def _write_box_binary_stl(
    path: Path,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
) -> None:
    """Write a watertight 12-triangle axis-aligned box as a binary STL (outward CCW)."""
    v = [
        (x0, y0, z0),  # 0
        (x1, y0, z0),  # 1
        (x1, y1, z0),  # 2
        (x0, y1, z0),  # 3
        (x0, y0, z1),  # 4
        (x1, y0, z1),  # 5
        (x1, y1, z1),  # 6
        (x0, y1, z1),  # 7
    ]
    # Outward CCW faces in right-handed Z-up coordinates
    tris = [
        # Bottom (-Z)
        (0, 2, 1),
        (0, 3, 2),
        # Top (+Z)
        (4, 5, 6),
        (4, 6, 7),
        # Front (-Y)
        (0, 1, 5),
        (0, 5, 4),
        # Back (+Y)
        (3, 7, 6),
        (3, 6, 2),
        # Left (-X)
        (0, 4, 7),
        (0, 7, 3),
        # Right (+X)
        (1, 2, 6),
        (1, 6, 5),
    ]
    buf = bytearray(b"test binary stl".ljust(80, b"\x00"))
    buf += struct.pack("<I", len(tris))
    for i0, i1, i2 in tris:
        p0, p1, p2 = v[i0], v[i1], v[i2]
        ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        mag = (nx * nx + ny * ny + nz * nz) ** 0.5
        buf += struct.pack(
            "<12fH",
            nx / mag,
            ny / mag,
            nz / mag,
            *p0,
            *p1,
            *p2,
            0,
        )
    path.write_bytes(bytes(buf))


def _parse_glb(glb_bytes: bytes) -> tuple[dict, bytes]:
    magic, version, total_len = struct.unpack_from("<III", glb_bytes, 0)
    assert magic == 0x46546C67
    assert version == 2
    assert total_len == len(glb_bytes)
    json_len, json_type = struct.unpack_from("<II", glb_bytes, 12)
    assert json_type == 0x4E4F534A
    json_chunk = glb_bytes[20 : 20 + json_len]
    gltf = json.loads(json_chunk.decode("utf-8"))
    bin_off = 20 + json_len
    bin_len, bin_type = struct.unpack_from("<II", glb_bytes, bin_off)
    assert bin_type == 0x004E4942
    bin_chunk = glb_bytes[bin_off + 8 : bin_off + 8 + bin_len]
    return gltf, bin_chunk


def _signed_volume_from_accessor(gltf: dict, bin_chunk: bytes, acc_idx: int) -> float:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    count = acc["count"]
    pts = [
        struct.unpack_from("<3f", bin_chunk, offset + i * 12)
        for i in range(count)
    ]
    vol6 = 0.0
    for i in range(0, len(pts), 3):
        a, b, c = pts[i], pts[i + 1], pts[i + 2]
        vol6 += (
            a[0] * (b[1] * c[2] - b[2] * c[1])
            + a[1] * (b[2] * c[0] - b[0] * c[2])
            + a[2] * (b[0] * c[1] - b[1] * c[0])
        )
    return vol6 / 6.0


class TestStlToGlb(unittest.TestCase):
    def test_coord_transform_and_glb_winding_and_floor_contact(self) -> None:
        # Review Focus #1: (x, y, z)_mm -> (x/1000, z/1000, -y/1000)_m
        self.assertEqual(scad_mm_to_godot_m((100.0, 50.0, 200.0)), (0.1, 0.2, -0.05))
        # Zero coordinate must never emit IEEE negative zero (-0.0)
        import math
        zero_pt = scad_mm_to_godot_m((0.0, 0.0, 0.0))
        self.assertEqual(zero_pt, (0.0, 0.0, 0.0))
        for axis_val in zero_pt:
            self.assertFalse(math.copysign(1.0, axis_val) < 0.0, f"Negative zero emitted: {axis_val!r}")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stl_path = tmp_path / "frame.stl"
            glb_path = tmp_path / "machine.glb"
            _write_box_binary_stl(stl_path, 0.0, 100.0, -50.0, 50.0, 0.0, 200.0)

            report = build_glb_from_parts(
                [
                    PartSpec(
                        name="frame",
                        stl_path=stl_path,
                        rgba=(0.75, 0.78, 0.82, 1.0),
                        metallic=0.3,
                        roughness=0.5,
                        pivot_mm=(0.0, 0.0, 0.0),
                        explode_dir_mm=(0.0, 0.0, 0.0),
                    )
                ],
                glb_path,
            )
            self.assertEqual(report.total_triangles, 12)
            self.assertAlmostEqual(report.overall_bounds_mm["min"][2], 0.0, places=3)
            self.assertAlmostEqual(report.overall_bounds_mm["max"][2], 200.0, places=3)

            gltf, bin_chunk = _parse_glb(glb_path.read_bytes())
            self.assertEqual(len(gltf["nodes"]), 2)  # root + frame
            frame_node = gltf["nodes"][1]
            self.assertEqual(frame_node["name"], "frame")

            pos_acc_idx = gltf["meshes"][0]["primitives"][0]["attributes"]["POSITION"]
            pos_acc = gltf["accessors"][pos_acc_idx]
            self.assertAlmostEqual(pos_acc["min"][0], 0.0, places=5)
            self.assertAlmostEqual(pos_acc["max"][0], 0.1, places=5)
            self.assertAlmostEqual(pos_acc["min"][1], 0.0, places=5)
            self.assertAlmostEqual(pos_acc["max"][1], 0.2, places=5)
            self.assertAlmostEqual(pos_acc["min"][2], -0.05, places=5)
            self.assertAlmostEqual(pos_acc["max"][2], 0.05, places=5)

            # Outward triangle winding preserved: signed volume == +0.1 * 0.1 * 0.2 = +0.002 m^3
            vol = _signed_volume_from_accessor(gltf, bin_chunk, pos_acc_idx)
            self.assertAlmostEqual(vol, 0.002, places=6)

            # Exact float32 accessor min/max bounds parity (no f64 rounding drift)
            bv = gltf["bufferViews"][pos_acc["bufferView"]]
            off = bv.get("byteOffset", 0) + pos_acc.get("byteOffset", 0)
            unpacked = [
                struct.unpack_from("<3f", bin_chunk, off + i * 12)
                for i in range(pos_acc["count"])
            ]
            for axis in range(3):
                vals = [p[axis] for p in unpacked]
                self.assertEqual(pos_acc["min"][axis], min(vals))
                self.assertEqual(pos_acc["max"][axis], max(vals))

    def test_float32_bounds_exact_for_non_dyadic_coordinates(self) -> None:
        # 13.7 mm -> 0.0137 m is not exact in float32; accessor min/max must equal float32 values
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stl_path = tmp_path / "odd.stl"
            glb_path = tmp_path / "odd.glb"
            _write_box_binary_stl(stl_path, -13.7, 147.3, -29.1, 88.9, 0.3, 199.7)
            build_glb_from_parts(
                [PartSpec(name="odd", stl_path=stl_path, rgba=(0.5, 0.5, 0.5, 1.0))],
                glb_path,
            )
            gltf, bin_chunk = _parse_glb(glb_path.read_bytes())
            pos_acc = gltf["accessors"][0]
            bv = gltf["bufferViews"][pos_acc["bufferView"]]
            off = bv.get("byteOffset", 0) + pos_acc.get("byteOffset", 0)
            unpacked = [
                struct.unpack_from("<3f", bin_chunk, off + i * 12)
                for i in range(pos_acc["count"])
            ]
            for axis in range(3):
                vals = [p[axis] for p in unpacked]
                self.assertEqual(pos_acc["min"][axis], min(vals))
                self.assertEqual(pos_acc["max"][axis], max(vals))

    def test_nonzero_pivot_sets_node_translation_and_local_origin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stl_path = tmp_path / "potty_gate.stl"
            glb_path = tmp_path / "gate.glb"
            _write_box_binary_stl(stl_path, -450.0, -350.0, -100.0, 100.0, 100.0, 200.0)

            build_glb_from_parts(
                [
                    PartSpec(
                        name="potty_gate",
                        stl_path=stl_path,
                        rgba=(0.2, 0.6, 0.8, 1.0),
                        metallic=0.4,
                        roughness=0.4,
                        pivot_mm=(-400.0, 0.0, 150.0),
                        explode_dir_mm=(0.0, 0.0, -180.0),
                    )
                ],
                glb_path,
            )
            gltf, _ = _parse_glb(glb_path.read_bytes())
            gate_node = gltf["nodes"][1]
            self.assertEqual(gate_node["name"], "potty_gate")
            self.assertEqual(gate_node["translation"], [-0.4, 0.15, 0.0])
            self.assertEqual(gate_node["extras"]["explode_offset_m"], [0.0, -0.18, 0.0])
            pos_acc = gltf["accessors"][0]
            self.assertAlmostEqual(pos_acc["min"][0], -0.05, places=5)
            self.assertAlmostEqual(pos_acc["max"][0], 0.05, places=5)
            self.assertAlmostEqual(pos_acc["min"][1], -0.05, places=5)
            self.assertAlmostEqual(pos_acc["max"][1], 0.05, places=5)

    def test_node_offset_mm_translates_centered_part_on_platter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stl_path = tmp_path / "impeller.stl"
            glb_path = tmp_path / "platter.glb"
            _write_box_binary_stl(stl_path, -50.0, 50.0, -50.0, 50.0, 0.0, 40.0)

            report = build_glb_from_parts(
                [
                    PartSpec(
                        name="impeller",
                        stl_path=stl_path,
                        rgba=(0.2, 0.6, 0.9, 1.0),
                        node_offset_mm=(-260.0, -135.0, 0.0),
                    )
                ],
                glb_path,
                root_name="printable_kit_root",
            )
            gltf, _ = _parse_glb(glb_path.read_bytes())
            node = gltf["nodes"][1]
            self.assertEqual(node["name"], "impeller")
            # (-260, -135, 0) mm -> (-0.26, 0.0, +0.135) m in Godot Y-up
            self.assertEqual(node["translation"], [-0.26, 0.0, 0.135])
            # Local mesh stays centered at origin with Y=0 floor contact
            pos_acc = gltf["accessors"][0]
            self.assertAlmostEqual(pos_acc["min"][0], -0.05, places=5)
            self.assertAlmostEqual(pos_acc["min"][1], 0.0, places=5)
            self.assertAlmostEqual(pos_acc["max"][1], 0.04, places=5)
            # World part_bounds_mm reflects platter offset
            self.assertEqual(report.part_bounds_mm["impeller"]["min"], [-310.0, -185.0, 0.0])
            self.assertEqual(report.part_bounds_mm["impeller"]["max"], [-210.0, -85.0, 40.0])

    def test_empty_or_truncated_stl_fails_closed(self) -> None:
        # Review Focus #4: 0-triangle or corrupt STL must fail closed
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            empty_stl = tmp_path / "empty.stl"
            empty_stl.write_bytes(b"\x00" * 80 + struct.pack("<I", 0))
            with self.assertRaises(ValueError):
                parse_binary_stl(empty_stl)

            trunc_stl = tmp_path / "trunc.stl"
            trunc_stl.write_bytes(b"\x00" * 80 + struct.pack("<I", 2) + b"\x00" * 10)
            with self.assertRaises(ValueError):
                parse_binary_stl(trunc_stl)

    def test_tracked_glbs_have_zero_negative_zero_and_fresh_explode_metadata(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        catalog = json.loads((repo_root / "godot" / "data" / "catalog.json").read_text(encoding="utf-8"))
        catalog_by_id = {m["machine_id"]: m for m in catalog["machines"]}
        for mid in ("d01", "d02", "d03", "d04", "d05", "d06"):
            glb_bytes = (repo_root / "godot" / "assets" / "models" / f"{mid}.glb").read_bytes()
            json_len, _ = struct.unpack_from("<II", glb_bytes, 12)
            raw_json = glb_bytes[20 : 20 + json_len].decode("utf-8")
            self.assertIsNone(
                re.search(r"-0\.0(?![0-9])", raw_json),
                f"{mid}.glb contains stale -0.0 in JSON chunk",
            )
            gltf = json.loads(raw_json)
            expected_offsets = catalog_by_id[mid]["explode_offsets_m"]
            for part_name, expected_vec in expected_offsets.items():
                node = next(n for n in gltf["nodes"] if n.get("name") == part_name)
                self.assertEqual(
                    node["extras"]["explode_offset_m"],
                    expected_vec,
                    f"{mid}.glb node {part_name} explode_offset_m drifted from catalog.json",
                )


if __name__ == "__main__":
    unittest.main()
