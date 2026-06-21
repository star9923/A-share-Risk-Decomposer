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
):
    src_text = str(src)
    if src.exists() and src_text not in sys.path:
        sys.path.insert(0, src_text)

from a_share_risk_adapters.tencent import fetch_symbol
from a_share_risk_domain.models import InputBundle
from a_share_risk_domain.storage import SQLiteSnapshotStore


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch Tencent market data and store normalized rows in SQLite.")
    parser.add_argument("symbols", nargs="+")
    parser.add_argument("--db", default=str(ROOT / "data" / "a_share_risk.db"))
    parser.add_argument("--days", type=int, default=80)
    parser.add_argument("--adjust", choices=("qfq", "hfq", "none"), default="qfq")
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args(argv)

    store = SQLiteSnapshotStore(Path(args.db))
    store.initialize()
    ingested = []
    for symbol in args.symbols:
        raw = fetch_symbol(symbol, days=args.days, adjust=args.adjust, timeout=args.timeout)
        if not raw["kline_days"]:
            raise ValueError(f"no kline rows returned for {symbol}")
        bundle = InputBundle.from_dict(
            {
                "symbol": raw["symbol"],
                "as_of_date": raw["kline_days"][-1]["date"],
                "quote": raw["quote"],
                "kline_days": raw["kline_days"],
                "capital": {},
                "logic": {},
                "research_note": "",
            }
        )
        store.save_input_bundle(bundle, source="tencent", raw_payload=raw)
        ingested.append({"symbol": bundle.symbol, "as_of_date": bundle.as_of_date})

    print(json.dumps({"ingested": ingested, "db_path": args.db}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

