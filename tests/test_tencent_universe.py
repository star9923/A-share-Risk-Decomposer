from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tests import _bootstrap  # noqa: F401

from a_share_risk_adapters.tencent_batch import ingest_tencent_universe, input_bundle_from_tencent_raw
from a_share_risk_adapters.universe import load_universe_symbols
from a_share_risk_domain.storage import SQLiteSnapshotStore


ROOT = Path(__file__).resolve().parents[1]


class TencentUniverseTests(unittest.TestCase):
    def test_load_universe_symbols_from_text_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            txt_path = Path(tmp_dir) / "symbols.txt"
            txt_path.write_text("# comment\nsymbol\n600001\n600002,样例\n600001\n", encoding="utf-8")
            json_path = Path(tmp_dir) / "symbols.json"
            json_path.write_text(
                json.dumps({"symbols": [{"symbol": "600003"}, "600004", {"code": "600003"}]}, ensure_ascii=False),
                encoding="utf-8",
            )

            self.assertEqual(load_universe_symbols(txt_path), ["600001", "600002"])
            self.assertEqual(load_universe_symbols(json_path), ["600003", "600004"])

    def test_tencent_raw_maps_to_input_bundle(self) -> None:
        raw = raw_from_fixture("rebound_outflow.json")
        bundle = input_bundle_from_tencent_raw(raw)

        self.assertEqual(bundle.symbol, "600001")
        self.assertEqual(bundle.as_of_date, "2026-06-19")
        self.assertEqual(bundle.quote.name, "样例反弹票")
        self.assertEqual(len(bundle.kline_days), 20)

    def test_ingest_tencent_universe_with_fake_fetcher(self) -> None:
        fixture_by_symbol = {
            "600001": raw_from_fixture("rebound_outflow.json"),
            "600002": raw_from_fixture("high_turnover_distribution.json"),
        }

        def fake_fetcher(**kwargs: Any) -> dict[str, Any]:
            return fixture_by_symbol[str(kwargs["symbol"])]

        with tempfile.TemporaryDirectory() as tmp_dir:
            universe_path = Path(tmp_dir) / "universe.txt"
            universe_path.write_text("600001\n600002\n", encoding="utf-8")
            db_path = Path(tmp_dir) / "universe.db"
            result = ingest_tencent_universe(
                universe_path=universe_path,
                db_path=db_path,
                fetcher=fake_fetcher,
            )
            store = SQLiteSnapshotStore(db_path)
            bundles = store.list_input_bundles("2026-06-19")

        self.assertEqual(result["requested"], 2)
        self.assertEqual(len(result["ingested"]), 2)
        self.assertEqual(result["failed"], [])
        self.assertEqual([bundle.symbol for bundle in bundles], ["600001", "600002"])

    def test_ingest_tencent_universe_records_failures_when_enabled(self) -> None:
        def fake_fetcher(**kwargs: Any) -> dict[str, Any]:
            if kwargs["symbol"] == "600404":
                raise RuntimeError("not found")
            return raw_from_fixture("rebound_outflow.json")

        with tempfile.TemporaryDirectory() as tmp_dir:
            universe_path = Path(tmp_dir) / "universe.txt"
            universe_path.write_text("600001\n600404\n", encoding="utf-8")
            result = ingest_tencent_universe(
                universe_path=universe_path,
                db_path=Path(tmp_dir) / "universe.db",
                fetcher=fake_fetcher,
            )

        self.assertEqual(result["requested"], 2)
        self.assertEqual(len(result["ingested"]), 1)
        self.assertEqual(result["failed"][0]["symbol"], "600404")
        self.assertIn("not found", result["failed"][0]["error"])


def raw_from_fixture(name: str) -> dict[str, Any]:
    fixture = json.loads((ROOT / "harness" / "scenarios" / name).read_text(encoding="utf-8"))
    return {
        "source": "tencent",
        "fetched_at": "2026-06-20T00:00:00+00:00",
        "symbol": fixture["symbol"],
        "quote": fixture["quote"],
        "kline_days": fixture["kline_days"],
    }


if __name__ == "__main__":
    unittest.main()
