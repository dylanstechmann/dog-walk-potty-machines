"""OpenSCAD compilation pipeline: STL subassembly export, bounds audit, GLB packing & PNG renders."""

from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dog_machines.ledger import (
    EXPECTED_MACHINE_IDS,
    repo_root_from_module,
    validate_all_profiles,
)
from dog_machines.stl_to_glb import GlbBuildReport, PartSpec, build_glb_from_parts

REQUIRED_PART_NAMES: tuple[str, ...] = (
    "frame",
    "belt",
    "potty_gate",
    "waste_drawer",
    "wash_bar",
    "odor_fan",
    "safety_guard",
    "dog_proxy",
)

# Material & explode defaults per standardized articulated subsystem
PART_VISUAL_STYLE: dict[str, dict[str, Any]] = {
    "frame": {
        "rgba": (0.28, 0.32, 0.37, 1.0),
        "metallic": 0.45,
        "roughness": 0.45,
        "explode_dir_mm": (0.0, 0.0, 0.0),
    },
    "belt": {
        "rgba": (0.14, 0.16, 0.18, 1.0),
        "metallic": 0.05,
        "roughness": 0.85,
        "explode_dir_mm": (0.0, 0.0, 170.0),
    },
    "potty_gate": {
        "rgba": (0.64, 0.70, 0.75, 1.0),
        "metallic": 0.75,
        "roughness": 0.30,
        "explode_dir_mm": (-160.0, 0.0, 90.0),
    },
    "waste_drawer": {
        "rgba": (0.22, 0.56, 0.52, 1.0),
        "metallic": 0.15,
        "roughness": 0.50,
        "explode_dir_mm": (0.0, -340.0, -60.0),
    },
    "wash_bar": {
        "rgba": (0.16, 0.62, 0.86, 1.0),
        "metallic": 0.55,
        "roughness": 0.30,
        "explode_dir_mm": (0.0, 260.0, -90.0),
    },
    "odor_fan": {
        "rgba": (0.88, 0.52, 0.18, 1.0),
        "metallic": 0.35,
        "roughness": 0.40,
        "explode_dir_mm": (-220.0, 0.0, 220.0),
    },
    "safety_guard": {
        "rgba": (0.72, 0.88, 0.96, 0.42),
        "metallic": 0.05,
        "roughness": 0.18,
        "explode_dir_mm": (0.0, 0.0, 320.0),
        "double_sided": True,
    },
    "dog_proxy": {
        "rgba": (0.76, 0.56, 0.36, 1.0),
        "metallic": 0.0,
        "roughness": 0.80,
        "explode_dir_mm": (0.0, 0.0, 420.0),
    },
}

# Per-machine explode overrides in OpenSCAD Z-up mm (e.g. D03 fan explodes +X outward)
MACHINE_EXPLODE_OVERRIDES_MM: dict[str, dict[str, tuple[float, float, float]]] = {
    "d03": {
        "odor_fan": (160.0, 0.0, 120.0),
    },
    "d04": {
        "odor_fan": (0.0, 0.0, 260.0),
    },
    "d06": {
        "odor_fan": (0.0, 0.0, 280.0),
    },
}


def get_machine_explode_offsets_m(machine_id: str) -> dict[str, list[float]]:
    """Return Godot-space (Y-up meters) per-part explode offset vectors for a machine."""
    from dog_machines.stl_to_glb import scad_mm_to_godot_m

    overrides = MACHINE_EXPLODE_OVERRIDES_MM.get(machine_id, {})
    out: dict[str, list[float]] = {}
    for pname in REQUIRED_PART_NAMES:
        vec_mm = overrides.get(pname, PART_VISUAL_STYLE[pname]["explode_dir_mm"])
        out[pname] = list(scad_mm_to_godot_m(vec_mm))
    return out


