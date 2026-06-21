from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

from tests import _bootstrap  # noqa: F401

from a_share_risk_api.service import AShareRiskApiService, ApiNotFoundError
from a_share_risk_api.stdlib_server import route_get, route_post


ROOT = Path(__file__).resolve().parents[1]


class StdlibApiServerTests(unittest.TestCase):
    def test_stdlib_routes_run_sqlite_backed_api_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            service = AShareRiskApiService.from_db_path(Path(tmp_dir) / "api.db")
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

            self.assertEqual(route_get(service, "/health", {}), {"status": "ok"})
            self.assertEqual(
                route_post(service, "/ingest/bundles", {"source": "fixture", "bundles": scenarios})["ingested"],
                3,
            )
            self.assertEqual(
                len(route_post(service, "/ingest/contracts", {"contracts": contracts})["applied"]),
                2,
            )

            analysis = route_post(
                service,
                "/analysis/run-from-db",
                {"symbol": "600001", "as_of_date": "2026-06-19", "lookback_days": 80},
            )
            persisted_signal = route_get(service, "/signals/600001", {"date": "2026-06-19"})
            scan = route_post(service, "/scans/run-from-db", {"as_of_date": "2026-06-19"})
            persisted_scan = route_get(service, "/scans/daily", {"date": "2026-06-19"})

        self.assertEqual(analysis["classification"], "基本面拖后腿")
        self.assertIn("题材很热 + 基本面变差", analysis["risk_flags"])
        self.assertEqual(persisted_signal["classification"], analysis["classification"])
        self.assertEqual(scan["universe_size"], 3)
        self.assertEqual(persisted_scan["buckets"]["capital_divergence"][0]["symbol"], "600001")

    def test_stdlib_routes_raise_not_found_for_missing_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            service = AShareRiskApiService.from_db_path(Path(tmp_dir) / "api.db")

            with self.assertRaises(ApiNotFoundError) as raised:
                route_get(service, "/signals/600001", {"date": "2026-06-19"})
            self.assertEqual(raised.exception.detail, "signal snapshot not found")

    def test_stdlib_routes_read_and_write_llm_settings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            service = AShareRiskApiService.from_db_path(Path(tmp_dir) / "api.db")

            saved = route_post(
                service,
                "/settings/llm",
                {
                    "api_endpoint": "https://api.example.com/v1/chat/completions",
                    "api_key": "key-123456",
                    "models": [{"id": "model-a", "name": "Model A"}],
                    "default_model": "model-a",
                },
            )
            loaded = route_get(service, "/settings/llm", {})

        self.assertTrue(saved["api_key_set"])
        self.assertNotIn("api_key", loaded)
        self.assertEqual(loaded["default_model"], "model-a")

    def test_stdlib_route_fetches_llm_models(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            service = AShareRiskApiService.from_db_path(Path(tmp_dir) / "api.db")

            with patch(
                "a_share_risk_api.service.fetch_model_list",
                return_value=[{"id": "model-a", "name": "Model A"}],
            ):
                result = route_post(
                    service,
                    "/settings/llm/models",
                    {
                        "api_endpoint": "https://api.example.com/v1/chat/completions",
                        "api_key": "key-123",
                    },
                )

        self.assertEqual(result["models"][0]["id"], "model-a")

    def test_stdlib_route_tests_llm_connection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            service = AShareRiskApiService.from_db_path(Path(tmp_dir) / "api.db")

            with patch(
                "a_share_risk_api.service.test_chat_connection",
                return_value={"status": "ok", "reply": "OK", "model": "model-a", "endpoint": "endpoint"},
            ):
                result = route_post(
                    service,
                    "/settings/llm/test",
                    {
                        "api_endpoint": "https://api.example.com/v1/chat/completions",
                        "api_key": "key-123",
                        "default_model": "model-a",
                    },
                )

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["reply"], "OK")


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
