from __future__ import annotations

import json
import unittest
from pathlib import Path

from tests import _bootstrap  # noqa: F401

from a_share_risk_domain.models import InputBundle
from a_share_risk_rules.engine import analyze_bundle


ROOT = Path(__file__).resolve().parents[1]


class SignalEngineTests(unittest.TestCase):
    def test_distribution_scenario_classifies_as_distribution_risk(self) -> None:
        payload = load_fixture("high_turnover_distribution.json")
        snapshot = analyze_bundle(InputBundle.from_dict(payload))
        self.assertEqual(snapshot.classification, "派发嫌疑")
        self.assertIn("高位 + 巨量换手 + 放量不涨", snapshot.risk_flags)

    def test_rebound_outflow_scenario_classifies_as_rebound(self) -> None:
        payload = load_fixture("rebound_outflow.json")
        snapshot = analyze_bundle(InputBundle.from_dict(payload))
        self.assertEqual(snapshot.classification, "反弹票")
        self.assertIn("价格反弹 + 主力净流出", snapshot.risk_flags)

    def test_trend_damage_scenario_classifies_as_downtrend_continuation(self) -> None:
        payload = load_fixture("trend_damage_shrink.json")
        snapshot = analyze_bundle(InputBundle.from_dict(payload))
        self.assertEqual(snapshot.classification, "下跌中继")
        self.assertIn("趋势破坏 + 缩量阴跌 + 无承接", snapshot.risk_flags)


def load_fixture(name: str) -> dict:
    path = ROOT / "harness" / "scenarios" / name
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
