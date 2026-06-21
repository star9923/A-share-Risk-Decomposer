from __future__ import annotations

from typing import Any

from a_share_risk_domain.storage import SQLiteSnapshotStore
from a_share_risk_rules.backtest import run_backtest, summarize_trades


def select_backtest_dates(
    store: SQLiteSnapshotStore,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    explicit_dates: list[str] | None = None,
    min_symbols: int = 1,
    max_dates: int | None = None,
    require_future_days: int = 0,
) -> list[str]:
    dates = explicit_dates or store.list_market_dates(
        start_date=start_date,
        end_date=end_date,
        min_symbols=min_symbols,
    )
    if require_future_days > 0:
        all_dates = store.list_market_dates(start_date=start_date, end_date=None, min_symbols=1)
        future_counts = {
            item: sum(1 for future_date in all_dates if future_date > item)
            for item in dates
        }
        dates = [item for item in dates if future_counts.get(item, 0) >= require_future_days]
    return dates[:max_dates] if max_dates is not None else dates


def run_backtest_dates(
    store: SQLiteSnapshotStore,
    *,
    as_of_dates: list[str],
    holding_windows: list[int],
    name: str = "db-batch-backtest",
    signal_version: str = "v0",
    symbols: list[str] | None = None,
    lookback_days: int = 80,
    min_cases: int = 1,
    save: bool = True,
) -> dict[str, Any]:
    if not holding_windows:
        raise ValueError("holding_windows must not be empty")

    completed: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    all_trades = []

    for as_of_date in as_of_dates:
        spec = store.build_backtest_spec_from_db(
            as_of_date=as_of_date,
            holding_windows=holding_windows,
            name=f"{name}:{as_of_date}",
            signal_version=signal_version,
            symbols=symbols,
            lookback_days=lookback_days,
        )
        result = run_backtest(spec)
        if result.case_count < min_cases:
            skipped.append({"as_of_date": as_of_date, "case_count": result.case_count, "reason": "below_min_cases"})
            continue
        if save:
            store.save_backtest_result(result)
        all_trades.extend(result.trades)
        completed.append(
            {
                "as_of_date": as_of_date,
                "run_id": result.run_id,
                "case_count": result.case_count,
                "summary": result.summary,
            }
        )

    return {
        "name": name,
        "signal_version": signal_version,
        "holding_windows": holding_windows,
        "requested_dates": as_of_dates,
        "completed_dates": [item["as_of_date"] for item in completed],
        "skipped_dates": skipped,
        "run_ids": [item["run_id"] for item in completed],
        "total_cases": sum(item["case_count"] for item in completed),
        "summary": summarize_trades(all_trades, holding_windows),
        "results": completed,
    }
