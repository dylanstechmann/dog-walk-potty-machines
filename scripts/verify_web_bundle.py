#!/usr/bin/env python3
"""Zero-dependency offline bundle & GitHub Pages workflow integrity verifier.

Checks:
1. Required tracked web explorer files exist (`web/index.html`,
   `web/explorer-manifest.json`, `web/.nojekyll`, and vendored
   `web/vendor/{model-viewer.min.js,LICENSE-model-viewer,source.json}`).
2. `web/index.html` contains zero external CDN/network URLs in `<script>`,
   `<link>`, `<img>`, or CSS `url()`/`@import`, zero host-path leaks, and every
   static local relative asset reference resolves inside `web/`.
3. `web/explorer-manifest.json` passes strict JSON parsing, honest
   `status_boundary` (`simulation_only: true`, `physical_operation_authorized:
   false`, `manufacturing_release: false`, `human_review_required: true`,
   `veterinary_or_animal_tested: false`), zero host-path leaks, `hardware_status:
   "unmeasured"`, 6 machines (`d01`–`d06`), 5 residential bench packs
   (`d01`–`d05`), 6 safety schematics, 17/17 simulated HIL scenarios, 6 CTP
   fixtures/protocols, 20 desktop-FDM printable parts, and 22 renders.
4. When `--strict-assets` is passed (after `build_web_explorer.py --stage-assets`
   and in `.github/workflows/pages-web-explorer.yml` prior to Pages upload),
   every relative asset path referenced in `web/explorer-manifest.json` MUST
   exist as a non-empty file inside `web/` with zero path-traversal escape.
5. Every `uses:` action in `.github/workflows/pages-web-explorer.yml` and
   `.github/workflows/cad-and-godot-ci.yml` is pinned to a 40-char commit SHA.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

EXPECTED_MACHINE_IDS: tuple[str, ...] = ("d01", "d02", "d03", "d04", "d05", "d06")
EXPECTED_BENCH_PACK_IDS: tuple[str, ...] = ("d01", "d02", "d03", "d04", "d05")
EXPECTED_STATUS_BOUNDARY: dict[str, bool] = {
    "simulation_only": True,
    "physical_operation_authorized": False,
    "manufacturing_release": False,
    "human_review_required": True,
    "veterinary_or_animal_tested": False,
}

EXTERNAL_URL_ATTR_RE = re.compile(
    r"""<(?:script|link|img|iframe|model-viewer)[^>]+(?:src|href)\s*=\s*["'](https?://|//)([^"']+)["']""",
    re.IGNORECASE,
)
CSS_EXTERNAL_URL_RE = re.compile(
    r"""(?:url\(\s*["']?|@import\s+["']?)(https?://|//)""",
    re.IGNORECASE,
)
LOCAL_ASSET_ATTR_RE = re.compile(
    r"""<(?:script|link|img)[^>]+(?:src|href)\s*=\s*["']([^"']+)["']""",
    re.IGNORECASE,
)
HOST_PATH_RE = re.compile(
    r"""(?:/workspace/|/home/[A-Za-z0-9_.-]+/|[A-Za-z]:\\Users\\|/Users/[A-Za-z0-9_.-]+/)"""
)
SAFE_REL_ASSET_RE = re.compile(r"^[A-Za-z0-9_./-]+$")
USES_ACTION_RE = re.compile(r"""^\s*(?:-\s*)?uses:\s*([^\s#]+)""", re.MULTILINE)
SHA_PIN_RE = re.compile(r"""^[^@]+@[0-9a-f]{40}$""")


def _loads_strict_json(raw: str, *, source: str) -> Any:
    def _reject(val: str) -> Any:
        raise ValueError(f"{source}: forbidden non-finite JSON constant {val!r}")

    return json.loads(raw, parse_constant=_reject)


def _check_no_host_paths(obj: Any, *, source: str) -> None:
    text = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
    hit = HOST_PATH_RE.search(text)
    if hit:
        raise ValueError(f"{source}: leaked host path fragment {hit.group(0)!r}")


def _verify_nested_honesty(obj: Any, *, path: str = "$") -> None:
    if isinstance(obj, dict):
        if "status_boundary" in obj:
            sb = obj["status_boundary"]
            if sb != EXPECTED_STATUS_BOUNDARY:
                raise ValueError(f"{path}.status_boundary mismatch: {sb!r}")
        if "hardware_status" in obj and obj["hardware_status"] != "unmeasured":
            raise ValueError(f"{path}.hardware_status must be 'unmeasured', got {obj['hardware_status']!r}")
        for k, v in obj.items():
            _verify_nested_honesty(v, path=f"{path}.{k}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _verify_nested_honesty(item, path=f"{path}[{idx}]")


def _collect_manifest_asset_paths(manifest: dict[str, Any]) -> list[str]:
    paths: list[str] = []

    def _add(val: Any) -> None:
        if isinstance(val, str) and val.strip():
            paths.append(val.strip())

    for m in manifest.get("machines", []):
        assets = m.get("assets") or {}
        for v in assets.values():
            _add(v)
        safety = m.get("safety") or {}
        _add(safety.get("schematic_svg"))
        bp = m.get("bench_pack")
        if isinstance(bp, dict):
            for k in ("dxf_svg", "nesting_svg", "harness_svg", "hil_svg"):
                _add(bp.get(k))

    for key in ("ctp_test_rig", "printable_kit"):
        assets = (manifest.get(key) or {}).get("assets") or {}
        for v in assets.values():
            _add(v)

    for r in manifest.get("renders", []):
        _add(r.get("path"))

    seen: set[str] = set()
    uniq: list[str] = []
    for p in paths:
        if p not in seen:
            seen.add(p)
            uniq.append(p)
    return uniq


def verify_workflow_sha_pinning(workflow_paths: list[Path]) -> list[str]:
    checked: list[str] = []
    for wf in workflow_paths:
        if not wf.is_file():
            raise FileNotFoundError(f"Missing required workflow file: {wf}")
        text = wf.read_text(encoding="utf-8")
        matches = USES_ACTION_RE.findall(text)
        if not matches:
            raise ValueError(f"{wf.name}: no 'uses:' actions found")
        for ref in matches:
            if ref.startswith("./"):
                continue
            if not SHA_PIN_RE.match(ref):
                raise ValueError(f"{wf.name}: GitHub Action {ref!r} is not pinned to a 40-char commit SHA")
            checked.append(f"{wf.name}:{ref}")
    return checked


def verify_web_bundle(
    *,
    root: Path | None = None,
    web_dir: Path | None = None,
    strict_assets: bool = False,
    check_workflows: bool = True,
) -> dict[str, Any]:
    base_root = root or ROOT
    wdir = web_dir or (base_root / "web")

    required_files = (
        wdir / "index.html",
        wdir / "explorer-manifest.json",
        wdir / "vendor" / "model-viewer.min.js",
        wdir / "vendor" / "LICENSE-model-viewer",
        wdir / "vendor" / "source.json",
    )
    for req in required_files:
        if not req.is_file() or req.stat().st_size == 0:
            raise FileNotFoundError(f"Missing or empty required static web file: {req}")
    if not (wdir / ".nojekyll").is_file():
        raise FileNotFoundError(f"Missing required GitHub Pages marker: {wdir / '.nojekyll'}")

    # 1. Inspect web/index.html for offline safety, local refs, and host-path leaks
    html = (wdir / "index.html").read_text(encoding="utf-8")
    ext_hits = EXTERNAL_URL_ATTR_RE.findall(html)
    if ext_hits:
        raise ValueError(f"web/index.html contains forbidden external asset URLs: {ext_hits[:3]}")
    css_ext_hits = CSS_EXTERNAL_URL_RE.findall(html)
    if css_ext_hits:
        raise ValueError(f"web/index.html contains forbidden external CSS url()/@import: {css_ext_hits[:3]}")
    _check_no_host_paths(html, source="web/index.html")

    wdir_resolved = wdir.resolve()
    for ref in LOCAL_ASSET_ATTR_RE.findall(html):
        if not ref or ref.startswith(("#", "mailto:")) or "${" in ref:
            continue
        if ref.lower().startswith(("javascript:", "vbscript:")):
            raise ValueError(f"web/index.html contains forbidden URI scheme: {ref!r}")
        if ref.lower().startswith("data:"):
            # Allow minimal empty favicon link only
            if ref.strip() == "data:,":
                continue
            raise ValueError(f"web/index.html contains disallowed data URI in asset tag: {ref[:40]!r}")
        clean_ref = ref.split("?", 1)[0].split("#", 1)[0]
        if not clean_ref:
            continue
        target = (wdir_resolved / clean_ref).resolve()
        if not target.is_relative_to(wdir_resolved) or not target.is_file():
            raise FileNotFoundError(f"web/index.html references missing or out-of-root local file: {ref!r}")

    # 2. Validate vendored source.json provenance
    vsrc = _loads_strict_json((wdir / "vendor" / "source.json").read_text(encoding="utf-8"), source="vendor/source.json")
    if vsrc.get("name") != "@google/model-viewer" or not vsrc.get("version") or not vsrc.get("integrity"):
        raise ValueError("web/vendor/source.json missing @google/model-viewer version/integrity provenance")

    # 3. Validate explorer-manifest.json
    manifest = _loads_strict_json(
        (wdir / "explorer-manifest.json").read_text(encoding="utf-8"),
        source="web/explorer-manifest.json",
    )
    _check_no_host_paths(manifest, source="web/explorer-manifest.json")
    _verify_nested_honesty(manifest)

    if manifest.get("status_boundary") != EXPECTED_STATUS_BOUNDARY:
        raise ValueError("web/explorer-manifest.json status_boundary mismatch")
    m_ids = tuple(m["machine_id"] for m in manifest.get("machines", []))
    if m_ids != EXPECTED_MACHINE_IDS:
        raise ValueError(f"Expected machines {EXPECTED_MACHINE_IDS}, got {m_ids}")
    if tuple(manifest.get("bench_pack_machine_ids", [])) != EXPECTED_BENCH_PACK_IDS:
        raise ValueError(f"Expected bench packs {EXPECTED_BENCH_PACK_IDS}, got {manifest.get('bench_pack_machine_ids')}")

    hil = manifest.get("safety_hil") or {}
    if int(hil.get("scenario_count", 0)) != 17 or int(hil.get("passed_count", 0)) != 17:
        raise ValueError(f"Expected 17/17 simulated safety HIL scenarios, got {hil.get('passed_count')}/{hil.get('scenario_count')}")

    ctp = manifest.get("ctp_test_rig") or {}
    if len(ctp.get("fixtures", [])) != 6 or len(ctp.get("ctp_protocol_matrix", [])) != 6:
        raise ValueError("Expected 6 CTP fixtures and 6 CTP protocols in explorer-manifest.json")

    kit = manifest.get("printable_kit") or {}
    if int(kit.get("part_count", 0)) != 20 or len(kit.get("parts", [])) != 20:
        raise ValueError(f"Expected 20 printable FDM parts, got {kit.get('part_count')}")

    renders = manifest.get("renders") or []
    if len(renders) < 22:
        raise ValueError(f"Expected >= 22 renders in explorer-manifest.json, got {len(renders)}")

    # 4. Verify asset paths (strictly if requested)
    all_assets = _collect_manifest_asset_paths(manifest)
    missing_assets: list[str] = []
    for rel in all_assets:
        if not SAFE_REL_ASSET_RE.match(rel) or rel.startswith("/") or ".." in Path(rel).parts:
            raise ValueError(f"Unsafe relative asset path in explorer-manifest.json: {rel!r}")
        p = (wdir_resolved / rel).resolve()
        if not p.is_relative_to(wdir_resolved):
            raise ValueError(f"Asset path escapes web root: {rel!r}")
        if not p.is_file() or p.stat().st_size == 0:
            missing_assets.append(rel)

    if strict_assets and missing_assets:
        sample = ", ".join(missing_assets[:8])
        raise FileNotFoundError(
            f"Strict web bundle check failed: {len(missing_assets)} missing asset(s) under {wdir}: {sample}"
        )

    pinned_actions: list[str] = []
    if check_workflows:
        wf_dir = base_root / ".github" / "workflows"
        pinned_actions = verify_workflow_sha_pinning(
            [
                wf_dir / "pages-web-explorer.yml",
                wf_dir / "cad-and-godot-ci.yml",
            ]
        )

    return {
        "status": "verified",
        "strict_assets": bool(strict_assets),
        "machine_count": len(manifest["machines"]),
        "bench_pack_count": len(manifest["bench_pack_machine_ids"]),
        "hil_count": len(hil.get("scenarios", [])),
        "printable_count": len(kit.get("parts", [])),
        "render_count": len(renders),
        "total_referenced_assets": len(all_assets),
        "missing_staged_assets": len(missing_assets),
        "pinned_workflow_actions": len(pinned_actions),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify static 3D web explorer bundle & GitHub Pages workflow.")
    parser.add_argument("--web-dir", type=Path, default=None, help="Path to web directory (default: <repo>/web)")
    parser.add_argument(
        "--strict-assets",
        action="store_true",
        help="Require all staged GLBs, PNG renders, and SVGs under web/assets/ to exist.",
    )
    parser.add_argument("--skip-workflows", action="store_true", help="Skip GitHub Actions SHA-pinning check.")
    args = parser.parse_args(argv)
    res = verify_web_bundle(
        root=ROOT,
        web_dir=args.web_dir,
        strict_assets=args.strict_assets,
        check_workflows=not args.skip_workflows,
    )
    print(
        f"[verify_web_bundle] status={res['status']} strict={res['strict_assets']} "
        f"machines={res['machine_count']} packs={res['bench_pack_count']} "
        f"hil={res['hil_count']} printables={res['printable_count']} renders={res['render_count']} "
        f"assets={res['total_referenced_assets']} (missing={res['missing_staged_assets']}) "
        f"pinned_actions={res['pinned_workflow_actions']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
