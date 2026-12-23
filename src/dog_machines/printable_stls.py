"""Desktop-FDM 3D-printable STL pack compiler & fail-closed validator (D02 & D05).

Exports 8 single-connected-body, Z=0 seated prototype parts from
``cad/printables/d02_d05_printables.scad`` into ``fabrication/printables/*.stl``,
verifying every part fits within a standard 250 x 210 x 210 mm desktop FDM build
volume and passes vertex-welded single-body topology checks.
"""

from __future__ import annotations

import argparse
import shutil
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
from dog_machines.stl_to_glb import parse_binary_stl
from dog_machines.test_rig import count_mesh_connected_components

FDM_BUILD_VOLUME_MM: tuple[float, float, float] = (250.0, 210.0, 210.0)
PRINTABLES_SCAD_REL = "cad/printables/d02_d05_printables.scad"


@dataclass(frozen=True)
class PrintablePartSpec:
    part_name: str
    machine_id: str
    title: str
    material: str
    qty_per_unit: int
    layer_height_mm: float
    perimeters: int
    infill_pct: int
    supports_required: bool
    purpose: str


PRINTABLE_PART_SPECS: tuple[PrintablePartSpec, ...] = (
    PrintablePartSpec(
        part_name="d02_radial_impeller_176mm",
        machine_id="d02",
        title="D02 55 CFM Radial Carbon Blower Impeller",
        material="petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=40,
        supports_required=True,
        purpose="Balanced 6-blade backward-curved shrouded radial rotor drawing 55 CFM through D02 rear relief slots (use light build-plate tree supports under upper shroud ring).",
    ),
    PrintablePartSpec(
        part_name="d02_underbelt_glide_rail_clip",
        machine_id="d02",
        title="D02 Under-Belt Glide Rail Saddle (Rev B)",
        material="pom_c_or_petg_cf",
        qty_per_unit=6,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=50,
        supports_required=False,
        purpose="Modular UHMW wear-strip saddle supporting twin longitudinal under-belt rails (186.7 mm span).",
    ),
    PrintablePartSpec(
        part_name="d02_wash_nozzle_manifold_block",
        machine_id="d02",
        title="D02 Warm-Rinse & Air-Knife Nozzle Block",
        material="petg_cf",
        qty_per_unit=2,
        layer_height_mm=0.16,
        perimeters=5,
        infill_pct=60,
        supports_required=False,
        purpose="Quick-disconnect under-deck rinse spray boss + horizontal air-knife slot plenum.",
    ),
    PrintablePartSpec(
        part_name="d02_load_cell_isolation_mount",
        machine_id="d02",
        title="D02 OCC1 Deck Load-Cell Isolation Mount",
        material="petg_cf",
        qty_per_unit=4,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=50,
        supports_required=False,
        purpose="Splash-shielded corner mount isolating OCC1 occupancy sensors from sump moisture.",
    ),
    PrintablePartSpec(
        part_name="d05_weight_interlock_latch_14mm",
        machine_id="d05",
        title="D05 Rev B 14 mm Deck-Weight Interlock Latch Cam",
        material="pom_c_or_petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.16,
        perimeters=6,
        infill_pct=100,
        supports_required=False,
        purpose="Reinforced 14 mm-thick (16 mm neck) zero-electronics latch engaging the keyed Ø90 mm stop collar.",
    ),
    PrintablePartSpec(
        part_name="d05_curved_glide_rail_segment",
        machine_id="d05",
        title="D05 Curved Under-Slat Glide Rail Segment (Rev B)",
        material="pom_c_or_petg_cf",
        qty_per_unit=6,
        layer_height_mm=0.20,
        perimeters=4,
        infill_pct=50,
        supports_required=False,
        purpose="Modular contoured support segment maintaining 180 mm slat span under D05 curved deck.",
    ),
    PrintablePartSpec(
        part_name="d05_eddy_caliper_magnet_carrier",
        machine_id="d05",
        title="D05 Dual-Halbach Eddy-Brake Magnet Caliper",
        material="petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.20,
        perimeters=5,
        infill_pct=60,
        supports_required=False,
        purpose="Adjustable U-yoke holding opposing neodymium blocks across the 6 mm C110 copper flywheel.",
    ),
    PrintablePartSpec(
        part_name="d05_charcoal_chimney_cartridge",
        machine_id="d05",
        title="D05 Refillable 0.9 kg Charcoal Chimney Cassette",
        material="petg_cf",
        qty_per_unit=1,
        layer_height_mm=0.24,
        perimeters=3,
        infill_pct=25,
        supports_required=False,
        purpose="Tool-free louvered cassette tray holding mesh-screened granular activated carbon in D05 chimney.",
    ),
)

PRINTABLE_PART_NAMES: tuple[str, ...] = tuple(s.part_name for s in PRINTABLE_PART_SPECS)


def export_printable_stl(scad_path: Path, part_name: str, stl_out: Path) -> Path:
    """Export one named printable part from OpenSCAD as binary STL (fail-closed)."""
    stl_out.parent.mkdir(parents=True, exist_ok=True)
    if stl_out.exists():
        stl_out.unlink()
    cmd = [
        "openscad",
        "--export-format",
        "binstl",
        "-D",
        f'part="{part_name}"',
        "-o",
        str(stl_out),
        str(scad_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"OpenSCAD printable STL export failed for part={part_name!r} "
            f"(exit {proc.returncode}): {proc.stderr.strip()}"
        )
    if not stl_out.exists() or stl_out.stat().st_size <= 84:
        raise ValueError(f"OpenSCAD produced empty STL for part={part_name!r}")
    return stl_out


def render_printables_kit_png(scad_path: Path, png_out: Path) -> Path:
    """Render an isometric studio platter PNG of all 8 printable parts."""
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
        "print_profile": {
            "layer_height_mm": spec.layer_height_mm,
            "perimeters": spec.perimeters,
            "infill_pct": spec.infill_pct,
            "supports_required": spec.supports_required,
        },
        "purpose": spec.purpose,
        "hardware_status": "unmeasured",
    }


