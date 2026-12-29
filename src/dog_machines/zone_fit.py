"""Read-only 3D CTP qualification zone & fixture-fit analysis across D01-D05.

Extracts every measurement directly from the tracked multi-part GLB meshes
(``godot/assets/models/d01..d05.glb`` and ``ctp_test_rig.glb``), compiled 2D DXF
plate contours (``fabrication/d01..d05/*.dxf`` via ``machines/d01..d05/dxf-pack.json``),
and validated manifests. No physical bench test or hardware measurement is inferred.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

from dog_machines.cradle_fit import part_vertices
from dog_machines.dxf_packs import extract_closed_loop_boxes, parse_dxf_geometry
from dog_machines.guard_check import rod_geometry
from dog_machines.ledger import (
    first_json_mismatch,
    loads_strict_json,
    repo_root_from_module,
)
from dog_machines.opening_fit import BLADES_MM
from dog_machines.schemas import (
    SchemaValidationError,
    require_finite_num,
)

Point3 = tuple[float, float, float]
Tri3 = tuple[Point3, Point3, Point3]
Point2 = tuple[float, float]
Seg2 = tuple[Point2, Point2]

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


@lru_cache(maxsize=64)
def _part_tris_cached(
    abs_path: str, dev: int, ino: int, mtime_ns: int, size: int, part: str
) -> tuple[Tri3, ...]:
    _ = (dev, ino, mtime_ns, size)
    verts = part_vertices(Path(abs_path), part)
    return tuple(zip(verts, verts, verts, strict=True))


def _file_cache_key(path: Path) -> tuple[str, int, int, int, int]:
    abs_path = os.path.abspath(path)
    st = os.stat(abs_path)
    return abs_path, st.st_dev, st.st_ino, st.st_mtime_ns, st.st_size


def _part_tris(path: Path, part: str) -> list[Tri3]:
    return list(_part_tris_cached(*_file_cache_key(path), part))


@lru_cache(maxsize=32)
def _dxf_loops_cached(
    abs_path: str, dev: int, ino: int, mtime_ns: int, size: int
) -> tuple[float, float, tuple[tuple[float, float], ...]]:
    _ = (dev, ino, mtime_ns, size)
    try:
        stats = parse_dxf_geometry(Path(abs_path))
        boxes = extract_closed_loop_boxes(stats)
    except ValueError as exc:
        raise SchemaValidationError(f"{Path(abs_path).name}: invalid compiled DXF ({exc})") from exc
    return round(stats.width_mm, 3), round(stats.height_mm, 3), boxes


@lru_cache(maxsize=16)
def _dxf_pack_plates_cached(
    abs_path: str, dev: int, ino: int, mtime_ns: int, size: int
) -> tuple[tuple[str, Any, Any], ...]:
    _ = (dev, ino, mtime_ns, size)
    pack = loads_strict_json(Path(abs_path))
    if not isinstance(pack, dict) or not isinstance(pack.get("plates"), list):
        raise SchemaValidationError(f"{abs_path}: dxf-pack.json must contain a plates list")
    rows: list[tuple[str, Any, Any]] = []
    for plate in pack["plates"]:
        if isinstance(plate, dict) and isinstance(plate.get("plate_id"), str):
            rows.append((plate["plate_id"], plate.get("dxf_path"), plate.get("thickness_mm")))
    return tuple(rows)


def _canonical_dxf_path(
    root: Path,
    mid: str,
    plate_id: str,
    raw_dxf_path: Any,
    *,
    root_resolved: Path | None = None,
) -> Path:
    expected_rel = f"fabrication/{mid}/{plate_id}.dxf"
    if not isinstance(raw_dxf_path, str) or raw_dxf_path != expected_rel:
        raise SchemaValidationError(
            f"{mid}/dxf-pack.json: plate {plate_id!r} dxf_path must be {expected_rel!r}, got {raw_dxf_path!r}"
        )
    root_res = root_resolved if root_resolved is not None else root.resolve()
    resolved = (root / raw_dxf_path).resolve()
    if not resolved.is_relative_to(root_res) or not resolved.is_file():
        raise SchemaValidationError(
            f"{mid}/dxf-pack.json: DXF path {raw_dxf_path!r} escapes repository root or is missing"
        )
    return resolved


def zone_fit_input_paths(
    root: Path,
    mid: str,
    *,
    root_resolved: Path | None = None,
) -> tuple[Path, ...]:
    """Return every tracked file read by zone_fit for machine ``mid`` (for cache invalidation)."""
    paths: list[Path] = [root / "godot" / "assets" / "models" / f"{mid}.glb"]
    if mid in RELIEF_GRATE_DXF_PLATES or mid in PLENUM_DXF_PLATES:
        pack_path = root / "machines" / mid / "dxf-pack.json"
        paths.append(pack_path)
        try:
            pack_key = _file_cache_key(pack_path)
        except FileNotFoundError:
            pack_key = None
        if pack_key is not None:
            root_res = root_resolved if root_resolved is not None else root.resolve()
            wanted = {
                pid
                for pid in (RELIEF_GRATE_DXF_PLATES.get(mid), PLENUM_DXF_PLATES.get(mid))
                if pid is not None
            }
            for pid, raw_dxf_path, _ in _dxf_pack_plates_cached(*pack_key):
                if pid in wanted:
                    paths.append(_canonical_dxf_path(root, mid, pid, raw_dxf_path, root_resolved=root_res))
    if mid == "d04":
        paths.append(root / "machines" / "d04" / "safety-wiring.json")
    return tuple(paths)


def _aabb(points: list[Point3]) -> tuple[float, float, float, float, float, float]:
    if not points:
        raise SchemaValidationError("Cannot compute AABB of empty point set")
    xs, ys, zs = zip(*points)
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def _straddles_y(tri: Tri3, y_plane: float = 0.0) -> bool:
    ys = (tri[0][1], tri[1][1], tri[2][1])
    return min(ys) < y_plane < max(ys) or (min(ys) <= y_plane <= max(ys) and min(ys) != max(ys))


def _slice_tris_y(tris: list[Tri3], y_plane: float = 0.0005) -> list[Seg2]:
    """Slice closed triangle meshes with plane Y = y_plane into exact 2D (X, Z) segments."""
    segs: list[Seg2] = []
    for tri in tris:
        pts: list[Point2] = []
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            if (a[1] < y_plane) != (b[1] < y_plane):
                t = (y_plane - a[1]) / (b[1] - a[1])
                pts.append((a[0] + t * (b[0] - a[0]), a[2] + t * (b[2] - a[2])))
        if len(pts) == 2 and (abs(pts[0][0] - pts[1][0]) > 1e-6 or abs(pts[0][1] - pts[1][1]) > 1e-6):
            segs.append((pts[0], pts[1]))
    return segs


def _point_to_seg_dist(px: float, pz: float, seg: Seg2) -> float:
    (x0, z0), (x1, z1) = seg
    dx, dz = x1 - x0, z1 - z0
    l2 = dx * dx + dz * dz
    if l2 <= 1e-12:
        return math.hypot(px - x0, pz - z0)
    t = max(0.0, min(1.0, ((px - x0) * dx + (pz - z0) * dz) / l2))
    return math.hypot(px - (x0 + t * dx), pz - (z0 + t * dz))


def _point_in_slice(px: float, pz: float, segs: list[Seg2]) -> bool:
    """Even-odd ray cast in +X against closed 2D cross-section boundary segments."""
    inside = False
    for (x0, z0), (x1, z1) in segs:
        if (z0 > pz) != (z1 > pz):
            x_int = x0 + (pz - z0) * (x1 - x0) / (z1 - z0)
            if x_int > px:
                inside = not inside
    return inside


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


@lru_cache(maxsize=16)
def _rod_geometry_cached(
    abs_path: str, dev: int, ino: int, mtime_ns: int, size: int
) -> tuple[tuple[str, Any], ...]:
    _ = (dev, ino, mtime_ns, size)
    return tuple(sorted(rod_geometry(Path(abs_path)).items()))


def _cached_rod_geometry(rig_glb: Path) -> dict[str, Any]:
    return dict(_rod_geometry_cached(*_file_cache_key(rig_glb)))


@lru_cache(maxsize=16)
def _clamp_geometry_cached(
    abs_path: str, dev: int, ino: int, mtime_ns: int, size: int
) -> tuple[tuple[str, float], ...]:
    _ = (dev, ino, mtime_ns, size)
    """Read sto_drop_timer_mount collar height, jaw width, wall thickness & throat from GLB."""
    pts = list(part_vertices(Path(abs_path), "sto_drop_timer_mount"))
    x0, _, y0, _, z0, z1 = _aabb(pts)
    z0_pts = [(round(p[0] - x0, 3), round(p[1] - y0, 3)) for p in pts if abs(p[2] - z0) < 0.01]
    if not z0_pts:
        raise SchemaValidationError("Missing sto_drop_timer_mount Z=0 footprint")
    mouth_x = min(p[0] for p in z0_pts)
    mouth_ys = sorted({p[1] for p in z0_pts if abs(p[0] - mouth_x) < 0.05})
    if len(mouth_ys) not in (4, 6):
        raise SchemaValidationError(f"Unexpected sto_drop_timer_mount mouth vertices: {mouth_ys}")
    height = round(z1 - z0, 3)
    outer = round(mouth_ys[-1] - mouth_ys[0], 3)
    wall = round(mouth_ys[1] - mouth_ys[0], 3)
    jaw_y = round(mouth_ys[-2] - mouth_ys[1], 3)
    throat = round((mouth_ys[3] - mouth_ys[2]) if len(mouth_ys) == 6 else (mouth_ys[2] - mouth_ys[1]), 3)
    # Extract inner pocket X extent along the inner -Y jaw face (unaffected by tray or timing fork)
    pocket_xs = sorted({p[0] for p in z0_pts if abs(p[1] - mouth_ys[1]) < 0.05 and p[0] <= mouth_x + outer})
    if len(pocket_xs) < 2:
        raise SchemaValidationError("Missing sto_drop_timer_mount inner jaw face")
    jaw_x = round(pocket_xs[-1] - pocket_xs[0], 3)
    if len(mouth_ys) == 4:
        # Verify open-throat side-entry mouth stays unobstructed across full collar height
        if any(
            mouth_x <= p[0] - x0 < pocket_xs[-1] - 0.5
            and mouth_ys[1] + 0.5 < p[1] - y0 < mouth_ys[2] - 0.5
            for p in pts
        ):
            raise SchemaValidationError("Solid obstructs sto_drop_timer_mount open throat")
    if jaw_x != jaw_y or wall <= 0 or throat <= 0 or height <= 0:
        raise SchemaValidationError(
            f"Inconsistent sto_drop_timer_mount jaw dimensions: jaw_x={jaw_x}, jaw_y={jaw_y}"
        )
    return (
        ("collar_height_mm", height),
        ("jaw_width_mm", jaw_x),
        ("outer_width_mm", outer),
        ("throat_width_mm", throat),
        ("wall_thickness_mm", wall),
    )


def clamp_geometry(rig_glb: Path) -> dict[str, float]:
    """Read sto_drop_timer_mount collar height, jaw width, wall thickness & throat from GLB."""
    return dict(_clamp_geometry_cached(*_file_cache_key(rig_glb)))


@lru_cache(maxsize=16)
def _pedal_adapter_geometry_cached(
    abs_path: str, dev: int, ino: int, mtime_ns: int, size: int
) -> tuple[tuple[str, float], ...]:
    _ = (dev, ino, mtime_ns, size)
    """Read pedal_abuse_load_adapter U-saddle pocket, wall thickness, front throat & pin height from GLB."""
    pts = list(part_vertices(Path(abs_path), "pedal_abuse_load_adapter"))
    x0, _, y0, y1, z0, z1 = _aabb(pts)
    saddle_w = round(y1 - y0, 3)
    # Saddle top is the highest horizontal plane strictly below the tall crane-scale clevis lug
    wall_zs = sorted({
        round(p[2] - z0, 3)
        for p in pts
        if p[0] - x0 <= 78.0 and (abs(p[1] - y0) < 0.05 or abs(p[1] - y1) < 0.05) and 30.0 < p[2] - z0 < (z1 - z0) - 5.0
    })
    if not wall_zs:
        raise SchemaValidationError("Missing pedal_abuse_load_adapter saddle top plane")
    saddle_h = wall_zs[-1]
    top_pts = [
        (round(p[0] - x0, 3), round(p[1] - y0, 3))
        for p in pts
        if abs((p[2] - z0) - saddle_h) < 0.05 and p[0] - x0 <= 84.5
    ]
    saddle_xs = sorted({p[0] for p in top_pts})
    saddle_ys = sorted({p[1] for p in top_pts})
    if len(saddle_xs) < 3 or len(saddle_ys) < 4:
        raise SchemaValidationError("Unexpected pedal_abuse_load_adapter U-saddle geometry")
    wall_y = round(saddle_ys[1] - saddle_ys[0], 3)
    pocket_y = round(saddle_w - 2.0 * wall_y, 3)
    saddle_len = round(saddle_xs[-1] - saddle_xs[0], 3)
    if len(saddle_xs) >= 4:
        # Legacy closed-front saddle
        front_wall_x = round(saddle_xs[1] - saddle_xs[0], 3)
        pocket_x = round(saddle_xs[2] - saddle_xs[1], 3)
    else:
        # Wave 19 open-front -X crank-arm U-cradle: saddle_xs = [0.0, pocket_back_x, saddle_len]
        front_wall_x = 0.0
        pocket_x = round(saddle_xs[1] - saddle_xs[0], 3)
        # Confirm open -X front face carries no solid wall above the treadle seat floor
        if any(
            abs(p[0] - x0) < 0.05
            and wall_y + 0.5 < p[1] - y0 < saddle_w - wall_y - 0.5
            and p[2] - z0 > 12.5
            for p in pts
        ):
            raise SchemaValidationError("Unexpected solid across open -X pedal adapter throat")
    # Locking pin bore runs through outer Y=0 face of the saddle
    pin_zs = sorted({
        round(p[2] - z0, 3)
        for p in pts
        if abs(p[1] - y0) < 0.05 and 25.0 <= p[2] - z0 <= saddle_h - 3.0
    })
    if len(pin_zs) < 2:
        raise SchemaValidationError("Missing locking-pin bore on pedal_abuse_load_adapter")
    pin_diam = round(max(pin_zs) - min(pin_zs), 3)
    pin_center_z = round((min(pin_zs) + max(pin_zs)) / 2.0, 3)
    # Pocket floor vertices lie at the corners of [front_wall_x, front_wall_x + pocket_x] x [wall_y, saddle_w - wall_y]
    floor_zs = sorted({
        round(p[2] - z0, 3)
        for p in pts
        if front_wall_x - 0.1 <= p[0] - x0 <= front_wall_x + pocket_x + 0.1
        and wall_y - 0.1 <= p[1] - y0 <= saddle_w - wall_y + 0.1
        and 1.0 < p[2] - z0 < 20.0
    })
    if not floor_zs:
        raise SchemaValidationError("Missing treadle seat floor in pedal_abuse_load_adapter")
    return (
        ("front_wall_x_mm", front_wall_x),
        ("pin_center_z_mm", pin_center_z),
        ("pin_diameter_mm", pin_diam),
        ("pocket_x_mm", pocket_x),
        ("pocket_y_mm", pocket_y),
        ("saddle_height_mm", saddle_h),
        ("saddle_length_mm", saddle_len),
        ("saddle_width_mm", saddle_w),
        ("seat_floor_z_mm", floor_zs[0]),
        ("wall_thickness_mm", wall_y),
    )


def pedal_adapter_geometry(rig_glb: Path) -> dict[str, float]:
    """Read pedal_abuse_load_adapter U-saddle pocket, wall thickness, front throat & pin height from GLB."""
    return dict(_pedal_adapter_geometry_cached(*_file_cache_key(rig_glb)))


@lru_cache(maxsize=16)
def _shroud_geometry_cached(
    abs_path: str, dev: int, ino: int, mtime_ns: int, size: int
) -> tuple[tuple[str, float], ...]:
    _ = (dev, ino, mtime_ns, size)
    """Read smoke_tracer_plenum_shroud flange outer size, clear aperture & height from GLB."""
    pts = list(part_vertices(Path(abs_path), "smoke_tracer_plenum_shroud"))
    x0, x1, y0, y1, z0, z1 = _aabb(pts)
    z0_xs = sorted({round(p[0], 3) for p in pts if abs(p[2] - z0) < 0.01})
    z0_ys = sorted({round(p[1], 3) for p in pts if abs(p[2] - z0) < 0.01})
    if len(z0_xs) != 4 or len(z0_ys) != 4:
        raise SchemaValidationError("Unexpected smoke_tracer_plenum_shroud base flange vertices")
    return (
        ("aperture_x_mm", round(z0_xs[2] - z0_xs[1], 3)),
        ("aperture_y_mm", round(z0_ys[2] - z0_ys[1], 3)),
        ("height_mm", round(z1 - z0, 3)),
        ("outer_x_mm", round(x1 - x0, 3)),
        ("outer_y_mm", round(y1 - y0, 3)),
    )


def shroud_geometry(rig_glb: Path) -> dict[str, float]:
    """Read smoke_tracer_plenum_shroud flange outer size, clear aperture & height from GLB."""
    return dict(_shroud_geometry_cached(*_file_cache_key(rig_glb)))


# ---------------------------------------------------------------------------
# 2. CTP-02 deck-end roller-apron Ø12 mm probe zones (D01-D05)
# ---------------------------------------------------------------------------


def _extract_roller_bounds(
    belt_segs: list[Seg2], slat_edge_x: float, slat_top_z: float, end: str, deck_z: float
) -> tuple[tuple[float, float], tuple[float, float], list[Seg2]]:
    """Find the roller X/Z bounds from Y=0 belt slice segments below deck_z - 6.5, plus any non-roller belt guard segments."""
    # Roller cylinder top is strictly deck_z - 7.0 mm (slat_t = 14 mm); filter to roller band first
    roller_z_cap = deck_z - 6.5
    band_segs: list[Seg2] = []
    for seg in belt_segs:
        (x0, z0), (x1, z1) = seg
        if max(z0, z1) > roller_z_cap:
            continue
        if end == "rear" and min(x0, x1) < slat_edge_x - 0.1:
            band_segs.append(seg)
        elif end == "front" and max(x0, x1) > slat_edge_x + 0.1:
            band_segs.append(seg)

    # Prefer multi-facet circular arc components (>= 12 connected facets <= 15 mm) so an overlapping
    # thin sheet-metal belt-mounted apron skirt (e.g. 3 mm bottom edge) cannot merge into the roller X interval.
    facet_segs = [s for s in band_segs if math.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1]) <= 15.0]
    arc_segs = [s for comp in _seg_components(facet_segs) if len(comp) >= 12 for s in comp]
    spans: list[tuple[float, float, float, float]] = [
        (min(x0, x1), max(x0, x1), min(z0, z1), max(z0, z1))
        for (x0, z0), (x1, z1) in (arc_segs or facet_segs or band_segs)
    ]
    groups = _merge_x_intervals(spans, tol=0.2)
    if not groups:
        raise SchemaValidationError(f"Missing {end} roller geometry past slat edge {slat_edge_x}")
    if end == "rear":
        roller = groups[-1]
        diam = round(roller[3] - roller[2], 3)
        rx = (round(roller[0], 3), round(roller[0] + diam, 3))
    else:
        roller = groups[0]
        diam = round(roller[3] - roller[2], 3)
        rx = (round(roller[1] - diam, 3), round(roller[1], 3))
    rz = (round(roller[2], 3), round(roller[3], 3))
    if not (50.0 <= diam <= 100.0 and rz[1] < deck_z):
        raise SchemaValidationError(f"Unexpected {end} roller diameter {diam} or top {rz[1]}")

    # Keep all belt-mounted guard contours intact (including any segment overlapping the roller interior);
    # exclude only the circular roller cylinder facets themselves so overlaps remain detectable.
    rcx = (rx[0] + rx[1]) * 0.5
    rcz = (rz[0] + rz[1]) * 0.5
    rad = diam * 0.5
    raw_guard_segs: list[Seg2] = []
    for seg in belt_segs:
        (x0, z0), (x1, z1) = seg
        # Exclude segments extending inboard into the walking slats
        if end == "rear" and max(x0, x1) > slat_edge_x + 0.5:
            continue
        if end == "front" and min(x0, x1) < slat_edge_x - 0.5:
            continue
        # Exclude vertical end faces of the outermost walking slat itself
        if end == "rear" and min(x0, x1) >= slat_edge_x - 0.1 and max(z0, z1) <= slat_top_z + 0.1:
            continue
        if end == "front" and max(x0, x1) <= slat_edge_x + 0.1 and max(z0, z1) <= slat_top_z + 0.1:
            continue
        d0 = abs(math.hypot(x0 - rcx, z0 - rcz) - rad)
        d1 = abs(math.hypot(x1 - rcx, z1 - rcz) - rad)
        if d0 <= 0.35 and d1 <= 0.35 and math.hypot(x1 - x0, z1 - z0) <= rad * 0.45:
            continue
        raw_guard_segs.append(seg)
    # Filter at the connected-component level so a skirt extending below rz[0] - 10 never loses its closing bottom edge.
    guard_segs: list[Seg2] = [
        seg
        for comp in _seg_components(raw_guard_segs)
        if any(max(s[0][1], s[1][1]) >= rz[0] - 10.0 for s in comp)
        for seg in comp
    ]
    return rx, rz, guard_segs


def _obstacle_label(mid: str, end: str, part: str) -> str:
    labels = {
        ("d01", "rear", "frame"): "Rear above-slat anti-pinch roller apron hood",
        ("d01", "front", "frame"): "Front above-slat anti-pinch roller apron hood",
        ("d02", "rear", "frame"): "Rear above-slat anti-pinch roller apron hood",
        ("d02", "front", "frame"): "Front above-slat anti-pinch roller apron hood",
        ("d03", "rear", "frame+belt"): "Fold-safe rear apron hood & stationary cowl",
        ("d03", "rear", "belt"): "Rear fold-deck anti-pinch apron hood",
        ("d03", "front", "belt"): "Front fold-deck bumper & sloped apron hood",
        ("d04", "rear", "frame"): "Rear above-slat anti-pinch roller apron hood",
        ("d04", "front", "frame"): "Front above-slat anti-pinch roller apron hood",
        ("d05", "rear", "frame"): "Rear above-slat anti-pinch roller apron hood",
        ("d05", "front", "frame"): "Front above-slat anti-pinch roller apron hood",
        ("d05", "front", "none"): "None (open deck end; no front apron)",
    }
    return labels.get((mid, end, part), f"{part} structure")


def _seg_to_seg_dist(a: Seg2, b: Seg2) -> float:
    return min(
        _point_to_seg_dist(a[0][0], a[0][1], b),
        _point_to_seg_dist(a[1][0], a[1][1], b),
        _point_to_seg_dist(b[0][0], b[0][1], a),
        _point_to_seg_dist(b[1][0], b[1][1], a),
    )


def _seg_components(segs: list[Seg2], weld_tol: float = 0.15) -> list[list[Seg2]]:
    """Group 2D segments into endpoint-connected components."""
    if not segs:
        return []
    n = len(segs)
    visited = [False] * n
    comps: list[list[Seg2]] = []
    for i in range(n):
        if visited[i]:
            continue
        comp: list[Seg2] = []
        stack = [i]
        visited[i] = True
        while stack:
            cur = stack.pop()
            comp.append(segs[cur])
            (ax0, az0), (ax1, az1) = segs[cur]
            for j in range(n):
                if visited[j]:
                    continue
                (bx0, bz0), (bx1, bz1) = segs[j]
                if (
                    math.hypot(ax0 - bx0, az0 - bz0) <= weld_tol
                    or math.hypot(ax0 - bx1, az0 - bz1) <= weld_tol
                    or math.hypot(ax1 - bx0, az1 - bz0) <= weld_tol
                    or math.hypot(ax1 - bx1, az1 - bz1) <= weld_tol
                ):
                    visited[j] = True
                    stack.append(j)
        comps.append(comp)
    return comps


def _max_component_seam_gap(segs: list[Seg2]) -> float:
    """Return the widest minimum-spanning-tree seam gap between disjoint 2D hood components (0.0 if single body)."""
    comps = _seg_components(segs)
    if len(comps) <= 1:
        return 0.0
    k = len(comps)
    # Prim's MST over component-to-component Euclidean distances
    in_tree = {0}
    max_edge = 0.0
    while len(in_tree) < k:
        best_d = float("inf")
        best_j = -1
        for i in in_tree:
            for j in range(k):
                if j in in_tree:
                    continue
                d = min(_seg_to_seg_dist(sa, sb) for sa in comps[i] for sb in comps[j])
                if d < best_d:
                    best_d = d
                    best_j = j
        in_tree.add(best_j)
        max_edge = max(max_edge, best_d)
    return round(max_edge, 3)


def _covered(comp: list[Seg2], hood: list[Seg2], end: str) -> bool:
    """True if the hood passes above and outboard of every point of comp, so nothing outside can reach it."""
    outward = -1.0 if end == "rear" else 1.0

    def _hit(px: float, pz: float) -> bool:
        above = outside = False
        for (x0, z0), (x1, z1) in hood:
            if min(x0, x1) <= px <= max(x0, x1) and x0 != x1:
                above |= z0 + (px - x0) * (z1 - z0) / (x1 - x0) > pz
            if min(z0, z1) <= pz <= max(z0, z1) and z0 != z1:
                outside |= (x0 + (pz - z0) * (x1 - x0) / (z1 - z0) - px) * outward > 0.0
        return above and outside

    return all(_hit(*point) for seg in comp for point in seg)


def _max_open_seam(segs: list[Seg2], end: str) -> float:
    """Widest seam between hood parts, ignoring parts that another part covers, such as a shaft inside a rolled hood."""
    comps = _seg_components(segs)
    exposed = [c for c in comps if not any(_covered(c, hood, end) for hood in comps if hood is not c)]
    return _max_component_seam_gap([seg for comp in exposed for seg in comp])


def _outer_skirt_bounds(
    segs: list[Seg2],
    roller_x: tuple[float, float],
    roller_z: tuple[float, float],
    end: str,
) -> tuple[bool, float | None]:
    """Check whether segs form a continuous vertical skirt across [rcz, roller_z[1]] outside the roller."""
    rcz = (roller_z[0] + roller_z[1]) * 0.5
    z_spans: list[tuple[float, float]] = []
    outer_xs: list[float] = []
    for (sx0, sz0), (sx1, sz1) in segs:
        on_outer = (
            (min(sx0, sx1) <= roller_x[0] + 0.5)
            if end == "rear"
            else (max(sx0, sx1) >= roller_x[1] - 0.5)
        )
        if on_outer and abs(sz1 - sz0) > 0.05:
            z_spans.append((min(sz0, sz1), max(sz0, sz1)))
            outer_xs.extend((sx0, sx1))
    merged: list[tuple[float, float]] = []
    for zl, zh in sorted(z_spans):
        if merged and zl <= merged[-1][1] + 0.1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], zh))
        else:
            merged.append((zl, zh))
    closed = any(zl <= rcz + 0.5 and zh >= roller_z[1] - 0.5 for zl, zh in merged)
    if not closed or not outer_xs:
        return False, None
    return True, (min(outer_xs) if end == "rear" else max(outer_xs))


def _merge_collinear_segments(segs: list[Seg2], tol: float = 1e-3) -> list[Seg2]:
    """Collapse triangulation-split collinear 2D segments into clean polygon boundary edges."""
    edges: set[Seg2] = set()
    for (x0, z0), (x1, z1) in segs:
        a = (round(x0, 3), round(z0, 3))
        b = (round(x1, 3), round(z1, 3))
        if a == b:
            continue
        edges.add((a, b) if a < b else (b, a))

    changed = True
    while changed:
        changed = False
        adj: dict[Point2, list[Point2]] = defaultdict(list)
        for a, b in edges:
            adj[a].append(b)
            adj[b].append(a)
        for v, nbrs in list(adj.items()):
            if len(nbrs) != 2:
                continue
            a, b = nbrs[0], nbrs[1]
            if a == b:
                continue
            e1 = (a, v) if a < v else (v, a)
            e2 = (b, v) if b < v else (v, b)
            if e1 not in edges or e2 not in edges:
                continue
            ux, uz = v[0] - a[0], v[1] - a[1]
            vx, vz = b[0] - v[0], b[1] - v[1]
            lu, lv = math.hypot(ux, uz), math.hypot(vx, vz)
            if lu <= 1e-6 or lv <= 1e-6:
                continue
            if abs(ux * vz - uz * vx) <= tol * lu * lv and (ux * vx + uz * vz) > 0.0:
                edges.remove(e1)
                edges.remove(e2)
                merged = (a, b) if a < b else (b, a)
                if merged[0] != merged[1]:
                    edges.add(merged)
                changed = True
                break
    return sorted(edges)


def _select_nearest_obstacle_segs(
    frame_segs: list[Seg2],
    belt_guard_segs: list[Seg2],
    slat_edge_x: float,
    slat_top_z: float,
    roller_x: tuple[float, float],
    roller_z: tuple[float, float],
    end: str,
) -> tuple[str, list[Seg2]]:
    """Collect 2D Y=0 cross-section segments of stationary and/or deck-mounted apron hoods enclosing the roller."""
    z_floor = max(30.0, roller_z[0] - 25.0)
    z_ceil = slat_top_z + 30.0
    # Primary local capture band (within 42 mm outside the bare roller) avoids distant grates/plenums;
    # falls back to 95 mm if no close apron exists.
    def _filter(segs: list[Seg2], outer_reach: float) -> list[Seg2]:
        if end == "rear":
            x_lo = roller_x[0] - outer_reach
            x_hi = slat_edge_x + 0.5
        else:
            x_lo = slat_edge_x - 0.5
            x_hi = roller_x[1] + outer_reach
        out: list[Seg2] = []
        for seg in segs:
            (x0, z0), (x1, z1) = seg
            if max(z0, z1) < z_floor or min(z0, z1) > z_ceil:
                continue
            if max(x0, x1) < x_lo or min(x0, x1) > x_hi:
                continue
            # Exclude segments extending inboard past the outermost slat edge (walking slats / under-slat rails)
            if end == "rear" and max(x0, x1) > slat_edge_x + 0.5:
                continue
            if end == "front" and min(x0, x1) < slat_edge_x - 0.5:
                continue
            out.append(seg)
        return out

    def _prune_behind_closed_skirt(segs: list[Seg2]) -> list[Seg2]:
        """Drop disconnected background structures (e.g. distant grates/plenums) strictly outside a closed apron skirt."""
        comps = _seg_components(segs)
        if len(comps) <= 1:
            return segs
        skirt_limit: float | None = None
        for comp in comps:
            closed, bound = _outer_skirt_bounds(comp, roller_x, roller_z, end)
            if closed and bound is not None:
                if skirt_limit is None or (end == "rear" and bound > skirt_limit) or (end == "front" and bound < skirt_limit):
                    skirt_limit = bound
        if skirt_limit is None:
            return segs
        kept: list[Seg2] = []
        for comp in comps:
            cxs = [p[0] for s in comp for p in s]
            if end == "rear" and max(cxs) < skirt_limit - 0.5:
                continue
            if end == "front" and min(cxs) > skirt_limit + 0.5:
                continue
            kept.extend(comp)
        return kept or segs

    def _whole_hoods(segs: list[Seg2], outer_reach: float) -> list[Seg2]:
        """Keep a deck-mounted hood in one piece, even where it reaches past the capture band."""
        near = {id(seg) for seg in _filter(segs, outer_reach)}
        return [seg for comp in _seg_components(segs) if any(id(s) in near for s in comp) for seg in comp]

    f_local = _prune_behind_closed_skirt(_filter(frame_segs, 42.0))
    b_local = _prune_behind_closed_skirt(_whole_hoods(belt_guard_segs, 42.0))
    if not f_local and not b_local:
        f_local = _prune_behind_closed_skirt(_filter(frame_segs, 95.0))
        b_local = _prune_behind_closed_skirt(_filter(belt_guard_segs, 95.0))
    if f_local and b_local:
        return "frame+belt", f_local + b_local
    if b_local:
        return "belt", b_local
    if f_local:
        return "frame", f_local
    return "none", []


def roller_apron_report(
    mid: str,
    model: Path,
    rig_glb: Path,
    preview: dict[str, Any],
    deck_z: float,
) -> dict[str, Any]:
    """Measure rear and front deck-end roller-apron clearances, moving-slat corner envelopes & Ø12 mm probe zones."""
    rod = _cached_rod_geometry(rig_glb)
    probe_d = round(float(rod["width_mm"]), 3)
    slats = preview["slats_x_min_max_z_mm"]
    slat_w = round(float(slats[0][1]) - float(slats[0][0]), 3)
    belt_tris = _part_tris(model, "belt")
    frame_tris = _part_tris(model, "frame")
    wash_tris = _part_tris(model, "wash_bar")
    belt_segs = _slice_tris_y(belt_tris)
    frame_segs = _slice_tris_y(frame_tris)
    wash_y0 = _solid_x_intervals_at_y0(wash_tris, 0.0, deck_z + 20.0)

    ends_out: dict[str, Any] = {}
    for end in ("rear", "front"):
        slat_edge_x = float(slats[0][0] if end == "rear" else slats[-1][1])
        slat_top_z = float(slats[0][2] if end == "rear" else slats[-1][2])
        roller_x, roller_z, belt_guard_segs = _extract_roller_bounds(
            belt_segs, slat_edge_x, slat_top_z, end, deck_z
        )
        diam = round(roller_z[1] - roller_z[0], 3)
        rcx = (roller_x[0] + roller_x[1]) * 0.5
        rcz = (roller_z[0] + roller_z[1]) * 0.5
        rad = diam * 0.5
        # Slat midplane rides on the roller cylinder (deck_z - roller_top = slat_t / 2 = 7.0 mm)
        slat_half_t = round(deck_z - roller_z[1], 3)
        slat_outer_r = round(rad + slat_half_t, 3)
        slat_corner_r = round(math.hypot(slat_outer_r, slat_w * 0.5), 3)
        exposed_x = round(
            (slat_edge_x - roller_x[0]) if end == "rear" else (roller_x[1] - slat_edge_x), 3
        )

        obs_part, obs_segs = _select_nearest_obstacle_segs(
            frame_segs, belt_guard_segs, slat_edge_x, slat_top_z, roller_x, roller_z, end
        )

        if not obs_segs:
            obs_x = None
            obs_z = None
            slat_gap = None
            top_open_2d = None
            roller_gap = None
            slat_outer_clr = None
            slat_corner_clr = None
            seam_gap = None
            overlap = 0.0
            outer_end_closed = False
            admits = True
            status = "open_end_no_apron"
            profile_segs: list[list[float]] = []
        else:
            ox_vals = [p[0] for s in obs_segs for p in s]
            oz_vals = [p[1] for s in obs_segs for p in s]
            obs_x = [round(min(ox_vals), 3), round(max(ox_vals), 3)]
            obs_z = [round(min(oz_vals), 3), round(max(oz_vals), 3)]

            # Exact signed clearance from roller circle (rcx, rcz, rad) to obstacle 2D slice.
            # Run even-odd point-in-slice on each participating part's COMPLETE unfiltered closed cross-section.
            full_slices: list[list[Seg2]] = []
            if "frame" in obs_part:
                full_slices.append(frame_segs)
            if "belt" in obs_part:
                full_slices.append(belt_guard_segs)
            min_center_dist = min(_point_to_seg_dist(rcx, rcz, seg) for seg in obs_segs)
            if any(_point_in_slice(rcx, rcz, slc) for slc in full_slices):
                signed_clr = -min_center_dist - rad
            else:
                signed_clr = min_center_dist - rad
            roller_gap = round(signed_clr, 3)
            slat_outer_clr = round(signed_clr - (slat_outer_r - rad), 3)
            slat_corner_clr = round(signed_clr - (slat_corner_r - rad), 3)
            overlap = round(max(0.0, -signed_clr), 3)

            # Exact 2D opening from outermost walking slat top corner (slat_edge_x, slat_top_z) to hood.
            # Check horizontal distance to any hood point in the upper cover zone [roller_z[1]-0.5, slat_top_z+20]:
            # if the hood overhangs directly above slat_edge_x (horiz <= 0.05 mm), the entry opening is the
            # vertical/2D clearance top_open_2d; otherwise report the horizontal slat-to-apron gap.
            top_open_2d = round(
                min(_point_to_seg_dist(slat_edge_x, slat_top_z, seg) for seg in obs_segs), 3
            )
            upper_pts_x = [
                p[0]
                for seg in obs_segs
                for p in seg
                if roller_z[1] - 0.5 <= p[1] <= slat_top_z + 20.0
            ]
            if upper_pts_x:
                horiz_gap = round(
                    (slat_edge_x - max(upper_pts_x)) if end == "rear" else (min(upper_pts_x) - slat_edge_x), 3
                )
            else:
                horiz_gap = round(
                    (slat_edge_x - obs_x[1]) if end == "rear" else (obs_x[0] - slat_edge_x), 3
                )
            slat_gap = top_open_2d if horiz_gap <= 0.05 else max(horiz_gap, top_open_2d)

            outer_end_closed, _ = _outer_skirt_bounds(obs_segs, roller_x, roller_z, end)
            seam_gap = _max_open_seam(obs_segs, end)

            admits = (
                (slat_gap >= probe_d)
                or (top_open_2d >= probe_d)
                or (seam_gap >= probe_d)
                or (not outer_end_closed)
            )
            if overlap > 0.0:
                status = "solid_overlap_and_open_top" if admits else "solid_overlap"
            elif slat_corner_clr < 0.0:
                status = "slat_wrap_interference"
            elif not admits:
                status = "covered_apron_blocks_probe"
            else:
                status = "exposed_roller_admits_probe"

            merged_profile = _merge_collinear_segments(obs_segs)
            profile_segs = [
                [round(s[0][0], 3), round(s[0][1], 3), round(s[1][0], 3), round(s[1][1], 3)]
                for s in merged_profile
            ]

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
            "roller_diameter_mm": diam,
            "slat_outer_radius_mm": slat_outer_r,
            "slat_corner_radius_mm": slat_corner_r,
            "exposed_roller_x_mm": exposed_x,
            "nearest_obstacle": {
                "part": obs_part,
                "label": _obstacle_label(mid, end, obs_part),
                "x_mm": obs_x,
                "z_mm": obs_z,
                "profile_segments_xz_mm": profile_segs,
            },
            "slat_to_obstacle_gap_mm": slat_gap,
            "top_opening_2d_mm": top_open_2d,
            "roller_to_obstacle_gap_mm": roller_gap,
            "slat_outer_clearance_mm": slat_outer_clr,
            "slat_corner_clearance_mm": slat_corner_clr,
            "max_hood_seam_gap_mm": seam_gap,
            "outer_end_closed": outer_end_closed,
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
        "has_slat_wrap_interference": any(
            ends_out[e]["slat_corner_clearance_mm"] is not None
            and ends_out[e]["slat_corner_clearance_mm"] < 0.0
            for e in ("rear", "front")
        ),
        "apron_probe_verified": False,
    }


# ---------------------------------------------------------------------------
# 3. Stationary rear potty_relief_grate openings (D01, D03, D04, D05)
# ---------------------------------------------------------------------------


def _parse_dxf_grate_slots(root: Path, mid: str, plate_id: str) -> tuple[int, float, float, float]:
    """Read relief-grate slot count, width, span, and thickness directly from the compiled DXF plate."""
    pack_path = root / "machines" / mid / "dxf-pack.json"
    plate_row = next(
        (row for row in _dxf_pack_plates_cached(*_file_cache_key(pack_path)) if row[0] == plate_id),
        None,
    )
    if plate_row is None:
        raise SchemaValidationError(f"{mid}/dxf-pack.json: missing {plate_id}")
    _, raw_dxf_path, raw_thickness = plate_row
    dxf_path = _canonical_dxf_path(root, mid, plate_id, raw_dxf_path)
    dxf_thick = require_finite_num(raw_thickness, f"{mid}/dxf-pack.json:{plate_id}.thickness_mm")
    if dxf_thick <= 0.0:
        raise SchemaValidationError(f"{mid}/dxf-pack.json:{plate_id}.thickness_mm must be > 0")
    outer_w, outer_h, loops = _dxf_loops_cached(*_file_cache_key(dxf_path))
    outer_removed = False
    slots: list[tuple[float, float]] = []
    for lw, lh in loops:
        if not outer_removed and abs(lw - outer_w) <= 0.1 and abs(lh - outer_h) <= 0.1:
            outer_removed = True
            continue
        if max(lw, lh) <= 12.0:
            continue
        slots.append((min(lw, lh), max(lw, lh)))
    if not outer_removed or not slots:
        raise SchemaValidationError(f"{dxf_path.name}: cannot extract relief-grate slots from compiled DXF")
    ws = [s[0] for s in slots]
    spans = [s[1] for s in slots]
    if max(ws) - min(ws) > 0.1 or max(spans) - min(spans) > 0.1:
        raise SchemaValidationError(f"{dxf_path.name}: non-uniform relief-grate slots in compiled DXF")
    return (
        len(slots),
        round(sum(ws) / len(ws), 3),
        round(sum(spans) / len(spans), 3),
        dxf_thick,
    )


def _parse_dxf_plenum_baffle(root: Path, mid: str, plate_id: str) -> tuple[float, list[float]]:
    """Read carbon-plenum baffle port diameter and outer face directly from the compiled DXF plate."""
    pack_path = root / "machines" / mid / "dxf-pack.json"
    plate_row = next(
        (row for row in _dxf_pack_plates_cached(*_file_cache_key(pack_path)) if row[0] == plate_id),
        None,
    )
    if plate_row is None:
        raise SchemaValidationError(f"{mid}/dxf-pack.json: missing {plate_id}")
    _, raw_dxf_path, _ = plate_row
    dxf_path = _canonical_dxf_path(root, mid, plate_id, raw_dxf_path)
    outer_w, outer_h, loops = _dxf_loops_cached(*_file_cache_key(dxf_path))
    outer_removed = False
    ports: list[float] = []
    for lw, lh in loops:
        if not outer_removed and abs(lw - outer_w) <= 0.1 and abs(lh - outer_h) <= 0.1:
            outer_removed = True
            continue
        if lw >= 50.0 and abs(lw - lh) <= 1.0:
            ports.append(round((lw + lh) * 0.5, 3))
    if not outer_removed or len(ports) != 1:
        raise SchemaValidationError(
            f"{dxf_path.name}: expected 1 circular plenum port in compiled DXF, found {ports}"
        )
    return ports[0], [outer_w, outer_h]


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
    rod_d = round(float(_cached_rod_geometry(rig_glb)["width_mm"]), 3)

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

    # Verify underside plane of the modeled grate directly from downward triangles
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
    width_delta = round(slot_w - dxf_w, 3)
    span_delta = round(slot_span - dxf_span, 3)
    thick_delta = round(grate_thick - dxf_thick, 3)
    dxf_match = (
        plenum_overlap_x == 0.0
        and len(slots) == dxf_count
        and abs(width_delta) < 1e-6
        and abs(span_delta) < 1e-6
        and abs(thick_delta) < 1e-6
    )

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
        "width_delta_vs_dxf_mm": width_delta,
        "span_delta_vs_dxf_mm": span_delta,
        "thickness_delta_vs_dxf_mm": thick_delta,
        "dxf_match": dxf_match,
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
        rail_zs = [
            p[2] for t in frame_tris
            if min(q[0] for q in t) < 200.0 < max(q[0] for q in t)
            for p in t
            if p[1] > 300.0 and 700.0 <= p[2] <= 800.0
        ]
        if not rail_zs:
            raise SchemaValidationError("D01: cannot locate upper side guide-rail underside Z")
        rail_bot_z = min(rail_zs)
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
    elif mid == "d02":
        rail_zs = [
            p[2] for t in frame_tris
            if min(q[0] for q in t) < 200.0 < max(q[0] for q in t)
            for p in t
            if p[1] > 320.0 and 860.0 <= p[2] <= 920.0
        ]
        if not rail_zs:
            raise SchemaValidationError("D02: cannot locate upper perimeter guide-rail underside Z")
        rail_bot_z = min(rail_zs)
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
    elif mid == "d03":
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
            z_foot_top = next((z for z in zs_leg if 20.0 <= z <= 30.0), None)
            z_rail_bot = next((z for z in zs_leg if 105.0 <= z <= 125.0), None)
            if z_foot_top is None or z_rail_bot is None:
                raise SchemaValidationError(f"D03: cannot locate leg clear Z span for {label}")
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
    elif mid == "d04":
        # Extract open front walk-in portal jamb wall directly from d04.glb (ahead of side viewing cutout)
        jamb_tris = [
            t for t in frame_tris
            if min(q[2] for q in t) <= 650.0 <= max(q[2] for q in t)
            and min(q[1] for q in t) >= 310.0
            and min(q[0] for q in t) >= 520.0
        ]
        jamb_ys = sorted({round(p[1], 3) for t in jamb_tris for p in t})
        jamb_xs = sorted({round(p[0], 3) for t in jamb_tris for p in t})
        if len(jamb_ys) < 2 or len(jamb_xs) < 2:
            raise SchemaValidationError("D04: cannot locate front walk-in portal jamb wall bounds")
        wall_thick = round(jamb_ys[-1] - jamb_ys[0], 3)
        jamb_x0 = jamb_xs[0]
        jamb_x1 = jamb_xs[-1]
        portal_zs = [
            p[2] for t in frame_tris
            if max(q[0] for q in t) >= jamb_x1 - 50.0 and _straddles_y(t, 0.0)
            for p in t
            if p[2] > 900.0
        ]
        if not portal_zs:
            raise SchemaValidationError("D04: cannot locate walk-in portal header Z height")
        portal_top_z = min(portal_zs)
        span_z = round(portal_top_z - deck_z, 3)
        # Measure clearance from seated C-clamp envelope on +X portal edge [jamb_x1 - outer_width, jamb_x1] to viewing pane
        clamp_x0 = round(jamb_x1 - clamp["outer_width_mm"], 3)
        ggap = _guard_gap_for_post(guard_tris, clamp_x0, jamb_x1, jamb_ys[0], jamb_ys[-1], deck_z, portal_top_z)
        candidates.append({
            "location": "Front walk-in portal arch jamb wall",
            "x_mm": round(jamb_x1, 3),
            "section_mm": [wall_thick, round(jamb_x1 - jamb_x0, 3)],
            "clear_span_z_mm": span_z,
            "shim_needed_mm": round(jaw - wall_thick, 3),
            "guard_gap_mm": ggap,
            "fits_section": wall_thick <= jaw,
            "fits_height": span_z >= collar_h,
            "clears_guard_wall": ggap is None or ggap >= wall_t,
            "end_thread_required": wall_thick > throat,
        })
    elif mid == "d05":
        rail_zs = [
            p[2] for t in frame_tris
            if min(q[0] for q in t) < 200.0 < max(q[0] for q in t)
            for p in t
            if p[1] > 280.0 and 690.0 <= p[2] <= 740.0
        ]
        if not rail_zs:
            raise SchemaValidationError("D05: cannot locate upper side guide-rail underside Z")
        rail_bot_z = min(rail_zs)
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
    else:
        raise SchemaValidationError(f"Unsupported residential machine for timer clamp check: {mid}")

    primary = candidates[0]
    if not primary["fits_height"]:
        status = "blocked_span_shortfall"
        summary = (
            f"{primary['location']} has {primary['clear_span_z_mm']:.1f} mm clear span vs "
            f"{collar_h:.1f} mm collar height ({primary['clear_span_z_mm'] - collar_h:+.1f} mm shortfall)."
        )
    elif not primary["fits_section"]:
        status = "blocked_no_stanchion"
        summary = (
            f"{primary['location']} ({primary['section_mm'][0]:.1f} mm) exceeds "
            f"{jaw:.1f} mm clamp jaw by {primary['section_mm'][0] - jaw:.1f} mm."
        )
    elif not primary["clears_guard_wall"]:
        status = "blocked_guard_interference"
        summary = (
            f"{primary['location']} leaves only {primary['guard_gap_mm']:.1f} mm to the guard wall "
            f"vs {wall_t:.1f} mm clamp wall thickness."
        )
    elif primary["end_thread_required"]:
        status = "fit_requires_end_thread"
        summary = (
            f"{primary['location']} ({primary['section_mm'][0]:.1f} mm) fits {jaw:.1f} mm jaw "
            f"but {throat:.1f} mm throat requires end-threading."
        )
    else:
        status = "side_entry_fit_with_shim"
        shim_txt = (
            f"{primary['shim_needed_mm']:.0f} mm EPDM pad + twin M5 side pinch screws"
            if mid == "d04"
            else f"{primary['shim_needed_mm']:.0f} mm snap shim + captive M5 bolt"
        )
        ggap_txt = (
            ""
            if primary["guard_gap_mm"] is None
            else f", clears splash guard by {primary['guard_gap_mm']:.0f} mm"
        )
        summary = (
            f"{primary['location']} ({primary['section_mm'][0]:.0f} mm, {primary['clear_span_z_mm']:.0f} mm span >= "
            f"{collar_h:.0f} mm) mounts laterally through the {throat:.0f} mm open C-jaw ({shim_txt}{ggap_txt}; zero end-threading)."
        )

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
    gate_pts = [p for t in _part_tris(model, "potty_gate") for p in t]
    frame_tris = _part_tris(model, "frame")

    # Locate -Y Baltic birch cheek outer face first, then extract outboard treadle and crank arm relative to it
    cheek_ys = sorted({
        round(p[1], 3)
        for t in frame_tris
        if min(q[0] for q in t) <= -358.0 <= max(q[0] for q in t)
        and min(q[2] for q in t) <= 134.0 <= max(q[2] for q in t)
        for p in t
        if p[1] < -280.0
    })
    if len(cheek_ys) < 2:
        raise SchemaValidationError("D05: missing -Y Baltic birch cheek beside foot treadle")
    cheek_outer_y = cheek_ys[0]

    treadle_pts = [p for p in gate_pts if p[0] >= -376.5 and p[1] <= cheek_outer_y - 1.0 and p[2] <= 141.5]
    tx0, tx1, ty0, ty1, tz0, tz1 = _aabb(treadle_pts)
    crank_pts = [
        p for p in gate_pts
        if -445.0 <= p[0] <= -353.5
        and ty1 - 12.5 <= p[1] <= ty1 - 3.5
        and 132.5 <= p[2] <= 151.5
    ]
    cx0, cx1, cy0, cy1, cz0, cz1 = _aabb(crank_pts)

    gap_to_cheek = round(cheek_outer_y - ty1, 3)
    wall = adapter["wall_thickness_mm"]
    pocket_x = adapter["pocket_x_mm"]
    pocket_y = adapter["pocket_y_mm"]
    treadle_x = round(tx1 - tx0, 3)
    treadle_y = round(ty1 - ty0, 3)
    min_cheek_overlap = round(max(0.0, wall - gap_to_cheek), 3)
    centered_wall_y = round((ty0 + ty1) / 2.0 + pocket_y / 2.0 + wall, 3)
    centered_cheek_overlap = round(max(0.0, centered_wall_y - cheek_outer_y), 3)

    pin_z_lo = round(tz0 + (adapter["pin_center_z_mm"] - adapter["pin_diameter_mm"] / 2.0) - adapter["seat_floor_z_mm"], 3)
    pin_z_hi = round(tz0 + (adapter["pin_center_z_mm"] + adapter["pin_diameter_mm"] / 2.0) - adapter["seat_floor_z_mm"], 3)
    crank_wall_overlap = adapter["front_wall_x_mm"] > 0.0 and cx0 < tx0 and cy0 < ty1 and cz1 > tz0
    crank_pin_overlap = cz1 > pin_z_lo and cz0 < pin_z_hi
    pocket_shortfall = treadle_x > pocket_x or treadle_y > pocket_y or tz1 > pin_z_lo

    if (
        min_cheek_overlap > 0.0
        or centered_cheek_overlap > 0.0
        or crank_wall_overlap
        or crank_pin_overlap
        or pocket_shortfall
    ):
        status = "blocked_cheek_and_crank_overlap"
        summary = (
            f"Treadle/crank conflict: {gap_to_cheek:.1f} mm cheek gap vs {wall:.1f} mm wall "
            f"({min_cheek_overlap:.1f} mm flush / {centered_cheek_overlap:.1f} mm centered overlap), "
            f"pocket {pocket_x:.1f}×{pocket_y:.1f} mm vs {treadle_x:.1f}×{treadle_y:.1f} mm treadle, "
            f"pin Z={pin_z_lo:.1f}..{pin_z_hi:.1f} mm."
        )
    else:
        status = "clear_fit"
        pin_clr = round(pin_z_lo - cz1, 3)
        centered_clr = round(cheek_outer_y - centered_wall_y, 3)
        summary = (
            f"Slim {adapter['saddle_width_mm']:.0f} mm open-front U-cradle ({wall:.0f} mm walls) clears the -Y birch cheek "
            f"by +{gap_to_cheek - wall:.1f} mm flush (+{centered_clr:.1f} mm centered on {gap_to_cheek:.1f} mm gap); open -X throat "
            f"and raised Ø{adapter['pin_diameter_mm']:.0f} mm pin clear the crank arm by +{pin_clr:.1f} mm."
        )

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
        "status": status,
        "summary": summary,
        "pedal_fit_verified": False,
    }


def _plenum_shroud_fit(
    mid: str, root: Path, model: Path, shroud: dict[str, float]
) -> dict[str, Any]:
    frame_tris = _part_tris(model, "frame")
    frame_pts = [p for t in frame_tris for p in t]
    guard_tris = _part_tris(model, "safety_guard")
    fan_pts = [p for t in _part_tris(model, "odor_fan") for p in t]
    shroud_ap = min(shroud["aperture_x_mm"], shroud["aperture_y_mm"])
    shroud_out_x = shroud["outer_x_mm"]
    shroud_out_y = shroud["outer_y_mm"]
    shroud_out = max(shroud_out_x, shroud_out_y)

    rear_guard_pts = [p for t in guard_tris if _straddles_y(t, 0.0) for p in t]
    rear_guard_box = _aabb(rear_guard_pts) if rear_guard_pts else None

    if mid in PLENUM_DXF_PLATES:
        port_d, face_dims = _parse_dxf_plenum_baffle(root, mid, PLENUM_DXF_PLATES[mid])
    else:
        # D05 passive chimney is the odor_fan GLB node itself; exterior -X face at min(X) = -740 (280 x 320 mm)
        fx0, _, fy0, fy1, _, _ = _aabb(fan_pts)
        port_pts = [p for p in fan_pts if abs(p[0] - fx0) < 0.01 and abs(p[1]) < 100.0 and 240.0 < p[2] < 400.0]
        if not port_pts:
            raise SchemaValidationError("D05: missing -X port vertices on charcoal chimney")
        port_d = round(max(p[2] for p in port_pts) - min(p[2] for p in port_pts), 3)
        # Main rectangular chimney housing height excludes the top 14 mm removable hatch lid
        body_z_vals = sorted({round(p[2], 3) for p in fan_pts if abs(p[0] - fx0) < 0.01})
        face_dims = [round(fy1 - fy0, 3), round(max(body_z_vals) - min(body_z_vals), 3)]

    rear_wall_gap: float | None = None
    bulkhead_obstructs = False
    louv1_conflict = False
    top_overhang_x = 0.0
    guard_overlap_z = 0.0

    if mid == "d01":
        port_face = "-X"
        plenum_pts = [p for p in frame_pts if -745.5 <= p[0] <= -622.5 and abs(p[1]) <= 160.5 and 129.5 <= p[2] <= 390.5]
        plenum_box = _aabb(plenum_pts)
        face_3d = [round(plenum_box[3] - plenum_box[2], 3), round(plenum_box[5] - plenum_box[4], 3)]
    elif mid == "d02":
        port_face = "-X"
        plenum_pts = [p for p in frame_pts if -680.5 <= p[0] <= -547.5 and abs(p[1]) <= 190.5 and 159.5 <= p[2] <= 420.5]
        plenum_box = _aabb(plenum_pts)
        face_3d = [round(plenum_box[3] - plenum_box[2], 3), round(plenum_box[5] - plenum_box[4], 3)]
        bulk_pts = [
            p for t in frame_tris
            if _straddles_y(t, 0.0) and all(abs(q[0] - (-690.0)) < 0.05 for q in t)
            for p in t
            if p[2] >= 24.0
        ]
        bulk_z_max = max(p[2] for p in bulk_pts) if bulk_pts else 0.0
        fan_z_min = min(p[2] for p in fan_pts)
        bulkhead_obstructs = bulk_z_max > fan_z_min + 10.0
    elif mid == "d03":
        port_face = "+X"
        plenum_pts = [p for p in frame_pts if -510.5 <= p[0] <= -359.5 and abs(p[1]) <= 165.5 and 824.5 <= p[2] <= 1135.5]
        plenum_box = _aabb(plenum_pts)
        face_3d = [round(plenum_box[3] - plenum_box[2], 3), round(plenum_box[5] - plenum_box[4], 3)]
    elif mid == "d04":
        port_face = "+Z"
        plenum_pts = [p for p in frame_pts if -580.5 <= p[0] <= -239.5 and abs(p[1]) <= 200.5 and 1169.5 <= p[2] <= 1270.5]
        plenum_box = _aabb(plenum_pts)
        face_3d = [round(plenum_box[3] - plenum_box[2], 3), round(plenum_box[1] - plenum_box[0], 3)]
        wiring = loads_strict_json(root / "machines" / "d04" / "safety-wiring.json")
        louv1_conflict = any(c.get("id") == "LOUV1" for c in wiring.get("components", []))
    elif mid == "d05":
        port_face = "-X"
        plenum_box = _aabb(fan_pts)
        face_3d = list(face_dims)
        # Check if any rear frame wall obstructs the -X chimney port at Y=0, Z in [275, 365]
        wall_xs = sorted({
            round(p[0], 3)
            for t in frame_tris
            if _straddles_y(t, 0.0)
            and max(q[2] for q in t) >= 275.0
            and min(q[2] for q in t) <= 365.0
            for p in t
            if p[0] <= plenum_box[0] + 1.0
        })
        if wall_xs:
            rear_wall_gap = round(plenum_box[0] - max(wall_xs), 3)
            bulkhead_obstructs = True
    else:
        raise SchemaValidationError(f"Unsupported machine for plenum shroud check: {mid}")

    # Cross-check 3D GLB plenum face against compiled DXF baffle dimensions for D01-D04
    if mid in PLENUM_DXF_PLATES and any(abs(a - b) > 1.0 for a, b in zip(face_3d, face_dims)):
        raise SchemaValidationError(
            f"{mid}: 3D plenum face {face_3d} disagrees with compiled DXF baffle face {face_dims}"
        )

    guard_intersects = rear_guard_box is not None and _boxes_overlap_3d(plenum_box, rear_guard_box)
    if guard_intersects and rear_guard_box is not None:
        guard_overlap_z = round(min(plenum_box[5], rear_guard_box[5]) - max(plenum_box[4], rear_guard_box[4]), 3)

    flange_overhang = [
        round(max(0.0, shroud_out_x - face_dims[0]), 3),
        round(max(0.0, shroud_out_y - face_dims[1]), 3),
    ]
    if mid == "d05":
        top_overhang_x = flange_overhang[0]

    port_exceeds = port_d > shroud_ap
    has_overhang = any(v > 0.0 for v in flange_overhang)

    if port_exceeds or has_overhang or bulkhead_obstructs or guard_intersects:
        if mid == "d04" and (port_exceeds or has_overhang):
            status = "blocked_port_exceeds_aperture_and_louv1"
        elif mid == "d05":
            status = "blocked_rear_wall_gap_overhang_and_guard"
        elif port_exceeds or has_overhang:
            status = "blocked_aperture_or_flange_overhang"
        elif bulkhead_obstructs:
            status = "aperture_clears_bulkhead_and_guard_overlap"
        else:
            status = "aperture_clears_guard_overlap_in_cad"
        reasons: list[str] = []
        if port_exceeds:
            reasons.append(f"Ø{port_d:.0f} mm port exceeds {shroud_ap:.0f} mm aperture ({shroud_ap - port_d:+.0f} mm)")
        if has_overhang:
            reasons.append(f"flange overhang {flange_overhang} mm on {face_dims[0]:.0f} × {face_dims[1]:.0f} mm face")
        if bulkhead_obstructs:
            reasons.append(
                f"rear frame wall obstructs port (gap={rear_wall_gap} mm)"
                if rear_wall_gap is not None
                else "rear bulkhead obstructs port"
            )
        if guard_intersects:
            reasons.append(f"splash guard overlaps plenum by {guard_overlap_z:.0f} mm")
        summary = "; ".join(reasons).capitalize() + "."
    elif mid == "d04" and louv1_conflict:
        status = "clear_fit_with_louv1_unpinned"
        summary = (
            f"Rooftop Ø{port_d:.0f} mm exhaust port clears the {shroud_ap:.0f} mm shroud aperture "
            f"(+{shroud_ap - port_d:.0f} mm) with zero flange overhang on the {face_dims[0]:.0f} × {face_dims[1]:.0f} mm "
            f"turret (unpin LOUV1 fail-open damper hinge pins for flush anemometer seating)."
        )
    elif mid == "d05":
        status = "clear_fit"
        summary = (
            f"Flush exterior -X chimney face ({face_dims[0]:.0f} × {face_dims[1]:.0f} mm, Ø{port_d:.0f} mm port) "
            f"clears the rear frame cutout with zero overhang on the {shroud_out:.0f} mm flange "
            f"(+{shroud_ap - port_d:.0f} mm aperture margin; zero splash-guard overlap; uses EPDM reducer collar)."
        )
    elif mid == "d02":
        status = "clear_fit"
        summary = (
            f"Ø{port_d:.0f} mm port clears the {shroud_ap:.0f} mm aperture (+{shroud_ap - port_d:.0f} mm) "
            f"through the open rear bulkhead window on the {face_dims[0]:.0f} × {face_dims[1]:.0f} mm face "
            f"with zero overhang and zero splash-guard overlap."
        )
    elif mid == "d03":
        status = "clear_fit"
        summary = (
            f"Ø{port_d:.0f} mm cabinet intake clears the {shroud_ap:.0f} mm aperture (+{shroud_ap - port_d:.0f} mm) "
            f"on the {face_dims[0]:.0f} × {face_dims[1]:.0f} mm face with zero overhang and zero splash-guard interference."
        )
    else:
        status = "clear_fit"
        summary = (
            f"Ø{port_d:.0f} mm port clears the {shroud_ap:.0f} mm shroud aperture (+{shroud_ap - port_d:.0f} mm) "
            f"on the {face_dims[0]:.0f} × {face_dims[1]:.0f} mm face with zero overhang and zero splash-guard overlap."
        )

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
    pedal = (
        _pedal_adapter_fit(mid, model, pedal_adapter_geometry(rig_glb))
        if mid == "d05"
        else _pedal_adapter_fit(mid, model, {})
    )
    return {
        "timer_clamp": _timer_clamp_fit(mid, model, clamp_geometry(rig_glb), deck_z),
        "pedal_adapter": pedal,
        "plenum_shroud": _plenum_shroud_fit(mid, root, model, shroud_geometry(rig_glb)),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify D01-D05 CTP qualification zones & fixture fits.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Recompute and verify against tracked machines/ctp-test-rig-summary.json (always enforced).",
    )
    parser.parse_args(argv)
    # Delegate to the canonical owner of machines/ctp-test-rig-summary.json to keep a single validation contract.
    from dog_machines.test_rig import validate_ctp_test_rig

    validate_ctp_test_rig(repo_root_from_module())
    print("CTP zone & fixture-fit parity PASS (D01-D05 roller aprons, rear relief grates, timer clamp, pedal adapter & plenum shroud).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
