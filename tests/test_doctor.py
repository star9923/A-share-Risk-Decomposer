from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DoctorTests(unittest.TestCase):
    def test_doctor_json_reports_core_readiness(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "doctor.py"),
                "--json",
                "--skip-socket",
            ],
            cwd=ROOT,
            check=True,
            text=True,
            capture_output=True,
        )
        report = json.loads(result.stdout)
        checks = {item["name"]: item for item in report["checks"]}

        self.assertIn(report["status"], {"ready", "degraded"})
        self.assertEqual(checks["python>=3.9"]["status"], "pass")
        self.assertEqual(checks["python-module:sqlite3"]["status"], "pass")
        self.assertEqual(checks["workspace:Makefile"]["status"], "pass")
        self.assertEqual(checks["localhost-socket-bind"]["status"], "skip")

    def test_doctor_strict_fails_when_required_module_is_missing(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "doctor.py"),
                "--json",
                "--skip-socket",
                "--strict",
                "--require-module",
                "definitely_missing_a_share_risk_module",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )
        report = json.loads(result.stdout)

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(report["status"], "blocked")
        self.assertGreaterEqual(report["summary"]["failed_required"], 1)


if __name__ == "__main__":
    unittest.main()
