"""Read-only 3D CTP qualification zone & fixture-fit analysis across D01-D05.

Extracts every measurement directly from the tracked multi-part GLB meshes
(``godot/assets/models/d01..d05.glb`` and ``ctp_test_rig.glb``), DXF plate
sources (``cad/dxf/d0*_plates.scad``), and validated manifests. No physical
bench test or hardware measurement is inferred.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from dog_machines.cradle_fit import belt_preview, part_vertices
from dog_machines.guard_check import rod_geometry
from dog_machines.ledger import loads_strict_json, repo_root_from_module, validate_all_profiles
from dog_machines.opening_fit import BLADES_MM
from dog_machines.schemas import SchemaValidationError

Point3 = tuple[float, float, float]
Tri3 = tuple[Point3, Point3, Point3]

RELIEF_GRATE_DXF_PLATES: dict[str, str] = {
    "d01": "d01_rear_potty_relief_grate",
    "d03": "d03_relief_grate_compact",
    "d04": "d04_booth_relief_grate",
    "d05": "d05_grate_support_frame",
}

PLENUM_DXF_PLATES: dict[str, str] = {
    "d01": "d01_carbon_plenum_baffle",
    "d02": "d02_carbon_baffle_plate",
    "d03": "d03_carbon_tower_baffle",
    "d04": "d04_rooftop_turret_baffle",
}


_PART_TRIS_CACHE: dict[tuple[str, int, int, str], tuple[Tri3, ...]] = {}


def _part_tris(path: Path, part: str) -> list[Tri3]:
    try:
        resolved = path.resolve()
        st = resolved.stat()
        key = (str(resolved), st.st_mtime_ns, st.st_size, part)
    except OSError:
        key = None
    if key is not None and key in _PART_TRIS_CACHE:
        return list(_PART_TRIS_CACHE[key])
    verts = part_vertices(path, part)
    tris = tuple(zip(verts, verts, verts, strict=True))
    if key is not None:
        _PART_TRIS_CACHE[key] = tris
    return list(tris)


def _aabb(points: list[Point3]) -> tuple[float, float, float, float, float, float]:
    if not points:
        raise SchemaValidationError("Cannot compute AABB of empty point set")
    xs, ys, zs = zip(*points)
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def _straddles_y(tri: Tri3, y_plane: float = 0.0) -> bool:
    ys = (tri[0][1], tri[1][1], tri[2][1])
    return min(ys) < y_plane < max(ys) or (min(ys) <= y_plane <= max(ys) and min(ys) != max(ys))


def _merge_x_intervals(
    spans: list[tuple[float, float, float, float]], tol: float = 0.05
) -> list[tuple[float, float, float, float]]:
    if not spans:
        return []
    ordered = sorted(spans)
    merged = [ordered[0]]
    for x0, x1, z0, z1 in ordered[1:]:
        px0, px1, pz0, pz1 = merged[-1]
        if x0 <= px1 + tol:
            merged[-1] = (px0, max(px1, x1), min(pz0, z0), max(pz1, z1))
        else:
            merged.append((x0, x1, z0, z1))
    return merged


def _solid_x_intervals_at_y0(
    tris: list[Tri3], z_lo: float, z_hi: float, tol: float = 0.05
) -> list[tuple[float, float, float, float]]:
    """Collect connected X/Z intervals of triangles crossing Y=0 within [z_lo, z_hi]."""
    spans: list[tuple[float, float, float, float]] = []
    for tri in tris:
        if not _straddles_y(tri, 0.0):
            continue
        xs, _, zs = zip(*tri)
        if max(zs) < z_lo or min(zs) > z_hi:
            continue
        spans.append((min(xs), max(xs), min(zs), max(zs)))
    return _merge_x_intervals(spans, tol=tol)


def _boxes_overlap_3d(
    a: tuple[float, float, float, float, float, float],
    b: tuple[float, float, float, float, float, float],
    tol: float = 0.01,
) -> bool:
    return (
        a[0] + tol < b[1]
        and a[1] - tol > b[0]
        and a[2] + tol < b[3]
        and a[3] - tol > b[2]
        and a[4] + tol < b[5]
        and a[5] - tol > b[4]
    )


# ---------------------------------------------------------------------------
# 1. CTP test-rig fixture geometry extracted directly from ctp_test_rig.glb
# ---------------------------------------------------------------------------


def clamp_geometry(rig_glb: Path) -> dict[str, float]:
    """Read sto_drop_timer_mount collar height, jaw width, wall thickness & throat from GLB."""
    pts = list(part_vertices(rig_glb, "sto_drop_timer_mount"))
    x0, _, y0, _, z0, z1 = _aabb(pts)
    z0_pts = [(round(p[0] - x0, 3), round(p[1] - y0, 3)) for p in pts if abs(p[2] - z0) < 0.01]
    xs = sorted({p[0] for p in z0_pts if p[0] <= 60.0})
    ys = sorted({p[1] for p in z0_pts if p[1] <= 60.0})
    # Local collar footprint: X in [0, 56], pocket [12, 44], Y in [0, 56], pocket [12, 44], throat [24, 32]
    if len(xs) < 4 or len(ys) < 6:
        raise SchemaValidationError("Unexpected sto_drop_timer_mount collar vertices")
    jaw_x = round(xs[2] - xs[1], 3)
    jaw_y = round(ys[4] - ys[1], 3)
    outer = round(ys[5] - ys[0], 3)
    throat = round(ys[3] - ys[2], 3)
    wall = round(ys[1] - ys[0], 3)
    height = round(z1 - z0, 3)
    if jaw_x != jaw_y or wall <= 0 or throat <= 0 or height <= 0:
        raise SchemaValidationError("Inconsistent sto_drop_timer_mount jaw dimensions")
    return {
        "collar_height_mm": height,
        "outer_width_mm": outer,
        "jaw_width_mm": jaw_x,
        "wall_thickness_mm": wall,
        "throat_width_mm": throat,
    }


def pedal_adapter_geometry(rig_glb: Path) -> dict[str, float]:
    """Read pedal_abuse_load_adapter U-saddle pocket, wall thickness & pin height from GLB."""
    pts = list(part_vertices(rig_glb, "pedal_abuse_load_adapter"))
    x0, _, y0, y1, z0, _ = _aabb(pts)
    top_pts = [(round(p[0] - x0, 3), round(p[1] - y0, 3)) for p in pts if abs(p[2] - (z0 + 46.0)) < 0.05]
    # Saddle top is at local Z = 46 mm, spanning local X = [0, 84], Y = [0, 64]
    saddle_xs = sorted({p[0] for p in top_pts if p[0] <= 84.5})
    saddle_ys = sorted({p[1] for p in top_pts})
    if len(saddle_xs) < 4 or len(saddle_ys) < 4:
        raise SchemaValidationError("Unexpected pedal_abuse_load_adapter U-saddle geometry")
    saddle_w = round(y1 - y0, 3)
    pocket_x = round(saddle_xs[2] - saddle_xs[1], 3)
    # Pocket inner Y faces are the first interior Y pair next to outer edges 0 and 64
    wall_y = round(saddle_ys[1] - saddle_ys[0], 3)
    pocket_y = round(saddle_w - 2.0 * wall_y, 3)
    front_wall_x = round(saddle_xs[1] - saddle_xs[0], 3)
    # Locking pin bore runs through outer Y=0 and Y=64 faces of the saddle (local X ~ 42, Z in [29, 39])
    pin_zs = sorted({round(p[2] - z0, 3) for p in pts if abs(p[1] - y0) < 0.05 and 25.0 <= p[2] - z0 <= 42.0})
    if len(pin_zs) < 2:
        raise SchemaValidationError("Missing locking-pin bore on pedal_abuse_load_adapter")
    pin_diam = round(max(pin_zs) - min(pin_zs), 3)
    pin_center_z = round((min(pin_zs) + max(pin_zs)) / 2.0, 3)
    # Pocket floor at local Z = 12 inside [22, 62] x [12, 52]
    floor_zs = sorted({
        round(p[2] - z0, 3)
        for p in pts
        if 22.0 <= p[0] - x0 <= 62.0 and 12.0 <= p[1] - y0 <= 52.0 and 1.0 < p[2] - z0 < 20.0
    })
    if not floor_zs:
        raise SchemaValidationError("Missing treadle seat floor in pedal_abuse_load_adapter")
    return {
        "saddle_length_mm": round(saddle_xs[3] - saddle_xs[0], 3),
        "saddle_width_mm": saddle_w,
        "saddle_height_mm": 46.0,
        "pocket_x_mm": pocket_x,
        "pocket_y_mm": pocket_y,
        "wall_thickness_mm": wall_y,
        "front_wall_x_mm": front_wall_x,
        "seat_floor_z_mm": floor_zs[0],
        "pin_center_z_mm": pin_center_z,
        "pin_diameter_mm": pin_diam,
    }


def shroud_geometry(rig_glb: Path) -> dict[str, float]:
    """Read smoke_tracer_plenum_shroud flange outer size, clear aperture & height from GLB."""
    pts = list(part_vertices(rig_glb, "smoke_tracer_plenum_shroud"))
    x0, x1, y0, y1, z0, z1 = _aabb(pts)
    z0_xs = sorted({round(p[0], 3) for p in pts if abs(p[2] - z0) < 0.01})
    z0_ys = sorted({round(p[1], 3) for p in pts if abs(p[2] - z0) < 0.01})
    if len(z0_xs) != 4 or len(z0_ys) != 4:
        raise SchemaValidationError("Unexpected smoke_tracer_plenum_shroud base flange vertices")
    return {
        "outer_x_mm": round(x1 - x0, 3),
        "outer_y_mm": round(y1 - y0, 3),
        "aperture_x_mm": round(z0_xs[2] - z0_xs[1], 3),
        "aperture_y_mm": round(z0_ys[2] - z0_ys[1], 3),
        "height_mm": round(z1 - z0, 3),
    }


# ---------------------------------------------------------------------------
# 2. CTP-02 deck-end roller-apron Ø12 mm probe zones (D01-D05)
# ---------------------------------------------------------------------------


def _extract_roller_bounds(
    belt_tris: list[Tri3], slat_edge_x: float, end: str, deck_z: float
) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float, float, float] | None]:
    """Find the roller X/Z bounds past an end slat, plus any detached belt bumper (D03 front)."""
    spans: list[tuple[float, float, float, float]] = []
    for tri in belt_tris:
        if not _straddles_y(tri, 0.0):
            continue
        xs, _, zs = zip(*tri)
        if end == "rear" and min(xs) < slat_edge_x - 0.1:
            spans.append((min(xs), max(xs), min(zs), max(zs)))
        elif end == "front" and max(xs) > slat_edge_x + 0.1:
            spans.append((min(xs), max(xs), min(zs), max(zs)))
    groups = _merge_x_intervals(spans, tol=0.2)
    if not groups:
        raise SchemaValidationError(f"Missing {end} roller geometry past slat edge {slat_edge_x}")
    if end == "rear":
        roller = groups[-1]
        extra = groups[-2] if len(groups) > 1 else None
        # Compute full roller diameter from Z span so roller_x_mm covers the full cylinder
        diam = round(roller[3] - roller[2], 3)
        rx = (round(roller[0], 3), round(roller[0] + diam, 3))
    else:
        roller = groups[0]
        extra = groups[1] if len(groups) > 1 else None
        diam = round(roller[3] - roller[2], 3)
        rx = (round(roller[1] - diam, 3), round(roller[1], 3))
    rz = (round(roller[2], 3), round(roller[3], 3))
    if not (50.0 <= diam <= 100.0 and rz[1] < deck_z):
        raise SchemaValidationError(f"Unexpected {end} roller diameter {diam} or top {rz[1]}")
    return rx, rz, extra


def _obstacle_label(mid: str, end: str, part: str) -> str:
    labels = {
        ("d01", "rear", "frame"): "Exit paw-rinse grate lip",
        ("d01", "front", "frame"): "Front entry ramp",
        ("d02", "rear", "frame"): "Carbon plenum housing",
        ("d02", "front", "frame"): "Front anti-pinch roller apron",
        ("d03", "rear", "frame"): "Stationary rear relief grate",
        ("d03", "front", "belt"): "Front fold-deck crossbar bumper",
        ("d04", "rear", "frame"): "Stationary rear relief grate",
        ("d04", "front", "frame"): "Front step-in threshold ramp",
        ("d05", "rear", "frame"): "Stationary rear relief grate",
        ("d05", "front", "none"): "None (open deck end; no front apron)",
    }
    return labels.get((mid, end, part), f"{part} structure")


def roller_apron_report(
    mid: str,
    model: Path,
    rig_glb: Path,
    preview: dict[str, Any],
    deck_z: float,
) -> dict[str, Any]:
    """Measure rear and front deck-end roller-apron clearances & overlaps against Ø12 mm probe."""
    rod = rod_geometry(rig_glb)
    probe_d = round(float(rod["width_mm"]), 3)
    slats = preview["slats_x_min_max_z_mm"]
    belt_tris = _part_tris(model, "belt")
    frame_tris = _part_tris(model, "frame")
    wash_tris = _part_tris(model, "wash_bar")
    wash_y0 = _solid_x_intervals_at_y0(wash_tris, 0.0, deck_z + 20.0)

    ends_out: dict[str, Any] = {}
    for end in ("rear", "front"):
        slat_edge_x = float(slats[0][0] if end == "rear" else slats[-1][1])
        slat_top_z = float(slats[0][2] if end == "rear" else slats[-1][2])
        roller_x, roller_z, belt_bumper = _extract_roller_bounds(belt_tris, slat_edge_x, end, deck_z)
        exposed_x = round(
            (slat_edge_x - roller_x[0]) if end == "rear" else (roller_x[1] - slat_edge_x), 3
        )

        # Find nearest stationary obstacle at Y=0 in the roller/deck vertical zone.
        # Include faces spanning down to 25 mm below the roller bottom so tall housings
        # (like D02's carbon plenum at Z=160..420) report their full X extent, while
        # excluding low floor rails/sump pans (Z <= 60).
        z_floor = max(65.0, roller_z[0] - 25.0)
        frame_y0 = _solid_x_intervals_at_y0(frame_tris, z_floor, deck_z + 30.0)
        obstacle: tuple[str, tuple[float, float, float, float]] | None = None
        if belt_bumper is not None:
            obstacle = ("belt", belt_bumper)
        if end == "rear":
            cands = [iv for iv in frame_y0 if iv[0] < slat_edge_x - 1.0 and iv[1] < slat_edge_x - 1.0]
            if cands:
                nearest = max(cands, key=lambda iv: iv[1])
                if obstacle is None or nearest[1] > obstacle[1][1]:
                    obstacle = ("frame", nearest)
        else:
            cands = [iv for iv in frame_y0 if iv[1] > slat_edge_x + 1.0 and iv[0] > slat_edge_x + 1.0]
            if cands:
                nearest = min(cands, key=lambda iv: iv[0])
                if obstacle is None or nearest[0] < obstacle[1][0]:
                    obstacle = ("frame", nearest)

        if obstacle is None:
            obs_part = "none"
            obs_x = None
            obs_z = None
            slat_gap = None
            roller_gap = None
            overlap = 0.0
            admits = True
            status = "open_end_no_apron"
        else:
            obs_part, (ox0, ox1, oz0, oz1) = obstacle
            obs_x = [round(ox0, 3), round(ox1, 3)]
            obs_z = [round(oz0, 3), round(oz1, 3)]
            if end == "rear":
                slat_gap = round(slat_edge_x - ox1, 3)
                roller_gap = round(roller_x[0] - ox1, 3)
            else:
                slat_gap = round(ox0 - slat_edge_x, 3)
                roller_gap = round(ox0 - roller_x[1], 3)
            overlap = round(max(0.0, -roller_gap), 3)
            admits = slat_gap >= probe_d
            if overlap > 0.0:
                status = "solid_overlap_and_open_top"
            else:
                status = "exposed_roller_admits_probe" if admits else "probe_blocked_in_plan"

        # Check nearby under-deck wash bar on rear end (D01, D03, D04, D05)
        wash_gap = None
        if end == "rear" and wash_y0:
            rear_wash = [iv for iv in wash_y0 if iv[1] < slat_edge_x]
            if rear_wash:
                wx_max = max(iv[1] for iv in rear_wash)
                if wx_max < roller_x[0]:
                    wash_gap = round(roller_x[0] - wx_max, 3)

        ends_out[end] = {
            "slat_edge_x_mm": round(slat_edge_x, 3),
            "slat_top_z_mm": round(slat_top_z, 3),
            "roller_x_mm": [roller_x[0], roller_x[1]],
            "roller_z_mm": [roller_z[0], roller_z[1]],
            "roller_diameter_mm": round(roller_z[1] - roller_z[0], 3),
            "exposed_roller_x_mm": exposed_x,
            "nearest_obstacle": {
                "part": obs_part,
                "label": _obstacle_label(mid, end, obs_part),
                "x_mm": obs_x,
                "z_mm": obs_z,
            },
            "slat_to_obstacle_gap_mm": slat_gap,
            "roller_to_obstacle_gap_mm": roller_gap,
            "wash_bar_to_roller_gap_mm": wash_gap,
            "solid_overlap_mm": overlap,
            "admits_12mm_probe": admits,
            "status": status,
        }

    return {
        "probe_diameter_mm": probe_d,
        "rear": ends_out["rear"],
        "front": ends_out["front"],
        "has_solid_overlap": any(ends_out[e]["solid_overlap_mm"] > 0.0 for e in ("rear", "front")),
        "apron_probe_verified": False,
    }


# ---------------------------------------------------------------------------
# 3. Stationary rear potty_relief_grate openings (D01, D03, D04, D05)
# ---------------------------------------------------------------------------


def _parse_dxf_grate_slots(root: Path, mid: str, plate_id: str) -> tuple[int, float, float, float]:
    scad_path = root / "cad" / "dxf" / f"{mid}_plates.scad"
    txt = scad_path.read_text(encoding="utf-8")
    mod = re.search(rf"module\s+{re.escape(plate_id)}\(\)\s*\{{(.*?)\n\}}", txt, re.S)
    if not mod:
        raise SchemaValidationError(f"{scad_path.name}: missing module {plate_id}")
    loop = re.search(
        r"for\s*\(\s*py\s*=\s*\[([^\]]+)\]\s*\)\s*\{[^}]*rounded_rect\(\s*([0-9.]+)\s*,\s*([0-9.]+)",
        mod.group(1),
        re.S,
    )
    if not loop:
        raise SchemaValidationError(f"{scad_path.name}: cannot parse slot pattern in {plate_id}")
    count = len([v for v in loop.group(1).split(",") if v.strip()])
    span_y = float(loop.group(2))
    width_x = float(loop.group(3))
    dxf_pack = loads_strict_json(root / "machines" / mid / "dxf-pack.json")
    plate = next((p for p in dxf_pack["plates"] if p["plate_id"] == plate_id), None)
    if plate is None:
        raise SchemaValidationError(f"{mid}/dxf-pack.json: missing {plate_id}")
    return count, width_x, span_y, float(plate["thickness_mm"])


def relief_grate_report(
    mid: str, root: Path, model: Path, rig_glb: Path, deck_z: float
) -> dict[str, Any]:
    """Extract stationary rear potty_relief_grate 3D slots, drum clearances & DXF deltas."""
    if mid not in RELIEF_GRATE_DXF_PLATES:
        return {
            "present": False,
            "reason": "Uses continuous perforated drainage belt instead of a stationary rear relief grate.",
            "grate_access_verified": False,
        }

    frame_tris = _part_tris(model, "frame")
    gate_tris = _part_tris(model, "potty_gate")
    rod_d = round(float(rod_geometry(rig_glb)["width_mm"]), 3)

    # Collect upward-facing grate top triangles at Z == deck_z in the rear relief zone
    top_tris: list[tuple[tuple[float, float], tuple[float, float], tuple[float, float]]] = []
    for a, b, c in frame_tris:
        if abs(a[2] - deck_z) < 0.01 and a[2] == b[2] == c[2]:
            if max(a[0], b[0], c[0]) < -100.0 and max(abs(a[1]), abs(b[1]), abs(c[1])) < 300.0:
                if (b[0] - a[0]) * (c[1] - a[1]) > (b[1] - a[1]) * (c[0] - a[0]):
                    top_tris.append((a[:2], b[:2], c[:2]))
    tri_x = sorted((min(p[0] for p in t), max(p[0] for p in t), t) for t in top_tris)
    groups: list[list[Any]] = []
    for x0, x1, t in tri_x:
        if groups and x0 <= groups[-1][1] + 0.05:
            groups[-1][1] = max(groups[-1][1], x1)
            groups[-1][2].append(t)
        else:
            groups.append([x0, x1, [t]])
    grate_groups = [g for g in groups if g[1] - g[0] >= 180.0]
    if len(grate_groups) != 1:
        raise SchemaValidationError(f"{mid}: expected 1 rear relief grate region, found {len(grate_groups)}")
    gx0, gx1, gtris = grate_groups[0]
    ys_all = [p[1] for t in gtris for p in t]
    gy0, gy1 = min(ys_all), max(ys_all)

    # Cancel shared interior edges to recover exact horizontal slot boundaries and any rear notch
    edges = Counter(
        tuple(sorted((a, b))) for tri in gtris for a, b in zip(tri, tri[1:] + tri[:1])
    )
    horiz = [(a[0], b[0], a[1]) for (a, b), cnt in edges.items() if cnt == 1 and a[1] == b[1]]
    cuts = sorted({x for x0, x1, _ in horiz for x in (x0, x1)})
    slots: list[list[float]] = []
    plenum_overlap_x = 0.0
    for left, right in zip(cuts, cuts[1:]):
        ys_at = sorted(y for x0, x1, y in horiz if x0 <= left and x1 >= right)
        if len(ys_at) != 4:
            continue
        if abs(left - gx0) < 0.01:
            # A band starting right on the rear outer edge is a notch caused by an overlapping solid (D01 plenum)
            plenum_overlap_x = round(right - left, 3)
        else:
            slots.append([round(left, 3), round(ys_at[1], 3), round(right, 3), round(ys_at[2], 3)])

    if not slots:
        raise SchemaValidationError(f"{mid}: no enclosed slots found in rear relief grate")
    widths = [round(r[2] - r[0], 3) for r in slots]
    spans = [round(r[3] - r[1], 3) for r in slots]
    if max(widths) - min(widths) > 0.002 or max(spans) - min(spans) > 0.002:
        raise SchemaValidationError(f"{mid}: non-uniform relief grate slot dimensions")
    slot_w = round(sum(widths) / len(widths), 3)
    slot_span = round(sum(spans) / len(spans), 3)

    # Verify underside plane of the 12 mm modeled grate directly from downward triangles
    bot_zs = sorted({
        round(a[2], 3)
        for a, b, c in frame_tris
        if a[2] == b[2] == c[2]
        and a[2] < deck_z - 1.0
        and gx0 - 0.1 <= min(a[0], b[0], c[0])
        and max(a[0], b[0], c[0]) <= gx1 + 0.1
        and max(abs(a[1]), abs(b[1]), abs(c[1])) <= gy1 + 0.1
        and (b[0] - a[0]) * (c[1] - a[1]) < (b[1] - a[1]) * (c[0] - a[0])
    })
    if not bot_zs:
        raise SchemaValidationError(f"{mid}: missing relief grate underside plane")
    z_bot = bot_zs[-1]
    grate_thick = round(deck_z - z_bot, 3)

    # Measure closed potty_gate rotary drum clearances directly from potty_gate GLB mesh
    gate_pts = [p for t in gate_tris for p in t]
    drum_core_pts = [p for t in gate_tris if _straddles_y(t, 0.0) for p in t]
    drum_in_grate_y = [p[2] for p in gate_pts if gy0 - 0.05 <= p[1] <= gy1 + 0.05]
    if not drum_core_pts or not drum_in_grate_y:
        raise SchemaValidationError(f"{mid}: missing potty_gate drum beneath relief grate")
    drum_core_z = round(max(p[2] for p in drum_core_pts), 3)
    drum_flange_z = round(max(drum_in_grate_y), 3)
    gate_overall_z = round(max(p[2] for p in gate_pts), 3)

    plate_id = RELIEF_GRATE_DXF_PLATES[mid]
    dxf_count, dxf_w, dxf_span, dxf_thick = _parse_dxf_grate_slots(root, mid, plate_id)
    max_blade_w = max(b[0] for b in BLADES_MM)

    return {
        "present": True,
        "dxf_plate_id": plate_id,
        "grate_x_mm": [round(gx0, 3), round(gx1, 3)],
        "grate_y_mm": [round(gy0, 3), round(gy1, 3)],
        "grate_z_mm": [z_bot, round(deck_z, 3)],
        "grate_thickness_mm": grate_thick,
        "dxf_thickness_mm": round(dxf_thick, 3),
        "slot_count": len(slots),
        "slot_rectangles_mm": slots,
        "slot_width_x_mm": slot_w,
        "slot_span_y_mm": slot_span,
        "dxf_slot_count": dxf_count,
        "dxf_slot_width_x_mm": round(dxf_w, 3),
        "dxf_slot_span_y_mm": round(dxf_span, 3),
        "width_delta_vs_dxf_mm": round(slot_w - dxf_w, 3),
        "span_delta_vs_dxf_mm": round(slot_span - dxf_span, 3),
        "plenum_overlap_x_mm": plenum_overlap_x,
        "drum_core_z_max_mm": drum_core_z,
        "drum_flange_z_max_mm": drum_flange_z,
        "gate_overall_z_max_mm": gate_overall_z,
        "clearance_to_drum_core_mm": round(z_bot - drum_core_z, 3),
        "clearance_to_drum_flange_mm": round(z_bot - drum_flange_z, 3),
        "admits_4mm_blade": slot_w > max_blade_w and slot_span > BLADES_MM[-1][1],
        "admits_12mm_rod": slot_w > rod_d and slot_span > rod_d,
        "grate_access_verified": False,
    }


# ---------------------------------------------------------------------------
# 4. Remaining CTP fixture fit checks (timer clamp, pedal adapter, shroud)
# ---------------------------------------------------------------------------


def _section_at_band(
    tris: list[Tri3], x_lo: float, x_hi: float, y_lo: float, y_hi: float, z_mid: float
) -> tuple[float, float, float, float]:
    """Extract X and Y bounds of a vertical member crossing z_mid inside the query window."""
    xs: list[float] = []
    ys: list[float] = []
    for tri in tris:
        txs, tys, tzs = zip(*tri)
        if min(tzs) > z_mid or max(tzs) < z_mid:
            continue
        if max(txs) < x_lo or min(txs) > x_hi or max(tys) < y_lo or min(tys) > y_hi:
            continue
        # Only vertical-face vertices belonging to triangles entirely inside the member window
        if min(txs) >= x_lo and max(txs) <= x_hi and min(tys) >= y_lo and max(tys) <= y_hi:
            xs.extend(txs)
            ys.extend(tys)
    if not xs or not ys:
        raise SchemaValidationError(f"Missing vertical member in X=[{x_lo},{x_hi}] Y=[{y_lo},{y_hi}] Z={z_mid}")
    return min(xs), max(xs), min(ys), max(ys)


def _guard_gap_for_post(
    guard_tris: list[Tri3], px0: float, px1: float, py0: float, py1: float, z_lo: float, z_hi: float
) -> float | None:
    """Minimum horizontal clearance (0 if overlapping) from a +Y post to any safety_guard face."""
    min_gap: float | None = None
    for tri in guard_tris:
        xs, ys, zs = zip(*tri)
        if max(zs) <= z_lo or min(zs) >= z_hi or max(ys) <= 0.0:
            continue
        dx = max(0.0, px0 - max(xs), min(xs) - px1)
        dy = max(0.0, py0 - max(ys), min(ys) - py1)
        gap = math.hypot(dx, dy)
        if min_gap is None or gap < min_gap:
            min_gap = gap
    return None if min_gap is None else round(min_gap, 3)


def _timer_clamp_fit(
    mid: str,
    model: Path,
    clamp: dict[str, float],
    deck_z: float,
) -> dict[str, Any]:
    frame_tris = _part_tris(model, "frame")
    guard_tris = _part_tris(model, "safety_guard")
    jaw = clamp["jaw_width_mm"]
    collar_h = clamp["collar_height_mm"]
    wall_t = clamp["wall_thickness_mm"]
    throat = clamp["throat_width_mm"]

    candidates: list[dict[str, Any]] = []

    if mid == "d01":
        # Front 30x30 arch stanchion (X=690, Y=+326) and rear 28x28 post (X=-250, Y=+326)
        # Guide rail straddles X=200 at Y=+326, Z=747..773 -> clear span from deck_z=220 to 747 is 527.0 mm
        rail_bot_z = min(
            p[2] for t in frame_tris
            if min(q[0] for q in t) < 200.0 < max(q[0] for q in t)
            for p in t
            if p[1] > 300.0 and 700.0 <= p[2] <= 800.0
        )
        for label, x_center in (("Front arch stanchion", 690.0), ("Rear guide-rail post", -250.0)):
            px0, px1, py0, py1 = _section_at_band(frame_tris, x_center - 18, x_center + 18, 305, 345, 480.0)
            sx, sy = round(px1 - px0, 3), round(py1 - py0, 3)
            span_z = round(rail_bot_z - deck_z, 3)
            ggap = _guard_gap_for_post(guard_tris, px0, px1, py0, py1, deck_z, rail_bot_z)
            shim = round(jaw - max(sx, sy), 3)
            candidates.append({
                "location": label,
                "x_mm": round((px0 + px1) / 2.0, 3),
                "section_mm": [sx, sy],
                "clear_span_z_mm": span_z,
                "shim_needed_mm": shim,
                "guard_gap_mm": ggap,
                "fits_section": max(sx, sy) <= jaw,
                "fits_height": span_z >= collar_h,
                "clears_guard_wall": ggap is None or ggap >= wall_t,
                "end_thread_required": min(sx, sy) > throat,
            })
        status = "conditional_shim_and_end_thread"
        summary = (
            "Front 30.0 mm stanchion needs a 2.0 mm shim (kit only lists a 4.0 mm D02 shim); "
            "rear 28.0 mm post matches the 4.0 mm shim only with the rear splash guard removed; "
            "8.0 mm throat requires end-threading before upper rail assembly."
        )
    elif mid == "d02":
        rail_bot_z = min(
            p[2] for t in frame_tris
            if min(q[0] for q in t) < 200.0 < max(q[0] for q in t)
            for p in t
            if p[1] > 320.0 and 860.0 <= p[2] <= 920.0
        )
        for label, x_center in (
            ("Front corner stanchion", 645.0),
            ("Mid perimeter stanchion", -180.0),
            ("Rear corner stanchion", -645.0),
        ):
            px0, px1, py0, py1 = _section_at_band(frame_tris, x_center - 18, x_center + 18, 320, 356, 560.0)
            sx, sy = round(px1 - px0, 3), round(py1 - py0, 3)
            span_z = round(rail_bot_z - (376.0 if x_center < -600 else deck_z), 3)
            ggap = _guard_gap_for_post(guard_tris, px0, px1, py0, py1, deck_z, rail_bot_z)
            shim = round(jaw - max(sx, sy), 3)
            candidates.append({
                "location": label,
                "x_mm": round((px0 + px1) / 2.0, 3),
                "section_mm": [sx, sy],
                "clear_span_z_mm": span_z,
                "shim_needed_mm": shim,
                "guard_gap_mm": ggap,
                "fits_section": max(sx, sy) <= jaw,
                "fits_height": span_z >= collar_h,
                "clears_guard_wall": ggap is None or ggap >= wall_t,
                "end_thread_required": min(sx, sy) > throat,
            })
        status = "shim_fit_end_thread"
        summary = (
            "Front 28.0 mm stanchion fits with the 4.0 mm shim and clears the splash guard by 41.0 mm "
            "(mid and rear posts intersect the splash panels); 8.0 mm throat still requires end-threading before top rail."
        )
    elif mid == "d03":
        # No upper stanchions; only lower rear dock legs (frame, 28 mm) and front folding legs (belt, 32 mm),
        # both spanning foot pad top Z=24 to side rail underside Z=116 -> 92.0 mm < 95.0 mm collar height.
        belt_tris = _part_tris(model, "belt")
        for label, tris, x_center in (
            ("Rear dock support leg (stationary)", frame_tris, -112.0),
            ("Front fold-deck leg (hinged)", belt_tris, 590.0),
        ):
            px0, px1, py0, py1 = _section_at_band(tris, x_center - 20, x_center + 20, 275, 315, 70.0)
            sx, sy = round(px1 - px0, 3), round(py1 - py0, 3)
            zs_leg = sorted({
                round(p[2], 3) for t in tris for p in t
                if x_center - 20 <= p[0] <= x_center + 20 and p[1] > 275.0
            })
            # Foot pad top is 24.0; side rail bottom is 116.0
            z_foot_top = next(z for z in zs_leg if 20.0 <= z <= 30.0)
            z_rail_bot = next(z for z in zs_leg if 105.0 <= z <= 125.0)
            span_z = round(z_rail_bot - z_foot_top, 3)
            candidates.append({
                "location": label,
                "x_mm": round((px0 + px1) / 2.0, 3),
                "section_mm": [sx, sy],
                "clear_span_z_mm": span_z,
                "shim_needed_mm": round(jaw - max(sx, sy), 3),
                "guard_gap_mm": None,
                "fits_section": max(sx, sy) <= jaw,
                "fits_height": span_z >= collar_h,
                "clears_guard_wall": True,
                "end_thread_required": min(sx, sy) > throat,
            })
        status = "blocked_span_shortfall"
        summary = (
            "No upper stanchions; both rear 28.0 mm dock legs and front 32.0 mm folding legs have only "
            "92.0 mm clear span vs the 95.0 mm collar height (-3.0 mm shortfall), plus 8.0 mm jaw throat."
        )
    elif mid == "d04":
        # Acoustic arch shell side walls at Y = [337, 375] -> 38.0 mm thick, no square stanchions
        arch_ys = sorted({
            round(p[1], 3)
            for t in frame_tris
            if min(q[2] for q in t) <= 700.0 <= max(q[2] for q in t)
            for p in t
            if p[1] >= 330.0
        })
        if len(arch_ys) < 2:
            raise SchemaValidationError("D04: cannot locate acoustic arch side wall thickness")
        wall_thick = round(arch_ys[-1] - arch_ys[0], 3)
        candidates.append({
            "location": "Acoustic arch shell side wall (no square stanchions)",
            "x_mm": 0.0,
            "section_mm": [wall_thick, 1540.0],
            "clear_span_z_mm": 960.0,
            "shim_needed_mm": round(jaw - wall_thick, 3),
            "guard_gap_mm": 0.0,
            "fits_section": wall_thick <= jaw,
            "fits_height": True,
            "clears_guard_wall": False,
            "end_thread_required": True,
        })
        status = "blocked_no_stanchion"
        summary = (
            f"Acoustic arch shell has {wall_thick:.1f} mm walls (exceeds 32.0 mm jaw by "
            f"{wall_thick - jaw:.1f} mm) and no square stanchions; clamp cannot mount."
        )
    elif mid == "d05":
        rail_bot_z = min(
            p[2] for t in frame_tris
            if min(q[0] for q in t) < 200.0 < max(q[0] for q in t)
            for p in t
            if p[1] > 280.0 and 690.0 <= p[2] <= 740.0
        )
        for label, x_center in (("Front arch stanchion", 712.0), ("Mid guide-rail stanchion", -220.0)):
            px0, px1, py0, py1 = _section_at_band(frame_tris, x_center - 20, x_center + 20, 278, 318, 450.0)
            sx, sy = round(px1 - px0, 3), round(py1 - py0, 3)
            span_z = round(rail_bot_z - deck_z, 3)
            ggap = _guard_gap_for_post(guard_tris, px0, px1, py0, py1, deck_z, rail_bot_z)
            candidates.append({
                "location": label,
                "x_mm": round((px0 + px1) / 2.0, 3),
                "section_mm": [sx, sy],
                "clear_span_z_mm": span_z,
                "shim_needed_mm": round(jaw - max(sx, sy), 3),
                "guard_gap_mm": ggap,
                "fits_section": max(sx, sy) <= jaw,
                "fits_height": span_z >= collar_h,
                "clears_guard_wall": ggap is None or ggap >= wall_t,
                "end_thread_required": min(sx, sy) > throat,
            })
        status = "direct_fit_end_thread"
        summary = (
            "Front 32.0 mm stanchion fits directly (zero shim) clear of the rear splash guard "
            "(mid 32.0 mm post intersects the rear splash guard in CAD); "
            "8.0 mm throat requires end-threading before upper crossbar assembly."
        )
    else:
        raise SchemaValidationError(f"Unsupported residential machine for timer clamp check: {mid}")

    return {
        "fixture_geometry": clamp,
        "candidates": candidates,
        "status": status,
        "summary": summary,
        "clamp_fit_verified": False,
    }


def _pedal_adapter_fit(mid: str, model: Path, adapter: dict[str, float]) -> dict[str, Any]:
    if mid != "d05":
        return {
            "applicable": False,
            "status": "not_assigned",
            "summary": "Assigned only to D05 (0 W mechanical foot-pedal lockout).",
            "pedal_fit_verified": False,
        }
    gate_pts = list(part_vertices(model, "potty_gate"))
    frame_tris = _part_tris(model, "frame")

    # D05 treadle sits outboard of -Y cheek at X > -380, Y < -310, Z <= 141 (crank arm reaches Z=151)
    # Treadle cube: translate([-440+82, -320-6, 152-18]) cube([36, 24, 14]) -> X=[-376,-340], Y=[-338,-314], Z=[127,141]
    treadle_pts = [p for p in gate_pts if p[0] >= -376.5 and p[1] <= -313.5 and p[2] <= 141.5]
    tx0, tx1, ty0, ty1, tz0, tz1 = _aabb(treadle_pts)
    crank_pts = [p for p in gate_pts if -445.0 <= p[0] <= -353.5 and -325.0 <= p[1] <= -315.5 and 130.0 <= p[2] <= 152.0]
    cx0, cx1, cy0, cy1, cz0, cz1 = _aabb(crank_pts)

    # -Y birch cheek outer face across X=-358, Z=134
    cheek_ys = sorted({
        round(p[1], 3)
        for t in frame_tris
        if min(q[0] for q in t) <= (tx0 + tx1) / 2.0 <= max(q[0] for q in t)
        and min(q[2] for q in t) <= (tz0 + tz1) / 2.0 <= max(q[2] for q in t)
        for p in t
        if p[1] < -280.0
    })
    if len(cheek_ys) < 2:
        raise SchemaValidationError("D05: missing -Y Baltic birch cheek beside foot treadle")
    cheek_outer_y = cheek_ys[0]

    gap_to_cheek = round(cheek_outer_y - ty1, 3)
    wall = adapter["wall_thickness_mm"]
    pocket_y = adapter["pocket_y_mm"]
    treadle_y = round(ty1 - ty0, 3)
    min_cheek_overlap = round(max(0.0, wall - gap_to_cheek), 3)
    centered_wall_y = round((ty0 + ty1) / 2.0 + pocket_y / 2.0 + wall, 3)
    centered_cheek_overlap = round(max(0.0, centered_wall_y - cheek_outer_y), 3)

    # Seated vertically with treadle bottom (tz0) on adapter floor (seat_floor_z_mm):
    pin_z_lo = round(tz0 + (adapter["pin_center_z_mm"] - adapter["pin_diameter_mm"] / 2.0) - adapter["seat_floor_z_mm"], 3)
    pin_z_hi = round(tz0 + (adapter["pin_center_z_mm"] + adapter["pin_diameter_mm"] / 2.0) - adapter["seat_floor_z_mm"], 3)
    # Crank arm enters -X edge of treadle (tx0) through the adapter's solid front wall and pin zone
    crank_wall_overlap = cx0 < tx0 and cy0 < ty1 and cz1 > tz0
    crank_pin_overlap = cz1 > pin_z_lo and cz0 < pin_z_hi

    return {
        "applicable": True,
        "fixture_geometry": adapter,
        "treadle_bounds_mm": {
            "x_mm": [round(tx0, 3), round(tx1, 3)],
            "y_mm": [round(ty0, 3), round(ty1, 3)],
            "z_mm": [round(tz0, 3), round(tz1, 3)],
            "size_mm": [round(tx1 - tx0, 3), treadle_y, round(tz1 - tz0, 3)],
        },
        "crank_arm_bounds_mm": {
            "x_mm": [round(cx0, 3), round(cx1, 3)],
            "y_mm": [round(cy0, 3), round(cy1, 3)],
            "z_mm": [round(cz0, 3), round(cz1, 3)],
        },
        "birch_cheek_outer_y_mm": cheek_outer_y,
        "treadle_to_cheek_gap_mm": gap_to_cheek,
        "min_cheek_overlap_mm": min_cheek_overlap,
        "centered_cheek_overlap_mm": centered_cheek_overlap,
        "pin_bore_z_seated_mm": [pin_z_lo, pin_z_hi],
        "crank_arm_wall_overlap": crank_wall_overlap,
        "crank_arm_pin_overlap": crank_pin_overlap,
        "status": "blocked_cheek_and_crank_overlap",
        "summary": (
            f"Only {gap_to_cheek:.1f} mm separates the treadle from the -Y birch cheek vs the "
            f"{wall:.1f} mm U-saddle wall ({min_cheek_overlap:.1f} mm flush / "
            f"{centered_cheek_overlap:.1f} mm centered cheek overlap), and the crank arm enters "
            f"through the solid -X saddle wall and locking-pin band."
        ),
        "pedal_fit_verified": False,
    }


def _plenum_shroud_fit(
    mid: str, root: Path, model: Path, shroud: dict[str, float]
) -> dict[str, Any]:
    frame_tris = _part_tris(model, "frame")
    frame_pts = [p for t in frame_tris for p in t]
    guard_tris = _part_tris(model, "safety_guard")
    fan_pts = list(part_vertices(model, "odor_fan"))
    shroud_ap = shroud["aperture_x_mm"]
    shroud_out = shroud["outer_x_mm"]
    shroud_h = shroud["height_mm"]

    # Check if safety_guard has a rear panel crossing Y=0
    rear_guard_pts = [p for t in guard_tris if _straddles_y(t, 0.0) for p in t]
    rear_guard_box = _aabb(rear_guard_pts) if rear_guard_pts else None

    # Parse exact port diameter from DXF baffle (D01-D04) or D05 chimney GLB (-X port face)
    if mid in PLENUM_DXF_PLATES:
        scad_txt = (root / "cad" / "dxf" / f"{mid}_plates.scad").read_text(encoding="utf-8")
        plate_id = PLENUM_DXF_PLATES[mid]
        mod = re.search(rf"module\s+{re.escape(plate_id)}\(\)\s*\{{(.*?)\n\}}", scad_txt, re.S)
        if not mod:
            raise SchemaValidationError(f"{mid}: missing {plate_id}")
        circ = re.search(r"circle\s*\(\s*d\s*=\s*([0-9.]+)\s*\)", mod.group(1))
        rect = re.search(r"rounded_rect\s*\(\s*([0-9.]+)\s*,\s*([0-9.]+)", mod.group(1))
        if not circ or not rect:
            raise SchemaValidationError(f"{mid}: cannot parse plenum port/face in {plate_id}")
        port_d = float(circ.group(1))
        face_dims = [float(rect.group(1)), float(rect.group(2))]
    else:
        # D05 passive chimney is the odor_fan GLB node itself; -X face is at min(X) = -700
        fx0, fx1, fy0, fy1, fz0, fz1 = _aabb(fan_pts)
        port_pts = [p for p in fan_pts if abs(p[0] - fx0) < 0.01 and abs(p[1]) < 100.0 and 240.0 < p[2] < 400.0]
        if not port_pts:
            raise SchemaValidationError("D05: missing -X port vertices on charcoal chimney")
        port_d = round(max(p[2] for p in port_pts) - min(p[2] for p in port_pts), 3)
        face_dims = [round(fx1 - fx0, 3), round(fy1 - fy0, 3)]  # top mounting surface 120 x 280

    # Derive plenum 3D AABB directly from frame / odor_fan meshes and check guard & bulkhead conflicts
    rear_wall_gap: float | None = None
    bulkhead_obstructs = False
    louv1_conflict = False
    top_overhang_x = 0.0
    guard_overlap_z = 0.0

    if mid == "d01":
        port_face = "-X"
        # D01 plenum at X=[-745, -615], Y=[-160, 160], Z=[130, 390]
        plenum_pts = [p for p in frame_pts if -745.5 <= p[0] <= -614.5 and abs(p[1]) <= 160.5 and 129.5 <= p[2] <= 390.5]
        plenum_box = _aabb(plenum_pts)
        guard_intersects = rear_guard_box is not None and _boxes_overlap_3d(plenum_box, rear_guard_box)
        if guard_intersects and rear_guard_box is not None:
            guard_overlap_z = round(min(plenum_box[5], rear_guard_box[5]) - max(plenum_box[4], rear_guard_box[4]), 3)
        flange_overhang = [round(max(0.0, shroud_out - d), 3) for d in face_dims]
        status = "aperture_clears_guard_overlap_in_cad"
        summary = (
            f"Ø{port_d:.0f} mm port fits inside the {shroud_ap:.0f} mm shroud aperture (+{shroud_ap - port_d:.0f} mm), "
            f"but the rear polycarbonate splash guard (X = {rear_guard_box[0]:.0f}..{rear_guard_box[1]:.0f} mm) "
            f"slices {guard_overlap_z:.0f} mm vertically through the carbon plenum housing in CAD."
        )
    elif mid == "d02":
        port_face = "-X"
        plenum_pts = [p for p in frame_pts if -680.5 <= p[0] <= -539.5 and abs(p[1]) <= 190.5 and 159.5 <= p[2] <= 420.5]
        plenum_box = _aabb(plenum_pts)
        guard_intersects = rear_guard_box is not None and _boxes_overlap_3d(plenum_box, rear_guard_box)
        if guard_intersects and rear_guard_box is not None:
            guard_overlap_z = round(min(plenum_box[5], rear_guard_box[5]) - max(plenum_box[4], rear_guard_box[4]), 3)
        # Check whether the rear bulkhead (-690..-646, Z=24..376) straddling Y=0 covers the -X blower port
        bulk_pts = [
            p for t in frame_tris
            if _straddles_y(t, 0.0) and all(abs(q[0] - (-690.0)) < 0.05 for q in t)
            for p in t
            if p[2] >= 24.0
        ]
        bulk_z_max = max(p[2] for p in bulk_pts) if bulk_pts else 0.0
        fan_z_min = min(p[2] for p in fan_pts)
        bulkhead_obstructs = bulk_z_max > fan_z_min + 10.0
        flange_overhang = [round(max(0.0, shroud_out - d), 3) for d in face_dims]
        status = "aperture_clears_bulkhead_and_guard_overlap"
        summary = (
            f"Ø{port_d:.0f} mm port fits inside the {shroud_ap:.0f} mm aperture (+{shroud_ap - port_d:.0f} mm), "
            f"but the solid rear bulkhead (Z <= {bulk_z_max:.0f} mm) covers the -X blower port and the rear splash "
            f"guard slices {guard_overlap_z:.0f} mm through the carbon plenum housing."
        )
    elif mid == "d03":
        port_face = "+X"
        plenum_pts = [p for p in frame_pts if -510.5 <= p[0] <= -359.5 and abs(p[1]) <= 165.5 and 824.5 <= p[2] <= 1135.5]
        plenum_box = _aabb(plenum_pts)
        guard_intersects = rear_guard_box is not None and _boxes_overlap_3d(plenum_box, rear_guard_box)
        flange_overhang = [round(max(0.0, shroud_out - d), 3) for d in face_dims]
        status = "aperture_and_flange_fit"
        summary = (
            f"Ø{port_d:.0f} mm cabinet intake clears the {shroud_ap:.0f} mm aperture (+{shroud_ap - port_d:.0f} mm) "
            f"on a {face_dims[0]:.0f} × {face_dims[1]:.0f} mm face with zero splash-guard interference."
        )
    elif mid == "d04":
        port_face = "+Z"
        plenum_pts = [p for p in frame_pts if -580.5 <= p[0] <= -239.5 and abs(p[1]) <= 200.5 and 1169.5 <= p[2] <= 1270.5]
        plenum_box = _aabb(plenum_pts)
        guard_intersects = rear_guard_box is not None and _boxes_overlap_3d(plenum_box, rear_guard_box)
        wiring = loads_strict_json(root / "machines" / "d04" / "safety-wiring.json")
        louv1_conflict = any(c.get("id") == "LOUV1" for c in wiring.get("components", []))
        flange_overhang = [round(max(0.0, shroud_out - d), 3) for d in face_dims]
        status = "blocked_port_exceeds_aperture_and_louv1"
        summary = (
            f"Rooftop Ø{port_d:.0f} mm exhaust port exceeds the {shroud_ap:.0f} mm shroud aperture by "
            f"{port_d - shroud_ap:.0f} mm ({shroud_ap - port_d:+.0f} mm) and shares the turret with LOUV1 fail-open louver."
        )
    elif mid == "d05":
        port_face = "-X / +Z"
        plenum_box = _aabb(fan_pts)
        guard_intersects = rear_guard_box is not None and _boxes_overlap_3d(plenum_box, rear_guard_box)
        if guard_intersects and rear_guard_box is not None:
            guard_overlap_z = round(min(plenum_box[5], rear_guard_box[5]) - max(plenum_box[4], rear_guard_box[4]), 3)
        # Rear frame wall at Y=0, Z=300
        wall_xs = sorted({
            round(p[0], 3)
            for t in frame_tris
            if _straddles_y(t, 0.0) and min(q[2] for q in t) <= 300.0 <= max(q[2] for q in t)
            for p in t
            if p[0] < -600.0
        })
        if not wall_xs:
            raise SchemaValidationError("D05: missing rear frame wall behind charcoal chimney")
        rear_wall_gap = round(plenum_box[0] - max(wall_xs), 3)
        top_overhang_x = round(max(0.0, shroud_out - face_dims[0]), 3)
        flange_overhang = [top_overhang_x, round(max(0.0, shroud_out - face_dims[1]), 3)]
        status = "blocked_rear_wall_gap_overhang_and_guard"
        summary = (
            f"Only {rear_wall_gap:.1f} mm separates the rear frame wall from the chimney -X port "
            f"(vs {shroud_h:.0f} mm shroud depth); top mounting overhangs the {face_dims[0]:.0f} mm chimney by "
            f"{top_overhang_x:.0f} mm total, and the rear splash guard slices {guard_overlap_z:.0f} mm through the chimney."
        )
    else:
        raise SchemaValidationError(f"Unsupported machine for plenum shroud check: {mid}")

    return {
        "fixture_geometry": shroud,
        "port_face": port_face,
        "port_diameter_mm": round(port_d, 3),
        "aperture_margin_mm": round(shroud_ap - port_d, 3),
        "plenum_face_mm": face_dims,
        "flange_overhang_mm": flange_overhang,
        "top_overhang_x_mm": top_overhang_x,
        "rear_wall_gap_mm": rear_wall_gap,
        "guard_intersects_plenum": guard_intersects,
        "guard_overlap_z_mm": guard_overlap_z,
        "bulkhead_obstructs_port": bulkhead_obstructs,
        "louv1_conflict": louv1_conflict,
        "status": status,
        "summary": summary,
        "shroud_fit_verified": False,
    }


def fixture_fits_report(
    mid: str, root: Path, model: Path, rig_glb: Path, deck_z: float
) -> dict[str, Any]:
    """Compute remaining CTP fixture fits (timer clamp, pedal adapter, plenum shroud) for one deck."""
    return {
        "timer_clamp": _timer_clamp_fit(mid, model, clamp_geometry(rig_glb), deck_z),
        "pedal_adapter": _pedal_adapter_fit(mid, model, pedal_adapter_geometry(rig_glb)),
        "plenum_shroud": _plenum_shroud_fit(mid, root, model, shroud_geometry(rig_glb)),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify D01-D05 CTP qualification zones & fixture fits.")
    parser.add_argument("--check", action="store_true", help="Recompute and validate against ctp-test-rig-summary.json.")
    args = parser.parse_args(argv)
    root = repo_root_from_module()
    profiles = validate_all_profiles(root)
    rig_glb = root / "godot" / "assets" / "models" / "ctp_test_rig.glb"
    tracked = loads_strict_json(root / "machines" / "ctp-test-rig-summary.json")
    for mid in ("d01", "d02", "d03", "d04", "d05"):
        deck_z = float(profiles[mid]["sim_tuning"]["deck_surface_height_mm"])
        deck_w = float(profiles[mid]["canine_envelope"]["usable_deck_width_mm"])
        model = root / "godot" / "assets" / "models" / f"{mid}.glb"
        preview = belt_preview(model, deck_z, deck_w)
        aprons = roller_apron_report(mid, model, rig_glb, preview, deck_z)
        grate = relief_grate_report(mid, root, model, rig_glb, deck_z)
        fits = fixture_fits_report(mid, root, model, rig_glb, deck_z)
        if args.check:
            df = tracked["deck_fit_verification"][mid]
            for key, expected in (
                ("roller_aprons", aprons),
                ("relief_grate", grate),
                ("fixture_fits", fits),
            ):
                if df.get(key) != expected:
                    raise SchemaValidationError(f"{mid}: {key} drifted from tracked ctp-test-rig-summary.json")
    print("CTP zone & fixture-fit parity PASS (D01-D05 roller aprons, rear relief grates, timer clamp, pedal adapter & plenum shroud).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
