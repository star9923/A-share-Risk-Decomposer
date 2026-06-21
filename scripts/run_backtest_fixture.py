#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
for src in (
    ROOT / "packages" / "domain" / "src",
    ROOT / "packages" / "rules" / "src",
    ROOT / "packages" / "llm" / "src",
):
    src_text = str(src)
    if src.exists() and src_text not in sys.path:
        sys.path.insert(0, src_text)

from a_share_risk_domain.models import BacktestSpec
from a_share_risk_domain.storage import SQLiteSnapshotStore
from a_share_risk_rules.backtest import run_backtest


def main(argv: list[str] | None = None) -> int:
    args = argv or sys.argv[1:]
    spec_path = Path(args[0]) if args else ROOT / "harness" / "backtests" / "sample_backtest.json"
    db_path = Path(args[1]) if len(args) > 1 else None
    payload = expand_scenario_refs(json.loads(spec_path.read_text(encoding="utf-8")), spec_path.parent)
    result = run_backtest(BacktestSpec.from_dict(payload))
    if db_path is not None:
        store = SQLiteSnapshotStore(db_path)
        store.initialize()
        store.save_backtest_result(result)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    return 0


def expand_scenario_refs(payload: dict[str, Any], base_dir: Path) -> dict[str, Any]:
    cases = []
    for case in payload.get("cases", []):
        if "scenario_file" in case:
            scenario_path = (base_dir / case["scenario_file"]).resolve()
            bundle = json.loads(scenario_path.read_text(encoding="utf-8"))
        else:
            bundle = case["bundle"]
        cases.append({"bundle": bundle, "future_closes": case.get("future_closes", [])})
    return {**payload, "cases": cases}


if __name__ == "__main__":
    raise SystemExit(main())

