"""Unit tests for the desktop-FDM 3D-printable STL pack manifest & fail-closed validator."""

from __future__ import annotations

import copy
import unittest
from pathlib import Path

from dog_machines.printable_stls import (
    FDM_BUILD_VOLUME_MM,
    PRINTABLE_PART_NAMES,
    PRINTABLE_PART_SPECS,
    validate_printable_stl_pack,
    validate_tracked_printable_pack,
)
from dog_machines.schemas import PRINTABLE_STL_PACK_SCHEMA, SchemaValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestPrintableStlPack(unittest.TestCase):
    def test_tracked_printable_stl_pack_valid_and_within_fdm_envelope(self) -> None:
        manifest = validate_tracked_printable_pack(REPO_ROOT)
        self.assertEqual(manifest["schema"], PRINTABLE_STL_PACK_SCHEMA)
        self.assertEqual(manifest["hardware_status"], "unmeasured")
        self.assertEqual(manifest["part_count"], 20)
        self.assertEqual(tuple(p["part_name"] for p in manifest["parts"]), PRINTABLE_PART_NAMES)
        # Wave 8A Minor #1 & Wave 10A: D02 blue-dominant cyan & D04 rose-magenta distinct colors
        d02_clip = next(s for s in PRINTABLE_PART_SPECS if s.part_name == "d02_underbelt_glide_rail_clip")
        self.assertGreater(d02_clip.rgba[2], d02_clip.rgba[1], "D02 clip must be blue-dominant cyan")
        d04_imp = next(s for s in PRINTABLE_PART_SPECS if s.part_name == "d04_80cfm_turret_impeller_204mm")
        self.assertGreater(d04_imp.rgba[0], 0.70)
        self.assertGreater(d04_imp.rgba[2], 0.55)
        self.assertLess(d04_imp.rgba[1], 0.55)
        self.assertEqual(manifest.get("kit_glb_path"), "godot/assets/models/printable_stls_kit.glb")
        kit_glb = REPO_ROOT / manifest["kit_glb_path"]
        self.assertTrue(kit_glb.exists(), f"Missing packed printable kit GLB: {kit_glb}")
        self.assertGreater(kit_glb.stat().st_size, 1024)
        self.assertEqual(manifest.get("kit_glb_size_bytes"), kit_glb.stat().st_size)

        # Verify all 8 nodes exist in printable_stls_kit.glb with non-overlapping platter AABBs
        import json
        import struct

        glb_bytes = kit_glb.read_bytes()
        json_len, _ = struct.unpack_from("<II", glb_bytes, 12)
        raw_json = glb_bytes[20 : 20 + json_len].decode("utf-8")
        self.assertNotIn("-0.0,", raw_json)
        gltf = json.loads(raw_json)
        mesh_node_list = [n for n in gltf["nodes"] if "mesh" in n]
        self.assertEqual(tuple(n["name"] for n in mesh_node_list), PRINTABLE_PART_NAMES)
        for p in manifest["parts"]:
            self.assertIn("platter_offset_mm", p)
            self.assertEqual(len(p["platter_offset_mm"]), 3)

        bx, by, bz = FDM_BUILD_VOLUME_MM
        for part in manifest["parts"]:
            self.assertEqual(part["connected_components"], 1)
            self.assertAlmostEqual(part["bounds_mm"]["min_z"], 0.0, delta=0.6)
            self.assertLessEqual(part["bounds_mm"]["size_x"], bx)
            self.assertLessEqual(part["bounds_mm"]["size_y"], by)
            self.assertLessEqual(part["bounds_mm"]["size_z"], bz)
            stl_path = REPO_ROOT / part["stl_path"]
            self.assertTrue(stl_path.exists(), f"Missing tracked STL {stl_path}")
            self.assertGreater(stl_path.stat().st_size, 84)
            # Rev C: zero degenerate zero-area triangles across all 8 desktop-FDM STLs
            self.assertEqual(
                part.get("degenerate_triangle_count"),
                0,
                f"{part['part_name']} must have 0 degenerate triangles, got {part.get('degenerate_triangle_count')}",
            )

        # Critical #2 & Important #5: verify symmetry & zero massive flat mid-air overhangs on support-free parts
        from dog_machines.stl_to_glb import parse_binary_stl

        parts_by_name = {p["part_name"]: p for p in manifest["parts"]}
        rail_b = parts_by_name["d05_curved_glide_rail_segment"]["bounds_mm"]
        self.assertAlmostEqual(
            rail_b["min_y"],
            -(rail_b["min_y"] + rail_b["size_y"]),
            delta=0.1,
            msg=f"d05_curved_glide_rail_segment must be Y-symmetric, got {rail_b}",
        )
        # Rev C: d05_weight_interlock_latch_14mm uses r=4 outer corner matching CNC DXF (bottom hook lip >= X=+64.5 at Y=-40)
        latch_mesh = parse_binary_stl(REPO_ROOT / parts_by_name["d05_weight_interlock_latch_14mm"]["stl_path"])
        bottom_lip_xs = [
            v[0]
            for tri in latch_mesh.triangles
            for v in tri
            if v[1] <= -39.5 and v[0] >= 54.0
        ]
        self.assertTrue(bottom_lip_xs, "Missing bottom hook lip vertices on d05_weight_interlock_latch_14mm")
        self.assertGreaterEqual(
            max(bottom_lip_xs),
            64.5,
            f"d05_weight_interlock_latch_14mm must use r=4 corner (>=65.5 mm lip), got max X={max(bottom_lip_xs):.2f}",
        )

        # Review Focus #5: every pair of parts on the 16-part 4x4 platter must clear by >= 20.0 mm in XY
        platter_aabbs = []
        for p in manifest["parts"]:
            ox, oy, _ = p["platter_offset_mm"]
            b = p["bounds_mm"]
            platter_aabbs.append((p["part_name"], b["min_x"] + ox, b["min_y"] + oy, b["min_x"] + b["size_x"] + ox, b["min_y"] + b["size_y"] + oy))
        for i in range(len(platter_aabbs)):
            an, ax0, ay0, ax1, ay1 = platter_aabbs[i]
            for j in range(i + 1, len(platter_aabbs)):
                bn, bx0, by0, bx1, by1 = platter_aabbs[j]
                gap_x = max(bx0 - ax1, ax0 - bx1)
                gap_y = max(by0 - ay1, ay0 - by1)
                self.assertGreaterEqual(
                    max(gap_x, gap_y),
                    20.0,
                    f"Platter XY gap < 20 mm between {an} and {bn} (gap_x={gap_x:.1f}, gap_y={gap_y:.1f})",
                )

        for pname in (
            "d01_tether_breakaway_clip_15n",
            "d01_slat_end_shroud_clip",
            "d01_twist_bagger_funnel_collar",
            "d02_underbelt_glide_rail_clip",
            "d03_stow_interlock_cam_bracket",
            "d03_compact_mist_nozzle_block",
            "d03_fold_latch_detent_housing",
            "d04_louver_fail_open_hinge_bracket",
            "d04_hepa_carbon_filter_latch",
            "d04_open_portal_breakbeam_hood",
            "d05_curved_glide_rail_segment",
            "d05_eddy_caliper_magnet_carrier",
            "d05_charcoal_chimney_cartridge",
        ):
            mesh = parse_binary_stl(REPO_ROOT / parts_by_name[pname]["stl_path"])
            flat_overhang_mm2 = 0.0
            for (v0, v1, v2) in mesh.triangles:
                if min(v0[2], v1[2], v2[2]) <= 0.5:
                    continue
                ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
                wx, wy, wz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
                cx = uy * wz - uz * wy
                cy = uz * wx - ux * wz
                cz = ux * wy - uy * wx
                mag = (cx * cx + cy * cy + cz * cz) ** 0.5
                if mag > 1e-9 and (cz / mag) < -0.95:
                    flat_overhang_mm2 += 0.5 * mag
            self.assertLess(
                flat_overhang_mm2,
                30.0,
                f"{pname} has {flat_overhang_mm2:.1f} mm^2 flat mid-air overhangs (blind ceilings/unsupported bridge)",
            )

    def test_printable_stl_validator_fails_closed_on_tamper(self) -> None:
        base = validate_tracked_printable_pack(REPO_ROOT)

        for mutate in (
            lambda d: d.__setitem__("hardware_status", "measured"),
            lambda d: d["status_boundary"].__setitem__("manufacturing_release", True),
            lambda d: d["parts"][0].__setitem__("connected_components", 2),
            lambda d: d["parts"][0]["bounds_mm"].__setitem__("size_x", 999.0),
            lambda d: d["parts"][0]["bounds_mm"].__setitem__("size_x", 200.0),
            lambda d: d["parts"][0].__setitem__("file_size_bytes", 999999),
            lambda d: d.__setitem__("fdm_build_volume_mm", [999.0, 999.0, 999.0]),
            lambda d: d["parts"][0]["print_profile"].__setitem__("supports_required", False),
            lambda d: d["parts"][0].__setitem__("qty_per_unit", True),
            lambda d: d["parts"][0].__setitem__("triangle_count", True),
            lambda d: d["parts"][0].__setitem__("degenerate_triangle_count", 1),
            lambda d: d["parts"][0].__setitem__("degenerate_triangle_count", True),
            lambda d: d["parts"][0].__setitem__("material", "PETG ($25 spool)"),
            lambda d: d.__setitem__("kit_glb_size_bytes", 9999999),
            lambda d: d.__setitem__("kit_glb_size_bytes", True),
            lambda d: d.__setitem__("kit_glb_path", "godot/assets/models/wrong.glb"),
            lambda d: d["parts"][0].__setitem__("platter_offset_mm", [0.0, 0.0, 0.0]),
        ):
            bad = copy.deepcopy(base)
            mutate(bad)
            with self.assertRaises(SchemaValidationError):
                validate_printable_stl_pack(bad, REPO_ROOT)

    def test_printable_kit_glb_validator_rejects_duplicate_nodes_and_corrupt_chunks(self) -> None:
        import json
        import struct
        import tempfile
        from dog_machines.printable_stls import _validate_printable_kit_glb
        from dog_machines.stl_to_glb import CHUNK_BIN, CHUNK_JSON, GLB_MAGIC, GLB_VERSION

        glb_bytes = (REPO_ROOT / "godot" / "assets" / "models" / "printable_stls_kit.glb").read_bytes()
        json_len, _ = struct.unpack_from("<II", glb_bytes, 12)
        gltf_orig = json.loads(glb_bytes[20 : 20 + json_len].decode("utf-8"))
        bin_chunk = glb_bytes[20 + json_len :]

        def _repack(doc: dict, json_chunk_type: int = CHUNK_JSON) -> bytes:
            jb = bytearray(json.dumps(doc, separators=(",", ":")).encode("utf-8"))
            while len(jb) % 4:
                jb.extend(b" ")
            total = 12 + 8 + len(jb) + len(bin_chunk)
            return struct.pack("<III", GLB_MAGIC, GLB_VERSION, total) + struct.pack("<II", len(jb), json_chunk_type) + bytes(jb) + bin_chunk

        with tempfile.TemporaryDirectory() as tmp:
            # 1. Duplicate node name (9 mesh nodes collapsing to 8 unique names) must fail closed
            dup_doc = copy.deepcopy(gltf_orig)
            dup_doc["nodes"].append(copy.deepcopy(dup_doc["nodes"][1]))
            dup_doc["nodes"][0]["children"].append(len(dup_doc["nodes"]) - 1)
            dup_bytes = _repack(dup_doc)
            p_dup = Path(tmp) / "dup.glb"
            p_dup.write_bytes(dup_bytes)
            with self.assertRaises(SchemaValidationError):
                _validate_printable_kit_glb(p_dup, len(dup_bytes), "test_dup")

            # 2. Wrong JSON chunk type must fail closed
            bad_chunk = _repack(gltf_orig, json_chunk_type=CHUNK_BIN)
            p_chunk = Path(tmp) / "bad_chunk.glb"
            p_chunk.write_bytes(bad_chunk)
            with self.assertRaises(SchemaValidationError):
                _validate_printable_kit_glb(p_chunk, len(bad_chunk), "test_chunk")

            # 3. Missing printable_kit_root in scene must fail closed
            bad_root = copy.deepcopy(gltf_orig)
            bad_root["nodes"][0]["name"] = "wrong_root"
            bad_root_bytes = _repack(bad_root)
            p_root = Path(tmp) / "bad_root.glb"
            p_root.write_bytes(bad_root_bytes)
            with self.assertRaises(SchemaValidationError):
                _validate_printable_kit_glb(p_root, len(bad_root_bytes), "test_root")

    def test_repack_printable_kit_glb_from_tracked_stls_without_openscad(self) -> None:
        import tempfile
        from dog_machines.printable_stls import repack_printable_kit_glb

        tracked = validate_tracked_printable_pack(REPO_ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            out_glb = Path(tmp) / "repacked.glb"
            manifest = repack_printable_kit_glb(repo_root=REPO_ROOT, output_glb=out_glb)
            self.assertEqual(manifest["part_count"], 20)
            self.assertEqual(out_glb.stat().st_size, tracked["kit_glb_size_bytes"])

    def test_stl_geometry_matches_detects_internal_vertex_edit_and_ignores_tri_order(self) -> None:
        import struct
        import tempfile
        from dog_machines.printable_stls import _stl_geometry_matches

        def _write_stl(path: Path, tris: list[tuple[tuple[float, float, float], ...]]) -> None:
            buf = bytearray(b"test".ljust(80, b"\x00"))
            buf.extend(struct.pack("<I", len(tris)))
            for (v0, v1, v2) in tris:
                buf.extend(struct.pack("<12fH", 0.0, 0.0, 1.0, *v0, *v1, *v2, 0))
            path.write_bytes(bytes(buf))

        tri_outer = ((0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (100.0, 100.0, 10.0))
        tri_inner_a = ((20.0, 20.0, 2.0), (40.0, 20.0, 2.0), (30.0, 40.0, 2.0))
        tri_inner_b = ((20.0, 20.0, 2.0), (45.0, 20.0, 2.0), (30.0, 40.0, 2.0))

        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "orig.stl"
            p_reordered = Path(tmp) / "reordered.stl"
            p_edited = Path(tmp) / "edited.stl"
            _write_stl(p1, [tri_outer, tri_inner_a])
            _write_stl(p_reordered, [tri_inner_a, tri_outer])
            _write_stl(p_edited, [tri_outer, tri_inner_b])
            self.assertTrue(_stl_geometry_matches(p1, p_reordered))
            self.assertFalse(_stl_geometry_matches(p1, p_edited))


if __name__ == "__main__":
    unittest.main()
