from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class BootstrapLocalTests(unittest.TestCase):
    def test_bootstrap_local_creates_manifest_and_workbench(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            db_path = tmp_path / "bootstrap.db"
            output_path = tmp_path / "workbench.html"
            manifest_path = tmp_path / "manifest.json"

            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "bootstrap_local.py"),
                    "--db",
                    str(db_path),
                    "--output",
                    str(output_path),
                    "--manifest",
                    str(manifest_path),
                ],
                cwd=ROOT,
                check=True,
                text=True,
                capture_output=True,
            )

            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            stdout_manifest = json.loads(result.stdout)
            html = output_path.read_text(encoding="utf-8")

        self.assertEqual(stdout_manifest["manifest_path"], str(manifest_path))
        self.assertEqual(manifest["analysis"]["classification"], "基本面拖后腿")
        self.assertIn("价格反弹 + 主力净流出", manifest["analysis"]["risk_flags"])
        self.assertIn("题材很热 + 基本面变差", manifest["analysis"]["risk_flags"])
        self.assertEqual(manifest["scan"]["universe_size"], 3)
        self.assertEqual(manifest["scan"]["bucket_counts"]["capital_divergence"], 1)
        self.assertEqual(manifest["backtest"]["case_count"], 3)
        self.assertTrue(manifest["backtest"]["run_id"])
        self.assertIn("A股风险拆解工作台", html)
        self.assertIn("题材很热 + 基本面变差", html)


if __name__ == "__main__":
    unittest.main()