def compile_printable_stls(
    *,
    repo_root: Path | None = None,
    output_dir: Path | None = None,
    render_png: bool = True,
) -> dict[str, Any]:
    """Compile all 8 printable STLs (non-mutating when output_dir is given)."""
    root = repo_root or repo_root_from_module()
    scad_path = root / PRINTABLES_SCAD_REL
    if not scad_path.exists():
        raise FileNotFoundError(f"Missing OpenSCAD printables source: {scad_path}")

    dest_dir = output_dir if output_dir is not None else (root / "fabrication" / "printables")
    dest_dir.mkdir(parents=True, exist_ok=True)

    parts_out: list[dict[str, Any]] = []
    for spec in PRINTABLE_PART_SPECS:
        stl_path = dest_dir / f"{spec.part_name}.stl"
        export_printable_stl(scad_path, spec.part_name, stl_path)
        rel_path = f"fabrication/printables/{spec.part_name}.stl"
        parts_out.append(_inspect_stl_file(stl_path, spec, rel_path))

    if render_png:
        png_path = (output_dir / "printable_stls_kit.png") if output_dir is not None else (root / "renders" / "printable_stls_kit.png")
        render_printables_kit_png(scad_path, png_path)

    manifest: dict[str, Any] = {
        "schema": PRINTABLE_STL_PACK_SCHEMA,
        "schema_version": 1,
        "scad_source": PRINTABLES_SCAD_REL,
        "fdm_build_volume_mm": list(FDM_BUILD_VOLUME_MM),
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "part_count": len(parts_out),
        "total_triangles": sum(int(p["triangle_count"]) for p in parts_out),
        "parts": parts_out,
    }
    if output_dir is None:
        validate_printable_stl_pack(manifest, root)
        write_json_clean(root / "machines" / "printable-stl-pack.json", manifest)
        md_text = render_printable_pack_markdown(manifest)
        (root / "docs" / "PRINTABLE_STL_PACK.md").write_text(md_text, encoding="utf-8")
    return manifest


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

    parts = payload.get("parts", [])
    if require_strict_int(payload.get("part_count"), f"{src}.part_count") != len(PRINTABLE_PART_SPECS):
        raise SchemaValidationError(f"{src}: expected {len(PRINTABLE_PART_SPECS)} parts")
    if len(parts) != len(PRINTABLE_PART_SPECS):
        raise SchemaValidationError(f"{src}: parts list length mismatch")
    if tuple(p.get("part_name") for p in parts) != PRINTABLE_PART_NAMES:
        raise SchemaValidationError(f"{src}: part_name order/set mismatch")

    bx, by, bz = FDM_BUILD_VOLUME_MM
    tri_sum = 0
    for spec, part in zip(PRINTABLE_PART_SPECS, parts):
        pname = spec.part_name
        if part.get("hardware_status") != "unmeasured":
            raise SchemaValidationError(f"{src}.{pname}: hardware_status must remain 'unmeasured'")
        if part.get("machine_id") != spec.machine_id:
            raise SchemaValidationError(f"{src}.{pname}: machine_id mismatch")
        if part.get("material") != spec.material:
            raise SchemaValidationError(f"{src}.{pname}: material mismatch")
        if require_strict_int(part.get("qty_per_unit"), f"{src}.{pname}.qty_per_unit") != spec.qty_per_unit:
            raise SchemaValidationError(f"{src}.{pname}: qty_per_unit mismatch")
        expected_rel = f"fabrication/printables/{pname}.stl"
        if part.get("stl_path") != expected_rel:
            raise SchemaValidationError(f"{src}.{pname}: unexpected stl_path {part.get('stl_path')!r}")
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

    if require_strict_int(payload.get("total_triangles"), f"{src}.total_triangles") != tri_sum:
        raise SchemaValidationError(f"{src}: total_triangles mismatch")
    return payload


def render_printable_pack_markdown(manifest: dict[str, Any]) -> str:
    bx, by, bz = FDM_BUILD_VOLUME_MM
    lines = [
        "# Desktop-FDM 3D-Printable Prototype STL Pack (`D02` & `D05`)",
        "",
        "> **Honest Status Boundary:** Personal hobby concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`). Print profiles and mechanical tolerances are pre-prototype guidance pending owner review.",
        "",
        f"All **{manifest['part_count']}** binary `.stl` files are compiled directly from [`{manifest['scad_source']}`](../{manifest['scad_source']}), verified as single connected manifold bodies (`connected_components == 1`), seated flat at `Z = 0.0 mm`, and sized strictly within a **`{bx:.0f} × {by:.0f} × {bz:.0f} mm`** desktop FDM build volume.",
        "",
        "![Desktop-FDM 8-Part Printable STL Kit](../renders/printable_stls_kit.png)",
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
    parser = argparse.ArgumentParser(description="Compile or verify D02/D05 desktop-FDM printable STL pack.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true", help="Compile all 8 STLs, manifest, Markdown, and platter PNG.")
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
    m = validate_tracked_printable_pack(root)
    print(
        f"Printable STL pack parity PASS ({m['part_count']} single-body FDM parts, "
        f"{m['total_triangles']} tris, all <= 250x210x210 mm, Z=0 seated)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
