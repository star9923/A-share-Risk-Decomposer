#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
for src in (
    ROOT / "packages" / "adapters" / "src",
    ROOT / "packages" / "domain" / "src",
    ROOT / "packages" / "rules" / "src",
    ROOT / "packages" / "llm" / "src",
):
    src_text = str(src)
    if src.exists() and src_text not in sys.path:
        sys.path.insert(0, src_text)

from a_share_risk_adapters.tencent_batch import ingest_tencent_universe
from a_share_risk_domain.storage import SQLiteSnapshotStore
from a_share_risk_rules.batch_backtest import run_backtest_dates, select_backtest_dates


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run batch historical backtests from SQLite market_daily rows.")
    parser.add_argument("--db", default=str(ROOT / "data" / "a_share_risk.db"))
    parser.add_argument("--universe", help="Optional symbol universe to fetch from Tencent before running the batch.")
    parser.add_argument("--days", type=int, default=120)
    parser.add_argument("--adjust", choices=("qfq", "hfq", "none"), default="qfq")
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--fail-fast", action="store_true")
    parser.add_argument("--dates", default="", help="Comma-separated as-of dates. If omitted, dates are selected from SQLite.")
    parser.add_argument("--start-date")
    parser.add_argument("--end-date")
    parser.add_argument("--max-dates", type=int)
    parser.add_argument("--min-symbols", type=int, default=1)
    parser.add_argument("--min-cases", type=int, default=1)
    parser.add_argument("--allow-incomplete-future", action="store_true")
    parser.add_argument("--symbols", default="", help="Optional comma-separated symbols inside the stored universe.")
    parser.add_argument("--windows", default="3,5,10,20", help="Comma-separated holding windows.")
    parser.add_argument("--lookback-days", type=int, default=80)
    parser.add_argument("--name", default="db-batch-backtest")
    parser.add_argument("--no-save", action="store_true")
    parser.add_argument("--compact", action="store_true")
    args = parser.parse_args(argv)

    db_path = Path(args.db)
    ingestion = None
    if args.universe:
        ingestion = ingest_tencent_universe(
            universe_path=Path(args.universe),
            db_path=db_path,
            days=args.days,
            adjust=args.adjust,
            timeout=args.timeout,
            continue_on_error=not args.fail_fast,
        )

    store = SQLiteSnapshotStore(db_path)
    store.initialize()
    holding_windows = parse_int_list(args.windows)
    explicit_dates = parse_str_list(args.dates) or None
    selected_dates = select_backtest_dates(
        store,
        start_date=args.start_date,
        end_date=args.end_date,
        explicit_dates=explicit_dates,
        min_symbols=args.min_symbols,
        max_dates=args.max_dates,
        require_future_days=0 if args.allow_incomplete_future else max(holding_windows),
    )
    result = run_backtest_dates(
        store,
        as_of_dates=selected_dates,
        holding_windows=holding_windows,
        name=args.name,
        symbols=parse_str_list(args.symbols) or None,
        lookback_days=args.lookback_days,
        min_cases=args.min_cases,
        save=not args.no_save,
    )
    output = {
        "db_path": str(db_path),
        "ingestion": ingestion,
        "selected_dates": selected_dates,
        "batch_backtest": result,
    }
    print(json.dumps(output, ensure_ascii=False, indent=None if args.compact else 2))
    return 1 if ingestion and ingestion["failed"] and args.fail_fast else 0


def parse_int_list(value: str) -> list[int]:
    return [int(item.strip()) for item in value.split(",") if item.strip()]


def parse_str_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


if __name__ == "__main__":
    raise SystemExit(main())
