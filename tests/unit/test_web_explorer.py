"""Unit tests for the static Pattern B 3D Web Explorer bundle & manifest."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


def _load_script(name: str):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestWebExplorerBundle(unittest.TestCase):
    def test_manifest_is_deterministic_and_current(self) -> None:
        builder = _load_script("build_web_explorer")
        manifest, copy_pairs = builder.build_manifest(ROOT)
        rendered = builder.render_manifest_json(manifest)
        tracked = (ROOT / "web" / "explorer-manifest.json").read_text(encoding="utf-8")
        self.assertEqual(tracked, rendered, "web/explorer-manifest.json is stale vs tracked sources")
        self.assertEqual(manifest["machine_count"], 6)
        self.assertEqual(manifest["bench_pack_machine_ids"], ["d01", "d02", "d03", "d04", "d05"])
        self.assertEqual(manifest["safety_hil"]["scenario_count"], 17)
        self.assertEqual(manifest["printable_kit"]["part_count"], 20)
        self.assertGreaterEqual(manifest["render_count"], 22)
        self.assertGreaterEqual(len(copy_pairs), 55)

    def test_verify_web_bundle_and_strict_staging(self) -> None:
        builder = _load_script("build_web_explorer")
        verifier = _load_script("verify_web_bundle")

        # 1. Tracked bundle verification (works on fresh clone without staged web/assets/)
        res = verifier.verify_web_bundle(root=ROOT, web_dir=ROOT / "web", strict_assets=False, check_workflows=True)
        self.assertEqual(res["status"], "verified")
        self.assertEqual(res["machine_count"], 6)
        self.assertGreaterEqual(res["pinned_workflow_actions"], 6)

        # 2. Full strict-assets verification in an isolated temp copy of web/
        _, copy_pairs = builder.build_manifest(ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_web = Path(tmp) / "web"
            shutil.copytree(
                ROOT / "web",
                tmp_web,
                ignore=shutil.ignore_patterns("assets"),
            )
            staged = builder.stage_assets(tmp_web, copy_pairs)
            self.assertEqual(staged, len(copy_pairs))
            strict_res = verifier.verify_web_bundle(
                root=ROOT,
                web_dir=tmp_web,
                strict_assets=True,
                check_workflows=True,
            )
            self.assertEqual(strict_res["status"], "verified")
            self.assertEqual(strict_res["missing_staged_assets"], 0)
            self.assertEqual(strict_res["total_referenced_assets"], len(copy_pairs))


if __name__ == "__main__":
    unittest.main()
