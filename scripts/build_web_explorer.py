#!/usr/bin/env python3
"""Deterministic builder & asset stager for the static 3D Web Explorer.

Pure Python standard library (zero third-party dependencies).
Reads tracked repository data (`godot/data/catalog.json`,
`machines/d01..d06/{safety-wiring,bench-prototype-pack,sheet-nesting}.json`,
`renders/*.png`, and `docs/{schematics,dxf_previews,nesting,manuals}/*.svg`)
to emit `web/explorer-manifest.json` deterministically.

When `--stage-assets` is passed, copies the tracked GLB models, PNG renders,
and vector SVGs into gitignored `web/assets/` so `web/` is a 100% self-contained
offline static bundle ready for local HTTP preview or GitHub Pages deployment.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_MACHINE_IDS: tuple[str, ...] = ("d01", "d02", "d03", "d04", "d05", "d06")
BENCH_PACK_IDS: tuple[str, ...] = ("d01", "d02", "d03", "d04", "d05")

RENDER_METADATA: dict[str, dict[str, str]] = {
    "d01.png": {
        "title": "D01 Rear Potty-Dock Slat-Mill (OpenSCAD CAD)",
        "category": "cad",
        "machine_id": "d01",
        "caption": "Parametric OpenSCAD assembly of D01 (Tier A, 1520 × 700 × 960 mm, rear rotary seal + twist bagger).",
    },
    "d02.png": {
        "title": "D02 Under-Deck Washdown Belt — Home Flagship (OpenSCAD CAD)",
        "category": "cad",
        "machine_id": "d02",
        "caption": "Parametric OpenSCAD assembly of D02 (Tier A, 1380 × 720 × 920 mm, 0.00 kg overhead moving mass).",
    },
    "d03.png": {
        "title": "D03 Wall-Mount Fold-Away Station (OpenSCAD CAD)",
        "category": "cad",
        "machine_id": "d03",
        "caption": "Parametric OpenSCAD assembly of D03 (Tier A, 280 mm stowed cabinet depth, Small & Medium dogs).",
    },
    "d04.png": {
        "title": "D04 Enclosed Carbon-Pod Booth (OpenSCAD CAD)",
        "category": "cad",
        "machine_id": "d04",
        "caption": "Parametric OpenSCAD assembly of D04 (Tier B, 80 CFM HEPA + 2.5 kg carbon turret, 46 dBA lined).",
    },
    "d05.png": {
        "title": "D05 Zero-Electronics Passive Gravity-Slat Unit (OpenSCAD CAD)",
        "category": "cad",
        "machine_id": "d05",
        "caption": "Parametric OpenSCAD assembly of D05 (Tier A, 0 W Track 2 mechanical foot-pedal trapdoor).",
    },
    "d06.png": {
        "title": "D06 Commercial Multi-Dog Washdown Tunnel (OpenSCAD CAD)",
        "category": "cad",
        "machine_id": "d06",
        "caption": "Parametric OpenSCAD assembly of D06 (Tier C commercial benchmark, 940 mm width, 120 CFM).",
    },
    "ctp_test_rig.png": {
        "title": "CTP-01..06 Bench Qualification Test-Rig Kit (OpenSCAD CAD)",
        "category": "rig_hil",
        "machine_id": "ctp_test_rig",
        "caption": "Six zero-live-dog qualification fixtures including 67.5 kg ballast cradle and stepped paw-pinch gauge.",
    },
    "printable_stls_kit.png": {
        "title": "20-Part Desktop-FDM Printable STL Platter (OpenSCAD CAD)",
        "category": "cad",
        "machine_id": "printable_kit",
        "caption": "20 single-body Z = 0 desktop-FDM prototype parts across D01–D05 within 250 × 210 × 210 mm.",
    },
    "godot_showroom.png": {
        "title": "Godot 4.7.2 Interactive 6-Machine Showroom",
        "category": "godot_sim",
        "machine_id": "all",
        "caption": "Side-by-side comparison of all six OpenSCAD assemblies loaded at runtime via GLTFDocument.",
    },
    "godot_d02_walk.png": {
        "title": "D02 Articulated 4-Leg Canine Walk & Live Sparklines",
        "category": "godot_sim",
        "machine_id": "d02",
        "caption": "Interactive walk-cycle simulation with rolling 30 s odor ppm and electrical power telemetry.",
    },
    "godot_d02_inspector.png": {
        "title": "D02 Clickable Subassembly BOM & STO Inspector",
        "category": "godot_sim",
        "machine_id": "d02",
        "caption": "Cyan-highlighted subassembly showing reconciled Sub-BOM mass, DXF plates, and STO chain.",
    },
    "godot_d02_exploded.png": {
        "title": "D02 Exploded View, X-Ray Cutaway & Rinse Spray",
        "category": "godot_sim",
        "machine_id": "d02",
        "caption": "Exploded CAD inspection with translucent frame cutaway and under-deck washdown visualization.",
    },
    "godot_d03_folded.png": {
        "title": "D03 Wall-Mount Folded (+88°) & STOW1 Hardware-STO Lockout",
        "category": "godot_sim",
        "machine_id": "d03",
        "caption": "Hinged 726 mm walking deck folded upright with kinematic STRUT1 dampers and 0 W actuator lockout.",
    },
    "godot_d03_large_warning.png": {
        "title": "D03 Large-Dog Out-of-Envelope Alert & Odor Fault Mode",
        "category": "godot_sim",
        "machine_id": "d03",
        "caption": "Explicit clearance overflow boundary alert when selecting Large (~38 kg) on compact D03.",
    },
    "godot_d01_build_guide.png": {
        "title": "D01 Progressive Build Guide (Stage 3/7)",
        "category": "build_guide",
        "machine_id": "d01",
        "caption": "Interactive multi-stage assembly guide with torque callouts and translucent upcoming parts.",
    },
    "godot_d02_build_guide.png": {
        "title": "D02 Progressive Build Guide (Stage 3/8)",
        "category": "build_guide",
        "machine_id": "d02",
        "caption": "Under-deck washdown belt assembly stage with auto-X-ray chassis and FJ-D02 torque schedule.",
    },
    "godot_d03_build_guide.png": {
        "title": "D03 Progressive Build Guide (Stage 2/7)",
        "category": "build_guide",
        "machine_id": "d03",
        "caption": "16 in stud French-cleat wall cabinet mounting and hinged deck assembly walkthrough.",
    },
    "godot_d04_build_guide.png": {
        "title": "D04 Progressive Build Guide (Stage 5/7 HEPA + Carbon Turret)",
        "category": "build_guide",
        "machine_id": "d04",
        "caption": "Enclosed carbon-pod rooftop HEPA + 2.5 kg carbon turret assembly stage.",
    },
    "godot_ctp_test_rig.png": {
        "title": "CTP-01..06 Bench Test Rig Seated on D02 Deck",
        "category": "rig_hil",
        "machine_id": "ctp_test_rig",
        "caption": "420 × 360 mm 4-paw ballast cradle seated on D02 with five companion test fixtures staged.",
    },
    "godot_hil_console.png": {
        "title": "Godot Safety HIL Waveform Console (HIL-10 Live Fold)",
        "category": "rig_hil",
        "machine_id": "d03",
        "caption": "Multi-channel 1 ms safety fault-injection oscilloscope synchronized with 3D kinematics.",
    },
    "godot_d04_hil_louver.png": {
        "title": "D04 HIL-16 Power-Loss Rooftop LOUV1 Fail-Open Damper (+85°)",
        "category": "rig_hil",
        "machine_id": "d04",
        "caption": "Simulated AC & 80 CFM turret loss triggering spring-driven LOUV1 damper opening in 0.201 s.",
    },
    "godot_printable_kit.png": {
        "title": "20-Part Desktop-FDM Printable Kit in 250 × 210 × 210 mm Envelope",
        "category": "godot_sim",
        "machine_id": "printable_kit",
        "caption": "Color-coded 4 × 5 PBR platter verifying every printable prototype fits standard desktop FDM.",
    },
}


def _load_json(path: Path) -> Any:
    def _reject_const(val: str) -> Any:
        raise ValueError(f"Non-standard JSON constant {val!r} in {path}")

    return json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_const)


def _check_rel_exists(root: Path, rel: str) -> str:
    p = root / rel
    if not p.is_file() or p.stat().st_size == 0:
        raise FileNotFoundError(f"Required tracked source asset missing or empty: {rel}")
    return rel


def build_manifest(root: Path = ROOT) -> tuple[dict[str, Any], list[tuple[Path, str]]]:
    """Build deterministic explorer manifest and (source_path, web_rel_path) copy list."""
    catalog = _load_json(root / "godot" / "data" / "catalog.json")
    status_boundary = catalog["status_boundary"]
    copy_pairs: list[tuple[Path, str]] = []
    seen_targets: set[str] = set()

    def _register(src_rel: str, web_rel: str) -> str:
        _check_rel_exists(root, src_rel)
        if web_rel not in seen_targets:
            seen_targets.add(web_rel)
            copy_pairs.append((root / src_rel, web_rel))
        return web_rel

    machines_out: list[dict[str, Any]] = []
    for m in catalog["machines"]:
        mid = m["machine_id"]
        if mid not in EXPECTED_MACHINE_IDS:
            raise ValueError(f"Unexpected machine_id in catalog.json: {mid!r}")

        sw = _load_json(root / "machines" / mid / "safety-wiring.json")
        bp_path = root / "machines" / mid / "bench-prototype-pack.json"
        bp = _load_json(bp_path) if bp_path.is_file() else None
        sn_path = root / "machines" / mid / "sheet-nesting.json"
        sn = _load_json(sn_path) if sn_path.is_file() else None

        glb_web = _register(f"godot/assets/models/{mid}.glb", f"assets/models/{mid}.glb")
        render_web = _register(f"renders/{mid}.png", f"assets/renders/{mid}.png")
        schematic_web = _register(
            f"docs/schematics/{mid}_safety_schematic.svg",
            f"assets/schematics/{mid}_safety_schematic.svg",
        )

        dxf_svg_web = None
        nesting_svg_web = None
        harness_svg_web = None
        hil_svg_web = None

        if mid in BENCH_PACK_IDS:
            dxf_svg_web = _register(
                f"docs/dxf_previews/{mid}_plates_sheet.svg",
                f"assets/dxf_previews/{mid}_plates_sheet.svg",
            )
            nesting_svg_web = _register(
                f"docs/nesting/{mid}_stock_nesting.svg",
                f"assets/nesting/{mid}_stock_nesting.svg",
            )
            if mid == "d05":
                harness_svg_web = _register(
                    "docs/manuals/d05_linkage_diagram.svg",
                    "assets/manuals/d05_linkage_diagram.svg",
                )
            else:
                harness_svg_web = _register(
                    f"docs/manuals/{mid}_harness_diagram.svg",
                    f"assets/manuals/{mid}_harness_diagram.svg",
                )
                hil_svg_web = _register(
                    f"docs/manuals/{mid}_hil_timing_diagram.svg",
                    f"assets/manuals/{mid}_hil_timing_diagram.svg",
                )

        # Compact bench-pack summary directly from bench-prototype-pack.json + sheet-nesting.json
        bench_pack_out = None
        if bp is not None:
            bench_pack_out = {
                "cad_revision": bp.get("cad_revision", "rev_c"),
                "track_role": bp.get("track_role", ""),
                "hardware_status": bp.get("hardware_status", "unmeasured"),
                "reconciled_summary": bp.get("reconciled_summary", {}),
                "tolerance_stackups": bp.get("tolerance_stackups", []),
                "fastener_joints": bp.get("fastener_joints", []),
                "dxf_svg": dxf_svg_web,
                "nesting_svg": nesting_svg_web,
                "harness_svg": harness_svg_web,
                "hil_svg": hil_svg_web,
                "sheet_nesting": (
                    {
                        "total_sheet_count": sn.get("total_sheet_count"),
                        "total_part_instances": sn.get("total_part_instances"),
                        "overall_bbox_utilization_pct": sn.get("overall_bbox_utilization_pct"),
                        "hardware_status": sn.get("hardware_status", "unmeasured"),
                        "sheets": [
                            {
                                "sheet_id": sh.get("sheet_id"),
                                "material": sh.get("material"),
                                "thickness_mm": sh.get("thickness_mm"),
                                "stock_size_mm": sh.get("stock_size_mm"),
                                "process": sh.get("process"),
                                "part_count": sh.get("part_count") or len(sh.get("placements", [])),
                                "bbox_utilization_pct": sh.get("bbox_utilization_pct"),
                            }
                            for sh in sn.get("sheets", [])
                        ],
                    }
                    if sn is not None
                    else None
                ),
            }

        safety_out = {
            "architecture_class": sw.get("architecture_class", ""),
            "hardware_status": sw.get("hardware_status", "unmeasured"),
            "schematic_svg": schematic_web,
            "power_domains": sw.get("power_domains", []),
            "components": sw.get("components", []),
            "single_fault_fmea": sw.get("single_fault_fmea", []),
            "ctp_traceability": sw.get("ctp_traceability", []),
        }

        machines_out.append(
            {
                "machine_id": mid,
                "code": m["code"],
                "display_name": m["display_name"],
                "short_name": m["short_name"],
                "summary": m["summary"],
                "home_fit_tier": m["home_fit_tier"],
                "track": m["track"],
                "tier_flags": m.get("tier_flags", []),
                "doorway_pass": m["doorway_pass"],
                "doorway_min_mm": m["doorway_min_mm"],
                "deployed_footprint_mm": m["deployed_footprint_mm"],
                "deployed_area_m2": m["deployed_area_m2"],
                "estimated_mass_kg": m["estimated_mass_kg"],
                "overhead_moving_mass_kg": m["overhead_moving_mass_kg"],
                "estimated_noise_dba": m["estimated_noise_dba"],
                "electronics_required": m["electronics_required"],
                "power_class": m["power_class"],
                "odor_control_tier": m["odor_control_tier"],
                "negative_pressure_fan_cfm": m["negative_pressure_fan_cfm"],
                "carbon_bed_mass_kg": m["carbon_bed_mass_kg"],
                "waste_mechanism": m["waste_mechanism"],
                "walking_mode": m["walking_mode"],
                "max_belt_speed_mps": m["max_belt_speed_mps"],
                "canine_envelope": m["canine_envelope"],
                "dog_fit": m["dog_fit"],
                "supported_dog_sizes": m["supported_dog_sizes"],
                "safety_features": m["safety_features"],
                "sim_tuning": m.get("sim_tuning", {}),
                "power_profile_w": m.get("power_profile_w", {}),
                "part_inspector": m.get("part_inspector", {}),
                "build_guide": m.get("build_guide"),
                "assets": {
                    "glb": glb_web,
                    "render_png": render_web,
                    "schematic_svg": schematic_web,
                    "dxf_svg": dxf_svg_web,
                    "nesting_svg": nesting_svg_web,
                    "harness_svg": harness_svg_web,
                    "hil_svg": hil_svg_web,
                },
                "safety": safety_out,
                "bench_pack": bench_pack_out,
            }
        )

    # Register CTP test rig & Printable kit 3D GLBs and renders
    ctp_glb_web = _register("godot/assets/models/ctp_test_rig.glb", "assets/models/ctp_test_rig.glb")
    ctp_render_web = _register("renders/ctp_test_rig.png", "assets/renders/ctp_test_rig.png")
    kit_glb_web = _register(
        "godot/assets/models/printable_stls_kit.glb",
        "assets/models/printable_stls_kit.glb",
    )
    kit_render_web = _register("renders/printable_stls_kit.png", "assets/renders/printable_stls_kit.png")

    ctp_rig = dict(catalog["ctp_test_rig"])
    ctp_rig["assets"] = {"glb": ctp_glb_web, "render_png": ctp_render_web}

    printable_kit = dict(catalog["printable_kit"])
    printable_kit["assets"] = {"glb": kit_glb_web, "render_png": kit_render_web}

    # Register all 22 renders in deterministic sorted order
    render_files = sorted(p.name for p in (root / "renders").glob("*.png"))
    gallery_renders: list[dict[str, str]] = []
    for fname in render_files:
        web_rel = _register(f"renders/{fname}", f"assets/renders/{fname}")
        meta = RENDER_METADATA.get(
            fname,
            {
                "title": fname.replace("_", " ").replace(".png", "").title(),
                "category": "godot_sim" if fname.startswith("godot_") else "cad",
                "machine_id": "all",
                "caption": f"Tracked repository engineering render ({fname}).",
            },
        )
        gallery_renders.append(
            {
                "filename": fname,
                "path": web_rel,
                "title": meta["title"],
                "category": meta["category"],
                "machine_id": meta["machine_id"],
                "caption": meta["caption"],
            }
        )

    manifest: dict[str, Any] = {
        "schema": "dog-walk-potty-machines/web-explorer-manifest/1",
        "schema_version": 1,
        "status_boundary": status_boundary,
        "hardware_status": "unmeasured",
        "machine_count": len(machines_out),
        "bench_pack_machine_ids": list(BENCH_PACK_IDS),
        "render_count": len(gallery_renders),
        "dog_envelopes": catalog["dog_envelopes"],
        "machines": machines_out,
        "ctp_test_rig": ctp_rig,
        "printable_kit": printable_kit,
        "safety_hil": catalog["safety_hil"],
        "renders": gallery_renders,
    }
    return manifest, copy_pairs


def render_manifest_json(manifest: dict[str, Any]) -> str:
    return json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def stage_assets(web_dir: Path, copy_pairs: list[tuple[Path, str]]) -> int:
    assets_root = web_dir / "assets"
    if assets_root.exists():
        shutil.rmtree(assets_root)
    count = 0
    for src, web_rel in copy_pairs:
        dst = web_dir / web_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        count += 1
    return count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build & stage static 3D web explorer manifest and assets.")
    parser.add_argument("--web-dir", type=Path, default=ROOT / "web", help="Target web directory (default: web/)")
    parser.add_argument("--check", action="store_true", help="Verify web/explorer-manifest.json is byte-identical.")
    parser.add_argument(
        "--stage-assets",
        action="store_true",
        help="Copy tracked GLBs, PNG renders, and SVGs into web/assets/ for local preview or Pages deploy.",
    )
    args = parser.parse_args(argv)

    manifest, copy_pairs = build_manifest(ROOT)
    rendered = render_manifest_json(manifest)
    manifest_path = args.web_dir / "explorer-manifest.json"

    if args.check:
        if not manifest_path.is_file():
            print(f"[build_web_explorer] FAIL: missing {manifest_path}", file=sys.stderr)
            return 1
        existing = manifest_path.read_text(encoding="utf-8")
        if existing != rendered:
            print(
                f"[build_web_explorer] FAIL: {manifest_path} is out of date; "
                "run `python3 scripts/build_web_explorer.py` to regenerate.",
                file=sys.stderr,
            )
            return 1
        print(f"[build_web_explorer] OK: {manifest_path.name} is byte-identical ({len(rendered)} bytes)")
    else:
        args.web_dir.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(rendered, encoding="utf-8")
        print(
            f"[build_web_explorer] WROTE {manifest_path} "
            f"(machines={manifest['machine_count']}, renders={manifest['render_count']}, "
            f"hil={manifest['safety_hil']['scenario_count']}, printables={manifest['printable_kit']['part_count']})"
        )

    if args.stage_assets:
        staged = stage_assets(args.web_dir, copy_pairs)
        print(f"[build_web_explorer] STAGED {staged} tracked assets into {args.web_dir / 'assets'}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
