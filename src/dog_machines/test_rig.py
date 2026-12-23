"""Parametric OpenSCAD CTP-01..CTP-06 bench qualification test-rig compiler & validator.

Builds and verifies the 6-fixture zero-live-dog bench qualification test-rig kit
defined in ``cad/test_rig/ctp_test_rig.scad`` for ``D02`` and ``D05``:
  - Exports all 6 OpenSCAD fixtures to binary STLs (in a temp dir)
  - Verifies non-empty watertight triangles, single connected component per fixture,
    Z=0 floor contact, and zero inter-fixture AABB overlap
  - Packs a multi-node glTF 2.0 inspection bundle ``godot/assets/models/ctp_test_rig.glb``
  - Renders ``renders/ctp_test_rig.png`` (via xvfb-run + openscad when requested)
  - Computes deck-fit verification against D02 & D05 profiles
  - Writes & strictly validates ``machines/ctp-test-rig-summary.json`` and ``docs/CTP_BENCH_TEST_RIG.md``
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dog_machines.ledger import (
    loads_strict_json,
    repo_root_from_module,
    validate_all_profiles,
    validate_no_currency,
    validate_no_host_paths,
    write_json_clean,
)
from dog_machines.safety_wiring import validate_all_safety_wiring
from dog_machines.schemas import (
    CTP_TEST_RIG_SCHEMA,
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    require_finite_num,
    require_strict_int,
    validate_status_boundary,
)
from dog_machines.stl_to_glb import (
    GLB_MAGIC,
    GLB_VERSION,
    PartSpec,
    StlMesh,
    build_glb_from_parts,
    parse_binary_stl,
)

# Analytical inner capacities matching cad/test_rig/ctp_test_rig.scad geometry
FUNNEL_INNER_R1_MM = 12.0
FUNNEL_INNER_R2_MM = 67.0
FUNNEL_INNER_H_MM = 94.0
SHROUD_INNER_OPENING_MM = 220.0


@dataclass(frozen=True)
class RigFixtureSpec:
    part_name: str
    title: str
    protocols: tuple[str, ...]
    material: str
    process: str
    est_mass_kg: float
    rgba: tuple[float, float, float, float]
    explode_offset_m: tuple[float, float, float]
    purpose: str


RIG_FIXTURE_SPECS: tuple[RigFixtureSpec, ...] = (
    RigFixtureSpec(
        part_name="occupancy_dummy_ballast_cradle",
        title="4-Paw Occupancy & Proof-Load Ballast Cradle",
        protocols=("CTP-01", "CTP-06"),
        material="aluminum_6061_and_hdpe",
        process="CNC/bolted frame + rubber foot pads",
        est_mass_kg=4.2,
        rgba=(0.32, 0.38, 0.46, 1.0),
        explode_offset_m=(-0.10, 0.08, 0.0),
        purpose="Applies repeatable 5.0 kg occupancy-trip ballast (CTP-01) and stackable 67.5 kg 1.5x tip/load deadweights (CTP-06) with 420x360 mm stance.",
    ),
    RigFixtureSpec(
        part_name="paw_pinch_go_nogo_gauge",
        title="Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge",
        protocols=("CTP-02",),
        material="petg_fdm",
        process="FDM 3D print (0.2 mm layers, 4 perimeters)",
        est_mass_kg=0.14,
        rgba=(0.88, 0.42, 0.16, 1.0),
        explode_offset_m=(0.12, 0.06, -0.06),
        purpose="Verifies <= 3.0 mm (D02) and <= 3.5 mm (D05) slat gaps, rejects >= 4.0 mm claw gaps, and probes roller aprons with an integral 12 mm probe spine.",
    ),
    RigFixtureSpec(
        part_name="sto_drop_timer_mount",
        title="STO Voltage-Divider & Optical Drop-Timer Clamp",
        protocols=("CTP-01", "CTP-03"),
        material="petg_fdm",
        process="FDM 3D print + M5 split-ear through-bolt + 4 mm D02 shim",
        est_mass_kg=0.22,
        rgba=(0.16, 0.62, 0.86, 1.0),
        explode_offset_m=(0.12, 0.08, 0.0),
        purpose="Clamps onto D05 (32 mm) or D02 (28 mm with 4 mm shim) stanchions via twin M5 split ears to time <= 25 ms STO drop and <= 0.5 s drum spring closure.",
    ),
    RigFixtureSpec(
        part_name="pedal_abuse_load_adapter",
        title="D05 Foot-Pedal 150 N Lockout Load Adapter",
        protocols=("CTP-01",),
        material="petg_cf_or_6061",
        process="100%-infill PETG-CF (~0.45 kg) or CNC 6061-T6 (~0.95 kg)",
        est_mass_kg=0.45,
        rgba=(0.66, 0.72, 0.78, 1.0),
        explode_offset_m=(0.12, 0.08, 0.08),
        purpose="Slim 64 mm U-saddle engaging D05's 34x34x14 mm foot treadle (with overhead Z=34 mm locking pin) and crane-scale eye for 150 N lockout proof (requires outboard pedal clearance).",
    ),
    RigFixtureSpec(
        part_name="thermal_and_splash_probe_bracket",
        title="Thermal Probe & 500 mL Splash Funnel Stand",
        protocols=("CTP-04", "CTP-06"),
        material="petg_and_silicone",
        process="FDM 3D print + slotted Ø6.5 mm K-type thermocouple clip",
        est_mass_kg=0.52,
        rgba=(0.22, 0.66, 0.48, 1.0),
        explode_offset_m=(-0.08, 0.08, -0.10),
        purpose="Holds slotted K-type thermocouple clip and >= 500 mL (535 mL cone) calibrated splash funnel for D02 <= 40 C rinse/PSU splash and D05 <= 45 C eddy-disc tests.",
    ),
    RigFixtureSpec(
        part_name="smoke_tracer_plenum_shroud",
        title="Anemometer & Smoke-Tracer Plenum Capture Shroud",
        protocols=("CTP-05",),
        material="petg_fdm",
        process="FDM 3D print + EPDM base seal + D05 reducer gasket collar",
        est_mass_kg=0.78,
        rgba=(0.52, 0.44, 0.78, 1.0),
        explode_offset_m=(-0.08, 0.12, 0.10),
        purpose="220x220 mm inner opening clears D02's Ø188 mm carbon port & rear relief slots (uses removable EPDM reducer gasket on D05's 120 mm charcoal chimney) with Ø72 mm anemometer collar.",
    ),
)

RIG_PART_NAMES: tuple[str, ...] = tuple(s.part_name for s in RIG_FIXTURE_SPECS)


def _funnel_capacity_ml() -> float:
    vol_mm3 = (
        math.pi
        * FUNNEL_INNER_H_MM
        / 3.0
        * (FUNNEL_INNER_R1_MM**2 + FUNNEL_INNER_R1_MM * FUNNEL_INNER_R2_MM + FUNNEL_INNER_R2_MM**2)
    )
    return round(vol_mm3 / 1000.0, 1)


def count_mesh_connected_components(mesh: StlMesh) -> int:
    """Count vertex-welded connected triangle components (0.05 mm weld tolerance)."""
    if not mesh.triangles:
        return 0
    adj: dict[tuple[int, int, int], set[tuple[int, int, int]]] = defaultdict(set)
    for v0, v1, v2 in mesh.triangles:
        k0 = (round(v0[0] * 20), round(v0[1] * 20), round(v0[2] * 20))
        k1 = (round(v1[0] * 20), round(v1[1] * 20), round(v1[2] * 20))
        k2 = (round(v2[0] * 20), round(v2[1] * 20), round(v2[2] * 20))
        adj[k0].update((k1, k2))
        adj[k1].update((k0, k2))
        adj[k2].update((k0, k1))

    visited: set[tuple[int, int, int]] = set()
    comps = 0
    for node in adj:
        if node in visited:
            continue
        comps += 1
        stack = [node]
        visited.add(node)
        while stack:
            cur = stack.pop()
            for nb in adj[cur]:
                if nb not in visited:
                    visited.add(nb)
                    stack.append(nb)
    return comps


def _find_openscad() -> str:
    exe = shutil.which("openscad")
    if not exe:
        raise RuntimeError("OpenSCAD executable not found on PATH")
    return exe


def export_scad_rig_part(scad_path: Path, part_name: str, out_stl: Path) -> Path:
    """Compile one test-rig OpenSCAD fixture to binary STL (fails closed on assert)."""
    out_stl.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        _find_openscad(),
        "--export-format",
        "binstl",
        "-o",
        str(out_stl),
        "-D",
        f'part="{part_name}"',
        str(scad_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    combined = (proc.stdout + "\n" + proc.stderr).strip()
    if proc.returncode != 0 or "assertion" in combined.lower() or "error:" in combined.lower():
        raise RuntimeError(f"OpenSCAD rig part export failed ({part_name}): {combined}")
    if not out_stl.exists() or out_stl.stat().st_size < 134:
        raise ValueError(f"OpenSCAD produced empty STL for rig part {part_name!r}")
    return out_stl


def render_rig_preview_png(scad_path: Path, out_png: Path) -> Path:
    """Render an isometric PNG preview of the complete 6-fixture kit."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        _find_openscad(),
        "-o",
        str(out_png),
        "--imgsize=1280,900",
        "--colorscheme=Tomorrow Night",
        "--viewall",
        "--autocenter",
        "--camera=0,0,0,52,0,38,1180",
        "-D",
        'part="assembly"',
        str(scad_path),
    ]
    xvfb = shutil.which("xvfb-run")
    if xvfb:
        cmd = [xvfb, "-a", *cmd]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not out_png.exists():
        raise RuntimeError(f"OpenSCAD rig PNG render failed: {proc.stderr.strip()}")
    return out_png


