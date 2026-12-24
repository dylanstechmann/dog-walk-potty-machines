"""Zero-dependency D02 & D05 CNC/laser stock sheet nesting compiler & fail-closed validator.

Packs all 12 verified OpenSCAD 2D DXF plates (multiplied by exact per-unit qty from
``machines/{d02,d05}/dxf-pack.json``) onto standard industrial stock sheets grouped by
(material, thickness_mm), enforcing process-appropriate kerf and edge margins.

Generates & validates:
  - machines/d02/sheet-nesting.json & machines/d05/sheet-nesting.json
  - docs/nesting/d02_stock_nesting.svg & docs/nesting/d05_stock_nesting.svg
  - docs/D02_D05_STOCK_NESTING.md

Honest Status Boundary: strictly simulation_only=true, manufacturing_release=false,
physical_operation_authorized=false, human_review_required=true,
veterinary_or_animal_tested=false, hardware_status="unmeasured", zero currency strings.
"""

from __future__ import annotations

import argparse
import html
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dog_machines.dxf_packs import DxfGeometryStats, parse_dxf_geometry
from dog_machines.ledger import (
    loads_strict_json,
    repo_root_from_module,
    validate_no_currency,
    validate_no_host_paths,
    write_json_clean,
)
from dog_machines.schemas import (
    REQUIRED_STATUS_BOUNDARY,
    SHEET_NESTING_SCHEMA,
    SchemaValidationError,
    require_finite_num,
    require_strict_int,
    validate_status_boundary,
)

NESTING_MACHINES: tuple[str, ...] = ("d01", "d02", "d03", "d04", "d05")
DEFAULT_EDGE_MARGIN_MM: float = 12.0


@dataclass(frozen=True)
class StockSheetSpec:
    stock_label: str
    width_mm: float
    height_mm: float
    process: str
    kerf_mm: float
    edge_margin_mm: float = DEFAULT_EDGE_MARGIN_MM


