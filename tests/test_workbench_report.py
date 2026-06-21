from __future__ import annotations

import json
import unittest
from pathlib import Path

from tests import _bootstrap  # noqa: F401

from a_share_risk_domain.models import BacktestSpec, InputBundle
from a_share_risk_reports.workbench import render_workbench
from a_share_risk_rules.backtest import run_backtest
from a_share_risk_rules.engine import analyze_bundle
from a_share_risk_rules.scanner import scan_bundles


ROOT = Path(__file__).resolve().parents[1]


class WorkbenchReportTests(unittest.TestCase):
    def test_render_workbench_contains_core_views_and_risk_text(self) -> None:
        bundles = [
            InputBundle.from_dict(load_json(ROOT / "harness" / "scenarios" / name))
            for name in (
                "rebound_outflow.json",
                "high_turnover_distribution.json",
                "trend_damage_shrink.json",
            )
        ]
        analysis = analyze_bundle(bundles[0]).to_dict()
        scan = scan_bundles(bundles, as_of_date="2026-06-19").to_dict()
        backtest = run_backtest(BacktestSpec.from_dict(load_backtest_fixture())).to_dict()

        html = render_workbench(analysis, scan, backtest)

        self.assertIn("A股风险拆解工作台", html)
        self.assertIn("单票拆解", html)
        self.assertIn("扫描榜单", html)
        self.assertIn("回测摘要", html)
        self.assertIn("价格反弹 + 主力净流出", html)
        self.assertIn("高位 + 巨量换手 + 放量不涨", html)
        self.assertIn("3日", html)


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
