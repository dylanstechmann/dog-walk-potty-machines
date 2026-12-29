"""Desktop-FDM 3D-printable STL pack compiler & fail-closed validator (D02, D03 & D05).

Exports 12 single-connected-body, Z=0 seated prototype parts from
``cad/printables/d02_d05_printables.scad`` and ``cad/printables/d03_printables.scad``
into ``fabrication/printables/*.stl``, verifying every part fits within a standard
250 x 210 x 210 mm desktop FDM build volume and passes vertex-welded single-body
topology checks.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import struct
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dog_machines.ledger import (
    loads_strict_json,
    repo_root_from_module,
    validate_no_currency,
    validate_no_host_paths,
    write_json_clean,
)
from dog_machines.schemas import (
    PRINTABLE_STL_PACK_SCHEMA,
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    require_finite_num,
    require_strict_int,
    validate_status_boundary,
)
from dog_machines.stl_to_glb import (
    CHUNK_JSON,
    GLB_MAGIC,
    GLB_VERSION,
    PartSpec,
    build_glb_from_parts,
    parse_binary_stl,
    scad_mm_to_godot_m,
)
from dog_machines.test_rig import count_mesh_connected_components

FDM_BUILD_VOLUME_MM: tuple[float, float, float] = (250.0, 210.0, 210.0)
PRINTABLES_DIR_REL = "cad/printables"
D01_PRINTABLES_SCAD_REL = f"{PRINTABLES_DIR_REL}/d01_printables.scad"
PRINTABLES_SCAD_REL = f"{PRINTABLES_DIR_REL}/d02_d05_printables.scad"
D03_PRINTABLES_SCAD_REL = f"{PRINTABLES_DIR_REL}/d03_printables.scad"
D04_PRINTABLES_SCAD_REL = f"{PRINTABLES_DIR_REL}/d04_printables.scad"
PRINTABLES_SCAD_SOURCES: tuple[str, ...] = (
    D01_PRINTABLES_SCAD_REL,
    PRINTABLES_SCAD_REL,
    D03_PRINTABLES_SCAD_REL,
    D04_PRINTABLES_SCAD_REL,
)
MODELS_DIR_REL = "godot/assets/models"
PRINTABLE_KIT_GLB_REL = f"{MODELS_DIR_REL}/printable_stls_kit.glb"


@dataclass(frozen=True)
class PrintablePartSpec:
    part_name: str
    machine_id: str
    scad_source: str
    title: str
    material: str
    qty_per_unit: int
    layer_height_mm: float
    perimeters: int
    infill_pct: int
    supports_required: bool
    purpose: str
    platter_offset_mm: tuple[float, float, float]
    rgba: tuple[float, float, float, float]


PRINTABLE_PART_SPECS: tuple[PrintablePartSpec, ...] = (
    PrintablePartSpec(
        part_name="d01_45cfm_radial_impeller_168mm",
        machine_id="d01",
        scad_source=D01_PRINTABLES_SCAD_REL,
        title="D01 45 CFM Rear Carbon Plenum Impeller",
        material="petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=40,
        supports_required=True,
        purpose="Balanced 6-blade Ø168 mm backward-curved shrouded rotor drawing 45 CFM through D01 rear relief slots (light build-plate tree supports under upper shroud ring).",
        platter_offset_mm=(-337.5, -450.0, 0.0),
        rgba=(0.48, 0.36, 0.88, 1.0),
    ),
    PrintablePartSpec(
        part_name="d01_tether_breakaway_clip_15n",
        machine_id="d01",
        scad_source=D01_PRINTABLES_SCAD_REL,
        title="D01 15 N Magnetic Breakaway Tether Clip",
        material="petg_cf",
        qty_per_unit=2,
        layer_height_mm=0.16,
        perimeters=5,
        infill_pct=60,
        supports_required=False,
        purpose="Top-entry neodymium breakaway side-rail guide tether clip releasing cleanly at ~15 N tension (unmeasured).",
        platter_offset_mm=(-112.5, -450.0, 0.0),
        rgba=(0.58, 0.44, 0.90, 1.0),
    ),
    PrintablePartSpec(
        part_name="d01_slat_end_shroud_clip",
        machine_id="d01",
        scad_source=D01_PRINTABLES_SCAD_REL,
        title="D01 Anti-Pinch Slat-End Shroud Clip",
        material="pom_c_or_petg_cf",
        qty_per_unit=6,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=50,
        supports_required=False,
        purpose="Modular beveled slat-end shroud & glide-rail saddle enclosing D01 curved slat edges.",
        platter_offset_mm=(112.5, -450.0, 0.0),
        rgba=(0.40, 0.48, 0.86, 1.0),
    ),
    PrintablePartSpec(
        part_name="d01_twist_bagger_funnel_collar",
        machine_id="d01",
        scad_source=D01_PRINTABLES_SCAD_REL,
        title="D01 Twist-Bagger Intake Funnel Collar",
        material="petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=40,
        supports_required=False,
        purpose="Self-supporting sloped funnel collar directing solid waste from D01 rotary drum into twist-bagger cassette.",
        platter_offset_mm=(337.5, -450.0, 0.0),
        rgba=(0.54, 0.40, 0.78, 1.0),
    ),
    PrintablePartSpec(
        part_name="d02_radial_impeller_176mm",
        machine_id="d02",
        scad_source=PRINTABLES_SCAD_REL,
        title="D02 55 CFM Radial Carbon Blower Impeller",
        material="petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=40,
        supports_required=True,
        purpose="Balanced 6-blade backward-curved shrouded radial rotor drawing 55 CFM through D02 rear relief slots (use light build-plate tree supports under upper shroud ring).",
        platter_offset_mm=(-337.5, -225.0, 0.0),
        rgba=(0.16, 0.62, 0.86, 1.0),
    ),
    PrintablePartSpec(
        part_name="d02_underbelt_glide_rail_clip",
        machine_id="d02",
        scad_source=PRINTABLES_SCAD_REL,
        title="D02 Under-Belt Glide Rail Saddle (Rev B)",
        material="pom_c_or_petg_cf",
        qty_per_unit=6,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=50,
        supports_required=False,
        purpose="Modular UHMW wear-strip saddle supporting twin longitudinal under-belt rails (186.7 mm span).",
        platter_offset_mm=(-112.5, -225.0, 0.0),
        rgba=(0.24, 0.68, 0.92, 1.0),
    ),
    PrintablePartSpec(
        part_name="d02_wash_nozzle_manifold_block",
        machine_id="d02",
        scad_source=PRINTABLES_SCAD_REL,
        title="D02 Warm-Rinse & Air-Knife Nozzle Block",
        material="petg_cf",
        qty_per_unit=2,
        layer_height_mm=0.16,
        perimeters=5,
        infill_pct=60,
        supports_required=False,
        purpose="Quick-disconnect under-deck rinse spray boss + horizontal air-knife slot plenum.",
        platter_offset_mm=(112.5, -225.0, 0.0),
        rgba=(0.20, 0.54, 0.78, 1.0),
    ),
    PrintablePartSpec(
        part_name="d02_load_cell_isolation_mount",
        machine_id="d02",
        scad_source=PRINTABLES_SCAD_REL,
        title="D02 Corner Foot Mount",
        material="petg_cf",
        qty_per_unit=4,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=50,
        supports_required=False,
        purpose="Mount for a corner foot. Its recess held a load cell and stays empty now that the deck switches sit under the belt.",
        platter_offset_mm=(337.5, -225.0, 0.0),
        rgba=(0.36, 0.44, 0.54, 1.0),
    ),
    PrintablePartSpec(
        part_name="d03_40cfm_radial_impeller_190mm",
        machine_id="d03",
        scad_source=D03_PRINTABLES_SCAD_REL,
        title="D03 40 CFM Vertical Carbon Tower Impeller",
        material="petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=40,
        supports_required=True,
        purpose="Balanced 6-blade Ø190 mm backward-curved shrouded rotor drawing 40 CFM through D03 upper wall-cabinet carbon bed (light build-plate tree supports under upper shroud ring).",
        platter_offset_mm=(-337.5, 0.0, 0.0),
        rgba=(0.16, 0.78, 0.56, 1.0),
    ),
    PrintablePartSpec(
        part_name="d03_stow_interlock_cam_bracket",
        machine_id="d03",
        scad_source=D03_PRINTABLES_SCAD_REL,
        title="D03 STOW1 Positive-Opening Hinge Cam Bracket",
        material="petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.16,
        perimeters=5,
        infill_pct=60,
        supports_required=False,
        purpose="Self-supporting cam ramp bracket actuating the dual-channel STOW1 positive-opening NC switch at the D03 deck hinge.",
        platter_offset_mm=(-112.5, 0.0, 0.0),
        rgba=(0.22, 0.72, 0.44, 1.0),
    ),
    PrintablePartSpec(
        part_name="d03_compact_mist_nozzle_block",
        machine_id="d03",
        scad_source=D03_PRINTABLES_SCAD_REL,
        title="D03 Compact Mist-Rinse & Wipe Nozzle Block",
        material="petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.16,
        perimeters=5,
        infill_pct=60,
        supports_required=False,
        purpose="Compact 5-port mist-rinse manifold with self-supporting 45-deg teardrop feed gallery for D03 rear potty dock.",
        platter_offset_mm=(112.5, 0.0, 0.0),
        rgba=(0.18, 0.66, 0.62, 1.0),
    ),
    PrintablePartSpec(
        part_name="d03_fold_latch_detent_housing",
        machine_id="d03",
        scad_source=D03_PRINTABLES_SCAD_REL,
        title="D03 Fold-Deck Mechanical Floor-Latch Housing",
        material="pom_c_or_petg_cf",
        qty_per_unit=2,
        layer_height_mm=0.16,
        perimeters=5,
        infill_pct=80,
        supports_required=False,
        purpose="Self-centering open-throat mechanical latch detent guide securing D03 hinged deck during walking and stowage.",
        platter_offset_mm=(337.5, 0.0, 0.0),
        rgba=(0.34, 0.74, 0.50, 1.0),
    ),
    PrintablePartSpec(
        part_name="d04_80cfm_turret_impeller_204mm",
        machine_id="d04",
        scad_source=D04_PRINTABLES_SCAD_REL,
        title="D04 80 CFM Rooftop HEPA+Carbon Impeller",
        material="petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=45,
        supports_required=True,
        purpose="High-static 6-blade Ø204 mm backward-curved radial rotor delivering 80 CFM @ 260 Pa across D04 HEPA H13 + 2.5 kg carbon turret (light build-plate tree supports under upper shroud ring).",
        platter_offset_mm=(-337.5, 225.0, 0.0),
        rgba=(0.86, 0.42, 0.72, 1.0),
    ),
    PrintablePartSpec(
        part_name="d04_louver_fail_open_hinge_bracket",
        machine_id="d04",
        scad_source=D04_PRINTABLES_SCAD_REL,
        title="D04 LOUV1 Fail-Open Damper Hinge Clevis",
        material="petg_cf",
        qty_per_unit=2,
        layer_height_mm=0.16,
        perimeters=5,
        infill_pct=60,
        supports_required=False,
        purpose="Rooftop torsion-spring pivot clevis with 45-deg teardrop Ø6.4 mm pin bore letting LOUV1 snap open 10->85 deg on power loss.",
        platter_offset_mm=(-112.5, 225.0, 0.0),
        rgba=(0.82, 0.36, 0.64, 1.0),
    ),
    PrintablePartSpec(
        part_name="d04_hepa_carbon_filter_latch",
        machine_id="d04",
        scad_source=D04_PRINTABLES_SCAD_REL,
        title="D04 Tool-Free HEPA & Carbon Turret Latch",
        material="petg",
        qty_per_unit=4,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=50,
        supports_required=False,
        purpose="Quarter-turn rooftop compression latch clamping the dual-stage HEPA H13 + 2.5 kg carbon turret cover tool-free.",
        platter_offset_mm=(112.5, 225.0, 0.0),
        rgba=(0.90, 0.50, 0.78, 1.0),
    ),
    PrintablePartSpec(
        part_name="d04_open_portal_breakbeam_hood",
        machine_id="d04",
        scad_source=D04_PRINTABLES_SCAD_REL,
        title="D04 Open-Portal OCC1 Breakbeam Hood",
        material="petg_cf",
        qty_per_unit=2,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=50,
        supports_required=False,
        purpose="Splash- & ambient-light-shielded open-top optical breakbeam housing mounted on D04 walk-in portal.",
        platter_offset_mm=(337.5, 225.0, 0.0),
        rgba=(0.76, 0.38, 0.68, 1.0),
    ),
    PrintablePartSpec(
        part_name="d05_weight_interlock_latch_14mm",
        machine_id="d05",
        scad_source=PRINTABLES_SCAD_REL,
        title="D05 Rev B 14 mm Deck-Weight Interlock Latch Cam",
        material="pom_c_or_petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.16,
        perimeters=6,
        infill_pct=100,
        supports_required=False,
        purpose="Reinforced 14 mm-thick (16 mm neck) zero-electronics latch engaging the keyed Ø90 mm stop collar.",
        platter_offset_mm=(-337.5, 450.0, 0.0),
        rgba=(0.88, 0.54, 0.18, 1.0),
    ),
    PrintablePartSpec(
        part_name="d05_curved_glide_rail_segment",
        machine_id="d05",
        scad_source=PRINTABLES_SCAD_REL,
        title="D05 Curved Under-Slat Glide Rail Segment (Rev B)",
        material="pom_c_or_petg_cf",
        qty_per_unit=6,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=50,
        supports_required=False,
        purpose="Modular contoured support segment maintaining 180 mm slat span under D05 curved deck.",
        platter_offset_mm=(-112.5, 450.0, 0.0),
        rgba=(0.78, 0.62, 0.36, 1.0),
    ),
    PrintablePartSpec(
        part_name="d05_eddy_caliper_magnet_carrier",
        machine_id="d05",
        scad_source=PRINTABLES_SCAD_REL,
        title="D05 Dual-Halbach Eddy-Brake Magnet Caliper",
        material="petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.20,
        perimeters=5,
        infill_pct=60,
        supports_required=False,
        purpose="Adjustable U-yoke holding opposing neodymium blocks across the 6 mm C110 copper flywheel.",
        platter_offset_mm=(112.5, 450.0, 0.0),
        rgba=(0.62, 0.44, 0.78, 1.0),
    ),
    PrintablePartSpec(
        part_name="d05_charcoal_chimney_cartridge",
        machine_id="d05",
        scad_source=PRINTABLES_SCAD_REL,
        title="D05 Refillable 0.9 kg Charcoal Chimney Cassette",
        material="petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.24,
        perimeters=3,
        infill_pct=25,
        supports_required=False,
        purpose="Tool-free louvered cassette tray holding mesh-screened granular activated carbon in D05 chimney.",
        platter_offset_mm=(337.5, 450.0, 0.0),
        rgba=(0.46, 0.52, 0.58, 1.0),
    ),
)

PRINTABLE_PART_NAMES: tuple[str, ...] = tuple(s.part_name for s in PRINTABLE_PART_SPECS)


def _canonical_mesh_signature(mesh: Any) -> list[tuple[tuple[int, int, int], ...]]:
    """Order-independent canonical triangle signature at 0.001 mm vertex resolution."""
    tris = [
        tuple(sorted((round(v[0] * 1000), round(v[1] * 1000), round(v[2] * 1000)) for v in tri))
        for tri in mesh.triangles
    ]
    tris.sort()
    return tris


def _stl_geometry_matches(existing_stl: Path, candidate_stl: Path) -> bool:
    """Return True iff candidate STL has identical size and order-independent triangle geometry (0.001 mm)."""
    if not existing_stl.exists() or existing_stl.stat().st_size != candidate_stl.stat().st_size:
        return False
    old_mesh = parse_binary_stl(existing_stl)
    new_mesh = parse_binary_stl(candidate_stl)
    if len(old_mesh.triangles) != len(new_mesh.triangles):
        return False
    return _canonical_mesh_signature(old_mesh) == _canonical_mesh_signature(new_mesh)


def export_printable_stl(
    scad_path: Path,
    part_name: str,
    stl_out: Path,
    *,
    skip_if_unchanged: bool = True,
) -> Path:
    """Export one named printable part from OpenSCAD as binary STL (fail-closed).

    Compiles to a sibling staging file first and preserves the existing tracked
    binary STL when triangle count, file size, and bounds match within 0.001 mm
    to eliminate non-deterministic binary STL diff churn across OpenSCAD runs.
    """
    stl_out.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = stl_out.with_suffix(".stl.tmp")
    if tmp_out.exists():
        tmp_out.unlink()
    cmd = [
        "openscad",
        "--export-format",
        "binstl",
        "-D",
        f'part="{part_name}"',
        "-o",
        str(tmp_out),
        str(scad_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        if tmp_out.exists():
            tmp_out.unlink()
        raise RuntimeError(
            f"OpenSCAD printable STL export failed for part={part_name!r} "
            f"(exit {proc.returncode}): {proc.stderr.strip()}"
        )
    if not tmp_out.exists() or tmp_out.stat().st_size <= 84:
        if tmp_out.exists():
            tmp_out.unlink()
        raise ValueError(f"OpenSCAD produced empty STL for part={part_name!r}")
    if skip_if_unchanged and _stl_geometry_matches(stl_out, tmp_out):
        tmp_out.unlink()
        return stl_out
    tmp_out.replace(stl_out)
    return stl_out


def render_printables_kit_png(scad_path: Path, png_out: Path) -> Path:
    """Render an isometric studio platter PNG of all 12 printable parts."""
    png_out.parent.mkdir(parents=True, exist_ok=True)
    base_cmd = [
        "openscad",
        "--imgsize=1100,720",
        "--colorscheme=Tomorrow",
        "--autocenter",
        "--viewall",
        "--camera=0,0,0,58,0,34,0",
        "-D",
        'part="assembly"',
        "-o",
        str(png_out),
        str(scad_path),
    ]
    cmd = ["xvfb-run", "-a", *base_cmd] if shutil.which("xvfb-run") else base_cmd
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not png_out.exists() or png_out.stat().st_size == 0:
        raise RuntimeError(f"OpenSCAD printable kit PNG render failed: {proc.stderr.strip()}")
    return png_out


def count_degenerate_triangles(mesh: Any, area_eps_mm2: float = 1e-9) -> int:
    """Count zero-area / collinear degenerate triangles in a parsed BinarySTLMesh."""
    degen = 0
    for (v0, v1, v2) in mesh.triangles:
        ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
        wx, wy, wz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
        cx = uy * wz - uz * wy
        cy = uz * wx - ux * wz
        cz = ux * wy - uy * wx
        if 0.5 * ((cx * cx + cy * cy + cz * cz) ** 0.5) <= area_eps_mm2:
            degen += 1
    return degen


def _inspect_stl_file(stl_path: Path, spec: PrintablePartSpec, rel_stl_path: str) -> dict[str, Any]:
    mesh = parse_binary_stl(stl_path)
    comps = count_mesh_connected_components(mesh)
    degen = count_degenerate_triangles(mesh)
    bmin, bmax = mesh.bounds_min_mm, mesh.bounds_max_mm
    sx = round(bmax[0] - bmin[0], 2)
    sy = round(bmax[1] - bmin[1], 2)
    sz = round(bmax[2] - bmin[2], 2)
    return {
        "part_name": spec.part_name,
        "machine_id": spec.machine_id,
        "scad_source": spec.scad_source,
        "title": spec.title,
        "material": spec.material,
        "qty_per_unit": spec.qty_per_unit,
        "stl_path": rel_stl_path,
        "file_size_bytes": int(stl_path.stat().st_size),
        "triangle_count": len(mesh.triangles),
        "degenerate_triangle_count": degen,
        "connected_components": comps,
        "bounds_mm": {
            "min_x": round(bmin[0], 2),
            "min_y": round(bmin[1], 2),
            "min_z": round(bmin[2], 2),
            "size_x": sx,
            "size_y": sy,
            "size_z": sz,
        },
        "platter_offset_mm": [float(v) for v in spec.platter_offset_mm],
        "print_profile": {
            "layer_height_mm": spec.layer_height_mm,
            "perimeters": spec.perimeters,
            "infill_pct": spec.infill_pct,
            "supports_required": spec.supports_required,
        },
        "purpose": spec.purpose,
        "hardware_status": "unmeasured",
    }


def _pack_printable_kit_glb(stl_paths_by_name: dict[str, Path], out_glb: Path) -> int:
    """Pack all 12 desktop-FDM STLs into a multi-node PBR glTF 2.0 platter .glb."""
    part_specs: list[PartSpec] = []
    for spec in PRINTABLE_PART_SPECS:
        part_specs.append(
            PartSpec(
                name=spec.part_name,
                stl_path=stl_paths_by_name[spec.part_name],
                rgba=spec.rgba,
                metallic=0.15,
                roughness=0.52,
                pivot_mm=(0.0, 0.0, 0.0),
                node_offset_mm=spec.platter_offset_mm,
            )
        )
    report = build_glb_from_parts(part_specs, out_glb, root_name="printable_kit_root")
    return report.file_size_bytes


def _build_manifest_dict(parts_out: list[dict[str, Any]], kit_glb_size: int) -> dict[str, Any]:
    return {
        "schema": PRINTABLE_STL_PACK_SCHEMA,
        "schema_version": 1,
        "scad_source": PRINTABLES_SCAD_REL,
        "scad_sources": list(PRINTABLES_SCAD_SOURCES),
        "kit_glb_path": PRINTABLE_KIT_GLB_REL,
        "kit_glb_size_bytes": kit_glb_size,
        "fdm_build_volume_mm": list(FDM_BUILD_VOLUME_MM),
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "part_count": len(parts_out),
        "total_triangles": sum(int(p["triangle_count"]) for p in parts_out),
        "parts": parts_out,
    }


def repack_printable_kit_glb(
    *,
    repo_root: Path | None = None,
    output_glb: Path | None = None,
) -> dict[str, Any]:
    """Repack printable_stls_kit.glb directly from tracked binary STLs without OpenSCAD."""
    root = repo_root or repo_root_from_module()
    stl_dir = root / "fabrication" / "printables"
    parts_out: list[dict[str, Any]] = []
    stl_paths_by_name: dict[str, Path] = {}
    for spec in PRINTABLE_PART_SPECS:
        stl_path = stl_dir / f"{spec.part_name}.stl"
        if not stl_path.exists():
            raise FileNotFoundError(f"Missing tracked printable STL for --pack-glb: {stl_path}")
        stl_paths_by_name[spec.part_name] = stl_path
        parts_out.append(_inspect_stl_file(stl_path, spec, f"fabrication/printables/{spec.part_name}.stl"))

    target_glb = output_glb if output_glb is not None else (root / PRINTABLE_KIT_GLB_REL)
    kit_glb_size = _pack_printable_kit_glb(stl_paths_by_name, target_glb)
    manifest = _build_manifest_dict(parts_out, kit_glb_size)
    if output_glb is None:
        validate_printable_stl_pack(manifest, root)
        write_json_clean(root / "machines" / "printable-stl-pack.json", manifest)
        (root / "docs" / "PRINTABLE_STL_PACK.md").write_text(
            render_printable_pack_markdown(manifest), encoding="utf-8"
        )
    return manifest


def compile_printable_stls(
    *,
    repo_root: Path | None = None,
    output_dir: Path | None = None,
    render_png: bool = True,
) -> dict[str, Any]:
    """Compile all 12 printable STLs + multi-node printable_stls_kit.glb."""
    root = repo_root or repo_root_from_module()
    for rel_scad in PRINTABLES_SCAD_SOURCES:
        if not (root / rel_scad).exists():
            raise FileNotFoundError(f"Missing OpenSCAD printables source: {root / rel_scad}")

    dest_dir = output_dir if output_dir is not None else (root / "fabrication" / "printables")
    dest_dir.mkdir(parents=True, exist_ok=True)

    parts_out: list[dict[str, Any]] = []
    stl_paths_by_name: dict[str, Path] = {}
    for spec in PRINTABLE_PART_SPECS:
        stl_path = dest_dir / f"{spec.part_name}.stl"
        export_printable_stl(
            root / spec.scad_source,
            spec.part_name,
            stl_path,
            skip_if_unchanged=(output_dir is None),
        )
        stl_paths_by_name[spec.part_name] = stl_path
        rel_path = f"fabrication/printables/{spec.part_name}.stl"
        parts_out.append(_inspect_stl_file(stl_path, spec, rel_path))

    kit_glb_out = (
        (output_dir / "printable_stls_kit.glb")
        if output_dir is not None
        else (root / PRINTABLE_KIT_GLB_REL)
    )
    kit_glb_size = _pack_printable_kit_glb(stl_paths_by_name, kit_glb_out)

    if render_png:
        png_path = (output_dir / "printable_stls_kit.png") if output_dir is not None else (root / "renders" / "printable_stls_kit.png")
        render_printables_kit_png(root / PRINTABLES_SCAD_REL, png_path)

    manifest = _build_manifest_dict(parts_out, kit_glb_size)
    if output_dir is None:
        validate_printable_stl_pack(manifest, root)
        write_json_clean(root / "machines" / "printable-stl-pack.json", manifest)
        md_text = render_printable_pack_markdown(manifest)
        (root / "docs" / "PRINTABLE_STL_PACK.md").write_text(md_text, encoding="utf-8")
    return manifest


def _validate_printable_kit_glb(
    glb_path: Path,
    expected_size_bytes: int,
    src: str,
) -> None:
    if not glb_path.exists():
        raise SchemaValidationError(f"{src}: missing packed printable kit GLB {glb_path.name}")
    glb_bytes = glb_path.read_bytes()
    if len(glb_bytes) != expected_size_bytes:
        raise SchemaValidationError(
            f"{src}: tracked GLB size {len(glb_bytes)} != manifest kit_glb_size_bytes {expected_size_bytes}"
        )
    if len(glb_bytes) < 28:
        raise SchemaValidationError(f"{src}: printable_stls_kit.glb truncated ({len(glb_bytes)} bytes)")
    magic, version, total_len = struct.unpack_from("<III", glb_bytes, 0)
    if magic != GLB_MAGIC or version != GLB_VERSION or total_len != len(glb_bytes):
        raise SchemaValidationError(f"{src}: invalid glTF 2.0 header in {glb_path.name}")
    json_len, chunk_type = struct.unpack_from("<II", glb_bytes, 12)
    if chunk_type != CHUNK_JSON:
        raise SchemaValidationError(
            f"{src}: {glb_path.name} chunk 0 type 0x{chunk_type:08X} != JSON (0x{CHUNK_JSON:08X})"
        )
    if 20 + json_len > len(glb_bytes):
        raise SchemaValidationError(f"{src}: {glb_path.name} JSON chunk exceeds file length")
    raw_json = glb_bytes[20 : 20 + json_len].decode("utf-8")
    if re.search(r"-0\.0(?![0-9])", raw_json):
        raise SchemaValidationError(f"{src}: {glb_path.name} contains IEEE -0.0 in JSON chunk")
    gltf = json.loads(raw_json)
    nodes = gltf.get("nodes", [])
    if not isinstance(nodes, list):
        raise SchemaValidationError(f"{src}: {glb_path.name} nodes must be a list")

    mesh_node_entries: list[tuple[int, dict[str, Any]]] = [
        (idx, n) for idx, n in enumerate(nodes) if isinstance(n, dict) and "mesh" in n
    ]
    for _, node in mesh_node_entries:
        if not isinstance(node.get("name"), str):
            raise SchemaValidationError(f"{src}: {glb_path.name} mesh node missing string name")
    mesh_node_names = tuple(node["name"] for _, node in mesh_node_entries)
    if mesh_node_names != PRINTABLE_PART_NAMES:
        raise SchemaValidationError(
            f"{src}: {glb_path.name} node order/set {mesh_node_names} != {PRINTABLE_PART_NAMES}"
        )

    # Verify default scene references root node 'printable_kit_root' containing all 8 mesh nodes
    scene_idx = gltf.get("scene")
    scenes = gltf.get("scenes", [])
    if not isinstance(scene_idx, int) or isinstance(scene_idx, bool) or not isinstance(scenes, list) or not (0 <= scene_idx < len(scenes)):
        raise SchemaValidationError(f"{src}: {glb_path.name} missing valid default scene")
    scene_roots = scenes[scene_idx].get("nodes", [])
    if not isinstance(scene_roots, list) or len(scene_roots) != 1 or not (0 <= scene_roots[0] < len(nodes)):
        raise SchemaValidationError(f"{src}: {glb_path.name} default scene must reference single root node")
    root_node = nodes[scene_roots[0]]
    if not isinstance(root_node, dict) or root_node.get("name") != "printable_kit_root":
        raise SchemaValidationError(f"{src}: {glb_path.name} root node must be named 'printable_kit_root'")
    expected_child_indices = [idx for idx, _ in mesh_node_entries]
    if root_node.get("children") != expected_child_indices:
        raise SchemaValidationError(
            f"{src}: {glb_path.name} root children do not match {len(PRINTABLE_PART_SPECS)} mesh nodes"
        )

    mesh_nodes = {node["name"]: node for _, node in mesh_node_entries}
    for spec in PRINTABLE_PART_SPECS:
        expected_trans = list(scad_mm_to_godot_m(spec.platter_offset_mm))
        actual_trans = mesh_nodes[spec.part_name].get("translation", [])
        if len(actual_trans) != 3 or any(abs(a - e) > 1e-6 for a, e in zip(actual_trans, expected_trans)):
            raise SchemaValidationError(
                f"{src}: {glb_path.name} node {spec.part_name!r} translation {actual_trans} != {expected_trans}"
            )


def validate_printable_stl_pack(payload: dict[str, Any], repo_root: Path) -> dict[str, Any]:
    """Fail-closed validation of printable-stl-pack.json + live binary STL inspection."""
    src = "machines/printable-stl-pack.json"
    if payload.get("schema") != PRINTABLE_STL_PACK_SCHEMA:
        raise SchemaValidationError(f"{src}: unexpected schema {payload.get('schema')!r}")
    validate_status_boundary(payload.get("status_boundary"), src)
    validate_no_host_paths(payload, src)
    validate_no_currency(payload, src)

    if payload.get("hardware_status") != "unmeasured":
        raise SchemaValidationError(f"{src}: hardware_status must remain 'unmeasured'")
    if payload.get("fdm_build_volume_mm") != list(FDM_BUILD_VOLUME_MM):
        raise SchemaValidationError(f"{src}: fdm_build_volume_mm mismatch")
    scad_path = repo_root / str(payload.get("scad_source", ""))
    if not scad_path.exists():
        raise SchemaValidationError(f"{src}: missing scad_source {payload.get('scad_source')!r}")
    if payload.get("scad_sources") != list(PRINTABLES_SCAD_SOURCES):
        raise SchemaValidationError(f"{src}: scad_sources mismatch {payload.get('scad_sources')!r}")
    for rel_scad in PRINTABLES_SCAD_SOURCES:
        if not (repo_root / rel_scad).exists():
            raise SchemaValidationError(f"{src}: missing scad source {rel_scad!r}")
    if payload.get("kit_glb_path") != PRINTABLE_KIT_GLB_REL:
        raise SchemaValidationError(
            f"{src}: expected kit_glb_path {PRINTABLE_KIT_GLB_REL!r}, got {payload.get('kit_glb_path')!r}"
        )
    kit_glb_size = require_strict_int(payload.get("kit_glb_size_bytes"), f"{src}.kit_glb_size_bytes")
    _validate_printable_kit_glb(repo_root / PRINTABLE_KIT_GLB_REL, kit_glb_size, src)

    parts = payload.get("parts", [])
    if require_strict_int(payload.get("part_count"), f"{src}.part_count") != len(PRINTABLE_PART_SPECS):
        raise SchemaValidationError(f"{src}: expected {len(PRINTABLE_PART_SPECS)} parts")
    if len(parts) != len(PRINTABLE_PART_SPECS):
        raise SchemaValidationError(f"{src}: parts list length mismatch")
    if tuple(p.get("part_name") for p in parts) != PRINTABLE_PART_NAMES:
        raise SchemaValidationError(f"{src}: part_name order/set mismatch")

    bx, by, bz = FDM_BUILD_VOLUME_MM
    tri_sum = 0
    platter_boxes: list[tuple[str, float, float, float, float]] = []
    for spec, part in zip(PRINTABLE_PART_SPECS, parts):
        pname = spec.part_name
        if part.get("hardware_status") != "unmeasured":
            raise SchemaValidationError(f"{src}.{pname}: hardware_status must remain 'unmeasured'")
        if part.get("machine_id") != spec.machine_id:
            raise SchemaValidationError(f"{src}.{pname}: machine_id mismatch")
        if part.get("scad_source") != spec.scad_source:
            raise SchemaValidationError(f"{src}.{pname}: scad_source mismatch")
        if part.get("material") != spec.material:
            raise SchemaValidationError(f"{src}.{pname}: material mismatch")
        if require_strict_int(part.get("qty_per_unit"), f"{src}.{pname}.qty_per_unit") != spec.qty_per_unit:
            raise SchemaValidationError(f"{src}.{pname}: qty_per_unit mismatch")
        expected_rel = f"fabrication/printables/{pname}.stl"
        if part.get("stl_path") != expected_rel:
            raise SchemaValidationError(f"{src}.{pname}: unexpected stl_path {part.get('stl_path')!r}")
        raw_offset = part.get("platter_offset_mm")
        if (
            not isinstance(raw_offset, list)
            or len(raw_offset) != 3
            or any(
                abs(require_finite_num(v, f"{src}.{pname}.platter_offset_mm") - exp) > 1e-6
                for v, exp in zip(raw_offset, spec.platter_offset_mm)
            )
        ):
            raise SchemaValidationError(
                f"{src}.{pname}: platter_offset_mm {raw_offset!r} != {list(spec.platter_offset_mm)}"
            )
        expected_prof = {
            "layer_height_mm": spec.layer_height_mm,
            "perimeters": spec.perimeters,
            "infill_pct": spec.infill_pct,
            "supports_required": spec.supports_required,
        }
        if part.get("print_profile") != expected_prof:
            raise SchemaValidationError(f"{src}.{pname}: print_profile mismatch")
        comps = require_strict_int(part.get("connected_components"), f"{src}.{pname}.connected_components")
        if comps != 1:
            raise SchemaValidationError(f"{src}.{pname}: expected single connected body (1), got {comps}")
        tris = require_strict_int(part.get("triangle_count"), f"{src}.{pname}.triangle_count")
        if tris < 12:
            raise SchemaValidationError(f"{src}.{pname}: triangle_count too small ({tris})")
        degen = require_strict_int(
            part.get("degenerate_triangle_count"), f"{src}.{pname}.degenerate_triangle_count"
        )
        if degen != 0:
            raise SchemaValidationError(
                f"{src}.{pname}: expected 0 degenerate triangles, manifest reports {degen}"
            )
        tri_sum += tris

        b = part.get("bounds_mm", {})
        min_x = require_finite_num(b.get("min_x"), f"{src}.{pname}.min_x")
        min_y = require_finite_num(b.get("min_y"), f"{src}.{pname}.min_y")
        min_z = require_finite_num(b.get("min_z"), f"{src}.{pname}.min_z")
        sx = require_finite_num(b.get("size_x"), f"{src}.{pname}.size_x")
        sy = require_finite_num(b.get("size_y"), f"{src}.{pname}.size_y")
        sz = require_finite_num(b.get("size_z"), f"{src}.{pname}.size_z")
        if abs(min_z) > 0.6:
            raise SchemaValidationError(f"{src}.{pname}: must sit on build plate Z=0, got min_z={min_z}")
        if sx > bx + 0.5 or sy > by + 0.5 or sz > bz + 0.5:
            raise SchemaValidationError(
                f"{src}.{pname}: exceeds desktop FDM volume {FDM_BUILD_VOLUME_MM} mm: ({sx}, {sy}, {sz})"
            )

        stl_path = repo_root / expected_rel
        if not stl_path.exists():
            raise SchemaValidationError(f"{src}.{pname}: missing tracked STL {stl_path.name}")
        fsize = require_strict_int(part.get("file_size_bytes"), f"{src}.{pname}.file_size_bytes")
        if stl_path.stat().st_size != fsize:
            raise SchemaValidationError(
                f"{src}.{pname}: tracked STL size {stl_path.stat().st_size} != manifest {fsize}"
            )
        mesh = parse_binary_stl(stl_path)
        if len(mesh.triangles) != tris:
            raise SchemaValidationError(
                f"{src}.{pname}: tracked STL triangle count {len(mesh.triangles)} != manifest {tris}"
            )
        live_min, live_max = mesh.bounds_min_mm, mesh.bounds_max_mm
        live_vals = (
            round(live_min[0], 2),
            round(live_min[1], 2),
            round(live_min[2], 2),
            round(live_max[0] - live_min[0], 2),
            round(live_max[1] - live_min[1], 2),
            round(live_max[2] - live_min[2], 2),
        )
        man_vals = (min_x, min_y, min_z, sx, sy, sz)
        if any(abs(a - c) > 0.02 for a, c in zip(live_vals, man_vals)):
            raise SchemaValidationError(
                f"{src}.{pname}: live STL bounds {live_vals} != manifest {man_vals}"
            )
        live_comps = count_mesh_connected_components(mesh)
        if live_comps != 1:
            raise SchemaValidationError(f"{src}.{pname}: tracked STL has {live_comps} disconnected bodies")
        live_degen = count_degenerate_triangles(mesh)
        if live_degen != 0:
            raise SchemaValidationError(
                f"{src}.{pname}: tracked STL contains {live_degen} degenerate zero-area triangles"
            )
        ox, oy, _oz = spec.platter_offset_mm
        platter_boxes.append((pname, min_x + ox, min_y + oy, min_x + sx + ox, min_y + sy + oy))

    for i in range(len(platter_boxes)):
        aname, ax0, ay0, ax1, ay1 = platter_boxes[i]
        for j in range(i + 1, len(platter_boxes)):
            bname, bx0, by0, bx1, by1 = platter_boxes[j]
            if ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0:
                raise SchemaValidationError(
                    f"{src}: platter AABB overlap between {aname!r} and {bname!r}"
                )

    if require_strict_int(payload.get("total_triangles"), f"{src}.total_triangles") != tri_sum:
        raise SchemaValidationError(f"{src}: total_triangles mismatch")
    return payload


def render_printable_pack_markdown(manifest: dict[str, Any]) -> str:
    bx, by, bz = FDM_BUILD_VOLUME_MM
    lines = [
        "# Desktop-FDM 3D-Printable Prototype STL Pack (`D01`–`D05`, All 5 Residential Concepts)",
        "",
        "> **Honest Status Boundary:** Personal hobby concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`). Print profiles and mechanical tolerances are pre-prototype guidance pending owner review.",
        "",
        f"All **{manifest['part_count']}** binary `.stl` files are compiled directly from [`{D01_PRINTABLES_SCAD_REL}`](../{D01_PRINTABLES_SCAD_REL}), [`{PRINTABLES_SCAD_REL}`](../{PRINTABLES_SCAD_REL}), [`{D03_PRINTABLES_SCAD_REL}`](../{D03_PRINTABLES_SCAD_REL}), and [`{D04_PRINTABLES_SCAD_REL}`](../{D04_PRINTABLES_SCAD_REL}), verified as single connected manifold bodies (`connected_components == 1`), seated flat at `Z = 0.0 mm`, sized strictly within a **`{bx:.0f} × {by:.0f} × {bz:.0f} mm`** desktop FDM build volume, and packed into an interactive 4×5 multi-node PBR platter [`{manifest['kit_glb_path']}`](../{manifest['kit_glb_path']}) viewable in Godot 4.7.2 via **Print Kit (`P`)**.",
        "",
        "![Desktop-FDM 20-Part Printable STL Kit](../renders/printable_stls_kit.png)",
        "",
        "## Printable Part Schedule",
        "",
        "| Part ID | Machine | Material | Qty | Dimensions (`X × Y × Z mm`) | Triangles | Print Profile | STL |",
        "|---|---|---|---:|---|---:|---|---|",
    ]
    for p in manifest["parts"]:
        b = p["bounds_mm"]
        pr = p["print_profile"]
        sup_txt = "tree supports" if pr["supports_required"] else "no supports"
        prof_str = f"{pr['layer_height_mm']:.2f} mm, {pr['perimeters']} walls, {pr['infill_pct']}% infill, {sup_txt}"
        lines.append(
            f"| `{p['part_name']}` | **{p['machine_id'].upper()}** | `{p['material']}` | {p['qty_per_unit']} | "
            f"`{b['size_x']:.1f} × {b['size_y']:.1f} × {b['size_z']:.1f}` | {p['triangle_count']} | "
            f"{prof_str} | [`{Path(p['stl_path']).name}`](../{p['stl_path']}) |"
        )
    lines.extend(
        [
            "",
            "## Assembly Fit Notes (FDM Prototype vs CNC Plate)",
            "",
            "- **D05 Latch Clevis Stack (`d05_weight_interlock_latch_14mm` vs `d05_weight_interlock_latch.dxf`):** The desktop-FDM prototype latch is intentionally thickened to `14.0 mm` (with a `16.0 mm` neck) to compensate for PETG-CF layer anisotropy, whereas the CNC POM-C DXF plate is `10.0 mm` thick. When test-fitting the FDM latch on the `FJ-D05-04` `M6` shoulder bolt, widen the clevis spacer stack by `+4.0 mm` (`>= 14.5 mm` clear jaw width) and shorten/swap to the `10.0 mm` stack when transitioning to the CNC POM-C latch.",
            "- **Zero Degenerate Triangles:** Every STL is verified at build and `--check` time to have `connected_components == 1` and `degenerate_triangle_count == 0`.",
            "",
            "## Verification Commands",
            "",
            "```bash",
            "PYTHONPATH=src python3 -m dog_machines.printable_stls --check",
            "PYTHONPATH=src python3 -m unittest tests/unit/test_printable_stls.py tests/cad/test_printable_stls.py -v",
            "```",
            "",
        ]
    )
    out = "\n".join(lines)
    validate_no_currency(out, "docs/PRINTABLE_STL_PACK.md")
    validate_no_host_paths(out, "docs/PRINTABLE_STL_PACK.md")
    return out


def validate_tracked_printable_pack(repo_root: Path | None = None) -> dict[str, Any]:
    root = repo_root or repo_root_from_module()
    mpath = root / "machines" / "printable-stl-pack.json"
    if not mpath.exists():
        raise SchemaValidationError("Missing machines/printable-stl-pack.json")
    manifest = validate_printable_stl_pack(loads_strict_json(mpath), root)
    md_path = root / "docs" / "PRINTABLE_STL_PACK.md"
    expected_md = render_printable_pack_markdown(manifest)
    if not md_path.exists() or md_path.read_text(encoding="utf-8") != expected_md:
        raise SchemaValidationError("docs/PRINTABLE_STL_PACK.md drifted from machines/printable-stl-pack.json")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile or verify D02/D03/D05 desktop-FDM printable STL pack.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true", help="Compile all 12 STLs, manifest, Markdown, and platter PNG.")
    mode.add_argument("--pack-glb", action="store_true", help="Repack printable_stls_kit.glb & manifest from tracked STLs without invoking OpenSCAD.")
    mode.add_argument("--check", action="store_true", help="Verify tracked STLs, manifest, and Markdown parity.")
    args = parser.parse_args(argv)

    root = repo_root_from_module()
    if args.build:
        m = compile_printable_stls(repo_root=root, render_png=True)
        print(
            f"Compiled {m['part_count']} desktop-FDM printable STLs ({m['total_triangles']} tris), "
            "machines/printable-stl-pack.json, docs/PRINTABLE_STL_PACK.md, and renders/printable_stls_kit.png"
        )
        return 0
    if args.pack_glb:
        m = repack_printable_kit_glb(repo_root=root)
        print(
            f"Repacked {m['part_count']} tracked printable STLs ({m['total_triangles']} tris) into "
            f"{m['kit_glb_path']} ({m['kit_glb_size_bytes']} bytes)"
        )
        return 0
    m = validate_tracked_printable_pack(root)
    print(
        f"Printable STL pack parity PASS ({m['part_count']} single-body FDM parts, "
        f"{m['total_triangles']} tris, all <= 250x210x210 mm, Z=0 seated)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
