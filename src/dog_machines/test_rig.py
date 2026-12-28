"""Parametric OpenSCAD CTP-01..CTP-06 bench qualification test-rig compiler & validator.

Builds and verifies the 6-fixture zero-live-dog bench qualification test-rig kit
defined in ``cad/test_rig/ctp_test_rig.scad`` for the residential concepts:
  - Exports all 6 OpenSCAD fixtures to binary STLs (in a temp dir)
  - Verifies non-empty watertight triangles, single connected component per fixture,
    Z=0 floor contact, and zero inter-fixture AABB overlap
  - Packs a multi-node glTF 2.0 inspection bundle ``godot/assets/models/ctp_test_rig.glb``
  - Renders ``renders/ctp_test_rig.png`` (via xvfb-run + openscad when requested)
  - Computes deck-fit verification against D01–D05 profiles, deployed meshes and intake templates
  - Writes & strictly validates ``machines/ctp-test-rig-summary.json`` and ``docs/CTP_BENCH_TEST_RIG.md``
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from dog_machines.bench_intake import BENCH_INTAKE_MACHINES, validate_tracked_intake_templates
from dog_machines.cradle_fit import PAD_RADIUS_MM, PAD_X_MM, PAD_Y_MM, belt_preview, part_vertices
from dog_machines.gauge_approach import approach_report, gauge_geometry
from dog_machines.guard_check import guard_report
from dog_machines.ledger import (
    first_json_mismatch,
    humanize_criteria_text,
    loads_strict_json,
    repo_root_from_module,
    validate_all_profiles,
    validate_no_currency,
    validate_no_host_paths,
    write_json_clean,
)
from dog_machines.opening_fit import BLADES_MM, opening_screen
from dog_machines.schemas import (
    CTP_TEST_RIG_SCHEMA,
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    require_finite_num,
    require_strict_int,
    validate_status_boundary,
)
from dog_machines.slot_depth import slot_depth_report
from dog_machines.zone_fit import (
    fixture_fits_report,
    relief_grate_report,
    roller_apron_report,
    shroud_geometry,
    zone_fit_input_paths,
)
from dog_machines.stl_to_glb import (
    CHUNK_JSON,
    GLB_MAGIC,
    GLB_VERSION,
    PartSpec,
    StlMesh,
    build_glb_from_parts,
    parse_binary_stl,
)

# Canonical relative artifact paths
RIG_SCAD_REL = "cad/test_rig/ctp_test_rig.scad"
RIG_GLB_REL = "godot/assets/models/ctp_test_rig.glb"
RIG_PNG_REL = "renders/ctp_test_rig.png"

# Analytical inner capacities matching cad/test_rig/ctp_test_rig.scad geometry
FUNNEL_INNER_R1_MM = 12.0
FUNNEL_INNER_R2_MM = 67.0
FUNNEL_INNER_H_MM = 94.0
SHROUD_INNER_OPENING_MM = 236.0
MAX_PROOF_BALLAST_KG = 75.0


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
        process="CNC/bolted cruciform-rib frame + rubber foot pads",
        est_mass_kg=4.8,
        rgba=(0.32, 0.38, 0.46, 1.0),
        explode_offset_m=(-0.10, 0.08, 0.0),
        purpose=f"Models the CTP-01 occupancy load and CTP-06 proof ballast up to {MAX_PROOF_BALLAST_KG:.1f} kg across D01-D05 (including D04's 72.0 kg target with +3.0 kg margin). Pad contact and capacity are unverified.",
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
        purpose="Compares slat openings with three 18 mm wide blade tips. The integral 12 mm rod and blades remain physically unverified.",
    ),
    RigFixtureSpec(
        part_name="sto_drop_timer_mount",
        title="STO Voltage-Divider & Optical Drop-Timer Clamp",
        protocols=("CTP-01", "CTP-03"),
        material="petg_fdm",
        process="FDM 3D print + M5 captive-bolt ears + side pinch screws + snap shim set",
        est_mass_kg=0.24,
        rgba=(0.16, 0.62, 0.86, 1.0),
        explode_offset_m=(0.12, 0.08, 0.0),
        purpose="Compact 76 mm-tall, 40 mm open-throat side-entry C-clamp fitting D01-D05 stanchions (28-32 mm), D03 92 mm legs, and D04 38 mm front portal walls with zero end-threading.",
    ),
    RigFixtureSpec(
        part_name="pedal_abuse_load_adapter",
        title="D05 Foot-Pedal 150 N Lockout Load Adapter",
        protocols=("CTP-01",),
        material="petg_cf_or_6061",
        process="100%-infill PETG-CF (~0.42 kg) or CNC 6061-T6 (~0.88 kg)",
        est_mass_kg=0.42,
        rgba=(0.66, 0.72, 0.78, 1.0),
        explode_offset_m=(0.12, 0.08, 0.08),
        purpose="Slim 44 mm open-front U-cradle (8 mm walls, 28 mm pocket, raised Z=44 mm Ø10 mm locking pin) clearing D05's -Y birch cheek (11.0 mm gap) and crank arm for 150 N lockout proof.",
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
        est_mass_kg=0.84,
        rgba=(0.52, 0.44, 0.78, 1.0),
        explode_offset_m=(-0.08, 0.12, 0.10),
        purpose="236x236 mm inner opening on a 260x260 mm flange clears D01-D05 ports (including D04 Ø224 mm turret and D05 flush -X chimney face) with zero flange overhang and Ø72 mm anemometer collar.",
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


def proof_target_kg(protocol: dict[str, Any]) -> float:
    metrics = [m for m in protocol["metrics"] if m["metric_id"] == "static_proof_mass_kg"]
    if len(metrics) != 1 or metrics[0]["kind"] != "min" or metrics[0]["unit"] != "kg":
        raise SchemaValidationError("CTP-06 requires one minimum proof mass in kg")
    target = require_finite_num(metrics[0]["limit"], "static_proof_mass_kg")
    if target <= 0:
        raise SchemaValidationError("CTP-06 proof target must be positive")
    return target


def protocol_fixtures(mid: str, protocol: dict[str, Any]) -> dict[str, Any]:
    """One assignment for the kit ledger, shop checklist and Godot inspector."""
    tid = protocol["test_id"]
    names = [s.part_name for s in RIG_FIXTURE_SPECS if tid in s.protocols]
    if tid == "CTP-01":
        names.remove("sto_drop_timer_mount" if mid == "d05" else "pedal_abuse_load_adapter")
    if tid == "CTP-06":
        if mid != "d05":
            names.remove("thermal_and_splash_probe_bracket")
        target = proof_target_kg(protocol)
        if target > MAX_PROOF_BALLAST_KG:
            names.remove("occupancy_dummy_ballast_cradle")
            return {
                "rig_fixtures": names,
                "fixture_blocker": (
                    f"CTP-06 blocked with this kit. The {target} kg target exceeds the "
                    f"{MAX_PROOF_BALLAST_KG:.1f} kg cradle limit by {round(target - MAX_PROOF_BALLAST_KG, 6)} kg."
                ),
            }
    return {"rig_fixtures": names}


_DECK_FIT_CACHE: OrderedDict[tuple[Any, ...], str] = OrderedDict()
_DECK_FIT_CACHE_MAX = 4


def _digest_json(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode("utf-8")).hexdigest()


def _deck_fit_cache_key(
    root: Path,
    profiles: dict[str, dict[str, Any]],
    templates: dict[str, dict[str, Any]],
    cradle_bounds: dict[str, float],
    gauge_model: Path,
) -> tuple[Any, ...] | None:
    try:
        root_res = root.resolve()
        gauge_abs = os.path.abspath(gauge_model)
        g_st = os.stat(gauge_abs)
        file_stats: list[tuple[str, str, int, int, int, int]] = []
        for mid in BENCH_INTAKE_MACHINES:
            for p in zone_fit_input_paths(root, mid, root_resolved=root_res):
                p_abs = os.path.abspath(p)
                st = os.stat(p_abs)
                file_stats.append((mid, p_abs, st.st_dev, st.st_ino, st.st_mtime_ns, st.st_size))
    except OSError:
        return None
    return (
        str(root_res),
        _digest_json(profiles),
        _digest_json(templates),
        tuple(sorted((k, float(v)) for k, v in cradle_bounds.items())),
        (gauge_abs, g_st.st_dev, g_st.st_ino, g_st.st_mtime_ns, g_st.st_size),
        tuple(file_stats),
    )


def _compute_deck_fit_uncached(
    root: Path,
    profiles: dict[str, dict[str, Any]],
    templates: dict[str, dict[str, Any]],
    cradle_bounds: dict[str, float],
    gauge_model: Path,
) -> dict[str, dict[str, Any]]:
    cradle_len = float(cradle_bounds["size_x"])
    cradle_wid = float(cradle_bounds["size_y"])
    if (cradle_len, cradle_wid) != (2 * (PAD_X_MM + PAD_RADIUS_MM), 2 * (PAD_Y_MM + PAD_RADIUS_MM)):
        raise SchemaValidationError("Cradle bounds disagree with the four-pad footprint")
    out: dict[str, dict[str, Any]] = {}
    for mid in BENCH_INTAKE_MACHINES:
        env = profiles[mid]["canine_envelope"]
        deck_l = float(env["usable_deck_length_mm"])
        deck_w = float(env["usable_deck_width_mm"])
        w_clear = deck_w - cradle_wid
        l_clear = deck_l - cradle_len
        proof = next(p for p in templates[mid]["protocols"] if p["test_id"] == "CTP-06")
        target = proof_target_kg(proof)
        if target != 1.5 * env["max_dog_mass_kg"]:
            raise SchemaValidationError(f"{mid}: CTP-06 target disagrees with profile mass")
        clearance = next(p for p in templates[mid]["protocols"] if p["test_id"] == "CTP-02")
        metric = next(m for m in clearance["metrics"] if m["metric_id"] == "max_slat_gap_mm")
        deck_z = float(profiles[mid]["sim_tuning"]["deck_surface_height_mm"])
        model = root / "godot" / "assets" / "models" / f"{mid}.glb"
        preview = belt_preview(model, deck_z, deck_w)
        screen = opening_screen(preview, deck_w, metric["limit"])
        fits = fixture_fits_report(mid, root, model, gauge_model, deck_z)
        primary_tc = fits["timer_clamp"]["candidates"][0]
        stanchion = float(primary_tc["section_mm"][0])
        shim_mm = float(primary_tc["shim_needed_mm"])
        tc_fits = (
            bool(primary_tc["fits_section"])
            and bool(primary_tc["fits_height"])
            and bool(primary_tc["clears_guard_wall"])
            and not bool(primary_tc["end_thread_required"])
        )
        out[mid] = {
            "usable_deck_length_mm": deck_l,
            "usable_deck_width_mm": deck_w,
            "cradle_footprint_mm": [cradle_len, cradle_wid],
            "width_clearance_mm": round(w_clear, 1),
            "length_clearance_mm": round(l_clear, 1),
            "stanchion_size_mm": stanchion,
            # Legacy pre-Wave-19 schema compatibility flag (kept alongside uses_shim_mm)
            "uses_4mm_shim": abs(shim_mm - 4.0) < 0.05,
            "uses_shim_mm": shim_mm,
            "timer_clamp_fit": tc_fits,
            "fit_pass": w_clear >= 50.0 and l_clear >= 200.0,
            "proof_target_kg": target,
            "proof_margin_kg": round(MAX_PROOF_BALLAST_KG - target, 3),
            "proof_within_capacity": target <= MAX_PROOF_BALLAST_KG,
            "preview": preview,
            "opening_screen": screen,
            "gauge_approach": approach_report(preview, screen),
            "roller_aprons": roller_apron_report(mid, model, gauge_model, preview, deck_z),
            "relief_grate": relief_grate_report(mid, root, model, gauge_model, deck_z),
            "fixture_fits": fits,
        }
        if mid == "d02":
            out[mid]["slot_depth"] = slot_depth_report(model, preview, screen)
            out[mid]["guard_check"] = guard_report(model, gauge_model, out[mid])
    return out


def _compute_deck_fit(
    root: Path,
    profiles: dict[str, dict[str, Any]],
    templates: dict[str, dict[str, Any]],
    cradle_bounds: dict[str, float],
    gauge_model: Path,
) -> dict[str, dict[str, Any]]:
    cache_key = _deck_fit_cache_key(root, profiles, templates, cradle_bounds, gauge_model)
    if cache_key is None:
        return _compute_deck_fit_uncached(root, profiles, templates, cradle_bounds, gauge_model)
    cached = _DECK_FIT_CACHE.get(cache_key)
    if cached is not None:
        _DECK_FIT_CACHE.move_to_end(cache_key)
        return json.loads(cached)
    out = _compute_deck_fit_uncached(root, profiles, templates, cradle_bounds, gauge_model)
    serialized = json.dumps(out)
    _DECK_FIT_CACHE[cache_key] = serialized
    while len(_DECK_FIT_CACHE) > _DECK_FIT_CACHE_MAX:
        _DECK_FIT_CACHE.popitem(last=False)
    return out


def _build_ctp_matrix(templates: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    by_id = {
        mid: {p["test_id"]: p for p in tpl["protocols"]}
        for mid, tpl in templates.items()
    }
    matrix = []
    for i in range(1, 7):
        tid = f"CTP-0{i}"
        row = {
            "test_id": tid,
            "fixtures": [s.part_name for s in RIG_FIXTURE_SPECS if tid in s.protocols],
            "hardware_status": "unmeasured",
            "bench_measurements": [],
            "by_machine": {},
        }
        for mid in BENCH_INTAKE_MACHINES:
            proto = by_id[mid][tid]
            row[f"{mid}_criteria"] = proto["target_criteria"]
            row["by_machine"][mid] = {
                **protocol_fixtures(mid, proto),
                "metrics": [
                    {key: m[key] for key in ("metric_id", "kind", "limit", "unit")}
                    for m in proto["metrics"]
                ],
            }
        matrix.append(row)
    return matrix


def compile_ctp_test_rig(
    *,
    repo_root: Path | None = None,
    output_dir: Path | None = None,
    render_png: bool = False,
) -> dict[str, Any]:
    """Compile all 6 CTP-01..06 fixtures non-mutatingly (or to repo outputs when output_dir=None)."""
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    templates = validate_tracked_intake_templates(root)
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

    deck_fit = _compute_deck_fit(root, profiles, templates, bounds_by_name["occupancy_dummy_ballast_cradle"], glb_dest)
    ctp_matrix = _build_ctp_matrix(templates)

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
            "max_ballast_proof_mass_kg": MAX_PROOF_BALLAST_KG,
            "gauge_blades_mm": [list(blade) for blade in BLADES_MM],
            "gauge_geometry": gauge_geometry(),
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
        validate_test_rig_summary(summary, root, profiles=profiles, templates=templates)
        write_json_clean(root / "machines" / "ctp-test-rig-summary.json", summary)
        md_text = render_test_rig_markdown(summary)
        (root / "docs" / "CTP_BENCH_TEST_RIG.md").write_text(md_text, encoding="utf-8")

    return summary


@lru_cache(maxsize=8)
def _inspect_rig_glb_cached(
    abs_path: str, dev: int, ino: int, mtime_ns: int, size: int
) -> tuple[tuple[tuple[str, int, tuple[float, float, float, float, float, float]], ...], int, dict[str, float]]:
    """Parse and verify ctp_test_rig.glb once per file stat signature, returning part tris, AABBs, and shroud aperture."""
    _ = (dev, ino, mtime_ns, size)
    glb_path = Path(abs_path)
    glb_bytes = glb_path.read_bytes()
    if len(glb_bytes) < 28:
        raise SchemaValidationError(f"{glb_path}: truncated GLB")
    magic, version, total_len = struct.unpack_from("<III", glb_bytes, 0)
    if magic != GLB_MAGIC or version != GLB_VERSION or total_len != len(glb_bytes):
        raise SchemaValidationError(f"{glb_path}: invalid GLB header or length")
    json_len, chunk_type = struct.unpack_from("<II", glb_bytes, 12)
    if chunk_type != CHUNK_JSON or 20 + json_len > len(glb_bytes):
        raise SchemaValidationError(f"{glb_path}: invalid or truncated GLB JSON chunk")

    def _reject_glb_constant(val: str) -> Any:
        raise SchemaValidationError(f"{glb_path}: non-standard GLB JSON constant {val!r}")

    try:
        raw_json = glb_bytes[20 : 20 + json_len].decode("utf-8")
        gltf = json.loads(raw_json, parse_constant=_reject_glb_constant)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SchemaValidationError(f"{glb_path}: corrupt GLB JSON chunk: {exc}") from exc
    if not isinstance(gltf, dict):
        raise SchemaValidationError(f"{glb_path}: GLB JSON root must be an object")
    if re.search(r"-0\.0(?![0-9])", raw_json):
        raise SchemaValidationError(f"{glb_path}: contains non-canonical -0.0 float token")
    try:
        nodes = gltf["nodes"]
        meshes = gltf["meshes"]
        accessors = gltf["accessors"]
        node_names = tuple(n["name"] for n in nodes[1:])
        if node_names != RIG_PART_NAMES or len(meshes) != len(RIG_PART_NAMES):
            raise SchemaValidationError(
                f"{glb_path}: GLB node names {node_names!r} != {RIG_PART_NAMES!r}"
            )
        part_stats: list[tuple[str, int, tuple[float, float, float, float, float, float]]] = []
        glb_tris = 0
        for pname, node in zip(RIG_PART_NAMES, nodes[1:]):
            mesh_obj = meshes[node["mesh"]]
            prims = mesh_obj["primitives"]
            if not isinstance(prims, list) or len(prims) != 1:
                raise SchemaValidationError(
                    f"{glb_path}: fixture {pname!r} must have exactly 1 primitive"
                )
            acc = accessors[prims[0]["attributes"]["POSITION"]]
            part_tris = require_strict_int(acc["count"], f"{glb_path}.{pname}.count") // 3
            glb_tris += part_tris
            pts = list(part_vertices(glb_path, pname))
            xs, ys, zs = zip(*pts)
            part_stats.append((pname, part_tris, (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))))
    except (AttributeError, KeyError, IndexError, TypeError) as exc:
        raise SchemaValidationError(f"{glb_path}: malformed GLB structure ({exc})") from exc
    return tuple(part_stats), glb_tris, shroud_geometry(glb_path)


def validate_test_rig_summary(
    payload: dict[str, Any],
    repo_root: Path | None = None,
    *,
    profiles: dict[str, dict[str, Any]] | None = None,
    templates: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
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
    if cad.get("scad_source") != RIG_SCAD_REL:
        raise SchemaValidationError(f"{src}: scad_source must be {RIG_SCAD_REL!r}")
    if cad.get("model_glb") != RIG_GLB_REL:
        raise SchemaValidationError(f"{src}: model_glb must be {RIG_GLB_REL!r}")
    if cad.get("render_png") != RIG_PNG_REL:
        raise SchemaValidationError(f"{src}: render_png must be {RIG_PNG_REL!r}")
    if require_strict_int(cad.get("fixture_count"), f"{src}.fixture_count") != len(RIG_PART_NAMES):
        raise SchemaValidationError(f"{src}: fixture_count mismatch")
    if require_strict_int(cad.get("interference_count"), f"{src}.interference_count") != 0:
        raise SchemaValidationError(f"{src}: interference_count must be 0")
    if require_strict_int(cad.get("floor_clip_count"), f"{src}.floor_clip_count") != 0:
        raise SchemaValidationError(f"{src}: floor_clip_count must be 0")
    total_tris = require_strict_int(cad.get("total_triangles"), f"{src}.total_triangles")
    expected_kit_mass = round(sum(s.est_mass_kg for s in RIG_FIXTURE_SPECS), 2)
    if require_finite_num(cad.get("portable_kit_mass_kg"), f"{src}.portable_kit_mass_kg") != expected_kit_mass:
        raise SchemaValidationError(f"{src}: portable_kit_mass_kg != {expected_kit_mass}")
    expected_funnel_ml = _funnel_capacity_ml()
    if require_finite_num(cad.get("funnel_capacity_ml"), f"{src}.funnel_capacity_ml") != expected_funnel_ml:
        raise SchemaValidationError(f"{src}: funnel_capacity_ml != {expected_funnel_ml}")
    shroud_open = require_finite_num(cad.get("shroud_inner_opening_mm"), f"{src}.shroud_inner_opening_mm")
    if shroud_open != SHROUD_INNER_OPENING_MM or shroud_open < 224.0:
        raise SchemaValidationError(f"{src}: shroud_inner_opening_mm must equal {SHROUD_INNER_OPENING_MM} mm")

    fixtures = payload.get("fixtures", [])
    if not isinstance(fixtures, list):
        raise SchemaValidationError(f"{src}: fixtures must be a list")
    names = tuple(f.get("part_name") for f in fixtures)
    if names != RIG_PART_NAMES:
        raise SchemaValidationError(f"{src}: fixtures must match {RIG_PART_NAMES}")

    bounds_by_name: dict[str, dict[str, float]] = {}
    sum_tris = 0
    for f, spec in zip(fixtures, RIG_FIXTURE_SPECS):
        pname = f["part_name"]
        if (
            f.get("protocols") != list(spec.protocols)
            or f.get("purpose") != spec.purpose
            or require_finite_num(f.get("est_mass_kg"), pname) != spec.est_mass_kg
        ):
            raise SchemaValidationError(f"{src}: {pname} differs from fixture specification")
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

    if cad.get("gauge_geometry") != gauge_geometry():
        raise SchemaValidationError(f"{src}: blade positions differ from gauge specification")
    if cad.get("gauge_blades_mm") != [list(blade) for blade in BLADES_MM]:
        raise SchemaValidationError(f"{src}: blade footprints differ from gauge specification")
    if require_finite_num(cad.get("max_ballast_proof_mass_kg"), src) != MAX_PROOF_BALLAST_KG:
        raise SchemaValidationError(f"{src}: cradle limit differs from fixture specification")

    root = repo_root or repo_root_from_module()
    if repo_root is not None:
        scad_path = repo_root / RIG_SCAD_REL
        if not scad_path.exists():
            raise SchemaValidationError(f"{src}: missing scad_source {scad_path}")

        glb_path = repo_root / RIG_GLB_REL
        if not glb_path.exists():
            raise SchemaValidationError(f"{src}: missing tracked GLB {glb_path}")
        glb_abs = os.path.abspath(glb_path)
        g_st = os.stat(glb_abs)
        part_stats, glb_tris, glb_shroud = _inspect_rig_glb_cached(
            glb_abs, g_st.st_dev, g_st.st_ino, g_st.st_mtime_ns, g_st.st_size
        )
        for f_rec, (pname, part_tris, actual_b) in zip(fixtures, part_stats):
            if part_tris != int(f_rec["triangle_count"]):
                raise SchemaValidationError(
                    f"{glb_path}: fixture {pname!r} GLB triangles ({part_tris}) != summary ({f_rec['triangle_count']})"
                )
            b_exp = bounds_by_name[pname]
            exp_b = (b_exp["min_x"], b_exp["max_x"], b_exp["min_y"], b_exp["max_y"], b_exp["min_z"], b_exp["max_z"])
            if any(abs(a - e) > 0.05 for a, e in zip(actual_b, exp_b)):
                raise SchemaValidationError(
                    f"{glb_path}: fixture {pname!r} AABB {actual_b} disagrees with summary {exp_b}"
                )
        if glb_tris != total_tris:
            raise SchemaValidationError(f"{glb_path}: GLB triangles ({glb_tris}) != summary ({total_tris})")
        if shroud_open != glb_shroud["aperture_x_mm"] or shroud_open != glb_shroud["aperture_y_mm"]:
            raise SchemaValidationError(
                f"{src}: shroud_inner_opening_mm ({shroud_open}) != GLB aperture "
                f"({glb_shroud['aperture_x_mm']} × {glb_shroud['aperture_y_mm']})"
            )

    loaded_templates = templates if templates is not None else validate_tracked_intake_templates(root)
    loaded_profiles = profiles if profiles is not None else validate_all_profiles(root)
    expected_fit = _compute_deck_fit(
        root, loaded_profiles, loaded_templates, bounds_by_name["occupancy_dummy_ballast_cradle"],
        root / RIG_GLB_REL,
    )
    if not all(fit["fit_pass"] for fit in expected_fit.values()):
        raise SchemaValidationError(f"{src}: cradle footprint violates profile clearances")
    for name, expected in (
        ("deck_fit_verification", expected_fit),
        ("ctp_protocol_matrix", _build_ctp_matrix(loaded_templates)),
    ):
        # JSON comparison distinguishes false/true from numeric 0/1.
        actual_val = payload.get(name)
        if json.dumps(actual_val, sort_keys=True) != json.dumps(expected, sort_keys=True):
            detail = first_json_mismatch(actual_val, expected, name)
            raise SchemaValidationError(
                f"{src}: {name} drifted from profiles, meshes, compiled DXFs or intake templates "
                f"({detail}); run `PYTHONPATH=src python3 -m dog_machines.test_rig --build`"
            )

    return payload


def render_test_rig_markdown(summary: dict[str, Any]) -> str:
    cad = summary["rig_cad_summary"]
    lines = [
        "# `CTP-01`–`CTP-06` Bench Qualification Test-Rig Kit (Zero Live Dogs)",
        "",
        "> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `simulation_rehearsal_only: true`, `hardware_status: \"unmeasured\"`, `bench_measurements: []`). This agent-run preview covers D01–D05 and awaits owner review. No physical testing has taken place.",
        "",
        "![CTP-01..06 OpenSCAD Test-Rig Kit](../renders/ctp_test_rig.png)",
        "",
        "## 1. Kit CAD Summary",
        "",
        f"- **OpenSCAD Source:** [`{cad['scad_source']}`](../{cad['scad_source']})",
        f"- **Multi-Node 3D Bundle:** [`{cad['model_glb']}`](../{cad['model_glb']}) (`{cad['fixture_count']}` single-body fixtures, `{cad['total_triangles']}` triangles)",
        f"- **Portable Unloaded Kit Mass:** **`{cad['portable_kit_mass_kg']:.2f} kg`** (modeled cradle limit of `{cad['max_ballast_proof_mass_kg']:.1f} kg` `CTP-06` static deadweight; splash funnel inner cone **`{cad['funnel_capacity_ml']:.1f} mL`**; shroud aperture **`{cad['shroud_inner_opening_mm']:.0f} × {cad['shroud_inner_opening_mm']:.0f} mm`**)",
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

    lines.extend([
        "",
        "## 3. Residential cradle preview",
        "",
        "Press **T** in Godot and choose D01–D05. **Kit** shows the six loose fixtures. "
        "Use the slider or **[** and **]** to move the empty cradle in 1% steps. "
        "**Rear**, **Center** and **Front** jump to 10%, 50% and 90% of the available travel. "
        "D03 uses the deployed deck. D06 has no residential intake template.",
        "",
        "### Footprint and proof ballast",
        "",
        "The footprint screen requires at least 200 mm of spare length and 50 mm of spare width "
        "across the entire profile envelope. These are total differences. The slat span below is shorter.",
        "",
        "CTP-06 compares the [intake target](BENCH_MEASUREMENT_INTAKE.md) with the modeled ballast "
        f"limit of {cad['max_ballast_proof_mass_kg']:.1f} kg. Both numbers describe deadweights. "
        "The estimated empty cradle mass is separate and gives no extra capacity. "
        "A zero margin means the target exactly equals the limit. No load or pad contact is verified.",
        "",
        "| Machine | Profile L × W (mm) | Spare L × W (mm) | Footprint | Timer clamp | CTP-06 target | Margin |",
        "|---|---:|---:|---|---|---:|---:|",
    ])
    fits = summary["deck_fit_verification"]
    for mid, df in fits.items():
        tc = df["fixture_fits"]["timer_clamp"]
        primary = tc["candidates"][0]
        tc_status = tc["status"]
        if tc_status == "side_entry_fit_with_shim":
            clamp = f"{primary['section_mm'][0]:.0f} mm ({primary['shim_needed_mm']:.0f} mm shim, side-entry)"
        elif tc_status == "blocked_span_shortfall":
            clamp = f"**Blocked ({primary['clear_span_z_mm']:.0f} < {tc['fixture_geometry']['collar_height_mm']:.0f} mm span)**"
        elif tc_status == "blocked_no_stanchion":
            clamp = f"**Blocked ({primary['section_mm'][0]:.0f} mm wall > {tc['fixture_geometry']['jaw_width_mm']:.0f} mm jaw)**"
        else:
            clamp = tc_status
        result = "Within limits" if df["fit_pass"] else "Outside limits"
        margin = f"{df['proof_margin_kg']:+.1f} kg"
        if not df["proof_within_capacity"]:
            margin = f"**Blocked ({margin})**"
        lines.append(
            f"| {mid.upper()} | {df['usable_deck_length_mm']:.0f} × {df['usable_deck_width_mm']:.0f} | "
            f"{df['length_clearance_mm']:.0f} × {df['width_clearance_mm']:.0f} | {result} | {clamp} | "
            f"{df['proof_target_kg']:.1f} kg | {margin} |"
        )

    lines.extend([
        "",
        "### Level cradle above the slats",
        "",
        "The preview keeps the 420 × 360 mm footprint inside the upper slat span. "
        "The level cradle base is set by the highest slat with positive area beneath any pad. "
        "A gap is the distance from that plane to the highest material beneath the indicated pair. "
        "The side view exaggerates height. A zero gap can coincide with substantial openings.",
        "",
        "| Machine | Upper slat span | Rear pose gap | Center pose gap | Front pose gap |",
        "|---|---:|---:|---:|---:|",
    ])
    for mid, df in fits.items():
        preview = df["preview"]
        gaps = [
            max(preview["poses"][pos]["rear_gap_mm"], preview["poses"][pos]["front_gap_mm"])
            for pos in ("rear", "center", "front")
        ]
        lines.append(f"| {mid.upper()} | {preview['slat_span_mm']:.1f} mm | "
                     + " | ".join(f"{v:.2f} mm" for v in gaps) + " |")

    lines.extend([
        "",
        "### Four pad footprints",
        "",
        f"Each 60 mm pad has {fits['d02']['preview']['pad_sides']} sides in the OpenSCAD model "
        f"and covers {fits['d02']['preview']['pad_area_mm2']:,.2f} mm² in plan view. "
        "The maps split each footprint into slat tops at the cradle plane (teal), "
        "slat tops below it (amber) and openings (gray). Openings include both slat gaps and drainage slots.",
        "",
        "The table gives the percentage of the four footprints combined that lies over material "
        "at the cradle plane. The range covers 101 evenly spaced positions, including both ends. "
        "Values can jump when a pad first overlaps a higher slat. No interpolation or load rating is implied.",
        "",
        "| Machine | Rear | Center | Front | Sampled range |",
        "|---|---:|---:|---:|---:|",
    ])
    for mid, df in fits.items():
        preview = df["preview"]
        sweep = preview["sweep_at_plane_pct"]
        row = " | ".join(f"{preview['poses'][name]['at_plane_pct']:.2f}%" for name in ("rear", "center", "front"))
        lines.append(f"| {mid.upper()} | {row} | {min(sweep):.2f}–{max(sweep):.2f}% |")

    center = fits["d02"]["preview"]["poses"]["center"]
    d04_margin = fits["d04"]["proof_margin_kg"]
    d04_note = (
        f"D04’s {fits['d04']['proof_target_kg']:.1f} kg proof target clears the upgraded "
        f"{cad['max_ballast_proof_mass_kg']:.1f} kg cradle limit with {d04_margin:+.1f} kg margin."
        if fits["d04"]["proof_within_capacity"]
        else "D04’s proof load remains blocked."
    )
    lines.extend([
        "",
        f"On D02 at center, both gaps are zero. The material at the plane covers {center['at_plane_pct']:.2f}% "
        f"of the footprints and the remaining {100 - center['at_plane_pct']:.2f}% lies over openings. "
        f"These are geometric projections of the empty kit. They omit tilt, compression, pressure, "
        f"load sharing, stability and interference with other parts. {d04_note}",
        "",
        "The [rig summary](../machines/ctp-test-rig-summary.json) records the four pad areas at each preset "
        "and the combined percentage at every slider position.",
    ])

    lines.extend([
        "",
        "### CTP-02 opening comparison",
        "",
        "Choose **CTP-02** or **Gap gauge** to expose the deployed deck. Select **Gaps** or **Slots**, "
        "then click the map or step with `[` and `]`. Switch blades to compare the centered tip outlines. "
        "The deck marker locates the opening. The enlarged plan shows the blade at the same scale as the opening.",
        "",
        "| Deck | Slat gaps | Widest gap | Intake limit | Above limit | Largest height step | Internal slots |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for mid, fit in fits.items():
        screen = fit["opening_screen"]
        lines.append(
            f"| {mid.upper()} | {screen['gaps']['count']} | {screen['max_gap_width_mm']:.1f} mm "
            f"| {screen['slat_gap_limit_mm']:.1f} mm | {screen['gaps_above_limit']} "
            f"| {screen['max_height_step_mm']:.3f} mm | {screen['slots']['count']} |"
        )
    lines.extend([
        "",
        "The intake limit applies to the horizontal gap between successive upper slats. "
        "The height step is the absolute difference between their top elevations. "
        "Slots are enclosed openings within a single slat and are counted separately.",
        "",
        "Each count below compares a blade tip to an opening in plan. **Clear** leaves space on both axes. "
        "**Touch** means an exact nominal match on at least one axis with no overlap. "
        "**Overlap** means the tip extends over material. Equality leaves no allowance for tolerances.",
        "",
        "| Opening type | Blade tip | Clear | Touch | Overlap |",
        "|---|---|---:|---:|---:|",
    ])
    for kind in ("gaps", "slots"):
        for index, (thickness, span) in enumerate(summary["rig_cad_summary"]["gauge_blades_mm"]):
            rows = [fit["opening_screen"][kind]["by_blade"][index] for fit in fits.values()]
            counts = " | ".join(str(sum(row[key] for row in rows)) for key in ("clear", "touch", "overlap"))
            lines.append(f"| {kind.capitalize()} | {thickness:.1f} × {span:.0f} mm | {counts} |")
    d02 = fits["d02"]["opening_screen"]
    lines.extend([
        "",
        f"**D02 review.** The 4 mm blade outline has space on both axes in "
        f"{d02['slots']['by_blade'][-1]['clear']} drainage slots. Review these separately from the "
        f"{d02['gaps']['count']} inter-slat gaps when interpreting the 4 mm probe requirement.",
        "",
        "This stationary top view omits insertion depth, the rest of the gauge, deck ends, "
        "rollers, guards, deformation and motion. Probe access and rejection remain unverified. "
        "The preview writes no bench measurements.",
        "",
        "### Stepped gauge approach",
        "",
        "Choose **Center tip** to align the selected blade with the middle of the opening. "
        "**Center row** aligns the middle blade along the length of the opening while keeping the "
        "selected blade centered across its width. **Plan** returns to the single-tip comparison.",
        "",
        "The three blades project 46, 40 and 34 mm from one shoulder. Their centers are 46 mm apart. "
        "Moving the slider lowers the rigid gauge from 24 mm above the reference plane to the first "
        "touch by any blade, including edge contact, or until the selected tip reaches that plane. "
        "The reference is the higher adjacent slat top for a gap, or the surrounding slat top for a slot.",
        "",
        "The counts below cover the five deployed decks. The last column counts modeled touches "
        "before the selected blade reaches the plane.",
        "",
        "| Alignment | Selected blade | Plane reached without contact | Touch at plane | Earlier touch |",
        "|---|---:|---:|---:|---:|",
    ])
    for mode, title in (("tip", "Center tip"), ("row", "Center row")):
        for i, (thickness, _) in enumerate(BLADES_MM):
            outcomes = [
                value for fit in fits.values() for rows in fit["gauge_approach"].values()
                for value in rows[i][mode]
            ]
            free = sum(v["count"] for v in outcomes if not v["touching_blades_mm"])
            level = sum(v["count"] for v in outcomes if v["touching_blades_mm"] and v["above_mm"] == 0)
            early = sum(v["count"] for v in outcomes if v["above_mm"] > 0)
            lines.append(f"| {title} | {thickness:.1f} mm | {free} | {level} | {early} |")
    lines.extend([
        "",
        "On D02, compare the 4 mm blade at the same drainage slot in both alignments. "
        "With the tip centered, the longer 3 mm blade touches the slat while the selected tip is "
        "12 mm above it. Centering the row moves the blades sideways by 46 mm and allows the "
        "selected tip to reach the plane without a modeled touch.",
        "",
        "Only tip encounters with upper slat faces count. The approach stops at the plane even "
        "when there is room below. The preview excludes other components, insertion depth, tilt, "
        "compliance and manufacturing tolerances. Physical blade rejection remains unmeasured.",
        "",
        "### D02 slot depth",
        "",
        "With D02 and **Slots** selected, choose **Slot depth**. This starts with the blade row "
        "centered when opened from **Plan**. Switch alignment or blade, pick a slot on the map "
        "and drag **Lower gauge**. The cutaway exposes the modeled belt and frame under the tips.",
        "",
    ])
    depth = fits["d02"]["slot_depth"]
    ids = depth["profile_by_slot"]
    lines.extend([
        f"The selected tip stops at the {depth['slat_thickness_mm']:.1f} mm slat underside or the "
        "first touch of any tip with the belt or frame. Depth is positive downward from the slat top. "
        "A negative value means that the selected tip is still above it. Slot numbers run rear to "
        "front, with three lanes per slat in order of increasing CAD Y.",
        "",
        "The table compares all three blade selections with the row centered. The last column "
        "gives the first surface touched for the 4 mm selection.",
        "",
        "| Slot numbers | 3 mm depth | 3.5 mm depth | 4 mm depth | 4 mm selection |",
        "|---|---:|---:|---:|---|",
    ])
    labels = {"slat": "Slat top", "frame": "Frame crossbar", "belt": "Belt roller"}
    for index, group in enumerate(depth["profiles"]):
        runs: list[list[int]] = []
        for slot, profile in enumerate(ids, 1):
            if profile == index:
                if runs and runs[-1][1] == slot - 1:
                    runs[-1][1] = slot
                else:
                    runs.append([slot, slot])
        numbers = ", ".join(f"{a}–{b}" if a != b else str(a) for a, b in runs)
        values = " | ".join(f"{case['depth_mm']:.3f} mm" for case in group["row"])
        hits = group["row"][-1]["contacts"]
        result = ", ".join(sorted({labels[h["surface"]] for h in hits})) or "Underside reached"
        lines.append(f"| {numbers} | {values} | {result} |")
    lines.extend([
        "",
        "The longer 3 mm blade reaches lower features first when the 4 mm blade is selected. "
        "Centering the tip instead of the row makes the longer blade meet the slat top with the "
        "selected tip still 12 mm above it. The [rig summary](../machines/ctp-test-rig-summary.json) "
        "records both alignments for every slot. Decimal places reflect model coordinates.",
        "",
        "This comparison covers rigid blade tips on a stationary deck. It omits the handle, other "
        "assemblies, motion, tilt, deflection and tolerances. Reaching the underside establishes "
        "no physical clearance or probe result. Bench measurements remain blank.",
        "",
        "### D02 guard check",
        "",
        "Choose **Guard check** on a D02 slot. **Find overlap** selects an affected placement. "
        "Use **Flip rod** to turn the whole gauge 180° about the deck normal while keeping the "
        "same slot and alignment. The gauge stays at the start of the approach, with the selected "
        "blade 24 mm above the slat. Red marks an intersection in that pose.",
        "",
    ])
    check = fits["d02"]["guard_check"]
    rod = check["rod"]
    low, high = check["height_band_mm"]
    lines.extend([
        f"The {rod['width_mm']:g} mm rod extends {rod['end_mm'] - rod['start_mm']:g} mm beyond the handle. "
        f"The side guard and frame sections are constant from Z = {low:g} to {high:g} mm throughout "
        "the sampled X range. That band covers the rod from the start of the approach down to "
        "the selected tip’s underside limit. A side overlap is already present at the start.",
        "",
        "The table lists every setting with an overlap. A slot can intersect both parts.",
        "",
        "| Rod points toward | Alignment | Blade | Guard overlap count | Slot numbers with post overlap |",
        "|---|---|---:|---:|---|",
    ])
    for case in check["cases"]:
        hits = case["slots_by_part"]
        if any(hits.values()):
            posts = ", ".join(map(str, hits["frame"])) or "None"
            lines.append(
                f"| {'+Y' if case['direction_y'] > 0 else '−Y'} | Center {case['mode']} "
                f"| {case['blade_mm']:g} mm | {len(hits['safety_guard'])} | {posts} |"
            )
    lines.extend([
        "",
        f"The [rig summary](../machines/ctp-test-rig-summary.json) covers {check['placements']:,} placements. "
        "Slot 85 is just beyond the front edge of the guard with the 3 mm tip centered and the "
        "rod pointing toward −Y. Turning the gauge also moves its flat back across the slot.",
        "",
        "This checks the integral rod against the stationary side guards and frame only. "
        "It excludes the grip, hand access and motion between poses. The slot depth view uses "
        "the original +Y orientation. The CTP-02 roller-apron probe result remains unmeasured.",
        "",
        "### Deck-end roller-apron probe zones (D01–D05)",
        "",
        "Choose **CTP-02** (or **Gap gauge**) and press **Aprons** to inspect the rear and front "
        "deck ends along the Y = 0 centerline against the integral Ø12 mm gauge rod. All measurements "
        "come directly from the stationary `belt`, `frame`, and `wash_bar` GLB meshes.",
        "",
        "| Machine | End | Exposed roller | Nearest structure | Entry opening | Roller / slat-corner clr | Solid overlap | Ø12 mm probe |",
        "|---|---|---:|---|---:|---:|---:|---|",
    ])
    for mid, df in fits.items():
        ap = df["roller_aprons"]
        for end in ("rear", "front"):
            e = ap[end]
            obs = e["nearest_obstacle"]["label"]
            sgap = "Open end" if e["slat_to_obstacle_gap_mm"] is None else f"{e['slat_to_obstacle_gap_mm']:.2f} mm"
            if e["roller_to_obstacle_gap_mm"] is None:
                rgap = "Open end"
            else:
                rgap = f"{e['roller_to_obstacle_gap_mm']:+.2f} / {e['slat_corner_clearance_mm']:+.2f} mm"
            ov = f"**{e['solid_overlap_mm']:.1f} mm**" if e["solid_overlap_mm"] > 0 else "0.0 mm"
            admit = "Admitted (open top)" if e["admits_12mm_probe"] else "Blocked"
            lines.append(
                f"| {mid.upper()} | {end.capitalize()} | {e['exposed_roller_x_mm']:.2f} mm | {obs} | "
                f"{sgap} | {rgap} | {ov} | {admit} |"
            )
    any_apron_overlap = any(df["roller_aprons"]["has_solid_overlap"] for df in fits.values())
    any_slat_jam = any(df["roller_aprons"]["has_slat_wrap_interference"] for df in fits.values())
    any_apron_admit = any(
        df["roller_aprons"][e]["admits_12mm_probe"] for df in fits.values() for e in ("rear", "front")
    )
    all_ends = [df["roller_aprons"][e] for df in fits.values() for e in ("rear", "front")]
    probe_d = float(next(iter(fits.values()))["roller_aprons"]["probe_diameter_mm"])
    if any_apron_overlap or any_slat_jam or any_apron_admit:
        apron_note = (
            "One or more residential deck ends still report roller-apron overlap, moving-slat corner interference, "
            f"or open Ø{probe_d:.1f} mm probe admission. Physical roller-apron probe rejection remains unmeasured."
        )
    else:
        min_roller_clr = min(float(e["roller_to_obstacle_gap_mm"]) for e in all_ends)
        min_corner_clr = min(float(e["slat_corner_clearance_mm"]) for e in all_ends)
        min_entry = min(float(e["slat_to_obstacle_gap_mm"]) for e in all_ends)
        max_entry = max(float(e["slat_to_obstacle_gap_mm"]) for e in all_ends)
        apron_note = (
            f"All {len(all_ends)} residential deck ends (D01–D05 rear and front) report **0.0 mm** solid "
            f"roller overlap, positive bare-roller clearance (`>= {min_roller_clr:+.2f} mm`), positive moving rigid-slat "
            f"corner clearance (`>= {min_corner_clr:+.2f} mm` outside `R_corner = hypot(r + slat_t/2, slat_w/2)`), "
            f"and above-slat anti-pinch entry openings (`{min_entry:.2f}`–`{max_entry:.2f} mm < {probe_d:.1f} mm`) "
            f"blocking the `Ø{probe_d:.1f} mm` probe rod in static CAD. "
            "Physical roller-apron probe rejection remains unmeasured."
        )
    lines.extend([
        "",
        apron_note,
        "",
        "### Stationary rear relief grates (D01, D03, D04, D05)",
        "",
        "On D01, D03, D04, and D05, press **Grate** inside **CTP-02** to inspect the stationary rear "
        "`potty_relief_grate` openings, closed `potty_gate` rotary drum clearances, and 3D-vs-DXF slot deltas. "
        "(D02 uses a continuous perforated drainage belt and has no stationary rear grate.)",
        "",
        "| Machine | 3D slot (X × Y mm) | DXF nominal (X × Y mm) | Δ width / span | Drum core clearance | Drum flange clearance | Plenum overlap |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    present_grates = [df["relief_grate"] for df in fits.values() if df["relief_grate"]["present"]]
    for mid, df in fits.items():
        gr = df["relief_grate"]
        if not gr["present"]:
            continue
        ov = f"**{gr['plenum_overlap_x_mm']:.1f} mm**" if gr["plenum_overlap_x_mm"] > 0 else "0.0 mm"
        lines.append(
            f"| {mid.upper()} | {gr['slot_count']} × {gr['slot_width_x_mm']:.3f} × {gr['slot_span_y_mm']:.0f} | "
            f"{gr['dxf_slot_count']} × {gr['dxf_slot_width_x_mm']:.1f} × {gr['dxf_slot_span_y_mm']:.0f} | "
            f"{gr['width_delta_vs_dxf_mm']:+.3f} / {gr['span_delta_vs_dxf_mm']:+.0f} mm | "
            f"{gr['clearance_to_drum_core_mm']:.3f} mm | {gr['clearance_to_drum_flange_mm']:.3f} mm | {ov} |"
        )
    total_grate_slots = sum(int(gr["slot_count"]) for gr in present_grates)
    def _grate_dxf_match(gr: dict[str, Any]) -> bool:
        if "dxf_match" in gr:
            return bool(gr["dxf_match"])
        dt = float(
            gr.get(
                "thickness_delta_vs_dxf_mm",
                float(gr["grate_thickness_mm"]) - float(gr["dxf_thickness_mm"]),
            )
        )
        return (
            gr["slot_count"] == gr["dxf_slot_count"]
            and abs(float(gr["width_delta_vs_dxf_mm"])) < 1e-6
            and abs(float(gr["span_delta_vs_dxf_mm"])) < 1e-6
            and abs(dt) < 1e-6
            and float(gr["plenum_overlap_x_mm"]) == 0.0
        )

    grates_match_dxf = all(_grate_dxf_match(gr) for gr in present_grates)
    grate_thick = float(present_grates[0]["dxf_thickness_mm"])
    grate_parity_note = (
        f"All {len(present_grates)} 3D relief grates match their {grate_thick:.1f} mm 304 stainless DXF plates "
        "with `0.000 mm` slot width, span, and thickness deltas and `0.0 mm` carbon-plenum overlap."
        if grates_match_dxf
        else "One or more 3D relief grates differ from their nominal DXF plate geometry or overlap the rear plenum."
    )
    tc_geom = fits["d05"]["fixture_fits"]["timer_clamp"]["fixture_geometry"]
    pa_geom = fits["d05"]["fixture_fits"]["pedal_adapter"]["fixture_geometry"]
    sh_geom = fits["d05"]["fixture_fits"]["plenum_shroud"]["fixture_geometry"]
    lines.extend([
        "",
        f"All {total_grate_slots} modeled relief-grate slots across D01, D03, D04, and D05 admit both the 4.0 mm no-go blade "
        f"and the Ø{probe_d:.1f} mm probe rod by design (waste-drop zone separate from the walking slat deck). "
        f"{grate_parity_note}",
        "",
        "### Remaining CTP fixture fits (timer clamp, pedal adapter & plenum shroud)",
        "",
        "Select **Timer clamp**, **Pedal adapter**, or **Tracer shroud** (or **CTP-05**) on any residential "
        "deck in Godot to view the 2D fixture-fit cross-section derived from `ctp_test_rig.glb` and the host GLB.",
        "",
        f"| Machine | `sto_drop_timer_mount` ({tc_geom['jaw_width_mm']:.0f} mm C-jaw / {tc_geom['collar_height_mm']:.0f} mm tall / {tc_geom['throat_width_mm']:.0f} mm open throat) | "
        f"`pedal_abuse_load_adapter` ({pa_geom['saddle_width_mm']:.0f} mm open-front cradle / {pa_geom['wall_thickness_mm']:.0f} mm walls) | "
        f"`smoke_tracer_plenum_shroud` ({sh_geom['aperture_x_mm']:.0f} mm aperture / {sh_geom['outer_x_mm']:.0f} mm flange) |",
        "|---|---|---|---|",
    ])
    for mid, df in fits.items():
        ff = df["fixture_fits"]
        lines.append(
            f"| {mid.upper()} | {ff['timer_clamp']['summary']} | {ff['pedal_adapter']['summary']} | "
            f"{ff['plenum_shroud']['summary']} |"
        )
    lines.extend([
        "",
        "These checks evaluate static CAD solids only; fixture tolerance stacks, hand access, and physical "
        "bench readings remain unmeasured (`hardware_status: \"unmeasured\"`, `bench_measurements: []`).",
        "",
        "## 4. Protocol assignments",
        "",
        "Select a protocol in Godot to inspect its targets and assigned fixtures. "
        "All hardware remains unmeasured. A fixture assignment describes the intended comparison only.",
    ])
    titles = {f["part_name"]: f["title"] for f in summary["fixtures"]}
    for mid in fits:
        lines.extend([
            "",
            f"### [{mid.upper()} checklist]({mid.upper()}_SHOP_CHECKLIST.md)",
            "",
            "| Protocol | Fixture assignment | Target |",
            "|---|---|---|",
        ])
        for row in summary["ctp_protocol_matrix"]:
            assignment = row["by_machine"][mid]
            fx = ", ".join(titles[x] for x in assignment["rig_fixtures"])
            if "fixture_blocker" in assignment:
                fx += f" **{assignment['fixture_blocker']}**"
            crit = humanize_criteria_text(str(row[mid + "_criteria"]))
            lines.append(f"| {row['test_id']} | {fx.strip()} | {crit} |")

    lines.extend(
        [
            "",
            "## 5. Verification & Rebuild Commands",
            "",
            "```bash",
            "PYTHONPATH=src python3 -m dog_machines.test_rig --build",
            "PYTHONPATH=src python3 -m dog_machines.build_manual --build",
            "PYTHONPATH=src python3 -m dog_machines.home_fit",
            "PYTHONPATH=src python3 -m dog_machines.test_rig --check",
            "PYTHONPATH=src python3 -m unittest discover -s tests/cad -p test_ctp_test_rig.py -v",
            "```",
            "",
        ]
    )
    out = "\n".join(lines)
    validate_no_currency(out, "docs/CTP_BENCH_TEST_RIG.md")
    validate_no_host_paths(out, "docs/CTP_BENCH_TEST_RIG.md")
    return out


def validate_ctp_test_rig(
    repo_root: Path | None = None,
    *,
    profiles: dict[str, dict[str, Any]] | None = None,
    templates: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    root = repo_root or repo_root_from_module()
    json_path = root / "machines" / "ctp-test-rig-summary.json"
    if not json_path.exists():
        raise SchemaValidationError(f"Missing {json_path}")
    actual = loads_strict_json(json_path)
    validate_test_rig_summary(actual, root, profiles=profiles, templates=templates)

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
            f"{cad['total_triangles']} tris, 0 clips, 0 overlaps, D01–D05 geometry and proof targets checked)"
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
