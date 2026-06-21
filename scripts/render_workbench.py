#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
for src in (
    ROOT / "packages" / "domain" / "src",
    ROOT / "packages" / "rules" / "src",
    ROOT / "packages" / "llm" / "src",
    ROOT / "packages" / "reports" / "src",
):
    src_text = str(src)
    if src.exists() and src_text not in sys.path:
        sys.path.insert(0, src_text)

from a_share_risk_domain.storage import SQLiteSnapshotStore
from a_share_risk_reports.workbench import render_workbench
from a_share_risk_rules.backtest import run_backtest
from a_share_risk_rules.engine import analyze_bundle
from a_share_risk_rules.scanner import scan_bundles


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render a static local workbench HTML file from SQLite data.")
    parser.add_argument("symbol")
    parser.add_argument("as_of_date")
    parser.add_argument("--db", default=str(ROOT / "data" / "a_share_risk.db"))
    parser.add_argument("--output", default=str(ROOT / "data" / "workbench.html"))
    parser.add_argument("--windows", default="3,5", help="Comma-separated backtest windows")
    parser.add_argument("--lookback-days", type=int, default=80)
    args = parser.parse_args(argv)

    windows = [int(item) for item in args.windows.split(",") if item]
    store = SQLiteSnapshotStore(Path(args.db))
    store.initialize()
    bundle = store.get_input_bundle(args.symbol, args.as_of_date, lookback_days=args.lookback_days)
    if bundle is None:
        print(f"input bundle not found for {args.symbol} {args.as_of_date}", file=sys.stderr)
        return 2

    analysis = analyze_bundle(bundle)
    store.save_snapshot(analysis)
    scan = scan_bundles(store.list_input_bundles(args.as_of_date, lookback_days=args.lookback_days), as_of_date=args.as_of_date)
    store.save_scan_result(scan)
    spec = store.build_backtest_spec_from_db(
        as_of_date=args.as_of_date,
        holding_windows=windows,
        name="workbench-backtest",
        lookback_days=args.lookback_days,
    )
    backtest = run_backtest(spec)
    store.save_backtest_result(backtest)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        render_workbench(analysis.to_dict(), scan.to_dict(), backtest.to_dict()),
        encoding="utf-8",
    )
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

