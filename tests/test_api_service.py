from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

from tests import _bootstrap  # noqa: F401

from a_share_risk_api.service import AShareRiskApiService, ApiNotFoundError
from a_share_risk_domain.storage import SQLiteSnapshotStore


ROOT = Path(__file__).resolve().parents[1]


class ApiServiceTests(unittest.TestCase):
    def test_sqlite_service_runs_the_local_api_flow(self) -> None:
        scenarios = [
            load_json(ROOT / "harness" / "scenarios" / name)
            for name in (
                "rebound_outflow.json",
                "high_turnover_distribution.json",
                "trend_damage_shrink.json",
            )
        ]
        contracts = [
            load_json(ROOT / "harness" / "contracts" / "fupanwang_capital_flow.json"),
            load_json(ROOT / "harness" / "contracts" / "fupanwang_theme_event.json"),
        ]

        with tempfile.TemporaryDirectory() as tmp_dir:
            service = AShareRiskApiService.from_db_path(Path(tmp_dir) / "api.db")

            self.assertEqual(service.health(), {"status": "ok"})
            self.assertEqual(service.ingest_bundles({"source": "fixture", "bundles": scenarios}), {"ingested": 3, "source": "fixture"})

            applied = service.ingest_contracts({"contracts": contracts})
            self.assertEqual(len(applied["applied"]), 2)

            analysis = service.run_analysis_from_db(
                {"symbol": "600001", "as_of_date": "2026-06-19", "lookback_days": 80}
            )
            name_analysis = service.run_analysis_from_db(
                {"symbol": "样例反弹票", "as_of_date": "2026-06-19", "lookback_days": 80}
            )
            persisted_signal = service.get_signal("600001", "2026-06-19")

            scan = service.run_scan_from_db({"as_of_date": "2026-06-19", "lookback_days": 80})
            persisted_scan = service.get_scan("2026-06-19")

            service.ingest_bundles(
                {
                    "source": "backtest-history",
                    "bundles": build_future_history_payloads(),
                }
            )
            backtest = service.run_backtest_from_db(
                {
                    "as_of_date": "2026-06-19",
                    "holding_windows": [3, 5],
                    "name": "service-db-backtest",
                }
            )
            persisted_backtest = service.get_backtest(backtest["run_id"])

        self.assertEqual(analysis["classification"], "基本面拖后腿")
        self.assertEqual(name_analysis["symbol"], "600001")
        self.assertEqual(name_analysis["classification"], analysis["classification"])
        self.assertIn("价格反弹 + 主力净流出", analysis["risk_flags"])
        self.assertIn("题材很热 + 基本面变差", analysis["risk_flags"])
        self.assertEqual(persisted_signal["scores"]["composite_risk"], analysis["scores"]["composite_risk"])
        self.assertEqual(scan["universe_size"], 3)
        self.assertEqual(persisted_scan["buckets"]["capital_divergence"][0]["symbol"], "600001")
        self.assertEqual(backtest["case_count"], 3)
        self.assertEqual(backtest["summary"]["overall"]["window_3"]["sample_size"], 3)
        self.assertEqual(persisted_backtest["run_id"], backtest["run_id"])

    def test_service_reports_missing_persisted_records_explicitly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            service = AShareRiskApiService.from_db_path(Path(tmp_dir) / "api.db")

            with self.assertRaises(ApiNotFoundError):
                service.get_signal("600001", "2026-06-19")
            with self.assertRaises(ApiNotFoundError):
                service.run_analysis_from_db({"symbol": "不存在", "as_of_date": "2026-06-19"})
            with self.assertRaises(ApiNotFoundError):
                service.get_scan("2026-06-19")
            with self.assertRaises(ApiNotFoundError):
                service.get_backtest("missing-run")

    def test_service_auto_ingests_missing_code_before_analysis(self) -> None:
        calls = []

        def fake_fetcher(**kwargs: Any) -> dict[str, Any]:
            calls.append(kwargs)
            return raw_from_fixture("rebound_outflow.json")

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "api.db"
            service = AShareRiskApiService(SQLiteSnapshotStore(db_path), fetcher=fake_fetcher)

            analysis = service.run_analysis_from_db(
                {"symbol": "600001", "as_of_date": "2026-06-19", "lookback_days": 80}
            )
            stored_symbol = service.store.resolve_symbol("样例反弹票", "2026-06-19")

        self.assertEqual(calls[0]["symbol"], "600001")
        self.assertEqual(calls[0]["days"], 120)
        self.assertEqual(analysis["symbol"], "600001")
        self.assertEqual(stored_symbol, "600001")

    def test_service_does_not_auto_ingest_unknown_name(self) -> None:
        def failing_fetcher(**kwargs: Any) -> dict[str, Any]:
            raise AssertionError(f"fetcher should not be called: {kwargs}")

        with tempfile.TemporaryDirectory() as tmp_dir:
            service = AShareRiskApiService(SQLiteSnapshotStore(Path(tmp_dir) / "api.db"), fetcher=failing_fetcher)

            with self.assertRaises(ApiNotFoundError) as raised:
                service.run_analysis_from_db({"symbol": "未入库股票名", "as_of_date": "2026-06-19"})

        self.assertIn("symbol or name not found", raised.exception.detail)

    def test_service_saves_llm_settings_without_echoing_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            service = AShareRiskApiService.from_db_path(Path(tmp_dir) / "api.db")

            saved = service.save_llm_settings(
                {
                    "api_endpoint": "https://one.example/api/llm/console/chat",
                    "models_endpoint": "https://one.example/api/llm/console/model/list",
                    "api_key": "secret-key-9999",
                    "send_user_agent": True,
                    "models": [{"id": "claude-opus-4-8", "name": "Claude 3 Sonnet"}],
                    "default_model": "claude-opus-4-8",
                }
            )
            loaded = service.get_llm_settings()

        self.assertNotIn("api_key", saved)
        self.assertTrue(loaded["api_key_set"])
        self.assertEqual(loaded["models_endpoint"], "https://one.example/api/llm/console/model/list")
        self.assertEqual(loaded["default_model"], "claude-opus-4-8")
        self.assertEqual(loaded["models"][0]["name"], "Claude 3 Sonnet")

    def test_service_fetches_llm_models_with_saved_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            service = AShareRiskApiService.from_db_path(Path(tmp_dir) / "api.db")
            service.save_llm_settings(
                {
                    "api_endpoint": "https://api.example.com/v1/chat/completions",
                    "api_key": "saved-secret",
                    "send_user_agent": True,
                }
            )

            with patch(
                "a_share_risk_api.service.fetch_model_list",
                return_value=[{"id": "model-a", "name": "Model A"}],
            ) as fetch_models:
                result = service.fetch_llm_models({})

        self.assertEqual(result["models"], [{"id": "model-a", "name": "Model A"}])
        fetch_models.assert_called_once_with(
            api_key="saved-secret",
            api_endpoint="https://api.example.com/v1/chat/completions",
            models_endpoint="",
            send_user_agent=True,
            timeout=20.0,
        )

    def test_service_falls_back_to_claude_code_presets_when_model_list_is_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            service = AShareRiskApiService.from_db_path(Path(tmp_dir) / "api.db")

            with patch(
                "a_share_risk_api.service.fetch_model_list",
                side_effect=RuntimeError("HTTP 403 html"),
            ):
                result = service.fetch_llm_models(
                    {
                        "api_endpoint": "https://one.iflytek.com/api/llm/console/chat",
                        "api_key": "secret",
                        "models": [{"id": "claude-opus-4-8", "name": "用户已填模型"}],
                        "default_model": "claude-opus-4-8",
                    }
                )

        self.assertEqual(result["source"], "preset_fallback")
        self.assertIn("供应商未开放标准模型列表接口", result["warning"])
        self.assertEqual(result["models"][0], {"id": "claude-opus-4-8", "name": "用户已填模型"})
        self.assertIn({"id": "claude-sonnet-4-6", "name": "Claude Sonnet 4.6"}, result["models"])

    def test_service_tests_llm_connection_with_saved_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            service = AShareRiskApiService.from_db_path(Path(tmp_dir) / "api.db")
            service.save_llm_settings(
                {
                    "api_endpoint": "https://one.example/api/llm/console/chat",
                    "api_key": "saved-secret",
                    "send_user_agent": True,
                    "models": [{"id": "claude-opus-4-8", "name": "Claude Opus"}],
                    "default_model": "claude-opus-4-8",
                }
            )

            with patch(
                "a_share_risk_api.service.test_chat_connection",
                return_value={"status": "ok", "reply": "OK", "model": "claude-opus-4-8", "endpoint": "endpoint"},
            ) as test_connection:
                result = service.test_llm_connection({})

        self.assertEqual(result["reply"], "OK")
        test_connection.assert_called_once_with(
            api_key="saved-secret",
            model="claude-opus-4-8",
            api_endpoint="https://one.example/api/llm/console/chat",
            send_user_agent=True,
            timeout=20.0,
        )


