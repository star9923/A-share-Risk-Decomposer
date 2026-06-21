from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests import _bootstrap  # noqa: F401

from a_share_risk_domain.models import InputBundle
from a_share_risk_domain.storage import SQLiteSnapshotStore
from a_share_risk_rules.engine import analyze_bundle
from a_share_risk_rules.scanner import scan_bundles


ROOT = Path(__file__).resolve().parents[1]


class IngestionStorageTests(unittest.TestCase):
    def test_input_bundle_round_trips_through_normalized_tables(self) -> None:
        fixture = load_fixture("rebound_outflow.json")
        original = InputBundle.from_dict(fixture)

        with tempfile.TemporaryDirectory() as tmp_dir:
            store = SQLiteSnapshotStore(Path(tmp_dir) / "ingest.db")
            store.initialize()
            store.save_input_bundle(original, source="fixture", raw_payload=fixture)
            loaded = store.get_input_bundle(original.symbol, original.as_of_date)

        self.assertIsNotNone(loaded)
        assert loaded is not None
        self.assertEqual(loaded.symbol, original.symbol)
        self.assertEqual(loaded.as_of_date, original.as_of_date)
        self.assertEqual(len(loaded.kline_days), len(original.kline_days))
        self.assertEqual(loaded.quote.turnover_rate_pct, original.quote.turnover_rate_pct)
        self.assertEqual(loaded.capital.main_net_inflow_wan, original.capital.main_net_inflow_wan)
        self.assertEqual(loaded.logic.catalyst_freshness, original.logic.catalyst_freshness)

        snapshot = analyze_bundle(loaded)
        self.assertEqual(snapshot.classification, "反弹票")

    def test_list_input_bundles_feeds_database_scan(self) -> None:
        fixtures = [load_fixture(name) for name in (
            "rebound_outflow.json",
            "high_turnover_distribution.json",
            "trend_damage_shrink.json",
        )]
        bundles = [InputBundle.from_dict(item) for item in fixtures]

        with tempfile.TemporaryDirectory() as tmp_dir:
            store = SQLiteSnapshotStore(Path(tmp_dir) / "ingest.db")
            store.initialize()
            for fixture, bundle in zip(fixtures, bundles):
                store.save_input_bundle(bundle, source="fixture", raw_payload=fixture)
            loaded_bundles = store.list_input_bundles("2026-06-19")
            scan_result = scan_bundles(loaded_bundles, as_of_date="2026-06-19")
            store.save_scan_result(scan_result)
            persisted_scan = store.get_scan_result("2026-06-19")

        self.assertEqual(len(loaded_bundles), 3)
        self.assertIsNotNone(persisted_scan)
        assert persisted_scan is not None
        self.assertEqual(persisted_scan["universe_size"], 3)
        self.assertEqual(len(persisted_scan["buckets"]["high_risk"]), 3)


def load_fixture(name: str) -> dict:
    path = ROOT / "harness" / "scenarios" / name
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