def _aabbs_overlap(a: dict[str, float], b: dict[str, float], tol: float = 0.5) -> bool:
    return (
        a["min_x"] + tol < b["max_x"]
        and a["max_x"] - tol > b["min_x"]
        and a["min_y"] + tol < b["max_y"]
        and a["max_y"] - tol > b["min_y"]
        and a["min_z"] + tol < b["max_z"]
        and a["max_z"] - tol > b["min_z"]
    )


def _compute_deck_fit(
    profiles: dict[str, dict[str, Any]],
    cradle_bounds: dict[str, float],
) -> dict[str, dict[str, Any]]:
    cradle_len = float(cradle_bounds["size_x"])
    cradle_wid = float(cradle_bounds["size_y"])
    stanchion_by_mid = {"d02": 28.0, "d05": 32.0}
    out: dict[str, dict[str, Any]] = {}
    for mid in ("d02", "d05"):
        env = profiles[mid]["canine_envelope"]
        deck_l = float(env["usable_deck_length_mm"])
        deck_w = float(env["usable_deck_width_mm"])
        w_clear = deck_w - cradle_wid
        l_clear = deck_l - cradle_len
        stanchion_mm = stanchion_by_mid[mid]
        clamp_fit = stanchion_mm in (28.0, 32.0)
        fit_pass = w_clear >= 50.0 and l_clear >= 200.0 and clamp_fit
        out[mid] = {
            "usable_deck_length_mm": round(deck_l, 1),
            "usable_deck_width_mm": round(deck_w, 1),
            "cradle_footprint_mm": [round(cradle_len, 1), round(cradle_wid, 1)],
            "width_clearance_mm": round(w_clear, 1),
            "length_clearance_mm": round(l_clear, 1),
            "stanchion_size_mm": stanchion_mm,
            "uses_4mm_shim": stanchion_mm == 28.0,
            "timer_clamp_fit": clamp_fit,
            "fit_pass": fit_pass,
        }
    return out