def build_future_history_payloads() -> list[dict[str, Any]]:
    spec = load_json(ROOT / "harness" / "backtests" / "sample_backtest.json")
    payloads = []
    for case in spec["cases"]:
        scenario_path = (ROOT / "harness" / "backtests" / case["scenario_file"]).resolve()
        base_payload = load_json(scenario_path)
        payloads.append(build_extended_payload(base_payload, case["future_closes"]))
    return payloads


def build_extended_payload(base_payload: dict[str, Any], future_rows: list[dict[str, Any]]) -> dict[str, Any]:
    last_future = future_rows[-1]
    previous_close = future_rows[-2]["close"] if len(future_rows) >= 2 else base_payload["quote"]["price"]
    return {
        **base_payload,
        "as_of_date": last_future["date"],
        "quote": {
            **base_payload["quote"],
            "price": last_future["close"],
            "prev_close": previous_close,
        },
        "kline_days": base_payload["kline_days"] + future_rows,
    }


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def raw_from_fixture(name: str) -> dict[str, Any]:
    fixture = load_json(ROOT / "harness" / "scenarios" / name)
    return {
        "source": "tencent",
        "fetched_at": "2026-06-20T00:00:00+00:00",
        "symbol": fixture["symbol"],
        "quote": fixture["quote"],
        "kline_days": fixture["kline_days"],
    }


if __name__ == "__main__":
    unittest.main()
