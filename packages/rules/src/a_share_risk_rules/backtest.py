from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from statistics import mean
from typing import Any

from a_share_risk_domain.models import BacktestResult, BacktestSpec, BacktestTrade
from a_share_risk_rules.engine import analyze_bundle, pct_change


def run_backtest(spec: BacktestSpec) -> BacktestResult:
    trades: list[BacktestTrade] = []
    for case in spec.cases:
        snapshot = analyze_bundle(case.bundle)
        entry_close = case.bundle.kline_days[-1].close
        returns_pct: dict[str, float | None] = {}
        for window in spec.holding_windows:
            future_bar = case.future_closes[window - 1] if len(case.future_closes) >= window else None
            returns_pct[str(window)] = (
                pct_change(entry_close, future_bar.close)
                if future_bar is not None
                else None
            )
        trades.append(
            BacktestTrade(
                symbol=case.bundle.symbol,
                as_of_date=case.bundle.as_of_date,
                classification=snapshot.classification,
                composite_risk=snapshot.scores["composite_risk"],
                risk_flags=snapshot.risk_flags,
                entry_close=entry_close,
                returns_pct=returns_pct,
            )
        )

    return BacktestResult(
        run_id=build_run_id(spec),
        name=spec.name,
        signal_version=spec.signal_version,
        case_count=len(spec.cases),
        holding_windows=spec.holding_windows,
        trades=trades,
        summary=summarize_trades(trades, spec.holding_windows),
    )


def summarize_trades(trades: list[BacktestTrade], holding_windows: list[int]) -> dict[str, Any]:
    return {
        "overall": summarize_group(trades, holding_windows),
        "by_classification": {
            classification: summarize_group(group, holding_windows)
            for classification, group in group_by_classification(trades).items()
        },
        "by_risk_flag": {
            flag: summarize_group(group, holding_windows)
            for flag, group in group_by_flag(trades).items()
        },
    }


def summarize_group(trades: list[BacktestTrade], holding_windows: list[int]) -> dict[str, Any]:
    result: dict[str, Any] = {"count": len(trades)}
    for window in holding_windows:
        key = str(window)
        values = [
            trade.returns_pct[key]
            for trade in trades
            if trade.returns_pct.get(key) is not None
        ]
        result[f"window_{key}"] = {
            "sample_size": len(values),
            "avg_return_pct": round(mean(values), 4) if values else None,
            "win_rate_pct": round(sum(1 for value in values if value > 0) / len(values) * 100, 2) if values else None,
            "worst_return_pct": round(min(values), 4) if values else None,
            "best_return_pct": round(max(values), 4) if values else None,
        }
    return result


def group_by_classification(trades: list[BacktestTrade]) -> dict[str, list[BacktestTrade]]:
    grouped: dict[str, list[BacktestTrade]] = defaultdict(list)
    for trade in trades:
        grouped[trade.classification].append(trade)
    return dict(grouped)


def group_by_flag(trades: list[BacktestTrade]) -> dict[str, list[BacktestTrade]]:
    grouped: dict[str, list[BacktestTrade]] = defaultdict(list)
    for trade in trades:
        for flag in trade.risk_flags:
            grouped[flag].append(trade)
    return dict(grouped)


def build_run_id(spec: BacktestSpec) -> str:
    payload = {
        "name": spec.name,
        "signal_version": spec.signal_version,
        "holding_windows": spec.holding_windows,
        "cases": [
            {
                "symbol": case.bundle.symbol,
                "as_of_date": case.bundle.as_of_date,
                "future_dates": [bar.date for bar in case.future_closes],
            }
            for case in spec.cases
        ],
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:16]

