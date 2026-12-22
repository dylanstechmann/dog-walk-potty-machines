"""Zero-dependency OpenSCAD 2D CNC/Laser DXF fabrication pack builder & validator (D02 & D05).

Compiles parametric OpenSCAD 2D plate profiles into DXF files, parses DXF entities
to verify exact bounding extents, renders 2x3 blueprint SVG cut-sheet previews, and
generates tracked manifests + engineering dossier (`docs/D02_D05_ENGINEERING_PACKS.md`).
"""

from __future__ import annotations

import argparse
import html
import math
import subprocess
import sys
import xml.etree.ElementTree as ET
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
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    validate_status_boundary,
)
from dog_machines.sub_bom import validate_all_sub_boms

DXF_PACK_SCHEMA = "dog-walk-potty-machines/dxf-fabrication-pack/1"
DXF_PACK_MACHINES: tuple[str, ...] = ("d02", "d05")
BOUNDS_TOLERANCE_MM = 1.5

DXF_PLATE_CATALOG: dict[str, dict[str, Any]] = {
    "d02": {
        "scad_source": "cad/dxf/d02_plates.scad",
        "plates": [
            {"plate_id": "d02_side_chassis_plate", "title": "Side Chassis Skirt", "material": "aluminum_6061_t6", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 1350.0, "nominal_height_mm": 232.0, "description": "Lower washdown chassis side plate with 6204-2RS drum bores and sump hatch"},
            {"plate_id": "d02_sump_drip_pan", "title": "Sloped Sump Drip Pan", "material": "stainless_304", "thickness_mm": 2.0, "qty": 1, "nominal_width_mm": 1260.0, "nominal_height_mm": 648.0, "description": "Under-deck washdown sump pan blank with Ø60 mm graywater drain port"},
            {"plate_id": "d02_perforated_slat_profile", "title": "Perforated Drain Slat", "material": "pom_c_acetal", "thickness_mm": 14.0, "qty": 29, "nominal_width_mm": 560.0, "nominal_height_mm": 35.0, "description": "Drainage walking slat template with 3 longitudinal urine channels"},
            {"plate_id": "d02_scraper_blade_bar", "title": "Under-Deck Scraper Bar", "material": "stainless_304", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 536.0, "nominal_height_mm": 120.0, "description": "Solid-waste scraper bar with silicone wiper holes and pivot slots"},
            {"plate_id": "d02_carbon_baffle_plate", "title": "Carbon Plenum Baffle", "material": "aluminum_5052", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 380.0, "nominal_height_mm": 260.0, "description": "Rear carbon filter baffle with Ø188 mm 55 CFM impeller intake port"},
            {"plate_id": "d02_splash_guard_panel", "title": "Stepped Splash Guard", "material": "polycarbonate_6mm", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 1230.0, "nominal_height_mm": 600.0, "description": "Stepped 600 mm rear leg-lift / 260 mm forward pinch guard contour"},
        ],
    },
    "d05": {
        "scad_source": "cad/dxf/d05_plates.scad",
        "plates": [
            {"plate_id": "d05_birch_side_cheek", "title": "Baltic Birch Side Cheek", "material": "baltic_birch_18mm_sealed", "thickness_mm": 18.0, "qty": 2, "nominal_width_mm": 1460.0, "nominal_height_mm": 196.0, "description": "Sculpted birch side frame with lightening cutout and bearing bores"},
            {"plate_id": "d05_eddy_flywheel_disc", "title": "Copper Eddy Flywheel", "material": "copper_c110_6mm", "thickness_mm": 6.0, "qty": 1, "nominal_width_mm": 190.0, "nominal_height_mm": 190.0, "description": "Ø190 mm passive magnetic eddy-current drag disc with radial vent slots"},
            {"plate_id": "d05_pedal_crank_arm", "title": "Foot-Pedal Crank Arm", "material": "aluminum_6061_t6", "thickness_mm": 8.0, "qty": 1, "nominal_width_mm": 160.0, "nominal_height_mm": 44.0, "description": "Mechanical crank linkage driving spring-closed rotary odor trapdoor"},
            {"plate_id": "d05_weight_interlock_latch", "title": "Weight Interlock Cam", "material": "pom_c_acetal", "thickness_mm": 10.0, "qty": 1, "nominal_width_mm": 140.0, "nominal_height_mm": 80.0, "description": "0 W deck-weight occupancy latch blocking pedal shaft whenever dog stands on deck"},
            {"plate_id": "d05_grate_support_frame", "title": "Rear Relief Grate Plate", "material": "stainless_304", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 526.0, "nominal_height_mm": 300.0, "description": "6-slot 304 stainless rear relief grate with corner alignment bores"},
            {"plate_id": "d05_splash_guard_panel", "title": "Rear Splash Guard Panel", "material": "polycarbonate_6mm", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 450.0, "nominal_height_mm": 590.0, "description": "590 mm polycarbonate rear leg-lift splash panel with curb slots"},
        ],
    },
}


