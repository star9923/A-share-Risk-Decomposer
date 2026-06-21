from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import _bootstrap  # noqa: F401

from a_share_risk_domain.models import InputBundle
from a_share_risk_domain.storage import SQLiteSnapshotStore
from a_share_risk_rules.batch_backtest import run_backtest_dates, select_backtest_dates


ROOT = Path(__file__).resolve().parents[1]


class BatchBacktestTests(unittest.TestCase):
    def test_select_dates_filters_dates_without_future_window(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            store = build_history_store(Path(tmp_dir) / "batch.db")

            dates = select_backtest_dates(store, require_future_days=3)

        self.assertIn("2026-06-19", dates)
        self.assertNotIn("2026-06-26", dates)

    def test_run_backtest_dates_persists_each_completed_date_and_aggregate_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            store = build_history_store(Path(tmp_dir) / "batch.db")
            result = run_backtest_dates(
                store,
                as_of_dates=["2026-06-19"],
                holding_windows=[3, 5],
                name="fixture-batch",
            )
            loaded = store.get_backtest_result(result["run_ids"][0])

        self.assertEqual(result["completed_dates"], ["2026-06-19"])
        self.assertEqual(result["total_cases"], 1)
        self.assertEqual(result["summary"]["overall"]["window_3"]["sample_size"], 1)
        self.assertIsNotNone(loaded)
        assert loaded is not None
        self.assertEqual(loaded["case_count"], 1)

    def test_cli_runs_batch_from_sqlite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "batch.db"
            build_history_store(db_path)
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "run_backtest_batch_db.py"),
                    "--db",
                    str(db_path),
                    "--dates",
                    "2026-06-19",
                    "--windows",
                    "3,5",
                    "--compact",
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )

        payload = json.loads(result.stdout)
        self.assertEqual(payload["selected_dates"], ["2026-06-19"])
        self.assertEqual(payload["batch_backtest"]["total_cases"], 1)


def build_history_store(db_path: Path) -> SQLiteSnapshotStore:
    fixture = load_json(ROOT / "harness" / "scenarios" / "rebound_outflow.json")
    original = InputBundle.from_dict(fixture)
    future_rows = [
        {"date": "2026-06-22", "open": 12.8, "close": 12.6, "high": 12.9, "low": 12.4, "volume_hands": 460000},
        {"date": "2026-06-23", "open": 12.6, "close": 12.2, "high": 12.7, "low": 12.1, "volume_hands": 455000},
        {"date": "2026-06-24", "open": 12.2, "close": 11.9, "high": 12.3, "low": 11.8, "volume_hands": 470000},
        {"date": "2026-06-25", "open": 11.9, "close": 12.0, "high": 12.2, "low": 11.7, "volume_hands": 430000},
        {"date": "2026-06-26", "open": 12.0, "close": 11.7, "high": 12.1, "low": 11.6, "volume_hands": 420000},
    ]
    extended_fixture = {
        **fixture,
        "as_of_date": "2026-06-26",
        "quote": {**fixture["quote"], "price": 11.7, "prev_close": 12.0},
        "kline_days": fixture["kline_days"] + future_rows,
    }
    store = SQLiteSnapshotStore(db_path)
    store.initialize()
    store.save_input_bundle(original, source="fixture", raw_payload=fixture)
    store.save_input_bundle(InputBundle.from_dict(extended_fixture), source="future-fixture", raw_payload=extended_fixture)
    return store


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
