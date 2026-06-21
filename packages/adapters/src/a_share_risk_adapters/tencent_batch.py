from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from a_share_risk_adapters.tencent import fetch_symbol
from a_share_risk_adapters.universe import load_universe_symbols
from a_share_risk_domain.models import InputBundle
from a_share_risk_domain.storage import SQLiteSnapshotStore


FetchSymbol = Callable[..., dict[str, Any]]


def ingest_tencent_universe(
    *,
    universe_path: str | Path,
    db_path: str | Path,
    days: int = 80,
    adjust: str = "qfq",
    timeout: float = 10.0,
    continue_on_error: bool = True,
    fetcher: FetchSymbol = fetch_symbol,
) -> dict[str, Any]:
    symbols = load_universe_symbols(universe_path)
    store = SQLiteSnapshotStore(Path(db_path))
    store.initialize()
    ingested: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []

    for symbol in symbols:
        try:
            raw = fetcher(symbol=symbol, days=days, adjust=adjust, timeout=timeout)
            bundle = input_bundle_from_tencent_raw(raw)
            store.save_input_bundle(bundle, source="tencent", raw_payload=raw)
            ingested.append({"symbol": bundle.symbol, "as_of_date": bundle.as_of_date})
        except Exception as exc:
            failed.append({"symbol": symbol, "error": str(exc)})
            if not continue_on_error:
                raise

    return {
        "db_path": str(Path(db_path)),
        "universe_path": str(Path(universe_path)),
        "requested": len(symbols),
        "ingested": ingested,
        "failed": failed,
    }


def input_bundle_from_tencent_raw(raw: dict[str, Any]) -> InputBundle:
    kline_days = raw.get("kline_days", [])
    if not kline_days:
        raise ValueError(f"no kline rows returned for {raw.get('symbol', '<unknown>')}")
    quote = dict(raw["quote"])
    quote.setdefault("code", raw.get("symbol", quote.get("code", "")))
    return InputBundle.from_dict(
        {
            "symbol": str(raw.get("symbol") or quote.get("code")),
            "as_of_date": str(kline_days[-1]["date"]),
            "quote": quote,
            "kline_days": kline_days,
            "capital": {},
            "logic": {},
            "research_note": "",
        }
    )