@dataclass(frozen=True)
class DxfGeometryStats:
    entity_count: int
    min_x: float
    min_y: float
    max_x: float
    max_y: float
    width_mm: float
    height_mm: float
    segments: tuple[tuple[float, float, float, float], ...]


def export_scad_plate_dxf(scad_path: Path, plate_id: str, dxf_out: Path) -> Path:
    """Invoke OpenSCAD headlessly to export a single 2D plate as DXF (fail-closed)."""
    dxf_out.parent.mkdir(parents=True, exist_ok=True)
    if dxf_out.exists():
        dxf_out.unlink()
    cmd = [
        "openscad",
        "-D",
        f'plate="{plate_id}"',
        "-o",
        str(dxf_out),
        str(scad_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"OpenSCAD DXF export failed for {scad_path.name} plate={plate_id!r} "
            f"(exit {proc.returncode}): {proc.stderr.strip()}"
        )
    if not dxf_out.exists() or dxf_out.stat().st_size < 100:
        raise ValueError(f"OpenSCAD produced empty DXF for plate={plate_id!r}")
    return dxf_out


def parse_dxf_geometry(path: Path) -> DxfGeometryStats:
    """Parse ASCII DXF LINE/LWPOLYLINE/CIRCLE entities to extract segments & 2D bounds."""
    if not path.exists():
        raise ValueError(f"DXF missing: {path}")
    raw_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    pairs: list[tuple[int, str]] = []
    idx = 0
    while idx + 1 < len(raw_lines):
        code_s = raw_lines[idx].strip()
        val_s = raw_lines[idx + 1].strip()
        idx += 2
        try:
            pairs.append((int(code_s), val_s))
        except ValueError:
            continue

    in_entities = False
    segments: list[tuple[float, float, float, float]] = []
    entity_count = 0

    i = 0
    while i < len(pairs):
        code, val = pairs[i]
        if code == 2 and val == "ENTITIES":
            in_entities = True
            i += 1
            continue
        if in_entities and code == 0 and val == "ENDSEC":
            break
        if in_entities and code == 0 and val in ("LINE", "LWPOLYLINE", "CIRCLE"):
            etype = val
            entity_count += 1
            i += 1
            attrs: dict[int, float] = {}
            poly_pts: list[tuple[float, float]] = []
            poly_closed = False
            pending_x: float | None = None
            while i < len(pairs) and pairs[i][0] != 0:
                c, v = pairs[i]
                i += 1
                if etype == "LWPOLYLINE":
                    if c == 70:
                        poly_closed = (int(float(v)) & 1) != 0
                    elif c == 10:
                        pending_x = float(v)
                    elif c == 20 and pending_x is not None:
                        poly_pts.append((pending_x, float(v)))
                        pending_x = None
                else:
                    if c in (10, 20, 11, 21, 40):
                        attrs[c] = float(v)
            if etype == "LINE" and all(k in attrs for k in (10, 20, 11, 21)):
                segments.append((attrs[10], attrs[20], attrs[11], attrs[21]))
            elif etype == "LWPOLYLINE" and len(poly_pts) >= 2:
                for p_idx in range(len(poly_pts) - 1):
                    x0, y0 = poly_pts[p_idx]
                    x1, y1 = poly_pts[p_idx + 1]
                    segments.append((x0, y0, x1, y1))
                if poly_closed:
                    x0, y0 = poly_pts[-1]
                    x1, y1 = poly_pts[0]
                    segments.append((x0, y0, x1, y1))
            elif etype == "CIRCLE" and all(k in attrs for k in (10, 20, 40)):
                cx, cy, r = attrs[10], attrs[20], attrs[40]
                steps = 24
                for s in range(steps):
                    a0 = 2.0 * math.pi * s / steps
                    a1 = 2.0 * math.pi * ((s + 1) % steps) / steps
                    segments.append(
                        (cx + r * math.cos(a0), cy + r * math.sin(a0), cx + r * math.cos(a1), cy + r * math.sin(a1))
                    )
            continue
        i += 1

    if entity_count == 0 or not segments:
        raise ValueError(f"DXF contains zero geometric entities: {path}")

    min_x = min(min(s[0], s[2]) for s in segments)
    max_x = max(max(s[0], s[2]) for s in segments)
    min_y = min(min(s[1], s[3]) for s in segments)
    max_y = max(max(s[1], s[3]) for s in segments)

    return DxfGeometryStats(
        entity_count=entity_count,
        min_x=round(min_x, 3),
        min_y=round(min_y, 3),
        max_x=round(max_x, 3),
        max_y=round(max_y, 3),
        width_mm=round(max_x - min_x, 3),
        height_mm=round(max_y - min_y, 3),
        segments=tuple(segments),
    )


def render_dxf_sheet_svg(
    machine_id: str,
    profile: dict[str, Any],
    plate_records: list[tuple[dict[str, Any], DxfGeometryStats]],
) -> str:
    """Render a crisp 2x3 blueprint SVG cut-sheet preview directly from parsed DXF geometry."""
    width, height = 1160, 740
    cols, rows = 3, 2
    margin_x, top_y = 20, 82
    cell_w = (width - 2 * margin_x - (cols - 1) * 14) / cols
    cell_h = (height - top_y - 46 - (rows - 1) * 14) / rows

    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'<rect width="{width}" height="{height}" fill="#0a1019"/>',
        f'<rect x="16" y="14" width="{width - 32}" height="56" rx="8" fill="#121c2c" stroke="#334155" stroke-width="1.4"/>',
        f'<text x="30" y="39" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="18" font-weight="700">{html.escape(profile["display_name"])} — 2D CNC / Laser DXF Cut Sheet (6 Plates)</text>',
        f'<text x="30" y="59" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="11">OpenSCAD Source: {html.escape(DXF_PLATE_CATALOG[machine_id]["scad_source"])}  |  Units: mm  |  Concept Study (manufacturing_release: false)</text>',
    ]

    for idx, (meta, stats) in enumerate(plate_records):
        col = idx % cols
        row = idx // cols
        x0 = margin_x + col * (cell_w + 14)
        y0 = top_y + row * (cell_h + 14)
        svg.append(
            f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{cell_w:.1f}" height="{cell_h:.1f}" rx="7" fill="#0f1726" stroke="#1e3a5f" stroke-width="1.2"/>'
        )
        svg.append(
            f'<text x="{x0 + 12:.1f}" y="{y0 + 21:.1f}" fill="#38bdf8" font-family="ui-sans-serif,system-ui,sans-serif" font-size="13" font-weight="700">{html.escape(meta["title"])} (×{meta["qty"]})</text>'
        )
        svg.append(
            f'<text x="{x0 + 12:.1f}" y="{y0 + 38:.1f}" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="10">{html.escape(meta["material"])} · {meta["thickness_mm"]:.1f} mm · {stats.width_mm:.0f} × {stats.height_mm:.0f} mm</text>'
        )

        # Fit DXF segments cleanly inside inner viewport of cell
        pad = 20.0
        vx0 = x0 + pad
        vy0 = y0 + 50.0
        vw = cell_w - 2 * pad
        vh = cell_h - 76.0
        scale = min(vw / max(1.0, stats.width_mm), vh / max(1.0, stats.height_mm))
        ox = vx0 + (vw - stats.width_mm * scale) / 2.0
        oy = vy0 + (vh - stats.height_mm * scale) / 2.0

        path_parts: list[str] = []
        for sx0, sy0, sx1, sy1 in stats.segments:
            px0 = ox + (sx0 - stats.min_x) * scale
            py0 = oy + (stats.max_y - sy0) * scale
            px1 = ox + (sx1 - stats.min_x) * scale
            py1 = oy + (stats.max_y - sy1) * scale
            path_parts.append(f"M{px0:.1f},{py0:.1f}L{px1:.1f},{py1:.1f}")
        svg.append(
            f'<path d="{"".join(path_parts)}" fill="none" stroke="#38bdf8" stroke-width="1.4" stroke-linecap="round"/>'
        )
        svg.append(
            f'<text x="{x0 + 12:.1f}" y="{y0 + cell_h - 10:.1f}" fill="#64748b" font-family="ui-monospace,monospace" font-size="9">{html.escape(meta["plate_id"])}.dxf · {stats.entity_count} entities</text>'
        )

    svg.append(
        f'<text x="20" y="{height - 16}" fill="#fde68a" font-family="ui-monospace,monospace" font-size="10">HONEST STATUS BOUNDARY: simulation_only=true | physical_operation_authorized=false | manufacturing_release=false | human_review_required=true</text>'
    )
    svg.append("</svg>\n")
    xml_text = "\n".join(svg)
    ET.fromstring(xml_text)
    return xml_text


