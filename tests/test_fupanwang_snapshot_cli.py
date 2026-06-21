from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class FupanwangSnapshotCliTests(unittest.TestCase):
    def test_parse_fupanwang_snapshot_cli_outputs_and_ingests_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "fupanwang.db"
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "parse_fupanwang_snapshot.py"),
                    str(ROOT / "harness" / "fupanwang_snapshots"),
                    "--db",
                    str(db_path),
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )

        payload = json.loads(result.stdout)
        self.assertEqual([item["kind"] for item in payload["contracts"]], ["capital_flow", "theme_event"])
        self.assertEqual(len(payload["ingest"]["applied"]), 2)


if __name__ == "__main__":
    unittest.main()
