from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests import _bootstrap  # noqa: F401

from a_share_risk_domain.models import InputBundle
from a_share_risk_domain.storage import SQLiteSnapshotStore
from a_share_risk_rules.backtest import run_backtest
from a_share_risk_rules.engine import analyze_bundle
from a_share_risk_rules.scanner import scan_bundles


ROOT = Path(__file__).resolve().parents[1]


class SQLiteSnapshotStoreTests(unittest.TestCase):
    def test_save_and_load_snapshot(self) -> None:
        fixture = json.loads((ROOT / "harness" / "scenarios" / "rebound_outflow.json").read_text(encoding="utf-8"))
        snapshot = analyze_bundle(InputBundle.from_dict(fixture))

        with tempfile.TemporaryDirectory() as tmp_dir:
            store = SQLiteSnapshotStore(Path(tmp_dir) / "test.db")
            store.initialize()
            store.save_snapshot(snapshot)
            loaded = store.get_snapshot(snapshot.symbol, snapshot.as_of_date, snapshot.signal_version)

        self.assertIsNotNone(loaded)
        assert loaded is not None
        self.assertEqual(loaded["classification"], snapshot.classification)
        self.assertEqual(loaded["scores"]["composite_risk"], snapshot.scores["composite_risk"])

    def test_save_and_load_scan_and_backtest_results(self) -> None:
        fixtures = [
            json.loads((ROOT / "harness" / "scenarios" / name).read_text(encoding="utf-8"))
            for name in ("rebound_outflow.json", "high_turnover_distribution.json")
        ]
        bundles = [InputBundle.from_dict(fixture) for fixture in fixtures]
        scan_result = scan_bundles(bundles)
        backtest_payload = build_backtest_payload(fixtures)
        backtest_result = run_backtest(backtest_payload)

        with tempfile.TemporaryDirectory() as tmp_dir:
            store = SQLiteSnapshotStore(Path(tmp_dir) / "test.db")
            store.initialize()
            store.save_scan_result(scan_result)
            store.save_backtest_result(backtest_result)
            loaded_scan = store.get_scan_result(scan_result.as_of_date, scan_result.signal_version)
            loaded_backtest = store.get_backtest_result(backtest_result.run_id)

        self.assertIsNotNone(loaded_scan)
        self.assertIsNotNone(loaded_backtest)
        assert loaded_scan is not None
        assert loaded_backtest is not None
        self.assertEqual(loaded_scan["universe_size"], 2)
        self.assertEqual(loaded_backtest["case_count"], 2)

    def test_initialize_creates_ingestion_tables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            store = SQLiteSnapshotStore(Path(tmp_dir) / "test.db")
            store.initialize()
            import sqlite3

            with sqlite3.connect(Path(tmp_dir) / "test.db") as conn:
                tables = {
                    row[0]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }

        self.assertIn("raw_ingest", tables)
        self.assertIn("market_daily", tables)
        self.assertIn("capital_daily", tables)
        self.assertIn("theme_event_daily", tables)

    def test_resolve_symbol_accepts_code_exact_name_and_partial_name(self) -> None:
        fixture = json.loads((ROOT / "harness" / "scenarios" / "rebound_outflow.json").read_text(encoding="utf-8"))
        prefixed_fixture = {
            **fixture,
            "symbol": "sh600416",
            "quote": {
                **fixture["quote"],
                "code": "600416",
                "name": "湘电股份",
            },
        }

        with tempfile.TemporaryDirectory() as tmp_dir:
            store = SQLiteSnapshotStore(Path(tmp_dir) / "test.db")
            store.initialize()
            store.save_input_bundle(InputBundle.from_dict(fixture), source="fixture", raw_payload=fixture)
            store.save_input_bundle(InputBundle.from_dict(prefixed_fixture), source="fixture", raw_payload=prefixed_fixture)

            self.assertEqual(store.resolve_symbol("600001", "2026-06-19"), "600001")
            self.assertEqual(store.resolve_symbol("样例反弹票", "2026-06-19"), "600001")
            self.assertEqual(store.resolve_symbol("反弹", "2026-06-19"), "600001")
            self.assertEqual(store.resolve_symbol("600416", "2026-06-19"), "sh600416")
            self.assertEqual(store.resolve_symbol("sh600416", "2026-06-19"), "sh600416")
            self.assertEqual(store.resolve_symbol("600416.SH", "2026-06-19"), "sh600416")
            self.assertEqual(store.resolve_symbol("湘电股份", "2026-06-19"), "sh600416")
            self.assertIsNone(store.resolve_symbol("不存在", "2026-06-19"))

    def test_llm_settings_masks_secret_and_preserves_saved_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            store = SQLiteSnapshotStore(Path(tmp_dir) / "test.db")
            store.initialize()
            saved = store.save_llm_settings(
                {
                    "api_protocol": "openai_chat_completions",
                    "api_endpoint": "https://one.example/api/llm/console/chat",
                    "models_endpoint": "https://one.example/api/llm/console/model/list",
                    "api_key": "sk-test-secret-1234",
                    "send_user_agent": True,
                    "models": [{"id": "x1", "name": "X Model"}],
                    "default_model": "x1",
                }
            )
            preserved = store.save_llm_settings(
                {
                    "api_protocol": "openai_chat_completions",
                    "api_endpoint": "https://one.example/api/llm/console/chat",
                    "models_endpoint": "",
                    "api_key": "",
                    "send_user_agent": False,
                    "models": [{"id": "x2", "name": "X Model 2"}],
                    "default_model": "x2",
                }
            )
            secret = store.get_llm_settings(include_secret=True)

        self.assertNotIn("api_key", saved)
        self.assertEqual(saved["api_key_preview"], "sk-...1234")
        self.assertEqual(saved["models_endpoint"], "https://one.example/api/llm/console/model/list")
        self.assertEqual(preserved["models_endpoint"], "")
        self.assertFalse(preserved["send_user_agent"])
        self.assertEqual(secret["api_key"], "sk-test-secret-1234")
        self.assertEqual(secret["default_model"], "x2")


def build_backtest_payload(fixtures: list[dict]):
    from a_share_risk_domain.models import BacktestSpec

    cases = [
        {
            "bundle": fixture,
            "future_closes": [
                {"date": "2026-06-22", "open": 10, "close": fixture["quote"]["price"] * 0.98, "high": 10, "low": 9, "volume_hands": 100},
                {"date": "2026-06-23", "open": 10, "close": fixture["quote"]["price"] * 0.96, "high": 10, "low": 9, "volume_hands": 100},
                {"date": "2026-06-24", "open": 10, "close": fixture["quote"]["price"] * 0.95, "high": 10, "low": 9, "volume_hands": 100}
            ],
        }
        for fixture in fixtures
    ]
    return BacktestSpec.from_dict(
        {
            "name": "storage-test",
            "signal_version": "v0",
            "holding_windows": [3],
            "cases": cases,
        }
    )


if __name__ == "__main__":
    unittest.main()