def render_engineering_packs_markdown(
    manifests: dict[str, dict[str, Any]],
    boms: dict[str, dict[str, Any]],
    netlists: dict[str, dict[str, Any]],
) -> str:
    lines = [
        "# `D02` & `D05` Parametric 2D DXF Fabrication & Engineering Packs",
        "",
        "> **Honest Status Boundary:** Personal hobby and learning concept packs developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `veterinary_or_animal_tested: false`, `hardware_status: \"unmeasured\"`). DXF plates are conceptual laser/CNC study profiles pending owner engineering review.",
        "",
        "## 1. Track Champions Covered",
        "",
        "- **Track 1 Automated Home Champion — `D02` Under-Deck Washdown Belt (`Tier A`):** `72.0 kg` reconciled sub-BOM (`48` CAD parts), dual-channel 24 V DC Hardware-STO safety schematic (`docs/schematics/d02_safety_schematic.svg`), and `6` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d02/`).",
        "- **Track 2 Zero-Electronics Champion — `D05` Passive Gravity-Slat Unit (`Tier A`, `0 W`):** `52.0 kg` reconciled sub-BOM (`38` CAD parts), `0 W` purely mechanical deck-weight interlock schematic (`docs/schematics/d05_safety_schematic.svg`), and `6` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d05/`).",
        "",
    ]
    for mid in DXF_PACK_MACHINES:
        m = manifests[mid]
        bom = boms[mid]
        nl = netlists[mid]
        lines.extend(
            [
                f"## {m['code']} — {m['display_name']}",
                "",
                f"- **OpenSCAD 2D Source:** [`{m['scad_source']}`](../{m['scad_source']})",
                f"- **Reconciled Sub-BOM:** [`machines/{mid}/sub-bom.json`](../machines/{mid}/sub-bom.json) (`{bom['cad_bom_totals']['part_count']}` CAD parts, `{bom['cad_bom_totals']['total_estimated_mass_kg']:.1f} kg`)",
                f"- **Hardware Safety Netlist:** [`machines/{mid}/safety-wiring.json`](../machines/{mid}/safety-wiring.json) (`{len(nl['single_fault_fmea'])}` single-fault FMEAs, `hardware_status: unmeasured`)",
                "",
                f"![{m['code']} 2D DXF Cut Sheet](dxf_previews/{mid}_plates_sheet.svg)",
                "",
                "| DXF Plate | Material | Thickness | Qty | Compiled Size (`W × H` mm) | Entities | Description |",
                "|---|---|---:|---:|---|---:|---|",
            ]
        )
        for p in m["plates"]:
            lines.append(
                f"| [`{p['plate_id']}.dxf`](../{p['dxf_path']}) | `{p['material']}` | `{p['thickness_mm']:.1f} mm` | `{p['qty']}` | "
                f"`{p['compiled_width_mm']:.1f} × {p['compiled_height_mm']:.1f}` | `{p['entity_count']}` | {p['description']} |"
            )
        lines.append("")

    lines.extend(
        [
            "## Verification Commands",
            "",
            "```bash",
            "PYTHONPATH=src python3 -m dog_machines.dxf_packs --check",
            "PYTHONPATH=src python3 -m unittest tests/cad/test_dxf_packs.py -v",
            "```",
            "",
        ]
    )
    text = "\n".join(lines)
    validate_no_host_paths(text, "docs/D02_D05_ENGINEERING_PACKS.md")
    validate_no_currency(text, "docs/D02_D05_ENGINEERING_PACKS.md")
    return text