# Standard commercial sheet sizes grouped by (machine_id, material, thickness_mm)
STOCK_CATALOG: dict[tuple[str, str, float], StockSheetSpec] = {
    # D01 stock sheets (dog-paced rear potty-dock slat-mill: 4x8 ft 6061, 2x4 ft 304/5052, 5x5 ft 12 mm birch, 4x4 ft PC)
    ("d01", "aluminum_6061_t6", 6.0): StockSheetSpec("4x8 ft 6061-T6 Sheet (2440 x 1220 x 6 mm)", 2440.0, 1220.0, "waterjet_or_cnc_mill", 2.0),
    ("d01", "stainless_304", 2.0): StockSheetSpec("2x4 ft 304 SS Sheet (1220 x 610 x 2 mm)", 1220.0, 610.0, "fiber_laser", 2.0),
    ("d01", "stainless_304", 3.0): StockSheetSpec("2x4 ft 304 SS Sheet (1220 x 610 x 3 mm)", 1220.0, 610.0, "fiber_laser", 2.0),
    ("d01", "aluminum_5052", 3.0): StockSheetSpec("2x4 ft 5052-H32 Sheet (1220 x 610 x 3 mm)", 1220.0, 610.0, "fiber_laser", 2.0),
    ("d01", "baltic_birch_12mm_sealed", 12.0): StockSheetSpec("5x5 ft European Baltic Birch (1525 x 1525 x 12 mm)", 1525.0, 1525.0, "cnc_router_1_4in_compression", 6.35),
    ("d01", "polycarbonate_6mm", 6.0): StockSheetSpec("4x4 ft Polycarbonate Half-Sheet (1220 x 1220 x 6 mm)", 1220.0, 1220.0, "cnc_router_1_4in_o_flute", 6.35),
    # D02 stock sheets (2.0 mm laser/waterjet kerf for metals; 6.35 mm CNC router for POM-C & polycarbonate)
    ("d02", "aluminum_6061_t6", 6.0): StockSheetSpec("4x8 ft 6061-T6 Sheet (2440 x 1220 x 6 mm)", 2440.0, 1220.0, "waterjet_or_cnc_mill", 2.0),
    ("d02", "stainless_304", 2.0): StockSheetSpec("4x8 ft 304 SS Sheet (2440 x 1220 x 2 mm)", 2440.0, 1220.0, "fiber_laser", 2.0),
    ("d02", "pom_c_acetal", 14.0): StockSheetSpec("2x4 ft POM-C Plate (1220 x 610 x 14 mm)", 1220.0, 610.0, "cnc_router_1_4in_endmill", 6.35),
    ("d02", "stainless_304", 3.0): StockSheetSpec("2x4 ft 304 SS Sheet (1220 x 610 x 3 mm)", 1220.0, 610.0, "fiber_laser", 2.0),
    ("d02", "aluminum_5052", 3.0): StockSheetSpec("2x4 ft 5052-H32 Sheet (1220 x 610 x 3 mm)", 1220.0, 610.0, "fiber_laser", 2.0),
    ("d02", "polycarbonate_6mm", 6.0): StockSheetSpec("4x8 ft Polycarbonate Sheet (2440 x 1220 x 6 mm)", 2440.0, 1220.0, "cnc_router_1_4in_o_flute", 6.35),
    # D03 stock sheets (compact apartment fold-away: 5x5 ft birch, 2x4 ft 6061/304/5052, 4x4 ft PC half-sheet)
    ("d03", "baltic_birch_18mm_sealed", 18.0): StockSheetSpec("5x5 ft European Baltic Birch (1525 x 1525 x 18 mm)", 1525.0, 1525.0, "cnc_router_1_4in_compression", 6.35),
    ("d03", "aluminum_6061_t6", 6.0): StockSheetSpec("2x4 ft 6061-T6 Sheet (1220 x 610 x 6 mm)", 1220.0, 610.0, "waterjet_or_cnc_mill", 2.0),
    ("d03", "stainless_304", 3.0): StockSheetSpec("2x4 ft 304 SS Sheet (1220 x 610 x 3 mm)", 1220.0, 610.0, "fiber_laser", 2.0),
    ("d03", "aluminum_5052", 3.0): StockSheetSpec("2x4 ft 5052-H32 Sheet (1220 x 610 x 3 mm)", 1220.0, 610.0, "fiber_laser", 2.0),
    ("d03", "polycarbonate_6mm", 6.0): StockSheetSpec("4x4 ft Polycarbonate Half-Sheet (1220 x 1220 x 6 mm)", 1220.0, 1220.0, "cnc_router_1_4in_o_flute", 6.35),
    # D04 stock sheets (enclosed acoustic/HEPA booth: 4x8 ft 6061/5052, 2x4 ft 304/5052, 5x5 ft birch, 4x4 ft PC)
    ("d04", "aluminum_6061_t6", 6.0): StockSheetSpec("4x8 ft 6061-T6 Sheet (2440 x 1220 x 6 mm)", 2440.0, 1220.0, "waterjet_or_cnc_mill", 2.0),
    ("d04", "aluminum_5052", 6.0): StockSheetSpec("4x8 ft 5052-H32 Sheet (2440 x 1220 x 6 mm)", 2440.0, 1220.0, "waterjet_or_cnc_mill", 2.0),
    ("d04", "stainless_304", 3.0): StockSheetSpec("2x4 ft 304 SS Sheet (1220 x 610 x 3 mm)", 1220.0, 610.0, "fiber_laser", 2.0),
    ("d04", "aluminum_5052", 3.0): StockSheetSpec("2x4 ft 5052-H32 Sheet (1220 x 610 x 3 mm)", 1220.0, 610.0, "fiber_laser", 2.0),
    ("d04", "baltic_birch_12mm_sealed", 12.0): StockSheetSpec("5x5 ft European Baltic Birch (1525 x 1525 x 12 mm)", 1525.0, 1525.0, "cnc_router_1_4in_compression", 6.35),
    ("d04", "polycarbonate_6mm", 6.0): StockSheetSpec("4x4 ft Polycarbonate Half-Sheet (1220 x 1220 x 6 mm)", 1220.0, 1220.0, "cnc_router_1_4in_o_flute", 6.35),
    # D05 stock sheets (authentic 5x5 ft Baltic birch, 12x12 in billets, 4x4 ft PC half-sheet)
    ("d05", "baltic_birch_18mm_sealed", 18.0): StockSheetSpec("5x5 ft European Baltic Birch (1525 x 1525 x 18 mm)", 1525.0, 1525.0, "cnc_router_1_4in_compression", 6.35),
    ("d05", "copper_c110_6mm", 6.0): StockSheetSpec("12x12 in C110 Copper Plate (305 x 305 x 6 mm)", 305.0, 305.0, "waterjet", 2.0),
    ("d05", "aluminum_6061_t6", 8.0): StockSheetSpec("12x12 in 6061-T6 Plate (305 x 305 x 8 mm)", 305.0, 305.0, "waterjet_or_cnc_mill", 2.0),
    ("d05", "pom_c_acetal", 10.0): StockSheetSpec("12x12 in POM-C Plate (305 x 305 x 10 mm)", 305.0, 305.0, "cnc_router_1_4in_endmill", 6.35),
    ("d05", "stainless_304", 3.0): StockSheetSpec("2x4 ft 304 SS Sheet (1220 x 610 x 3 mm)", 1220.0, 610.0, "fiber_laser", 2.0),
    ("d05", "polycarbonate_6mm", 6.0): StockSheetSpec("4x4 ft Polycarbonate Half-Sheet (1220 x 1220 x 6 mm)", 1220.0, 1220.0, "cnc_router_1_4in_o_flute", 6.35),
}


