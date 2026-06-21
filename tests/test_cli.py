from __future__ import annotations

import argparse
import os
import subprocess
import sys
import unittest
from pathlib import Path

from tests import _bootstrap  # noqa: F401

from a_share_risk_cli.main import build_start_plan, main


ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_start_plan_uses_existing_project_commands(self) -> None:
        args = argparse.Namespace(
            db="data/a_share_risk.db",
            api_host="127.0.0.1",
            api_port=8000,
            web_host="127.0.0.1",
            web_port=3000,
            corepack_home=".cache/corepack",
            no_bootstrap=False,
            no_install=True,
        )

        plan = build_start_plan(args, ROOT)

        self.assertEqual(plan.api_url, "http://127.0.0.1:8000")
        self.assertEqual(plan.web_url, "http://127.0.0.1:3000")
        self.assertIn("bootstrap_local.py", " ".join(plan.bootstrap_command))
        self.assertIn("serve_api.py", " ".join(plan.api_command))
        self.assertEqual(plan.web_command[:4], ["corepack", "pnpm", "--filter", "web"])

    def test_cli_dry_run_defaults_to_start(self) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "a_share_risk_cli.main", "--dry-run"],
            cwd=ROOT,
            env={**os.environ, "PYTHONPATH": str(ROOT / "packages" / "cli" / "src")},
            check=True,
            capture_output=True,
            text=True,
        )

        self.assertIn("api=http://127.0.0.1:8000", result.stdout)
        self.assertIn("web=http://127.0.0.1:3000", result.stdout)
        self.assertIn("api_command:", result.stdout)
        self.assertIn("web_command:", result.stdout)

    def test_main_accepts_explicit_start_dry_run(self) -> None:
        self.assertEqual(main(["start", "--root", str(ROOT), "--dry-run"]), 0)


if __name__ == "__main__":
    unittest.main()
