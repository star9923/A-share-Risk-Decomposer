from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests import _bootstrap  # noqa: F401

from a_share_risk_domain.models import BacktestSpec, InputBundle
from a_share_risk_domain.storage import SQLiteSnapshotStore
from a_share_risk_rules.backtest import run_backtest
from a_share_risk_rules.scanner import scan_bundles


ROOT = Path(__file__).resolve().parents[1]


class ScanAndBacktestTests(unittest.TestCase):
    def test_scan_buckets_core_risk_scenarios(self) -> None:
        bundles = [
            InputBundle.from_dict(load_json(ROOT / "harness" / "scenarios" / name))
            for name in (
                "rebound_outflow.json",
                "high_turnover_distribution.json",
                "trend_damage_shrink.json",
            )
        ]

        result = scan_bundles(bundles)
        payload = result.to_dict()

        self.assertEqual(payload["universe_size"], 3)
        self.assertEqual(len(payload["buckets"]["high_risk"]), 3)
        self.assertEqual(payload["buckets"]["capital_divergence"][0]["symbol"], "600001")
        self.assertEqual(payload["buckets"]["distribution_suspicion"][0]["symbol"], "600002")
        self.assertEqual(payload["buckets"]["downtrend_continuation"][0]["symbol"], "600003")

    def test_backtest_summarizes_returns_by_classification_and_flag(self) -> None:
        payload = load_backtest_fixture()
        result = run_backtest(BacktestSpec.from_dict(payload)).to_dict()

        self.assertEqual(result["case_count"], 3)
        self.assertEqual(result["summary"]["overall"]["window_3"]["sample_size"], 3)
        self.assertIn("派发嫌疑", result["summary"]["by_classification"])
        self.assertIn("高位 + 巨量换手 + 放量不涨", result["summary"]["by_risk_flag"])
        self.assertLess(result["summary"]["overall"]["window_5"]["avg_return_pct"], 0)

    def test_database_backtest_uses_past_features_and_future_returns_separately(self) -> None:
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

        with tempfile.TemporaryDirectory() as tmp_dir:
            store = SQLiteSnapshotStore(Path(tmp_dir) / "backtest.db")
            store.initialize()
            store.save_input_bundle(original, source="fixture", raw_payload=fixture)
            store.save_input_bundle(InputBundle.from_dict(extended_fixture), source="future-fixture", raw_payload=extended_fixture)
            spec = store.build_backtest_spec_from_db("2026-06-19", holding_windows=[3, 5], name="db-test")
            result = run_backtest(spec)
            store.save_backtest_result(result)
            loaded = store.get_backtest_result(result.run_id)

        self.assertEqual(len(spec.cases), 1)
        self.assertEqual(spec.cases[0].bundle.kline_days[-1].date, "2026-06-19")
        self.assertEqual(spec.cases[0].future_closes[0].date, "2026-06-22")
        self.assertEqual(spec.cases[0].bundle.quote.turnover_rate_pct, fixture["quote"]["turnover_rate_pct"])
        self.assertEqual(result.trades[0].returns_pct["3"], -7.7519)
        self.assertIsNotNone(loaded)
        assert loaded is not None
        self.assertEqual(loaded["case_count"], 1)


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_backtest_fixture() -> dict:
    sample = load_json(ROOT / "harness" / "backtests" / "sample_backtest.json")
    cases = []
    for case in sample["cases"]:
        bundle = load_json((ROOT / "harness" / "backtests" / case["scenario_file"]).resolve())
        cases.append({"bundle": bundle, "future_closes": case["future_closes"]})
    return {**sample, "cases": cases}


if __name__ == "__main__":
    unittest.main()