# Per-machine articulated pivots in OpenSCAD Z-up mm so Godot rotates/translates parts accurately
MACHINE_PART_PIVOTS_MM: dict[str, dict[str, tuple[float, float, float]]] = {
    "d01": {
        "frame": (0.0, 0.0, 0.0),
        "belt": (210.0, 0.0, 195.0),
        "potty_gate": (-460.0, 0.0, 152.0),
        "waste_drawer": (-460.0, 0.0, 68.0),
        "wash_bar": (-265.0, 0.0, 194.0),
        "odor_fan": (-748.0, 0.0, 260.0),
        "safety_guard": (0.0, 0.0, 220.0),
        "dog_proxy": (180.0, 0.0, 220.0),
    },
    "d02": {
        "frame": (0.0, 0.0, 0.0),
        "belt": (65.0, 0.0, 235.0),
        "potty_gate": (-340.0, 0.0, 146.0),
        "waste_drawer": (-340.0, 0.0, 76.0),
        "wash_bar": (120.0, 0.0, 140.0),
        "odor_fan": (-682.0, 0.0, 290.0),
        "safety_guard": (0.0, 0.0, 260.0),
        "dog_proxy": (80.0, 0.0, 260.0),
    },
    "d03": {
        "frame": (0.0, 0.0, 0.0),
        "belt": (-58.0, 0.0, 152.0),
        "potty_gate": (-240.0, 0.0, 142.0),
        "waste_drawer": (-240.0, 0.0, 64.0),
        "wash_bar": (-150.0, 0.0, 168.0),
        "odor_fan": (-356.0, 0.0, 980.0),
        "safety_guard": (-350.0, 0.0, 190.0),
        "dog_proxy": (180.0, 0.0, 190.0),
    },
    "d04": {
        "frame": (0.0, 0.0, 0.0),
        "belt": (210.0, 0.0, 195.0),
        "potty_gate": (-430.0, 0.0, 152.0),
        "waste_drawer": (-430.0, 0.0, 74.0),
        "wash_bar": (-260.0, 0.0, 194.0),
        "odor_fan": (-410.0, 0.0, 1272.0),
        "safety_guard": (0.0, 0.0, 220.0),
        "dog_proxy": (170.0, 0.0, 220.0),
    },
    "d05": {
        "frame": (0.0, 0.0, 0.0),
        "belt": (210.0, 0.0, 185.0),
        "potty_gate": (-440.0, 0.0, 152.0),
        "waste_drawer": (-440.0, 0.0, 64.0),
        "wash_bar": (-255.0, 0.0, 186.0),
        "odor_fan": (-640.0, 0.0, 320.0),
        "safety_guard": (0.0, 0.0, 210.0),
        "dog_proxy": (180.0, 0.0, 210.0),
    },
    "d06": {
        "frame": (0.0, 0.0, 0.0),
        "belt": (260.0, 0.0, 250.0),
        "potty_gate": (-620.0, 0.0, 178.0),
        "waste_drawer": (-620.0, 0.0, 74.0),
        "wash_bar": (-460.0, 0.0, 232.0),
        "odor_fan": (-520.0, 0.0, 1332.0),
        "safety_guard": (0.0, 0.0, 280.0),
        "dog_proxy": (220.0, 0.0, 280.0),
    },
}


@dataclass(frozen=True)
class MachineBuildReceipt:
    machine_id: str
    glb_path: Path
    png_path: Path | None
    glb_report: GlbBuildReport
    machine_bounds_mm: dict[str, list[float]]
    machine_extents_mm: tuple[float, float, float]