def _nest_group_shelf(
    *,
    items: list[dict[str, Any]],
    spec: StockSheetSpec,
    sheet_prefix: str,
) -> list[dict[str, Any]]:
    """Deterministic shelf bin-packer trying 0-deg and 90-deg orientations with strict kerf & margin."""
    m = spec.edge_margin_mm
    k = spec.kerf_mm
    max_x = spec.width_mm - m
    max_y = spec.height_mm - m
    usable_w = max_x - m
    usable_h = max_y - m

    # Sort largest area / longest edge first for deterministic high density
    ordered = sorted(
        items,
        key=lambda it: (-(it["width_mm"] * it["height_mm"]), -max(it["width_mm"], it["height_mm"]), it["plate_id"], it["instance_idx"]),
    )

    sheets_raw: list[list[dict[str, Any]]] = []
    # Each sheet maintains shelves: list of [shelf_y, shelf_h, cursor_x]
    sheet_shelves: list[list[list[float]]] = []

    def _orientations_for(w: float, h: float) -> list[tuple[float, float, bool]]:
        opts: list[tuple[float, float, bool]] = []
        # Prefer orientation that minimizes shelf height (or fits tightest vertically) so rows pack densely
        cands = [(w, h, False)]
        if abs(w - h) > 0.01:
            cands.append((h, w, True))
        # Sort candidate orientations: prefer smaller placed height first only if width fits usable_w;
        # special preference: if rotating makes width fit cleanly along height (e.g. 29x 560x35 slats on 1220x610),
        # try both and pick the orientation that fits more rows per sheet!
        def _capacity_score(opt: tuple[float, float, bool]) -> tuple[int, float]:
            pw, ph, _ = opt
            if pw > usable_w + 1e-6 or ph > usable_h + 1e-6:
                return (0, 0.0)
            cols = int((usable_w + k + 1e-6) // (pw + k))
            rows = int((usable_h + k + 1e-6) // (ph + k))
            return (cols * rows, -ph)

        cands.sort(key=_capacity_score, reverse=True)
        for pw, ph, rot in cands:
            if pw <= usable_w + 1e-6 and ph <= usable_h + 1e-6:
                opts.append((pw, ph, rot))
        return opts

    for item in ordered:
        orientations = _orientations_for(float(item["width_mm"]), float(item["height_mm"]))
        if not orientations:
            raise SchemaValidationError(
                f"{item['plate_id']} ({item['width_mm']}x{item['height_mm']} mm) exceeds usable sheet {usable_w:.1f}x{usable_h:.1f} mm"
            )
        placed = False
        for s_idx, shelves in enumerate(sheet_shelves):
            # Try fitting onto an existing shelf
            for sh in shelves:
                sy, sh_h, cx = sh
                for pw, ph, rot in orientations:
                    nx = m if cx == m else round(cx + k, 2)
                    if nx + pw <= max_x + 1e-6 and ph <= sh_h + 1e-6:
                        rx = round(nx, 2)
                        ry = round(sy, 2)
                        rpw = round(pw, 2)
                        rph = round(ph, 2)
                        sheets_raw[s_idx].append(
                            {
                                "plate_id": item["plate_id"],
                                "instance_num": int(item["instance_idx"]),
                                "dxf_path": item["dxf_path"],
                                "x_mm": rx,
                                "y_mm": ry,
                                "placed_width_mm": rpw,
                                "placed_height_mm": rph,
                                "rotated_90": rot,
                            }
                        )
                        sh[2] = round(rx + rpw, 2)
                        placed = True
                        break
                if placed:
                    break
            if placed:
                break
            # Try opening a new shelf on this existing sheet
            next_y = m if not shelves else round(shelves[-1][0] + shelves[-1][1] + k, 2)
            for pw, ph, rot in orientations:
                if next_y + ph <= max_y + 1e-6 and m + pw <= max_x + 1e-6:
                    rm = round(m, 2)
                    ry = round(next_y, 2)
                    rpw = round(pw, 2)
                    rph = round(ph, 2)
                    shelves.append([ry, rph, round(rm + rpw, 2)])
                    sheets_raw[s_idx].append(
                        {
                            "plate_id": item["plate_id"],
                            "instance_num": int(item["instance_idx"]),
                            "dxf_path": item["dxf_path"],
                            "x_mm": rm,
                            "y_mm": ry,
                            "placed_width_mm": rpw,
                            "placed_height_mm": rph,
                            "rotated_90": rot,
                        }
                    )
                    placed = True
                    break
            if placed:
                break

        if not placed:
            pw, ph, rot = orientations[0]
            rm = round(m, 2)
            rpw = round(pw, 2)
            rph = round(ph, 2)
            sheet_shelves.append([[rm, rph, round(rm + rpw, 2)]])
            sheets_raw.append(
                [
                    {
                        "plate_id": item["plate_id"],
                        "instance_num": int(item["instance_idx"]),
                        "dxf_path": item["dxf_path"],
                        "x_mm": rm,
                        "y_mm": rm,
                        "placed_width_mm": rpw,
                        "placed_height_mm": rph,
                        "rotated_90": rot,
                    }
                ]
            )

    sheets_out: list[dict[str, Any]] = []
    sheet_area = spec.width_mm * spec.height_mm
    for idx, placements in enumerate(sheets_raw, start=1):
        used_area = sum(p["placed_width_mm"] * p["placed_height_mm"] for p in placements)
        util_pct = round((used_area / sheet_area) * 100.0, 2)
        sheets_out.append(
            {
                "sheet_id": f"{sheet_prefix}-S{idx:02d}",
                "stock_label": spec.stock_label,
                "material": items[0]["material"],
                "thickness_mm": float(items[0]["thickness_mm"]),
                "process": spec.process,
                "sheet_width_mm": round(spec.width_mm, 2),
                "sheet_height_mm": round(spec.height_mm, 2),
                "edge_margin_mm": round(spec.edge_margin_mm, 2),
                "kerf_mm": round(spec.kerf_mm, 2),
                "part_count": len(placements),
                "bbox_utilization_pct": util_pct,
                "placements": placements,
            }
        )
    return sheets_out


def build_sheet_nesting(
    machine_id: str,
    repo_root: Path | None = None,
    *,
    dxf_pack: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if machine_id not in NESTING_MACHINES:
        raise SchemaValidationError(f"Unsupported sheet nesting machine_id: {machine_id!r}")
    root = repo_root or repo_root_from_module()
    pack = dxf_pack if dxf_pack is not None else loads_strict_json(root / "machines" / machine_id / "dxf-pack.json")

    groups: dict[tuple[str, float], list[dict[str, Any]]] = {}
    group_order: list[tuple[str, float]] = []
    for plate in pack["plates"]:
        mat = str(plate["material"])
        thk = float(plate["thickness_mm"])
        key = (mat, thk)
        if key not in groups:
            groups[key] = []
            group_order.append(key)
        qty = int(plate["qty"])
        for inst in range(1, qty + 1):
            groups[key].append(
                {
                    "plate_id": str(plate["plate_id"]),
                    "instance_idx": inst,
                    "dxf_path": str(plate["dxf_path"]),
                    "material": mat,
                    "thickness_mm": thk,
                    "width_mm": float(plate["compiled_width_mm"]),
                    "height_mm": float(plate["compiled_height_mm"]),
                }
            )

    sheets_all: list[dict[str, Any]] = []
    for g_idx, key in enumerate(group_order, start=1):
        mat, thk = key
        spec = STOCK_CATALOG.get((machine_id, mat, thk))
        if spec is None:
            raise SchemaValidationError(f"No standard stock sheet defined for {(machine_id, mat, thk)!r}")
        prefix = f"NEST-{machine_id.upper()}-G{g_idx:02d}"
        sheets_all.extend(_nest_group_shelf(items=groups[key], spec=spec, sheet_prefix=prefix))

    total_sheet_area = sum(s["sheet_width_mm"] * s["sheet_height_mm"] for s in sheets_all)
    total_part_area = sum(
        p["placed_width_mm"] * p["placed_height_mm"]
        for s in sheets_all
        for p in s["placements"]
    )
    overall_util = round((total_part_area / total_sheet_area) * 100.0, 2) if total_sheet_area > 0 else 0.0

    payload: dict[str, Any] = {
        "schema": SHEET_NESTING_SCHEMA,
        "schema_version": 1,
        "machine_id": machine_id,
        "code": machine_id.upper(),
        "display_name": str(pack["display_name"]),
        "dxf_pack_source": f"machines/{machine_id}/dxf-pack.json",
        "nesting_svg_path": f"docs/nesting/{machine_id}_stock_nesting.svg",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "total_sheet_count": len(sheets_all),
        "total_part_instances": sum(int(s["part_count"]) for s in sheets_all),
        "overall_bbox_utilization_pct": overall_util,
        "sheets": sheets_all,
    }
    return validate_sheet_nesting(payload, machine_id, root, dxf_pack=pack)


def validate_sheet_nesting(
    payload: dict[str, Any],
    expected_machine_id: str,
    repo_root: Path | None = None,
    *,
    dxf_pack: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fail-closed validation of sheet-nesting.json: 0 overlaps, kerf, margins & qty parity."""
    if expected_machine_id not in NESTING_MACHINES:
        raise SchemaValidationError(f"Unsupported sheet nesting machine_id: {expected_machine_id!r}")
    root = repo_root or repo_root_from_module()
    src = f"machines/{expected_machine_id}/sheet-nesting.json"

    if not isinstance(payload, dict):
        raise SchemaValidationError(f"{src}: payload must be a JSON object")
    if payload.get("schema") != SHEET_NESTING_SCHEMA:
        raise SchemaValidationError(f"{src}: unexpected schema {payload.get('schema')!r}")
    if require_strict_int(payload.get("schema_version"), f"{src}.schema_version") != 1:
        raise SchemaValidationError(f"{src}: schema_version must be 1")
    if payload.get("machine_id") != expected_machine_id or payload.get("code") != expected_machine_id.upper():
        raise SchemaValidationError(f"{src}: machine_id/code mismatch")

    validate_status_boundary(payload.get("status_boundary"), src)
    validate_no_host_paths(payload, src)
    validate_no_currency(payload, src)

    if payload.get("hardware_status") != "unmeasured":
        raise SchemaValidationError(f"{src}: hardware_status must remain 'unmeasured'")
    if payload.get("bench_measurements") != []:
        raise SchemaValidationError(f"{src}: bench_measurements must remain []")

    pack = dxf_pack if dxf_pack is not None else loads_strict_json(root / "machines" / expected_machine_id / "dxf-pack.json")
    if payload.get("display_name") != str(pack["display_name"]):
        raise SchemaValidationError(f"{src}: display_name drifted from dxf-pack.json")
    if payload.get("dxf_pack_source") != f"machines/{expected_machine_id}/dxf-pack.json":
        raise SchemaValidationError(f"{src}: unexpected dxf_pack_source {payload.get('dxf_pack_source')!r}")
    if payload.get("nesting_svg_path") != f"docs/nesting/{expected_machine_id}_stock_nesting.svg":
        raise SchemaValidationError(f"{src}: unexpected nesting_svg_path {payload.get('nesting_svg_path')!r}")

    plates_by_id = {str(p["plate_id"]): p for p in pack["plates"]}
    expected_qty = {str(p["plate_id"]): int(p["qty"]) for p in pack["plates"]}

    sheets = payload.get("sheets")
    if not isinstance(sheets, list) or not sheets:
        raise SchemaValidationError(f"{src}: sheets must be a non-empty list")
    if require_strict_int(payload.get("total_sheet_count"), f"{src}.total_sheet_count") != len(sheets):
        raise SchemaValidationError(f"{src}: total_sheet_count mismatch")

    actual_qty: dict[str, int] = {pid: 0 for pid in plates_by_id}
    seen_instances: set[tuple[str, int]] = set()
    seen_sheet_ids: set[str] = set()
    total_instances = 0
    total_sheet_area = 0.0
    total_part_area = 0.0

    for sh in sheets:
        if not isinstance(sh, dict):
            raise SchemaValidationError(f"{src}: sheet entry must be an object")
        sid = str(sh.get("sheet_id", ""))
        if not sid or sid in seen_sheet_ids:
            raise SchemaValidationError(f"{src}: missing or duplicate sheet_id {sid!r}")
        seen_sheet_ids.add(sid)

        sh_mat = str(sh.get("material", ""))
        sh_thk = require_finite_num(sh.get("thickness_mm"), f"{src}.{sid}.thickness_mm")
        cat_spec = STOCK_CATALOG.get((expected_machine_id, sh_mat, sh_thk))
        if cat_spec is None:
            raise SchemaValidationError(
                f"{src}.{sid}: unknown (material, thickness_mm)={(sh_mat, sh_thk)!r} not in STOCK_CATALOG"
            )

        sw = require_finite_num(sh.get("sheet_width_mm"), f"{src}.{sid}.sheet_width_mm")
        sh_h = require_finite_num(sh.get("sheet_height_mm"), f"{src}.{sid}.sheet_height_mm")
        margin = require_finite_num(sh.get("edge_margin_mm"), f"{src}.{sid}.edge_margin_mm")
        kerf = require_finite_num(sh.get("kerf_mm"), f"{src}.{sid}.kerf_mm")
        if sw <= 0 or sh_h <= 0 or margin < 0 or kerf <= 0:
            raise SchemaValidationError(f"{src}.{sid}: invalid sheet geometry or kerf")
        if (
            abs(sw - cat_spec.width_mm) > 1e-6
            or abs(sh_h - cat_spec.height_mm) > 1e-6
            or abs(margin - cat_spec.edge_margin_mm) > 1e-6
            or abs(kerf - cat_spec.kerf_mm) > 1e-6
            or sh.get("stock_label") != cat_spec.stock_label
            or sh.get("process") != cat_spec.process
        ):
            raise SchemaValidationError(
                f"{src}.{sid}: stock sheet spec drifted from STOCK_CATALOG for {(expected_machine_id, sh_mat, sh_thk)}"
            )

        placements = sh.get("placements")
        if not isinstance(placements, list) or not placements:
            raise SchemaValidationError(f"{src}.{sid}: placements must be a non-empty list")
        if require_strict_int(sh.get("part_count"), f"{src}.{sid}.part_count") != len(placements):
            raise SchemaValidationError(f"{src}.{sid}: part_count mismatch")

        rects: list[tuple[float, float, float, float, str]] = []
        used_area = 0.0
        for pl in placements:
            if not isinstance(pl, dict):
                raise SchemaValidationError(f"{src}.{sid}: placement entry must be an object")
            pid = str(pl.get("plate_id", ""))
            if pid not in plates_by_id:
                raise SchemaValidationError(f"{src}.{sid}: unknown plate_id {pid!r}")
            pmeta = plates_by_id[pid]
            if pl.get("dxf_path") != str(pmeta["dxf_path"]):
                raise SchemaValidationError(
                    f"{src}.{sid}.{pid}: dxf_path {pl.get('dxf_path')!r} != {pmeta['dxf_path']!r}"
                )
            inst_num = require_strict_int(pl.get("instance_num"), f"{src}.{sid}.{pid}.instance_num")
            if not (1 <= inst_num <= expected_qty[pid]) or (pid, inst_num) in seen_instances:
                raise SchemaValidationError(
                    f"{src}.{sid}.{pid}: invalid or duplicate instance_num {inst_num} (expected unique 1..{expected_qty[pid]})"
                )
            seen_instances.add((pid, inst_num))
            if sh_mat != str(pmeta["material"]) or abs(sh_thk - float(pmeta["thickness_mm"])) > 1e-6:
                raise SchemaValidationError(f"{src}.{sid}: plate {pid} material/thickness mismatch with sheet")

            x0 = require_finite_num(pl.get("x_mm"), f"{src}.{sid}.{pid}.x_mm")
            y0 = require_finite_num(pl.get("y_mm"), f"{src}.{sid}.{pid}.y_mm")
            pw = require_finite_num(pl.get("placed_width_mm"), f"{src}.{sid}.{pid}.placed_width_mm")
            ph = require_finite_num(pl.get("placed_height_mm"), f"{src}.{sid}.{pid}.placed_height_mm")
            rot = pl.get("rotated_90")
            if not isinstance(rot, bool):
                raise SchemaValidationError(f"{src}.{sid}.{pid}: rotated_90 must be bool")

            exp_w = float(pmeta["compiled_height_mm"]) if rot else float(pmeta["compiled_width_mm"])
            exp_h = float(pmeta["compiled_width_mm"]) if rot else float(pmeta["compiled_height_mm"])
            if abs(pw - exp_w) > 0.15 or abs(ph - exp_h) > 0.15:
                raise SchemaValidationError(
                    f"{src}.{sid}.{pid}: placed size ({pw}x{ph}) != DXF compiled ({exp_w}x{exp_h})"
                )

            x1 = x0 + pw
            y1 = y0 + ph
            if x0 < margin - 1e-6 or y0 < margin - 1e-6 or x1 > sw - margin + 1e-6 or y1 > sh_h - margin + 1e-6:
                raise SchemaValidationError(
                    f"{src}.{sid}.{pid}: placement [{x0},{y0}]..[{x1},{y1}] violates {margin} mm sheet margin on {sw}x{sh_h}"
                )

            rects.append((x0, y0, x1, y1, f"{pid}#{pl.get('instance_num')}"))
            actual_qty[pid] += 1
            used_area += pw * ph
            total_instances += 1

        # Pairwise overlap & kerf clearance enforcement
        for i in range(len(rects)):
            ax0, ay0, ax1, ay1, albl = rects[i]
            for j in range(i + 1, len(rects)):
                bx0, by0, bx1, by1, blbl = rects[j]
                sep_x = (ax1 + kerf <= bx0 + 1e-6) or (bx1 + kerf <= ax0 + 1e-6)
                sep_y = (ay1 + kerf <= by0 + 1e-6) or (by1 + kerf <= ay0 + 1e-6)
                if not (sep_x or sep_y):
                    raise SchemaValidationError(
                        f"{src}.{sid}: overlap or kerf (< {kerf} mm) violation between {albl} and {blbl}"
                    )

        exp_util = round((used_area / (sw * sh_h)) * 100.0, 2)
        act_util = require_finite_num(sh.get("bbox_utilization_pct"), f"{src}.{sid}.bbox_utilization_pct")
        if abs(act_util - exp_util) > 0.05:
            raise SchemaValidationError(f"{src}.{sid}: bbox_utilization_pct {act_util} != {exp_util}")

        total_sheet_area += sw * sh_h
        total_part_area += used_area

    if require_strict_int(payload.get("total_part_instances"), f"{src}.total_part_instances") != total_instances:
        raise SchemaValidationError(f"{src}: total_part_instances mismatch")
    if actual_qty != expected_qty:
        raise SchemaValidationError(f"{src}: nested plate quantities {actual_qty} != dxf-pack.json {expected_qty}")

    exp_overall = round((total_part_area / total_sheet_area) * 100.0, 2)
    act_overall = require_finite_num(payload.get("overall_bbox_utilization_pct"), f"{src}.overall_bbox_utilization_pct")
    if abs(act_overall - exp_overall) > 0.05:
        raise SchemaValidationError(f"{src}: overall_bbox_utilization_pct {act_overall} != {exp_overall}")

    return payload


def render_nesting_svg(
    payload: dict[str, Any],
    repo_root: Path | None = None,
    *,
    dxf_cache: dict[str, DxfGeometryStats] | None = None,
) -> str:
    """Render real translated DXF plate contours nested onto standard stock sheets."""
    root = repo_root or repo_root_from_module()
    cache = dxf_cache if dxf_cache is not None else {}
    sheets = payload["sheets"]
    code = payload["code"]

    cols = 2
    cell_w = 620.0
    cell_h = 310.0
    pad_x = 24.0
    pad_y = 20.0
    header_h = 84.0
    footer_h = 64.0
    rows = (len(sheets) + cols - 1) // cols
    W = int(pad_x * 2 + cols * cell_w + (cols - 1) * 20.0)
    H = int(header_h + rows * cell_h + (rows - 1) * pad_y + footer_h + 24.0)

    mat_colors = {
        "aluminum_6061_t6": ("#1e3a5f", "#38bdf8"),
        "aluminum_5052": ("#1f3a52", "#7dd3fc"),
        "stainless_304": ("#273244", "#cbd5e1"),
        "pom_c_acetal": ("#3a2515", "#f59e0b"),
        "polycarbonate_6mm": ("#12313b", "#22d3ee"),
        "baltic_birch_12mm_sealed": ("#3b2b18", "#eab308"),
        "baltic_birch_18mm_sealed": ("#3b2b18", "#eab308"),
        "copper_c110_6mm": ("#451e16", "#fb923c"),
    }

    margins_str = "/".join(f"{v:.1f}" for v in sorted({float(s["edge_margin_mm"]) for s in sheets}))
    kerfs_str = "/".join(f"{v:.2f}" for v in sorted({float(s["kerf_mm"]) for s in sheets}))
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        f'<rect width="{W}" height="{H}" fill="#0b111b"/>',
        f'<rect x="16" y="14" width="{W - 32}" height="60" rx="10" fill="#131c2c" stroke="#334155" stroke-width="1.4"/>',
        f'<text x="32" y="39" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="17" font-weight="700">{code} CNC / Laser Stock Sheet Nesting Cut-Sheets ({payload["total_sheet_count"]} Sheets, {payload["total_part_instances"]} Part Instances)</text>',
        f'<text x="32" y="60" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="11">Overall BBox Utilization: {payload["overall_bbox_utilization_pct"]:.1f}% | Edge Margin: {margins_str} mm | Kerf: {kerfs_str} mm | manufacturing_release=false</text>',
    ]

    for idx, sh in enumerate(sheets):
        r = idx // cols
        c = idx % cols
        bx = pad_x + c * (cell_w + 20.0)
        by = header_h + 12.0 + r * (cell_h + pad_y)
        fill_c, stroke_c = mat_colors.get(sh["material"], ("#1e293b", "#94a3b8"))

        svg.append(
            f'<rect data-role="sheet-frame" data-id="{html.escape(sh["sheet_id"])}" x="{bx:.1f}" y="{by:.1f}" width="{cell_w:.1f}" height="{cell_h:.1f}" rx="8" fill="#111927" stroke="#334155" stroke-width="1.3"/>'
        )
        svg.append(
            f'<text x="{bx + 14:.1f}" y="{by + 22:.1f}" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="12" font-weight="700">{html.escape(sh["sheet_id"])}: {html.escape(sh["stock_label"])}</text>'
        )
        svg.append(
            f'<text x="{bx + 14:.1f}" y="{by + 39:.1f}" fill="{stroke_c}" font-family="ui-monospace,monospace" font-size="10">Parts: {sh["part_count"]} | Kerf: {sh["kerf_mm"]:.2f} mm | Margin: {sh["edge_margin_mm"]:.0f} mm | Util: {sh["bbox_utilization_pct"]:.1f}% ({html.escape(sh["process"])})</text>'
        )

        # Draw proportional stock sheet inside [bx+16..bx+cell_w-16, by+50..by+cell_h-14]
        avail_w = cell_w - 32.0
        avail_h = cell_h - 66.0
        sw = float(sh["sheet_width_mm"])
        sh_h = float(sh["sheet_height_mm"])
        scale = min(avail_w / sw, avail_h / sh_h)
        draw_w = sw * scale
        draw_h = sh_h * scale
        ox = bx + 16.0 + (avail_w - draw_w) / 2.0
        oy = by + 50.0 + (avail_h - draw_h) / 2.0

        # Outer stock sheet rectangle & dashed usable margin box
        svg.append(
            f'<rect x="{ox:.1f}" y="{oy:.1f}" width="{draw_w:.1f}" height="{draw_h:.1f}" fill="{fill_c}" fill-opacity="0.35" stroke="#64748b" stroke-width="1.4"/>'
        )
        m_px = float(sh["edge_margin_mm"]) * scale
        svg.append(
            f'<rect x="{ox + m_px:.1f}" y="{oy + m_px:.1f}" width="{max(1.0, draw_w - 2 * m_px):.1f}" height="{max(1.0, draw_h - 2 * m_px):.1f}" fill="none" stroke="#475569" stroke-dasharray="4 3" stroke-width="0.9"/>'
        )

        for pl in sh["placements"]:
            px = ox + float(pl["x_mm"]) * scale
            py = oy + float(pl["y_mm"]) * scale
            pw = float(pl["placed_width_mm"]) * scale
            ph = float(pl["placed_height_mm"]) * scale
            svg.append(
                f'<rect x="{px:.2f}" y="{py:.2f}" width="{pw:.2f}" height="{ph:.2f}" fill="{fill_c}" fill-opacity="0.72" stroke="{stroke_c}" stroke-width="0.9"/>'
            )

            # Overlay translated real DXF contour geometry
            rel_dxf = str(pl["dxf_path"])
            if rel_dxf not in cache:
                cache[rel_dxf] = parse_dxf_geometry(root / rel_dxf)
            stats = cache[rel_dxf]
            rot = bool(pl["rotated_90"])
            path_cmds: list[str] = []
            for x0, y0, x1, y1 in stats.segments:
                lx0 = x0 - stats.min_x
                ly0 = y0 - stats.min_y
                lx1 = x1 - stats.min_x
                ly1 = y1 - stats.min_y
                if rot:
                    rx0, ry0 = ly0, stats.width_mm - lx0
                    rx1, ry1 = ly1, stats.width_mm - lx1
                else:
                    rx0, ry0 = lx0, ly0
                    rx1, ry1 = lx1, ly1
                sx0 = px + rx0 * scale
                sy0 = py + ry0 * scale
                sx1 = px + rx1 * scale
                sy1 = py + ry1 * scale
                path_cmds.append(f"M{sx0:.1f} {sy0:.1f}L{sx1:.1f} {sy1:.1f}")
            if path_cmds:
                svg.append(
                    f'<path d="{"".join(path_cmds)}" fill="none" stroke="#f8fafc" stroke-opacity="0.82" stroke-width="0.7"/>'
                )

    fy = H - footer_h - 8.0
    svg.append(f'<rect x="16" y="{fy:.1f}" width="{W - 32}" height="{footer_h - 6:.1f}" rx="8" fill="#131c2c" stroke="#334155" stroke-width="1.2"/>')
    svg.append(
        f'<text x="32" y="{fy + 22:.1f}" fill="#cbd5e1" font-family="ui-monospace,monospace" font-size="10.5">Real translated DXF contours rendered from fabrication/{payload["machine_id"]}/*.dxf | Pairwise clearance >= kerf_mm verified fail-closed.</text>'
    )
    svg.append(
        f'<text x="32" y="{fy + 43:.1f}" fill="#fde68a" font-family="ui-monospace,monospace" font-size="10">STATUS BOUNDARY: simulation_only=true | physical_operation_authorized=false | manufacturing_release=false | veterinary_or_animal_tested=false | hardware_status=unmeasured</text>'
    )
    svg.append("</svg>\n")
    xml_text = "\n".join(svg)
    ET.fromstring(xml_text)
    validate_no_host_paths(xml_text, payload["nesting_svg_path"])
    validate_no_currency(xml_text, payload["nesting_svg_path"])
    return xml_text


def render_nesting_markdown(nested_by_id: dict[str, dict[str, Any]]) -> str:
    lines = [
        "# CNC / Laser Stock Sheet Nesting & Material Utilization (`D01`–`D05`, All 5 Residential Concepts)",
        "",
        "> **Honest Status Boundary:** Personal hobby concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, zero pricing/currency). Sheet counts and nesting layouts are pre-prototype planning estimates pending owner review.",
        "",
        "Every tracked 2D DXF plate in `fabrication/d01/` through `fabrication/d05/` is expanded by its exact per-unit `qty` and deterministically bin-packed onto standard stock sheets enforcing **`12.0 mm` edge margins** and process kerf (**`2.0 mm`** fiber laser/waterjet for metals, **`6.35 mm`** 1/4-in CNC router for Baltic birch, POM-C, and polycarbonate).",
        "",
    ]
    for mid in NESTING_MACHINES:
        n = nested_by_id[mid]
        code = n["code"]
        rel_svg = n["nesting_svg_path"].replace("docs/", "")
        lines.extend(
            [
                f"## {code} Stock Sheet Nesting (`{n['total_sheet_count']}` Sheets · `{n['total_part_instances']}` Part Instances · `{n['overall_bbox_utilization_pct']:.1f}%` BBox Utilization)",
                "",
                f"![{code} Stock Sheet Nesting]({rel_svg})",
                "",
                "| Sheet ID | Stock Sheet | Material | Thick (mm) | Process | Kerf (mm) | Parts | BBox Util |",
                "|---|---|---|---:|---|---:|---:|---:|",
            ]
        )
        for sh in n["sheets"]:
            lines.append(
                f"| `{sh['sheet_id']}` | {sh['stock_label']} | `{sh['material']}` | {sh['thickness_mm']:.1f} | "
                f"`{sh['process']}` | {sh['kerf_mm']:.2f} | {sh['part_count']} | `{sh['bbox_utilization_pct']:.1f}%` |"
            )
        lines.append("")

    lines.extend(
        [
            "## Shop Planning Notes",
            "",
            "- **`D02` Polycarbonate Splash Guards (`2× 1230 × 600 mm`):** Under the conservative `12.0 mm` perimeter clamp margin (`1196.0 mm` usable width on a `1220 mm` sheet), two `600 mm` panels plus `6.35 mm` CNC router kerf total `1206.35 mm > 1196.0 mm`, splitting cleanly onto two sheets. On a vacuum-table router where perimeter margin can safely drop to `<= 6.8 mm` (`1220 - 1206.35 = 13.65 mm`, i.e., `6.82 mm`/edge), both `D02` guards fit on a single `4×8 ft` sheet.",
            "",
            "## Verification Command",
            "",
            "```bash",
            "PYTHONPATH=src python3 -m dog_machines.sheet_nesting --check",
            "```",
            "",
        ]
    )
    out = "\n".join(lines)
    validate_no_host_paths(out, "docs/D02_D05_STOCK_NESTING.md")
    validate_no_currency(out, "docs/D02_D05_STOCK_NESTING.md")
    return out


def write_all_sheet_nesting(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    (root / "docs" / "nesting").mkdir(parents=True, exist_ok=True)
    dxf_cache: dict[str, DxfGeometryStats] = {}
    out: dict[str, dict[str, Any]] = {}
    for mid in NESTING_MACHINES:
        pack = loads_strict_json(root / "machines" / mid / "dxf-pack.json")
        nested = build_sheet_nesting(mid, root, dxf_pack=pack)
        write_json_clean(root / "machines" / mid / "sheet-nesting.json", nested)
        svg_txt = render_nesting_svg(nested, root, dxf_cache=dxf_cache)
        (root / nested["nesting_svg_path"]).write_text(svg_txt, encoding="utf-8")
        out[mid] = nested
    (root / "docs" / "D02_D05_STOCK_NESTING.md").write_text(
        render_nesting_markdown(out), encoding="utf-8"
    )
    return out


def validate_all_sheet_nesting(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    dxf_cache: dict[str, DxfGeometryStats] = {}
    out: dict[str, dict[str, Any]] = {}
    for mid in NESTING_MACHINES:
        pack = loads_strict_json(root / "machines" / mid / "dxf-pack.json")
        jpath = root / "machines" / mid / "sheet-nesting.json"
        if not jpath.exists():
            raise SchemaValidationError(f"Missing machines/{mid}/sheet-nesting.json")
        actual = validate_sheet_nesting(loads_strict_json(jpath), mid, root, dxf_pack=pack)
        expected = build_sheet_nesting(mid, root, dxf_pack=pack)
        if actual != expected:
            raise SchemaValidationError(f"machines/{mid}/sheet-nesting.json drifted from canonical packer")

        svg_path = root / actual["nesting_svg_path"]
        exp_svg = render_nesting_svg(actual, root, dxf_cache=dxf_cache)
        if not svg_path.exists() or svg_path.read_text(encoding="utf-8") != exp_svg:
            raise SchemaValidationError(f"{actual['nesting_svg_path']} drifted from sheet-nesting.json")
        ET.fromstring(exp_svg)
        out[mid] = actual

    md_path = root / "docs" / "D02_D05_STOCK_NESTING.md"
    exp_md = render_nesting_markdown(out)
    if not md_path.exists() or md_path.read_text(encoding="utf-8") != exp_md:
        raise SchemaValidationError("docs/D02_D05_STOCK_NESTING.md drifted from sheet-nesting.json")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile or validate D02/D05 CNC stock sheet nesting.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true", help="Generate sheet-nesting.json, SVG cut-sheets & Markdown.")
    mode.add_argument("--check", action="store_true", help="Fail-closed verification of nesting parity & zero overlaps.")
    args = parser.parse_args(argv)

    root = repo_root_from_module()
    if args.build:
        res = write_all_sheet_nesting(root)
        summary = "; ".join(
            f"{m.upper()} ({res[m]['total_sheet_count']} sheets/{res[m]['total_part_instances']} parts, {res[m]['overall_bbox_utilization_pct']:.1f}% util)"
            for m in NESTING_MACHINES
        )
        print(f"Generated stock nesting: {summary}")
        return 0
    res = validate_all_sheet_nesting(root)
    summary = "; ".join(
        f"{m.upper()}: {res[m]['total_sheet_count']} sheets/{res[m]['total_part_instances']} parts"
        for m in NESTING_MACHINES
    )
    print(f"Stock sheet nesting parity PASS ({summary}; 0 overlaps, kerf & margins verified)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
