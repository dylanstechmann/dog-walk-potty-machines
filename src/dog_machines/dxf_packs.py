"""Zero-dependency OpenSCAD 2D CNC/Laser DXF fabrication pack builder & validator (D02 & D05).

Compiles parametric OpenSCAD 2D plate profiles into DXF files, parses DXF entities
to verify exact bounding extents, closed manifold contours (zero open endpoints and
zero retracing/duplicate slits), renders blueprint SVG cut-sheet previews, and
generates tracked manifests + engineering dossier (`docs/D02_D05_ENGINEERING_PACKS.md`).
"""

from __future__ import annotations

import argparse
import html
import math
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dog_machines.belts import BELTS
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
DXF_PACK_MACHINES: tuple[str, ...] = ("d01", "d02", "d03", "d04", "d05")
BOUNDS_TOLERANCE_MM = 1.5

DXF_PLATE_CATALOG: dict[str, dict[str, Any]] = {
    "d01": {
        "scad_source": "cad/dxf/d01_plates.scad",
        "plates": [
            {"plate_id": "d01_chassis_side_rail_plate", "title": "Side Chassis Rail Plate", "material": "aluminum_6061_t6", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 1484.0, "nominal_height_mm": 196.0, "expected_loop_count": 19, "description": "Lower chassis side rail with the rotary drum's Ø35 mm H7 6202-2RS bore, rear drawer bay and holes for the angles that carry the eight deck switches"},
            {"plate_id": "d01_belt_side_plate", "title": "Belt Side Plate", "material": "aluminum_6061_t6", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 870.0, "nominal_height_mm": 68.0, "expected_loop_count": 13, "description": "Side plate of the sprung belt, with Ø35 mm H7 6202-2RS bores 772 mm apart for the rollers. It carries the tie-bars and both hoods and rests on two deck switches"},
            {"plate_id": "d01_dock_tray", "title": "Potty Dock Tray", "material": "stainless_304", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 604.0, "nominal_height_mm": 376.0, "expected_loop_count": 7, "description": "Tray that carries the relief grate and fills the space around it. It rests on four deck switches"},
            {"plate_id": "d01_rear_sump_funnel_blank", "title": "Rear Sump Funnel Blank", "material": "stainless_304", "thickness_mm": 2.0, "qty": 1, "nominal_width_mm": 560.0, "nominal_height_mm": 360.0, "expected_loop_count": 10, "description": "Sloped rear under-dock 304 stainless funnel blank with Ø48 mm sealed urine-bottle quick-disconnect port"},
            {"plate_id": "d01_rear_potty_relief_grate", "title": "Rear Potty Relief Grate", "material": "stainless_304", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 548.0, "nominal_height_mm": 320.0, "expected_loop_count": 11, "description": "6-slot 304 stainless stationary rear relief grate (0.0695 m^2 open area for 0.306 m/s inward capture draw at 45 CFM)"},
            {"plate_id": "d01_carbon_plenum_baffle", "title": "Carbon Plenum Baffle", "material": "aluminum_5052", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 320.0, "nominal_height_mm": 260.0, "expected_loop_count": 10, "description": "Rear carbon filter bulkhead baffle with Ø180 mm 45 CFM radial impeller intake port"},
            {"plate_id": "d01_tpe_birch_slat_core", "title": "Birch Walking Slat Core", "material": "baltic_birch_12mm_sealed", "thickness_mm": 12.0, "qty": BELTS["d01"].slats, "nominal_width_mm": 560.0, "nominal_height_mm": 38.5, "expected_loop_count": 5, "description": "12 mm sealed Baltic birch walking slat core (full 42-slat continuous track loop; 2 mm vulcanized TPE tread; 3.5 mm nominal gap on 42 mm pitch)"},
            {"plate_id": "d01_rear_splash_guard_panel", "title": "Rear Splash Guard Panel", "material": "polycarbonate_6mm", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 342.0, "nominal_height_mm": 600.0, "expected_loop_count": 7, "description": "Removable 342 mm-wide x 600 mm-tall polycarbonate side leg-lift splash panel matching 3D d01_safety_guard"},
        ],
    },
    "d02": {
        "scad_source": "cad/dxf/d02_plates.scad",
        "plates": [
            {"plate_id": "d02_side_chassis_plate", "title": "Side Chassis Skirt", "material": "aluminum_6061_t6", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 1350.0, "nominal_height_mm": 232.0, "expected_loop_count": 17, "description": "Lower washdown chassis side plate with an 84 mm drawer bay and holes for the angles that carry the four deck switches"},
            {"plate_id": "d02_belt_side_plate", "title": "Belt Side Plate", "material": "aluminum_6061_t6", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 1182.0, "nominal_height_mm": 143.5, "expected_loop_count": 12, "description": "Side plate of the sprung belt, with Ø47 mm H7 6204-2RS bores 1118 mm apart for the rollers. It carries the crossbars, both hoods and the scraper and rests on two deck switches"},
            {"plate_id": "d02_sump_drip_pan", "title": "Sloped Sump Drip Pan", "material": "stainless_304", "thickness_mm": 2.0, "qty": 1, "nominal_width_mm": 1260.0, "nominal_height_mm": 648.0, "expected_loop_count": 11, "description": "Under-deck washdown sump pan blank with Ø60 mm graywater drain port"},
            {"plate_id": "d02_perforated_slat_profile", "title": "Perforated Drain Slat", "material": "pom_c_acetal", "thickness_mm": 14.0, "qty": BELTS["d02"].slats, "nominal_width_mm": 560.0, "nominal_height_mm": 35.0, "expected_loop_count": 6, "description": "Drainage walking slat with 3 longitudinal urine channels (full 65-slat loop on 38 mm pitch)"},
            {"plate_id": "d02_scraper_blade_bar", "title": "Under-Deck Scraper Bar", "material": "stainless_304", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 536.0, "nominal_height_mm": 120.0, "expected_loop_count": 9, "description": "Solid-waste scraper bar with silicone wiper holes and pivot slots"},
            {"plate_id": "d02_carbon_baffle_plate", "title": "Carbon Plenum Baffle", "material": "aluminum_5052", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 380.0, "nominal_height_mm": 260.0, "expected_loop_count": 10, "description": "Rear carbon filter baffle with Ø188 mm 55 CFM impeller intake port"},
            {"plate_id": "d02_splash_guard_panel", "title": "Stepped Splash Guard", "material": "polycarbonate_6mm", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 1136.0, "nominal_height_mm": 600.0, "expected_loop_count": 9, "description": "Stepped 1136 mm-wide (706 mm rear / 430 mm front) x 600 mm-tall polycarbonate splash guard matching 3D d02_safety_guard"},
        ],
    },
    "d03": {
        "scad_source": "cad/dxf/d03_plates.scad",
        "plates": [
            {"plate_id": "d03_wall_cabinet_side_panel", "title": "Wall Cabinet Side Panel", "material": "baltic_birch_18mm_sealed", "thickness_mm": 18.0, "qty": 2, "nominal_width_mm": 1280.0, "nominal_height_mm": 280.0, "expected_loop_count": 11, "description": "280 mm deep wall cabinet side panel with upper carbon scrubber bay and hinge gusset bores"},
            {"plate_id": "d03_french_cleat_wall_bar", "title": "French-Cleat Wall Bar", "material": "aluminum_6061_t6", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 620.0, "nominal_height_mm": 70.0, "expected_loop_count": 9, "description": "Wall-stud French-cleat rail with 406.4 mm (16 in) stud-center M8 lag-bolt slots"},
            {"plate_id": "d03_fold_deck_side_rail", "title": "Hinged Fold-Deck Rail", "material": "aluminum_6061_t6", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 726.0, "nominal_height_mm": 72.0, "expected_loop_count": 11, "description": "726 mm fold-away deck side rail with a rounded hinge end, Ø12 mm hinge pivot bore, lift-spring pin bore, and holes for the angles that carry two deck switches"},
            {"plate_id": "d03_belt_side_plate", "title": "Belt Side Plate", "material": "aluminum_6061_t6", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 592.0, "nominal_height_mm": 84.0, "expected_loop_count": 13, "description": "Side plate of the sprung belt, with Ø35 mm H7 6202-2RS bores 540 mm apart for the rollers. It carries both hoods and rests on two deck switches in the folding deck"},
            {"plate_id": "d03_dock_tray", "title": "Potty Dock Tray", "material": "stainless_304", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 552.0, "nominal_height_mm": 232.0, "expected_loop_count": 7, "description": "Tray that carries the relief grate and fills the space around it. It rests on four deck switches"},
            {"plate_id": "d03_relief_grate_compact", "title": "Compact Relief Grate", "material": "stainless_304", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 464.0, "nominal_height_mm": 200.0, "expected_loop_count": 11, "description": "6-slot 304 stainless compact rear relief grate with corner alignment dowel bores"},
            {"plate_id": "d03_carbon_tower_baffle", "title": "Carbon Tower Baffle", "material": "aluminum_5052", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 330.0, "nominal_height_mm": 310.0, "expected_loop_count": 10, "description": "Upper wall-cabinet carbon baffle with Ø204 mm 40 CFM impeller intake port"},
            {"plate_id": "d03_splash_pane_and_wing", "title": "Splash Pane & Swing-In Wing", "material": "polycarbonate_6mm", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 740.0, "nominal_height_mm": 500.0, "expected_loop_count": 29, "description": "Clear polycarbonate side splash panel. A 3 mm slot parts it into a fixed 221 mm rear pane and a 516 mm wing that swings in behind the folding deck"},
        ],
    },
    "d04": {
        "scad_source": "cad/dxf/d04_plates.scad",
        "plates": [
            {"plate_id": "d04_base_plinth_side_plate", "title": "Base Plinth Side Plate", "material": "aluminum_6061_t6", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 1560.0, "nominal_height_mm": 192.0, "expected_loop_count": 19, "description": "Lower booth plinth side plate with the rotary drum's Ø35 mm H7 bore, 310x84 mm rear waste drawer bay and holes for the angles that carry the eight deck switches"},
            {"plate_id": "d04_belt_side_plate", "title": "Belt Side Plate", "material": "aluminum_6061_t6", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 892.0, "nominal_height_mm": 68.0, "expected_loop_count": 13, "description": "Side plate of the sprung belt, with Ø35 mm H7 6202-2RS bores 792 mm apart for the rollers. It carries the tie-bars and both hoods and rests on two deck switches"},
            {"plate_id": "d04_dock_tray", "title": "Potty Dock Tray", "material": "stainless_304", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 612.0, "nominal_height_mm": 449.0, "expected_loop_count": 7, "description": "Tray that carries the relief grate and fills the plinth from the rear wall to the belt. It rests on four deck switches"},
            {"plate_id": "d04_acoustic_arch_side_frame", "title": "Acoustic Arch Side Frame", "material": "aluminum_5052", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 1540.0, "nominal_height_mm": 960.0, "expected_loop_count": 10, "description": "Semi-enclosed 5052-H32 acoustic booth arch side frame with 820x580 mm panoramic side viewing cutout"},
            {"plate_id": "d04_booth_relief_grate", "title": "Booth Relief Grate", "material": "stainless_304", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 566.0, "nominal_height_mm": 320.0, "expected_loop_count": 11, "description": "6-slot 304 stainless self-rinsing booth relief grate (0.0721 m^2 open area for 0.524 m/s inward draw at 80 CFM)"},
            {"plate_id": "d04_rooftop_turret_baffle", "title": "Rooftop Turret Baffle", "material": "aluminum_5052", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 400.0, "nominal_height_mm": 340.0, "expected_loop_count": 10, "description": "Rooftop dual-stage HEPA + 2.5 kg carbon turret bulkhead baffle with Ø224 mm 80 CFM radial impeller intake port"},
            {"plate_id": "d04_tpe_birch_slat_core", "title": "Birch Walking Slat Core", "material": "baltic_birch_12mm_sealed", "thickness_mm": 12.0, "qty": BELTS["d04"].slats, "nominal_width_mm": 580.0, "nominal_height_mm": 38.5, "expected_loop_count": 5, "description": "12 mm sealed Baltic birch walking slat core (full 43-slat continuous track loop; 3.5 mm nominal gap on 42 mm pitch)"},
            {"plate_id": "d04_interior_splash_liner", "title": "Interior Splash Liner", "material": "polycarbonate_6mm", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 440.0, "nominal_height_mm": 760.0, "expected_loop_count": 7, "description": "Washable 440 mm-wide x 760 mm-tall clear polycarbonate interior leg-lift splash panel with bottom curb mounting slots"},
        ],
    },
    "d05": {
        "scad_source": "cad/dxf/d05_plates.scad",
        "plates": [
            {"plate_id": "d05_birch_side_cheek", "title": "Baltic Birch Side Cheek", "material": "baltic_birch_18mm_sealed", "thickness_mm": 18.0, "qty": 2, "nominal_width_mm": 1460.0, "nominal_height_mm": 196.0, "expected_loop_count": 13, "description": "Rev B sculpted birch side cheek with Ø42 mm flanged steel H7 sleeve bores and Z=152 mm rotary bore"},
            {"plate_id": "d05_eddy_flywheel_disc", "title": "Copper Eddy Flywheel", "material": "copper_c110_6mm", "thickness_mm": 6.0, "qty": 1, "nominal_width_mm": 190.0, "nominal_height_mm": 190.0, "expected_loop_count": 12, "description": "Ø190 mm passive magnetic eddy-current drag disc with radial vent slots"},
            {"plate_id": "d05_pedal_crank_arm", "title": "Foot-Pedal Crank Arm", "material": "aluminum_6061_t6", "thickness_mm": 8.0, "qty": 1, "nominal_width_mm": 160.0, "nominal_height_mm": 44.0, "expected_loop_count": 5, "description": "Mechanical crank linkage driving spring-closed rotary odor trapdoor"},
            {"plate_id": "d05_weight_interlock_latch", "title": "Weight Interlock Cam", "material": "pom_c_acetal", "thickness_mm": 10.0, "qty": 1, "nominal_width_mm": 140.0, "nominal_height_mm": 80.0, "expected_loop_count": 3, "description": "Rev B 0 W deck-weight latch cam (>= 14 mm reinforced neck engaging keyed Ø90 mm stop collar)"},
            {"plate_id": "d05_grate_support_frame", "title": "Rear Relief Grate Plate", "material": "stainless_304", "thickness_mm": 3.0, "qty": 1, "nominal_width_mm": 526.0, "nominal_height_mm": 300.0, "expected_loop_count": 11, "description": "6-slot 304 stainless rear relief grate with corner alignment bores"},
            {"plate_id": "d05_splash_guard_panel", "title": "Rear Splash Guard Panel", "material": "polycarbonate_6mm", "thickness_mm": 6.0, "qty": 2, "nominal_width_mm": 348.0, "nominal_height_mm": 590.0, "expected_loop_count": 7, "description": "348 mm-wide x 590 mm-tall polycarbonate rear leg-lift splash panel matching 3D d05_safety_guard"},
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
    closed_loop_count: int
    open_endpoint_count: int
    retracing_segment_count: int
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


def _analyze_contour_topology(
    segments: list[tuple[float, float, float, float]],
) -> tuple[int, int, int]:
    """Return (closed_loop_count, open_endpoint_count, retracing_segment_count)."""
    adj: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
    edge_counts: dict[tuple[tuple[int, int], tuple[int, int]], int] = defaultdict(int)
    retracing = 0

    for x0, y0, x1, y1 in segments:
        p0 = (round(x0 * 100), round(y0 * 100))
        p1 = (round(x1 * 100), round(y1 * 100))
        if p0 == p1:
            retracing += 1
            continue
        adj[p0].append(p1)
        adj[p1].append(p0)
        key = (p0, p1) if p0 < p1 else (p1, p0)
        edge_counts[key] += 1

    # Any duplicated edge or sharp 180-deg retracing vertex indicates a zero-kerf slit
    retracing += sum(cnt - 1 for cnt in edge_counts.values() if cnt > 1)
    for v, nbrs in adj.items():
        if len(nbrs) == 2:
            a, b = nbrs[0], nbrs[1]
            ux, uy = a[0] - v[0], a[1] - v[1]
            wx, wy = b[0] - v[0], b[1] - v[1]
            mu = math.hypot(ux, uy)
            mw = math.hypot(wx, wy)
            if mu > 0 and mw > 0:
                cos_ang = (ux * wx + uy * wy) / (mu * mw)
                # cos_ang > 0.999 implies an ~0-deg hairpin retracing spike
                if cos_ang > 0.999:
                    retracing += 1

    open_endpoints = sum(1 for nbrs in adj.values() if len(nbrs) != 2)

    visited: set[tuple[int, int]] = set()
    loops = 0
    for node in adj:
        if node in visited:
            continue
        stack = [node]
        comp: list[tuple[int, int]] = []
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            comp.append(cur)
            for nb in adj[cur]:
                if nb not in visited:
                    stack.append(nb)
        if all(len(adj[n]) == 2 for n in comp) and len(comp) >= 3:
            loops += 1

    return loops, open_endpoints, retracing


def extract_closed_loop_boxes(stats: DxfGeometryStats) -> tuple[tuple[float, float], ...]:
    """Return sorted (width_mm, height_mm) bounding boxes for every manifold closed loop in a parsed DXF."""
    if stats.open_endpoint_count != 0 or stats.retracing_segment_count != 0:
        raise ValueError(
            f"DXF contour topology invalid (open_endpoints={stats.open_endpoint_count}, "
            f"retracing={stats.retracing_segment_count})"
        )
    adj: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
    for x0, y0, x1, y1 in stats.segments:
        p0 = (round(x0 * 100), round(y0 * 100))
        p1 = (round(x1 * 100), round(y1 * 100))
        if p0 != p1:
            adj[p0].append(p1)
            adj[p1].append(p0)

    visited: set[tuple[int, int]] = set()
    boxes: list[tuple[float, float]] = []
    for node in adj:
        if node in visited:
            continue
        stack = [node]
        comp: list[tuple[int, int]] = []
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            comp.append(cur)
            for nb in adj[cur]:
                if nb not in visited:
                    stack.append(nb)
        if not (all(len(adj[n]) == 2 for n in comp) and len(comp) >= 3):
            raise ValueError("DXF contains non-manifold or degenerate loop component")
        xs = [pt[0] for pt in comp]
        ys = [pt[1] for pt in comp]
        boxes.append((round((max(xs) - min(xs)) / 100.0, 3), round((max(ys) - min(ys)) / 100.0, 3)))

    if len(boxes) != stats.closed_loop_count:
        raise ValueError(
            f"DXF loop box count ({len(boxes)}) != closed_loop_count ({stats.closed_loop_count})"
        )
    return tuple(sorted(boxes))


def parse_dxf_geometry(path: Path) -> DxfGeometryStats:
    """Parse ASCII DXF LINE/LWPOLYLINE/CIRCLE/ARC entities to extract segments, bounds & topology."""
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
        if in_entities and code == 0 and val in ("LINE", "LWPOLYLINE", "CIRCLE", "ARC"):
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
                        flag_f = float(v)
                        if not math.isfinite(flag_f):
                            raise ValueError(f"Non-finite DXF attribute (LWPOLYLINE code 70): {v!r}")
                        poly_closed = (int(flag_f) & 1) != 0
                    elif c == 10:
                        val_f = float(v)
                        if not math.isfinite(val_f):
                            raise ValueError(f"Non-finite DXF attribute (LWPOLYLINE code 10): {v!r}")
                        pending_x = val_f
                    elif c == 20 and pending_x is not None:
                        val_f = float(v)
                        if not math.isfinite(val_f):
                            raise ValueError(f"Non-finite DXF attribute (LWPOLYLINE code 20): {v!r}")
                        poly_pts.append((pending_x, val_f))
                        pending_x = None
                else:
                    if c in (10, 20, 11, 21, 40, 50, 51, 230):
                        val_f = float(v)
                        if not math.isfinite(val_f):
                            raise ValueError(f"Non-finite DXF attribute ({etype} code {c}): {v!r}")
                        attrs[c] = val_f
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
                if r <= 0.0:
                    raise ValueError(f"Invalid CIRCLE radius {r} in {path}")
                steps = 24
                for s in range(steps):
                    a0 = 2.0 * math.pi * s / steps
                    a1 = 2.0 * math.pi * ((s + 1) % steps) / steps
                    segments.append(
                        (cx + r * math.cos(a0), cy + r * math.sin(a0), cx + r * math.cos(a1), cy + r * math.sin(a1))
                    )
            elif etype == "ARC" and all(k in attrs for k in (10, 20, 40, 50, 51)):
                cx, cy, r = attrs[10], attrs[20], attrs[40]
                if r <= 0.0:
                    raise ValueError(f"Invalid ARC radius {r} in {path}")
                if attrs.get(230, 1.0) < 0.0:
                    raise ValueError(f"Unsupported mirrored OCS extrusion (230={attrs[230]}) on ARC in {path}")
                start_deg = attrs[50] % 360.0
                end_deg = attrs[51] % 360.0
                sweep_deg = (end_deg - start_deg) % 360.0
                if sweep_deg <= 0.0:
                    sweep_deg = 360.0
                arc_len = r * math.radians(sweep_deg)
                # Adaptive chord count keeps every chord above the 0.01 mm grid weld resolution
                max_steps_by_len = max(1, int(arc_len / 0.10))
                steps = min(max_steps_by_len, max(1, int(math.ceil(sweep_deg / 15.0))))
                for s in range(steps):
                    a0 = math.radians(start_deg + sweep_deg * s / steps)
                    a1 = math.radians(start_deg + sweep_deg * (s + 1) / steps)
                    x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
                    x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
                    if (round(x0 * 100), round(y0 * 100)) != (round(x1 * 100), round(y1 * 100)) or steps == 1:
                        segments.append((x0, y0, x1, y1))
            continue
        i += 1

    if entity_count == 0 or not segments:
        raise ValueError(f"DXF contains zero geometric entities: {path}")

    min_x = min(min(s[0], s[2]) for s in segments)
    max_x = max(max(s[0], s[2]) for s in segments)
    min_y = min(min(s[1], s[3]) for s in segments)
    max_y = max(max(s[1], s[3]) for s in segments)
    loops, open_eps, retracing = _analyze_contour_topology(segments)

    return DxfGeometryStats(
        entity_count=entity_count,
        min_x=round(min_x, 3),
        min_y=round(min_y, 3),
        max_x=round(max_x, 3),
        max_y=round(max_y, 3),
        width_mm=round(max_x - min_x, 3),
        height_mm=round(max_y - min_y, 3),
        closed_loop_count=loops,
        open_endpoint_count=open_eps,
        retracing_segment_count=retracing,
        segments=tuple(segments),
    )


def render_dxf_sheet_svg(
    machine_id: str,
    profile: dict[str, Any],
    plate_records: list[tuple[dict[str, Any], DxfGeometryStats]],
) -> str:
    """Render a crisp blueprint SVG cut-sheet preview, three plates to a row, directly from parsed DXF geometry."""
    cols, rows = 3, math.ceil(len(plate_records) / 3)
    margin_x, top_y, cell_h = 20, 82, 299
    width, height = 1160, top_y + 46 + rows * cell_h + (rows - 1) * 14
    cell_w = (width - 2 * margin_x - (cols - 1) * 14) / cols

    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'<rect width="{width}" height="{height}" fill="#0a1019"/>',
        f'<rect x="16" y="14" width="{width - 32}" height="56" rx="8" fill="#121c2c" stroke="#334155" stroke-width="1.4"/>',
        f'<text x="30" y="39" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="18" font-weight="700">{html.escape(profile["display_name"])} — 2D CNC / Laser DXF Cut Sheet ({len(plate_records)} Plates)</text>',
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
            f'<text x="{x0 + 12:.1f}" y="{y0 + cell_h - 10:.1f}" fill="#64748b" font-family="ui-monospace,monospace" font-size="9">{html.escape(meta["plate_id"])}.dxf · {stats.closed_loop_count} loops · {stats.entity_count} entities</text>'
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
    d01_bom = boms["d01"]["cad_bom_totals"]
    d02_bom = boms["d02"]["cad_bom_totals"]
    d03_bom = boms["d03"]["cad_bom_totals"]
    d04_bom = boms["d04"]["cad_bom_totals"]
    d05_bom = boms["d05"]["cad_bom_totals"]
    lines = [
        "# `D01`–`D05` Parametric 2D DXF Fabrication & Engineering Packs (All 5 Residential Concepts)",
        "",
        "> **Honest Status Boundary:** Personal hobby and learning concept packs developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `veterinary_or_animal_tested: false`, `hardware_status: \"unmeasured\"`). DXF plates are conceptual laser/CNC study profiles pending owner engineering review.",
        "",
        "## 1. Residential Home Concepts Covered (5/5 Complete: 3 Tier A + 2 Tier B)",
        "",
        f"- **Track 1 Dog-Paced Slat-Mill — `D01` Rear Potty-Dock Slat-Mill (`Tier A`):** `{d01_bom['total_estimated_mass_kg']:.1f} kg` reconciled sub-BOM (`{d01_bom['part_count']}` CAD parts, `0 W` dog-paced slat deck + `45 CFM` rear carbon dock), dual-channel 24 V DC Hardware-STO schematic (`docs/schematics/d01_safety_schematic.svg`), and `{manifests['d01']['plate_count']}` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d01/`).",
        f"- **Track 1 Automated Home Flagship — `D02` Under-Deck Washdown Belt (`Tier B`, over the 80 kg limit):** `{d02_bom['total_estimated_mass_kg']:.1f} kg` reconciled sub-BOM (`{d02_bom['part_count']}` CAD parts), dual-channel 24 V DC Hardware-STO safety schematic (`docs/schematics/d02_safety_schematic.svg`), and `{manifests['d02']['plate_count']}` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d02/`).",
        f"- **Track 1 Compact Apartment Champion — `D03` Wall-Mount Fold-Away Station (`Tier A`):** `{d03_bom['total_estimated_mass_kg']:.1f} kg` reconciled sub-BOM (`{d03_bom['part_count']}` CAD parts, folds to `757 mm` from the wall, for dogs `<= 26 kg`), dual-channel 24 V DC Hardware-STO + `STOW1` fold-interlock schematic (`docs/schematics/d03_safety_schematic.svg`), and `{manifests['d03']['plate_count']}` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d03/`).",
        f"- **Track 1 Acoustic & HEPA Booth — `D04` Enclosed Carbon-Pod Booth (`Tier B Conditional Home`):** `{d04_bom['total_estimated_mass_kg']:.1f} kg` reconciled sub-BOM (`{d04_bom['part_count']}` CAD parts, `46 dBA` acoustic shell, `80 CFM` dual-stage HEPA + `2.5 kg` carbon turret, `1.15 kg` fail-open rooftop louver/impeller -> honest Tier B rating), dual-channel 24 V DC Hardware-STO schematic (`docs/schematics/d04_safety_schematic.svg`), and `{manifests['d04']['plate_count']}` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d04/`).",
        f"- **Track 2 Zero-Electronics Champion — `D05` Passive Gravity-Slat Unit (`Tier A`, `0 W`):** `{d05_bom['total_estimated_mass_kg']:.1f} kg` reconciled sub-BOM (`{d05_bom['part_count']}` CAD parts), `0 W` purely mechanical deck-weight interlock schematic (`docs/schematics/d05_safety_schematic.svg`), and `{manifests['d05']['plate_count']}` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d05/`).",
        "",
    ]
    for mid in DXF_PACK_MACHINES:
        m = manifests[mid]
        bom = boms[mid]
        nl = netlists[mid]
        lines.extend(
            [
                f"## {m['display_name']}",
                "",
                f"- **OpenSCAD 2D Source:** [`{m['scad_source']}`](../{m['scad_source']})",
                f"- **Reconciled Sub-BOM:** [`machines/{mid}/sub-bom.json`](../machines/{mid}/sub-bom.json) (`{bom['cad_bom_totals']['part_count']}` CAD parts, `{bom['cad_bom_totals']['total_estimated_mass_kg']:.1f} kg`)",
                f"- **Hardware Safety Netlist:** [`machines/{mid}/safety-wiring.json`](../machines/{mid}/safety-wiring.json) (`{len(nl['single_fault_fmea'])}` single-fault FMEAs, `hardware_status: unmeasured`)",
                "",
                f"![{m['code']} 2D DXF Cut Sheet](dxf_previews/{mid}_plates_sheet.svg)",
                "",
                "| DXF Plate | Material | Thickness | Qty | Compiled Size (`W × H` mm) | Closed Loops | Description |",
                "|---|---|---:|---:|---|---:|---|",
            ]
        )
        for p in m["plates"]:
            lines.append(
                f"| [`{p['plate_id']}.dxf`](../{p['dxf_path']}) | `{p['material']}` | `{p['thickness_mm']:.1f} mm` | `{p['qty']}` | "
                f"`{p['compiled_width_mm']:.1f} × {p['compiled_height_mm']:.1f}` | `{p['closed_loop_count']}` | {p['description']} |"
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


def _build_plate_entry(machine_id: str, meta: dict[str, Any], stats: DxfGeometryStats) -> dict[str, Any]:
    return {
        "plate_id": meta["plate_id"],
        "title": meta["title"],
        "material": meta["material"],
        "thickness_mm": float(meta["thickness_mm"]),
        "qty": int(meta["qty"]),
        "dxf_path": f"fabrication/{machine_id}/{meta['plate_id']}.dxf",
        "nominal_width_mm": float(meta["nominal_width_mm"]),
        "nominal_height_mm": float(meta["nominal_height_mm"]),
        "compiled_width_mm": stats.width_mm,
        "compiled_height_mm": stats.height_mm,
        "expected_loop_count": int(meta["expected_loop_count"]),
        "closed_loop_count": stats.closed_loop_count,
        "entity_count": stats.entity_count,
        "description": meta["description"],
    }


def _check_plate_geometry(machine_id: str, meta: dict[str, Any], stats: DxfGeometryStats) -> None:
    pid = meta["plate_id"]
    w_diff = abs(stats.width_mm - float(meta["nominal_width_mm"]))
    h_diff = abs(stats.height_mm - float(meta["nominal_height_mm"]))
    if w_diff > BOUNDS_TOLERANCE_MM or h_diff > BOUNDS_TOLERANCE_MM:
        raise SchemaValidationError(
            f"{machine_id}/{pid}: compiled DXF bounds {stats.width_mm:.2f}x{stats.height_mm:.2f} mm "
            f"deviate from nominal {meta['nominal_width_mm']}x{meta['nominal_height_mm']} mm "
            f"(> ±{BOUNDS_TOLERANCE_MM} mm)"
        )
    if stats.open_endpoint_count != 0:
        raise SchemaValidationError(
            f"{machine_id}/{pid}: DXF has {stats.open_endpoint_count} open contour endpoints"
        )
    if stats.retracing_segment_count != 0:
        raise SchemaValidationError(
            f"{machine_id}/{pid}: DXF has {stats.retracing_segment_count} retracing/duplicate slit segments"
        )
    if stats.closed_loop_count != int(meta["expected_loop_count"]):
        raise SchemaValidationError(
            f"{machine_id}/{pid}: expected {meta['expected_loop_count']} disjoint closed loops, "
            f"got {stats.closed_loop_count}"
        )


def compile_dxf_pack(
    machine_id: str,
    repo_root: Path | None = None,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Compile a machine's OpenSCAD 2D plates, validate topology/bounds, and emit cut-sheet SVG."""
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
        _check_plate_geometry(machine_id, meta, stats)
        plates_out.append(_build_plate_entry(machine_id, meta, stats))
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


def validate_dxf_pack_manifest(
    manifest: dict[str, Any],
    machine_id: str,
    repo_root: Path | None = None,
) -> tuple[dict[str, Any], list[tuple[dict[str, Any], DxfGeometryStats]]]:
    """Validate a dxf-pack.json manifest strictly against catalog metadata and tracked DXF files."""
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    profile = profiles[machine_id]
    spec = DXF_PLATE_CATALOG[machine_id]
    src = f"machines/{machine_id}/dxf-pack.json"

    validate_status_boundary(manifest.get("status_boundary"), src)
    validate_no_host_paths(manifest, src)
    validate_no_currency(manifest, src)

    expected_plates: list[dict[str, Any]] = []
    svg_records: list[tuple[dict[str, Any], DxfGeometryStats]] = []
    for meta in spec["plates"]:
        pid = meta["plate_id"]
        dxf_p = root / "fabrication" / machine_id / f"{pid}.dxf"
        if not dxf_p.exists():
            raise SchemaValidationError(f"{src}: missing tracked DXF fabrication/{machine_id}/{pid}.dxf")
        stats = parse_dxf_geometry(dxf_p)
        _check_plate_geometry(machine_id, meta, stats)
        expected_plates.append(_build_plate_entry(machine_id, meta, stats))
        svg_records.append((meta, stats))

    expected_manifest: dict[str, Any] = {
        "schema": DXF_PACK_SCHEMA,
        "schema_version": 1,
        "machine_id": machine_id,
        "code": profile["code"],
        "display_name": profile["display_name"],
        "scad_source": spec["scad_source"],
        "preview_svg_path": f"docs/dxf_previews/{machine_id}_plates_sheet.svg",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "plate_count": len(expected_plates),
        "plates": expected_plates,
    }
    if manifest != expected_manifest:
        raise SchemaValidationError(
            f"{src}: manifest deviates from catalog/tracked DXF geometry; run `python3 -m dog_machines.dxf_packs --build`"
        )
    return manifest, svg_records


def write_all_dxf_packs(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    boms = validate_all_sub_boms(root)
    netlists = validate_all_safety_wiring(root)
    manifests = {mid: compile_dxf_pack(mid, repo_root=root, output_dir=None) for mid in DXF_PACK_MACHINES}
    md = render_engineering_packs_markdown(manifests, boms, netlists)
    (root / "docs" / "D02_D05_ENGINEERING_PACKS.md").write_text(md, encoding="utf-8")
    return manifests


def validate_all_dxf_packs(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    """Verify tracked DXF files, exact manifest parity, SVG cut sheets, and dossier without running OpenSCAD."""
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
        validated, svg_records = validate_dxf_pack_manifest(man, mid, root)

        svg_p = root / validated["preview_svg_path"]
        if not svg_p.exists():
            raise SchemaValidationError(f"Missing {validated['preview_svg_path']}")
        expected_svg = render_dxf_sheet_svg(mid, profiles[mid], svg_records)
        actual_svg = svg_p.read_text(encoding="utf-8")
        ET.fromstring(actual_svg)
        if actual_svg != expected_svg:
            raise SchemaValidationError(f"{validated['preview_svg_path']} out of sync")
        manifests[mid] = validated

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
        print(f"Compiled {total} OpenSCAD 2D DXF plates, {len(mans)} cut-sheet SVGs, and docs/D02_D05_ENGINEERING_PACKS.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