def export_scad_part_stl(
    scad_path: Path,
    part_name: str,
    stl_out: Path,
    dog_size: str = "medium",
) -> Path:
    """Invoke OpenSCAD headlessly to export a single named part as binary STL."""
    stl_out.parent.mkdir(parents=True, exist_ok=True)
    if stl_out.exists():
        stl_out.unlink()
    cmd = [
        "openscad",
        "--export-format",
        "binstl",
        "-D",
        f'part="{part_name}"',
        "-D",
        f'dog_size="{dog_size}"',
        "-o",
        str(stl_out),
        str(scad_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"OpenSCAD failed exporting {scad_path.name} part={part_name!r} "
            f"(exit {proc.returncode}): {proc.stderr.strip()}"
        )
    if not stl_out.exists() or stl_out.stat().st_size <= 84:
        raise ValueError(
            f"OpenSCAD produced empty STL for {scad_path.name} part={part_name!r}: "
            f"{proc.stderr.strip()}"
        )
    return stl_out


def render_scad_preview_png(
    scad_path: Path,
    png_out: Path,
    dog_size: str = "medium",
    width: int = 800,
    height: int = 600,
) -> Path:
    """Render an isometric OpenSCAD preview PNG headlessly via xvfb-run when available."""
    png_out.parent.mkdir(parents=True, exist_ok=True)
    base_cmd = [
        "openscad",
        f"--imgsize={width},{height}",
        "--colorscheme=Tomorrow",
        "--autocenter",
        "--viewall",
        "--camera=0,0,0,62,0,38,0",
        "-D",
        'part="assembly"',
        "-D",
        f'dog_size="{dog_size}"',
        "-o",
        str(png_out),
        str(scad_path),
    ]
    if shutil.which("xvfb-run"):
        cmd = ["xvfb-run", "-a", *base_cmd]
    else:
        cmd = base_cmd
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not png_out.exists() or png_out.stat().st_size == 0:
        raise RuntimeError(
            f"OpenSCAD PNG render failed for {scad_path.name} "
            f"(exit {proc.returncode}): {proc.stderr.strip()}"
        )
    return png_out


def compute_machine_envelope_mm(
    part_bounds_mm: dict[str, dict[str, list[float]]],
) -> tuple[dict[str, list[float]], tuple[float, float, float]]:
    """Compute physical machine bounding box excluding dog_proxy."""
    mn = [math.inf, math.inf, math.inf]
    mx = [-math.inf, -math.inf, -math.inf]
    for name, b in part_bounds_mm.items():
        if name == "dog_proxy":
            continue
        for i in range(3):
            if b["min"][i] < mn[i]:
                mn[i] = b["min"][i]
            if b["max"][i] > mx[i]:
                mx[i] = b["max"][i]
    extents = (round(mx[0] - mn[0], 2), round(mx[1] - mn[1], 2), round(mx[2] - mn[2], 2))
    return (
        {"min": [round(v, 2) for v in mn], "max": [round(v, 2) for v in mx]},
        extents,
    )


def compile_machine_scad(
    machine_id: str,
    repo_root: Path | None = None,
    render_png: bool = True,
    check_bounds: bool = True,
    output_dir: Path | None = None,
) -> MachineBuildReceipt:
    """Compile all 8 OpenSCAD subassemblies for a machine into a multi-node GLB and optional PNG."""
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    if machine_id not in profiles:
        raise ValueError(f"Unknown machine_id: {machine_id!r}")
    profile = profiles[machine_id]
    scad_path = root / profile["provenance"]["cad_source"]
    if not scad_path.exists():
        raise FileNotFoundError(f"Missing OpenSCAD source: {scad_path}")

    stl_dir = (output_dir / "stl" / machine_id) if output_dir else (root / "builds" / "stl" / machine_id)
    pivots = MACHINE_PART_PIVOTS_MM[machine_id]

    part_specs: list[PartSpec] = []
    for part_name in REQUIRED_PART_NAMES:
        stl_path = export_scad_part_stl(
            scad_path, part_name, stl_dir / f"{part_name}.stl"
        )
        style = PART_VISUAL_STYLE[part_name]
        # D05 uses a warm birch-timber frame tint; D06 uses brushed stainless steel tint
        rgba = style["rgba"]
        metallic = style["metallic"]
        roughness = style["roughness"]
        if machine_id == "d05" and part_name == "frame":
            rgba = (0.72, 0.58, 0.40, 1.0)
            metallic = 0.05
            roughness = 0.70
        elif machine_id == "d06" and part_name == "frame":
            rgba = (0.70, 0.74, 0.78, 1.0)
            metallic = 0.78
            roughness = 0.28
        elif machine_id == "d04" and part_name == "frame":
            rgba = (0.86, 0.88, 0.90, 1.0)
            metallic = 0.15
            roughness = 0.42

        explode_overrides = MACHINE_EXPLODE_OVERRIDES_MM.get(machine_id, {})
        part_specs.append(
            PartSpec(
                name=part_name,
                stl_path=stl_path,
                rgba=rgba,
                metallic=metallic,
                roughness=roughness,
                pivot_mm=pivots[part_name],
                explode_dir_mm=explode_overrides.get(part_name, style["explode_dir_mm"]),
                double_sided=bool(style.get("double_sided", False)),
            )
        )

    glb_path = (output_dir / f"{machine_id}.glb") if output_dir else (root / profile["provenance"]["model_glb"])
    staged_glb = glb_path.with_suffix(".glb.tmp")
    report = build_glb_from_parts(part_specs, staged_glb, root_name=f"{machine_id}_root")
    bounds_mm, extents_mm = compute_machine_envelope_mm(report.part_bounds_mm)

    try:
        if check_bounds:
            min_z = bounds_mm["min"][2]
            if abs(min_z) > 1.0:
                raise ValueError(
                    f"{machine_id}: machine floor contact off by {min_z:.2f} mm (must be within ±1.0 mm)"
                )
            expected_fp = profile["dimensions"]["deployed_footprint_mm"]
            for axis, label in enumerate(("length_x", "width_y", "height_z")):
                diff = abs(extents_mm[axis] - float(expected_fp[axis]))
                if diff > 30.0:
                    raise ValueError(
                        f"{machine_id}: compiled {label}={extents_mm[axis]:.1f} mm deviates "
                        f"from profile deployed_footprint_mm[{axis}]={expected_fp[axis]:.1f} mm "
                        f"by {diff:.1f} mm (> 30.0 mm tolerance)"
                    )
        staged_glb.replace(glb_path)
    except Exception:
        if staged_glb.exists():
            staged_glb.unlink()
        raise

    report = GlbBuildReport(
        output_path=glb_path,
        part_names=report.part_names,
        total_triangles=report.total_triangles,
        part_bounds_mm=report.part_bounds_mm,
        overall_bounds_mm=report.overall_bounds_mm,
        file_size_bytes=report.file_size_bytes,
    )

    png_path: Path | None = None
    if render_png:
        png_target = (output_dir / f"{machine_id}.png") if output_dir else (root / profile["provenance"]["render_png"])
        png_path = render_scad_preview_png(scad_path, png_target)

    return MachineBuildReceipt(
        machine_id=machine_id,
        glb_path=glb_path,
        png_path=png_path,
        glb_report=report,
        machine_bounds_mm=bounds_mm,
        machine_extents_mm=extents_mm,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compile OpenSCAD dog walk-and-potty machines to GLB and PNG."
    )
    parser.add_argument(
        "--machine",
        default="all",
        help="Comma-separated machine IDs (e.g. d01,d02) or 'all'.",
    )
    parser.add_argument(
        "--render-png",
        action="store_true",
        help="Also render isometric OpenSCAD preview PNGs under renders/.",
    )
    parser.add_argument(
        "--no-check-bounds",
        action="store_true",
        help="Skip bounding-box parity assertion against profile.json.",
    )
    args = parser.parse_args(argv)
    targets = (
        list(EXPECTED_MACHINE_IDS)
        if args.machine == "all"
        else [m.strip().lower() for m in args.machine.split(",") if m.strip()]
    )
    for mid in targets:
        receipt = compile_machine_scad(
            mid,
            render_png=args.render_png,
            check_bounds=not args.no_check_bounds,
        )
        print(
            f"[{mid.upper()}] GLB={receipt.glb_path.name} "
            f"({receipt.glb_report.file_size_bytes / 1024:.1f} KiB, "
            f"{receipt.glb_report.total_triangles} tris) "
            f"extents_mm={receipt.machine_extents_mm} "
            f"min_z={receipt.machine_bounds_mm['min'][2]:.1f}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
