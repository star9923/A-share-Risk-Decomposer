#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
for src in (
    ROOT / "packages" / "domain" / "src",
    ROOT / "packages" / "rules" / "src",
    ROOT / "packages" / "llm" / "src",
):
    src_text = str(src)
    if src.exists() and src_text not in sys.path:
        sys.path.insert(0, src_text)

from a_share_risk_domain.storage import SQLiteSnapshotStore
from a_share_risk_rules.backtest import run_backtest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a backtest from SQLite market_daily rows.")
    parser.add_argument("as_of_date")
    parser.add_argument("--db", default=str(ROOT / "data" / "a_share_risk.db"))
    parser.add_argument("--name", default="db-backtest")
    parser.add_argument("--windows", default="3,5,10,20", help="Comma-separated holding windows")
    parser.add_argument("--symbols", default="", help="Optional comma-separated symbols")
    parser.add_argument("--lookback-days", type=int, default=80)
    args = parser.parse_args(argv)

    holding_windows = [int(item) for item in args.windows.split(",") if item]
    symbols = [item.strip() for item in args.symbols.split(",") if item.strip()] or None
    store = SQLiteSnapshotStore(Path(args.db))
    store.initialize()
    spec = store.build_backtest_spec_from_db(
        as_of_date=args.as_of_date,
        holding_windows=holding_windows,
        name=args.name,
        symbols=symbols,
        lookback_days=args.lookback_days,
    )
    result = run_backtest(spec)
    store.save_backtest_result(result)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