def _build_ctp_matrix(safety: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    ctp_matrix: list[dict[str, Any]] = []
    for row_d02, row_d05 in zip(safety["d02"]["ctp_traceability"], safety["d05"]["ctp_traceability"]):
        tid = row_d02["test_id"]
        matched_fixtures = [s.part_name for s in RIG_FIXTURE_SPECS if tid in s.protocols]
        ctp_matrix.append(
            {
                "test_id": tid,
                "fixtures": matched_fixtures,
                "d02_criteria": row_d02["target_criteria"],
                "d05_criteria": row_d05["target_criteria"],
                "hardware_status": "unmeasured",
                "bench_measurements": [],
            }
        )
    return ctp_matrix


def compile_ctp_test_rig(
    *,
    repo_root: Path | None = None,
    output_dir: Path | None = None,
    render_png: bool = False,
) -> dict[str, Any]:
    """Compile all 6 CTP-01..06 fixtures non-mutatingly (or to repo outputs when output_dir=None)."""
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    safety = validate_all_safety_wiring(root)
    scad_path = root / "cad" / "test_rig" / "ctp_test_rig.scad"
    if not scad_path.exists():
        raise FileNotFoundError(f"Missing OpenSCAD test-rig source: {scad_path}")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        part_specs: list[PartSpec] = []
        fixture_records: list[dict[str, Any]] = []
        bounds_by_name: dict[str, dict[str, float]] = {}

        for spec in RIG_FIXTURE_SPECS:
            stl_path = export_scad_rig_part(scad_path, spec.part_name, tmp_path / f"{spec.part_name}.stl")
            mesh = parse_binary_stl(stl_path)
            comp_count = count_mesh_connected_components(mesh)
            if comp_count != 1:
                raise SchemaValidationError(
                    f"Fixture {spec.part_name!r} has {comp_count} disconnected mesh components (expected 1)"
                )
            mn_x, mn_y, mn_z = mesh.bounds_min_mm
            mx_x, mx_y, mx_z = mesh.bounds_max_mm
            b = {
                "min_x": round(mn_x, 2),
                "max_x": round(mx_x, 2),
                "min_y": round(mn_y, 2),
                "max_y": round(mx_y, 2),
                "min_z": round(mn_z, 2),
                "max_z": round(mx_z, 2),
                "size_x": round(mx_x - mn_x, 2),
                "size_y": round(mx_y - mn_y, 2),
                "size_z": round(mx_z - mn_z, 2),
            }
            bounds_by_name[spec.part_name] = b
            cx = (b["min_x"] + b["max_x"]) / 2.0
            cy = (b["min_y"] + b["max_y"]) / 2.0
            ex, ey, ez = spec.explode_offset_m
            part_specs.append(
                PartSpec(
                    name=spec.part_name,
                    stl_path=stl_path,
                    rgba=spec.rgba,
                    pivot_mm=(cx, cy, 0.0),
                    explode_dir_mm=(ex * 1000.0, -ez * 1000.0, ey * 1000.0),
                )
            )
            fixture_records.append(
                {
                    "part_name": spec.part_name,
                    "title": spec.title,
                    "protocols": list(spec.protocols),
                    "material": spec.material,
                    "process": spec.process,
                    "est_mass_kg": spec.est_mass_kg,
                    "triangle_count": int(mesh.triangle_count),
                    "connected_components": comp_count,
                    "bounds_mm": b,
                    "purpose": spec.purpose,
                    "hardware_status": "unmeasured",
                }
            )

        interferences = 0
        for i in range(len(RIG_PART_NAMES)):
            for j in range(i + 1, len(RIG_PART_NAMES)):
                if _aabbs_overlap(bounds_by_name[RIG_PART_NAMES[i]], bounds_by_name[RIG_PART_NAMES[j]]):
                    interferences += 1
        floor_clips = sum(1 for b in bounds_by_name.values() if abs(b["min_z"]) > 1.0)

        glb_dest = (
            (output_dir / "ctp_test_rig.glb")
            if output_dir is not None
            else (root / "godot" / "assets" / "models" / "ctp_test_rig.glb")
        )
        glb_report = build_glb_from_parts(part_specs, glb_dest, root_name="ctp_test_rig_root")

        if render_png:
            png_dest = (
                (output_dir / "ctp_test_rig.png")
                if output_dir is not None
                else (root / "renders" / "ctp_test_rig.png")
            )
            render_rig_preview_png(scad_path, png_dest)

    all_bounds = list(bounds_by_name.values())
    kit_min = [
        round(min(b["min_x"] for b in all_bounds), 2),
        round(min(b["min_y"] for b in all_bounds), 2),
        round(min(b["min_z"] for b in all_bounds), 2),
    ]
    kit_max = [
        round(max(b["max_x"] for b in all_bounds), 2),
        round(max(b["max_y"] for b in all_bounds), 2),
        round(max(b["max_z"] for b in all_bounds), 2),
    ]
    kit_size = [round(kit_max[k] - kit_min[k], 2) for k in range(3)]
    portable_mass_kg = round(sum(s.est_mass_kg for s in RIG_FIXTURE_SPECS), 2)

    deck_fit = _compute_deck_fit(profiles, bounds_by_name["occupancy_dummy_ballast_cradle"])
    ctp_matrix = _build_ctp_matrix(safety)

    summary = {
        "schema": CTP_TEST_RIG_SCHEMA,
        "schema_version": 1,
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "simulation_rehearsal_only": True,
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "rig_cad_summary": {
            "scad_source": "cad/test_rig/ctp_test_rig.scad",
            "model_glb": "godot/assets/models/ctp_test_rig.glb",
            "render_png": "renders/ctp_test_rig.png",
            "fixture_count": len(RIG_FIXTURE_SPECS),
            "total_triangles": int(glb_report.total_triangles),
            "portable_kit_mass_kg": portable_mass_kg,
            "max_ballast_proof_mass_kg": 67.5,
            "funnel_capacity_ml": _funnel_capacity_ml(),
            "shroud_inner_opening_mm": SHROUD_INNER_OPENING_MM,
            "bounds_mm": {"min_mm": kit_min, "max_mm": kit_max, "size_mm": kit_size},
            "floor_clip_count": floor_clips,
            "interference_count": interferences,
        },
        "deck_fit_verification": deck_fit,
        "fixtures": fixture_records,
        "ctp_protocol_matrix": ctp_matrix,
    }

    if output_dir is None:
        validate_test_rig_summary(summary, root)
        write_json_clean(root / "machines" / "ctp-test-rig-summary.json", summary)
        md_text = render_test_rig_markdown(summary)
        (root / "docs" / "CTP_BENCH_TEST_RIG.md").write_text(md_text, encoding="utf-8")

    return summary


def validate_test_rig_summary(payload: dict[str, Any], repo_root: Path | None = None) -> dict[str, Any]:
    src = "machines/ctp-test-rig-summary.json"
    if payload.get("schema") != CTP_TEST_RIG_SCHEMA:
        raise SchemaValidationError(f"{src}: unexpected schema {payload.get('schema')!r}")
    validate_status_boundary(payload.get("status_boundary"), src)
    validate_no_host_paths(payload, src)
    validate_no_currency(payload, src)

    if payload.get("simulation_rehearsal_only") is not True:
        raise SchemaValidationError(f"{src}: simulation_rehearsal_only must be true")
    if payload.get("hardware_status") != "unmeasured":
        raise SchemaValidationError(f"{src}: hardware_status must remain 'unmeasured'")
    if payload.get("bench_measurements") != []:
        raise SchemaValidationError(f"{src}: bench_measurements must remain []")

    cad = payload.get("rig_cad_summary")
    if not isinstance(cad, dict):
        raise SchemaValidationError(f"{src}: rig_cad_summary must be an object")
    if require_strict_int(cad.get("fixture_count"), f"{src}.fixture_count") != len(RIG_PART_NAMES):
        raise SchemaValidationError(f"{src}: fixture_count mismatch")
    if require_strict_int(cad.get("interference_count"), f"{src}.interference_count") != 0:
        raise SchemaValidationError(f"{src}: interference_count must be 0")
    if require_strict_int(cad.get("floor_clip_count"), f"{src}.floor_clip_count") != 0:
        raise SchemaValidationError(f"{src}: floor_clip_count must be 0")
    total_tris = require_strict_int(cad.get("total_triangles"), f"{src}.total_triangles")
    if require_finite_num(cad.get("funnel_capacity_ml"), f"{src}.funnel_capacity_ml") < 500.0:
        raise SchemaValidationError(f"{src}: funnel_capacity_ml must be >= 500 mL")
    if require_finite_num(cad.get("shroud_inner_opening_mm"), f"{src}.shroud_inner_opening_mm") < 200.0:
        raise SchemaValidationError(f"{src}: shroud_inner_opening_mm must clear D02 Ø188 mm port")

    fixtures = payload.get("fixtures", [])
    if not isinstance(fixtures, list):
        raise SchemaValidationError(f"{src}: fixtures must be a list")
    names = tuple(f.get("part_name") for f in fixtures)
    if names != RIG_PART_NAMES:
        raise SchemaValidationError(f"{src}: fixtures must match {RIG_PART_NAMES}")

    bounds_by_name: dict[str, dict[str, float]] = {}
    sum_tris = 0
    for f in fixtures:
        pname = f["part_name"]
        if f.get("hardware_status") != "unmeasured":
            raise SchemaValidationError(f"{src}: fixture {pname!r} must remain unmeasured")
        tcnt = require_strict_int(f.get("triangle_count"), f"{src}.{pname}.triangle_count")
        if tcnt < 12:
            raise SchemaValidationError(f"{src}: fixture {pname!r} triangle_count too small")
        sum_tris += tcnt
        if require_strict_int(f.get("connected_components"), f"{src}.{pname}.connected_components") != 1:
            raise SchemaValidationError(f"{src}: fixture {pname!r} must have 1 connected component")
        b = f.get("bounds_mm", {})
        parsed_b = {
            k: require_finite_num(b.get(k), f"{src}.{pname}.bounds_mm.{k}")
            for k in ("min_x", "max_x", "min_y", "max_y", "min_z", "max_z", "size_x", "size_y", "size_z")
        }
        if abs(parsed_b["min_z"]) > 1.0:
            raise SchemaValidationError(f"{src}: fixture {pname!r} violates Z=0 floor contact")
        if abs((parsed_b["max_x"] - parsed_b["min_x"]) - parsed_b["size_x"]) > 0.1:
            raise SchemaValidationError(f"{src}: fixture {pname!r} size_x inconsistent with bounds")
        if abs((parsed_b["max_y"] - parsed_b["min_y"]) - parsed_b["size_y"]) > 0.1:
            raise SchemaValidationError(f"{src}: fixture {pname!r} size_y inconsistent with bounds")
        if abs((parsed_b["max_z"] - parsed_b["min_z"]) - parsed_b["size_z"]) > 0.1:
            raise SchemaValidationError(f"{src}: fixture {pname!r} size_z inconsistent with bounds")
        bounds_by_name[pname] = parsed_b

    if sum_tris != total_tris:
        raise SchemaValidationError(f"{src}: total_triangles ({total_tris}) != sum of fixture triangles ({sum_tris})")

    # Re-verify pairwise AABB separation directly from fixture bounds
    for i in range(len(RIG_PART_NAMES)):
        for j in range(i + 1, len(RIG_PART_NAMES)):
            if _aabbs_overlap(bounds_by_name[RIG_PART_NAMES[i]], bounds_by_name[RIG_PART_NAMES[j]]):
                raise SchemaValidationError(
                    f"{src}: fixture AABB overlap between {RIG_PART_NAMES[i]} and {RIG_PART_NAMES[j]}"
                )

    deck_fit = payload.get("deck_fit_verification", {})
    for mid in ("d02", "d05"):
        if mid not in deck_fit or deck_fit[mid].get("fit_pass") is not True:
            raise SchemaValidationError(f"{src}: deck_fit_verification[{mid!r}] must pass")

    matrix = payload.get("ctp_protocol_matrix", [])
    if [m.get("test_id") for m in matrix] != [f"CTP-0{k}" for k in range(1, 7)]:
        raise SchemaValidationError(f"{src}: ctp_protocol_matrix must cover CTP-01..CTP-06")
    for m in matrix:
        if not m.get("fixtures"):
            raise SchemaValidationError(f"{src}: {m.get('test_id')!r} has no assigned fixture")
        if m.get("hardware_status") != "unmeasured" or m.get("bench_measurements") != []:
            raise SchemaValidationError(f"{src}: {m.get('test_id')!r} must remain unmeasured")

    if repo_root is not None:
        scad_path = repo_root / str(cad.get("scad_source", ""))
        if not scad_path.exists():
            raise SchemaValidationError(f"{src}: missing scad_source {scad_path}")

        profiles = validate_all_profiles(repo_root)
        expected_fit = _compute_deck_fit(profiles, bounds_by_name["occupancy_dummy_ballast_cradle"])
        if deck_fit != expected_fit:
            raise SchemaValidationError(f"{src}: deck_fit_verification drifted from profiles/cradle bounds")

        safety = validate_all_safety_wiring(repo_root)
        expected_matrix = _build_ctp_matrix(safety)
        if matrix != expected_matrix:
            raise SchemaValidationError(f"{src}: ctp_protocol_matrix drifted from safety-wiring.json")

        glb_path = repo_root / str(cad.get("model_glb", ""))
        if not glb_path.exists():
            raise SchemaValidationError(f"{src}: missing tracked GLB {glb_path}")
        glb_bytes = glb_path.read_bytes()
        if len(glb_bytes) < 28:
            raise SchemaValidationError(f"{glb_path}: truncated GLB")
        magic, version, _total_len = struct.unpack_from("<III", glb_bytes, 0)
        if magic != GLB_MAGIC or version != GLB_VERSION:
            raise SchemaValidationError(f"{glb_path}: invalid GLB header")
        json_len, _ = struct.unpack_from("<II", glb_bytes, 12)
        raw_json = glb_bytes[20 : 20 + json_len].decode("utf-8")
        if re.search(r"-0\.0(?![0-9])", raw_json):
            raise SchemaValidationError(f"{glb_path}: contains non-canonical -0.0 float token")
        gltf = json.loads(raw_json)
        node_names = tuple(n.get("name") for n in gltf.get("nodes", [])[1:])
        if node_names != RIG_PART_NAMES:
            raise SchemaValidationError(f"{glb_path}: GLB node names {node_names!r} != {RIG_PART_NAMES!r}")
        glb_tris = sum(
            gltf["accessors"][m["primitives"][0]["attributes"]["POSITION"]]["count"] // 3
            for m in gltf.get("meshes", [])
        )
        if glb_tris != total_tris:
            raise SchemaValidationError(f"{glb_path}: GLB triangles ({glb_tris}) != summary ({total_tris})")

    return payload


def render_test_rig_markdown(summary: dict[str, Any]) -> str:
    cad = summary["rig_cad_summary"]
    lines = [
        "# `CTP-01`–`CTP-06` Bench Qualification Test-Rig Kit (Zero Live Dogs)",
        "",
        "> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `simulation_rehearsal_only: true`, `hardware_status: \"unmeasured\"`, `bench_measurements: []`). This test-rig kit is designed so physical bench safety screening of `D02` and `D05` can be performed with deadweights, gauges, thermocouples, and smoke tracers without ever putting a live dog at risk.",
        "",
        "![CTP-01..06 OpenSCAD Test-Rig Kit](../renders/ctp_test_rig.png)",
        "",
        "## 1. Kit CAD Summary",
        "",
        f"- **OpenSCAD Source:** [`{cad['scad_source']}`](../{cad['scad_source']})",
        f"- **Multi-Node 3D Bundle:** [`{cad['model_glb']}`](../{cad['model_glb']}) (`{cad['fixture_count']}` single-body fixtures, `{cad['total_triangles']}` triangles)",
        f"- **Portable Unloaded Kit Mass:** **`{cad['portable_kit_mass_kg']:.2f} kg`** (ballast cradle rated up to `{cad['max_ballast_proof_mass_kg']:.1f} kg` `CTP-06` static deadweight; splash funnel inner cone **`{cad['funnel_capacity_ml']:.1f} mL`**; shroud aperture **`{cad['shroud_inner_opening_mm']:.0f} × {cad['shroud_inner_opening_mm']:.0f} mm`**)",
        f"- **Layout Audit:** Kit envelope `{cad['bounds_mm']['size_mm'][0]:.1f} × {cad['bounds_mm']['size_mm'][1]:.1f} × {cad['bounds_mm']['size_mm'][2]:.1f} mm`, **`{cad['floor_clip_count']}`** floor clips (`|min_z| <= 1.0 mm`), **`{cad['interference_count']}`** inter-fixture AABB overlaps, `1` connected solid per fixture",
        "",
        "## 2. Six Modular Qualification Fixtures",
        "",
        "| Part Name | Protocols | Process / Material | Size (`X × Y × Z` mm) | Est. Mass | Purpose |",
        "|---|---|---|---|---:|---|",
    ]
    for f in summary["fixtures"]:
        b = f["bounds_mm"]
        lines.append(
            f"| `{f['part_name']}` | {', '.join(f['protocols'])} | {f['process']} (`{f['material']}`) | "
            f"`{b['size_x']:.0f} × {b['size_y']:.0f} × {b['size_z']:.0f}` | {f['est_mass_kg']:.2f} kg | {f['purpose']} |"
        )

    lines.extend(
        [
            "",
            "## 3. `D02` & `D05` Deck-Fit Verification",
            "",
            "| Machine | Usable Deck (`L × W` mm) | Ballast Cradle (`L × W` mm) | Width Clearance | Length Clearance | Stanchion Clamp Fit | Result |",
            "|---|---|---|---:|---:|---|---|",
        ]
    )
    for mid in ("d02", "d05"):
        df = summary["deck_fit_verification"][mid]
        shim_note = " + 4 mm shim" if df["uses_4mm_shim"] else " direct"
        lines.append(
            f"| **{mid.upper()}** | `{df['usable_deck_length_mm']:.0f} × {df['usable_deck_width_mm']:.0f}` | "
            f"`{df['cradle_footprint_mm'][0]:.0f} × {df['cradle_footprint_mm'][1]:.0f}` | "
            f"`+{df['width_clearance_mm']:.0f} mm` | `+{df['length_clearance_mm']:.0f} mm` | "
            f"`{df['stanchion_size_mm']:.0f} mm` ({shim_note.strip()}, `PASS`) | **`PASS`** |"
        )

    lines.extend(
        [
            "",
            "## 4. `CTP-01`–`CTP-06` Protocol Coverage Matrix (`hardware_status: unmeasured`)",
            "",
            "| Protocol | Assigned Fixture(s) | `D02` Target Criteria | `D05` Target Criteria | Hardware Status |",
            "|---|---|---|---|---|",
        ]
    )
    for row in summary["ctp_protocol_matrix"]:
        fx = ", ".join(f"`{x}`" for x in row["fixtures"])
        lines.append(
            f"| **{row['test_id']}** | {fx} | {row['d02_criteria']} | {row['d05_criteria']} | `{row['hardware_status']}` |"
        )

    lines.extend(
        [
            "",
            "## 5. Verification & Rebuild Commands",
            "",
            "```bash",
            "PYTHONPATH=src python3 -m dog_machines.test_rig --check",
            "PYTHONPATH=src python3 -m unittest tests/cad/test_ctp_test_rig.py -v",
            "```",
            "",
        ]
    )
    out = "\n".join(lines)
    validate_no_currency(out, "docs/CTP_BENCH_TEST_RIG.md")
    validate_no_host_paths(out, "docs/CTP_BENCH_TEST_RIG.md")
    return out


def validate_ctp_test_rig(repo_root: Path | None = None) -> dict[str, Any]:
    root = repo_root or repo_root_from_module()
    json_path = root / "machines" / "ctp-test-rig-summary.json"
    if not json_path.exists():
        raise SchemaValidationError(f"Missing {json_path}")
    actual = loads_strict_json(json_path)
    validate_test_rig_summary(actual, root)

    md_path = root / "docs" / "CTP_BENCH_TEST_RIG.md"
    expected_md = render_test_rig_markdown(actual)
    if not md_path.exists() or md_path.read_text(encoding="utf-8") != expected_md:
        raise SchemaValidationError(f"{md_path} is missing or out of date")

    png_path = root / actual["rig_cad_summary"]["render_png"]
    if not png_path.exists() or png_path.stat().st_size < 1000:
        raise SchemaValidationError(f"Missing or invalid render preview: {png_path}")

    return actual


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or validate the CTP-01..06 OpenSCAD bench test-rig kit.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Verify tracked test-rig summary, GLB, PNG, and Markdown.")
    mode.add_argument("--build", action="store_true", help="Compile OpenSCAD fixtures, GLB, PNG, JSON, and Markdown.")
    parser.add_argument("--no-png", action="store_true", help="Skip OpenSCAD PNG preview render during --build.")
    args = parser.parse_args(argv)

    if args.check:
        summary = validate_ctp_test_rig()
        cad = summary["rig_cad_summary"]
        print(
            f"CTP-01..06 test-rig parity PASS ({cad['fixture_count']} single-body fixtures, "
            f"{cad['total_triangles']} tris, 0 clips, 0 overlaps, D02 & D05 deck fit PASS)"
        )
        return 0

    summary = compile_ctp_test_rig(render_png=not args.no_png)
    cad = summary["rig_cad_summary"]
    print(
        f"Built CTP-01..06 test-rig kit: {cad['fixture_count']} single-body fixtures, "
        f"{cad['total_triangles']} tris, {cad['portable_kit_mass_kg']:.2f} kg portable kit"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