def compile_dxf_pack(
    machine_id: str,
    repo_root: Path | None = None,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Compile all 6 OpenSCAD 2D plates for D02 or D05, validate bounds, and emit cut-sheet SVG."""
    root = repo_root or repo_root_from_module()
    if machine_id not in DXF_PLATE_CATALOG:
        raise ValueError(f"Unsupported DXF pack machine_id: {machine_id!r}")
    profiles = validate_all_profiles(root)
    profile = profiles[machine_id]
    spec = DXF_PLATE_CATALOG[machine_id]
    scad_path = root / spec["scad_source"]
    if not scad_path.exists():
        raise FileNotFoundError(f"Missing OpenSCAD 2D plate source: {scad_path}")

    dxf_dir = output_dir if output_dir else (root / "fabrication" / machine_id)
    dxf_dir.mkdir(parents=True, exist_ok=True)

    plates_out: list[dict[str, Any]] = []
    svg_records: list[tuple[dict[str, Any], DxfGeometryStats]] = []
    for meta in spec["plates"]:
        pid = meta["plate_id"]
        dxf_path = dxf_dir / f"{pid}.dxf"
        export_scad_plate_dxf(scad_path, pid, dxf_path)
        stats = parse_dxf_geometry(dxf_path)
        w_diff = abs(stats.width_mm - float(meta["nominal_width_mm"]))
        h_diff = abs(stats.height_mm - float(meta["nominal_height_mm"]))
        if w_diff > BOUNDS_TOLERANCE_MM or h_diff > BOUNDS_TOLERANCE_MM:
            raise ValueError(
                f"{machine_id}/{pid}: compiled DXF bounds {stats.width_mm:.2f}x{stats.height_mm:.2f} mm "
                f"deviate from nominal {meta['nominal_width_mm']}x{meta['nominal_height_mm']} mm "
                f"(> ±{BOUNDS_TOLERANCE_MM} mm)"
            )
        plates_out.append(
            {
                "plate_id": pid,
                "title": meta["title"],
                "material": meta["material"],
                "thickness_mm": float(meta["thickness_mm"]),
                "qty": int(meta["qty"]),
                "dxf_path": f"fabrication/{machine_id}/{pid}.dxf",
                "nominal_width_mm": float(meta["nominal_width_mm"]),
                "nominal_height_mm": float(meta["nominal_height_mm"]),
                "compiled_width_mm": stats.width_mm,
                "compiled_height_mm": stats.height_mm,
                "entity_count": stats.entity_count,
                "description": meta["description"],
            }
        )
        svg_records.append((meta, stats))

    svg_xml = render_dxf_sheet_svg(machine_id, profile, svg_records)
    if output_dir is not None:
        (output_dir / f"{machine_id}_plates_sheet.svg").write_text(svg_xml, encoding="utf-8")
    else:
        preview_dir = root / "docs" / "dxf_previews"
        preview_dir.mkdir(parents=True, exist_ok=True)
        (preview_dir / f"{machine_id}_plates_sheet.svg").write_text(svg_xml, encoding="utf-8")

    manifest: dict[str, Any] = {
        "schema": DXF_PACK_SCHEMA,
        "schema_version": 1,
        "machine_id": machine_id,
        "code": profile["code"],
        "display_name": profile["display_name"],
        "scad_source": spec["scad_source"],
        "preview_svg_path": f"docs/dxf_previews/{machine_id}_plates_sheet.svg",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "plate_count": len(plates_out),
        "plates": plates_out,
    }
    validate_no_host_paths(manifest, f"machines/{machine_id}/dxf-pack.json")
    validate_no_currency(manifest, f"machines/{machine_id}/dxf-pack.json")
    if output_dir is None:
        write_json_clean(root / "machines" / machine_id / "dxf-pack.json", manifest)
    return manifest


def write_all_dxf_packs(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    boms = validate_all_sub_boms(root)
    netlists = validate_all_safety_wiring(root)
    manifests = {mid: compile_dxf_pack(mid, repo_root=root, output_dir=None) for mid in DXF_PACK_MACHINES}
    md = render_engineering_packs_markdown(manifests, boms, netlists)
    (root / "docs" / "D02_D05_ENGINEERING_PACKS.md").write_text(md, encoding="utf-8")
    return manifests


def validate_all_dxf_packs(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    """Verify tracked DXF files, manifests, SVG cut sheets, and dossier without running OpenSCAD."""
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    boms = validate_all_sub_boms(root)
    netlists = validate_all_safety_wiring(root)
    manifests: dict[str, dict[str, Any]] = {}

    for mid in DXF_PACK_MACHINES:
        man_path = root / "machines" / mid / "dxf-pack.json"
        if not man_path.exists():
            raise SchemaValidationError(f"Missing machines/{mid}/dxf-pack.json")
        man = loads_strict_json(man_path)
        src = f"machines/{mid}/dxf-pack.json"
        if man.get("schema") != DXF_PACK_SCHEMA:
            raise SchemaValidationError(f"{src}: unexpected schema")
        validate_status_boundary(man.get("status_boundary"), src)
        validate_no_host_paths(man, src)
        validate_no_currency(man, src)
        if man.get("hardware_status") != "unmeasured":
            raise SchemaValidationError(f"{src}: hardware_status must remain 'unmeasured'")

        spec_plates = {p["plate_id"]: p for p in DXF_PLATE_CATALOG[mid]["plates"]}
        plates = man.get("plates", [])
        if len(plates) != len(spec_plates):
            raise SchemaValidationError(f"{src}: expected {len(spec_plates)} plates, got {len(plates)}")

        svg_records: list[tuple[dict[str, Any], DxfGeometryStats]] = []
        for p in plates:
            pid = p["plate_id"]
            if pid not in spec_plates:
                raise SchemaValidationError(f"{src}: unexpected plate {pid!r}")
            dxf_p = root / p["dxf_path"]
            if not dxf_p.exists():
                raise SchemaValidationError(f"{src}: missing tracked DXF {p['dxf_path']}")
            stats = parse_dxf_geometry(dxf_p)
            if abs(stats.width_mm - float(p["nominal_width_mm"])) > BOUNDS_TOLERANCE_MM:
                raise SchemaValidationError(f"{src}: {pid} width_mm out of bounds")
            if abs(stats.height_mm - float(p["nominal_height_mm"])) > BOUNDS_TOLERANCE_MM:
                raise SchemaValidationError(f"{src}: {pid} height_mm out of bounds")
            if stats.entity_count != int(p["entity_count"]):
                raise SchemaValidationError(f"{src}: {pid} entity_count mismatch vs tracked DXF")
            svg_records.append((spec_plates[pid], stats))

        svg_p = root / man["preview_svg_path"]
        if not svg_p.exists():
            raise SchemaValidationError(f"Missing {man['preview_svg_path']}")
        expected_svg = render_dxf_sheet_svg(mid, profiles[mid], svg_records)
        actual_svg = svg_p.read_text(encoding="utf-8")
        ET.fromstring(actual_svg)
        if actual_svg != expected_svg:
            raise SchemaValidationError(f"{man['preview_svg_path']} out of sync")
        manifests[mid] = man

    md_p = root / "docs" / "D02_D05_ENGINEERING_PACKS.md"
    if not md_p.exists():
        raise SchemaValidationError("Missing docs/D02_D05_ENGINEERING_PACKS.md")
    if md_p.read_text(encoding="utf-8") != render_engineering_packs_markdown(manifests, boms, netlists):
        raise SchemaValidationError("docs/D02_D05_ENGINEERING_PACKS.md out of sync")

    return manifests


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or verify D02 & D05 OpenSCAD 2D DXF fabrication packs.")
    parser.add_argument("--check", action="store_true", help="Verify tracked DXFs, manifests, SVGs & dossier parity.")
    parser.add_argument("--build", action="store_true", help="Compile all 12 OpenSCAD 2D DXF plates & artifacts.")
    args = parser.parse_args(argv)
    if args.check and not args.build:
        mans = validate_all_dxf_packs()
        total = sum(m["plate_count"] for m in mans.values())
        print(f"DXF fabrication packs parity PASS ({len(mans)} machines, {total} tracked CNC/laser plates)")
    else:
        mans = write_all_dxf_packs()
        total = sum(m["plate_count"] for m in mans.values())
        print(f"Compiled {total} OpenSCAD 2D DXF plates, 2 cut-sheet SVGs, and docs/D02_D05_ENGINEERING_PACKS.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
