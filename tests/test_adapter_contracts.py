from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests import _bootstrap  # noqa: F401

from a_share_risk_adapters.contracts import parse_contract
from a_share_risk_adapters.fupanwang import snapshot_to_contracts
from a_share_risk_domain.models import InputBundle
from a_share_risk_domain.storage import SQLiteSnapshotStore
from a_share_risk_rules.engine import analyze_bundle


ROOT = Path(__file__).resolve().parents[1]


class AdapterContractTests(unittest.TestCase):
    def test_fupanwang_snapshot_parser_outputs_contracts(self) -> None:
        contracts = snapshot_to_contracts(load_fupanwang_snapshot("600001_snapshot.json"))

        self.assertEqual([item["kind"] for item in contracts], ["capital_flow", "theme_event"])
        capital = parse_contract(contracts[0])
        theme = parse_contract(contracts[1])

        self.assertIsNotNone(capital.capital)
        assert capital.capital is not None
        self.assertEqual(capital.capital.main_net_inflow_wan, -6800.0)
        self.assertEqual(capital.capital.large_order_net_wan, -2300.0)
        self.assertEqual(capital.capital.flow_streak_days, -4)
        self.assertIsNotNone(theme.logic)
        assert theme.logic is not None
        self.assertEqual(theme.logic.theme_hotness, "very_hot")
        self.assertEqual(theme.logic.sector_resonance, "strong")
        self.assertIn("低空经济", theme.research_note)

    def test_parse_capital_flow_contract(self) -> None:
        parsed = parse_contract(load_contract("fupanwang_capital_flow.json"))

        self.assertEqual(parsed.contract.source, "fupanwang")
        self.assertEqual(parsed.contract.kind, "capital_flow")
        self.assertIsNotNone(parsed.capital)
        assert parsed.capital is not None
        self.assertEqual(parsed.capital.main_net_inflow_wan, -6800.0)
        self.assertEqual(parsed.capital.large_order_net_wan, -2300.0)
        self.assertEqual(parsed.capital.flow_streak_days, -4)

    def test_parse_theme_event_contract(self) -> None:
        parsed = parse_contract(load_contract("fupanwang_theme_event.json"))

        self.assertEqual(parsed.contract.source, "fupanwang")
        self.assertEqual(parsed.contract.kind, "theme_event")
        self.assertIsNotNone(parsed.logic)
        assert parsed.logic is not None
        self.assertEqual(parsed.logic.catalyst_freshness, "fresh")
        self.assertEqual(parsed.logic.sector_resonance, "strong")
        self.assertEqual(parsed.logic.theme_hotness, "very_hot")
        self.assertEqual(parsed.logic.fundamentals_state, "weakening")
        self.assertIn("热点题材", parsed.research_note)

    def test_contracts_overlay_database_input_bundle(self) -> None:
        fixture = load_fixture("rebound_outflow.json")
        bundle = InputBundle.from_dict(fixture)
        capital = parse_contract(load_contract("fupanwang_capital_flow.json"))
        theme = parse_contract(load_contract("fupanwang_theme_event.json"))

        with tempfile.TemporaryDirectory() as tmp_dir:
            store = SQLiteSnapshotStore(Path(tmp_dir) / "contracts.db")
            store.initialize()
            store.save_input_bundle(bundle, source="fixture", raw_payload=fixture)
            assert capital.capital is not None
            store.save_capital_snapshot(
                symbol=capital.contract.symbol,
                as_of_date=capital.contract.as_of_date,
                capital=capital.capital,
                source=capital.contract.source,
                raw_payload=load_contract("fupanwang_capital_flow.json"),
            )
            assert theme.logic is not None
            store.save_logic_snapshot(
                symbol=theme.contract.symbol,
                as_of_date=theme.contract.as_of_date,
                logic=theme.logic,
                research_note=theme.research_note,
                source=theme.contract.source,
                raw_payload=load_contract("fupanwang_theme_event.json"),
            )
            loaded = store.get_input_bundle("600001", "2026-06-19")

        self.assertIsNotNone(loaded)
        assert loaded is not None
        self.assertEqual(loaded.capital.main_net_inflow_wan, -6800.0)
        self.assertEqual(loaded.logic.theme_hotness, "very_hot")
        self.assertIn("热点题材", loaded.research_note)
        snapshot = analyze_bundle(loaded)
        self.assertIn("价格反弹 + 主力净流出", snapshot.risk_flags)
        self.assertIn("题材很热 + 基本面变差", snapshot.risk_flags)

    def test_fupanwang_snapshot_contracts_overlay_database_input_bundle(self) -> None:
        fixture = load_fixture("rebound_outflow.json")
        bundle = InputBundle.from_dict(fixture)
        contracts = [parse_contract(item) for item in snapshot_to_contracts(load_fupanwang_snapshot("600001_snapshot.json"))]

        with tempfile.TemporaryDirectory() as tmp_dir:
            store = SQLiteSnapshotStore(Path(tmp_dir) / "fupanwang.db")
            store.initialize()
            store.save_input_bundle(bundle, source="fixture", raw_payload=fixture)
            for parsed in contracts:
                if parsed.capital is not None:
                    store.save_capital_snapshot(
                        symbol=parsed.contract.symbol,
                        as_of_date=parsed.contract.as_of_date,
                        capital=parsed.capital,
                        source=parsed.contract.source,
                        raw_payload=parsed.contract.payload,
                    )
                if parsed.logic is not None:
                    store.save_logic_snapshot(
                        symbol=parsed.contract.symbol,
                        as_of_date=parsed.contract.as_of_date,
                        logic=parsed.logic,
                        research_note=parsed.research_note,
                        source=parsed.contract.source,
                        raw_payload=parsed.contract.payload,
                    )
            loaded = store.get_input_bundle("600001", "2026-06-19")

        self.assertIsNotNone(loaded)
        assert loaded is not None
        snapshot = analyze_bundle(loaded)
        self.assertEqual(snapshot.classification, "基本面拖后腿")
        self.assertIn("价格反弹 + 主力净流出", snapshot.risk_flags)
        self.assertIn("题材很热 + 基本面变差", snapshot.risk_flags)


def load_contract(name: str) -> dict:
    path = ROOT / "harness" / "contracts" / name
    return json.loads(path.read_text(encoding="utf-8"))


def load_fixture(name: str) -> dict:
    path = ROOT / "harness" / "scenarios" / name
    return json.loads(path.read_text(encoding="utf-8"))


def load_fupanwang_snapshot(name: str) -> dict:
    path = ROOT / "harness" / "fupanwang_snapshots" / name
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
