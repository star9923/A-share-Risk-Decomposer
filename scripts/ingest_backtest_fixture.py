#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
for src in (
    ROOT / "packages" / "domain" / "src",
):
    src_text = str(src)
    if src.exists() and src_text not in sys.path:
        sys.path.insert(0, src_text)

from a_share_risk_domain.models import InputBundle, MarketBar
from a_share_risk_domain.storage import SQLiteSnapshotStore


def main(argv: list[str] | None = None) -> int:
    args = argv or sys.argv[1:]
    spec_path = Path(args[0]) if args else ROOT / "harness" / "backtests" / "sample_backtest.json"
    db_path = Path(args[1]) if len(args) > 1 else ROOT / "data" / "a_share_risk.db"

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    store = SQLiteSnapshotStore(db_path)
    store.initialize()
    ingested: list[dict[str, Any]] = []
    for case in spec.get("cases", []):
        scenario_path = (spec_path.parent / case["scenario_file"]).resolve()
        base_payload = json.loads(scenario_path.read_text(encoding="utf-8"))
        base_bundle = InputBundle.from_dict(base_payload)
        store.save_input_bundle(base_bundle, source="backtest-fixture-base", raw_payload=base_payload)

        future_rows = case.get("future_closes", [])
        if future_rows:
            extended_payload = build_extended_payload(base_payload, future_rows)
            store.save_input_bundle(
                InputBundle.from_dict(extended_payload),
                source="backtest-fixture-history",
                raw_payload=extended_payload,
            )
        ingested.append(
            {
                "symbol": base_bundle.symbol,
                "as_of_date": base_bundle.as_of_date,
                "future_rows": len(future_rows),
            }
        )

    print(json.dumps({"ingested": ingested, "db_path": str(db_path)}, ensure_ascii=False, indent=2))
    return 0


def build_extended_payload(base_payload: dict[str, Any], future_rows: list[dict[str, Any]]) -> dict[str, Any]:
    last_future = MarketBar.from_dict(future_rows[-1])
    prev_future = MarketBar.from_dict(future_rows[-2]) if len(future_rows) >= 2 else None
    quote = {
        **base_payload["quote"],
        "price": last_future.close,
        "prev_close": prev_future.close if prev_future is not None else base_payload["quote"]["price"],
    }
    return {
        **base_payload,
        "as_of_date": last_future.date,
        "quote": quote,
        "kline_days": base_payload["kline_days"] + future_rows,
    }


if __name__ == "__main__":
    raise SystemExit(main())

