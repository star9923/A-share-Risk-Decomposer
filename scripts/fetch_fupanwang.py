#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
for src in (
    ROOT / "apps" / "api" / "src",
    ROOT / "packages" / "adapters" / "src",
    ROOT / "packages" / "domain" / "src",
    ROOT / "packages" / "rules" / "src",
    ROOT / "packages" / "llm" / "src",
):
    src_text = str(src)
    if src.exists() and src_text not in sys.path:
        sys.path.insert(0, src_text)

from a_share_risk_adapters.fupanwang_live import fetch_fupanwang_contracts
from a_share_risk_api.service import AShareRiskApiService


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch a live fupanwang page/API and emit adapter contracts.")
    parser.add_argument("target", help="A 6-digit A-share symbol or a full URL/file URL.")
    parser.add_argument("--symbol", help="Override symbol when target URL does not contain a 6-digit code.")
    parser.add_argument("--as-of-date", help="Use this date when the source does not expose a page date.")
    parser.add_argument("--db", help="If provided, ingest parsed contracts into this SQLite database.")
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--compact", action="store_true")
    args = parser.parse_args(argv)

    symbol, url = split_target(args.target, args.symbol)
    fetched = fetch_fupanwang_contracts(
        symbol=symbol,
        url=url,
        as_of_date=args.as_of_date,
        timeout=args.timeout,
    )

    result: dict[str, object] = fetched.to_dict()
    if args.db:
        service = AShareRiskApiService.from_db_path(Path(args.db))
        result["ingest"] = service.ingest_contracts({"contracts": fetched.contracts})

    print(json.dumps(result, ensure_ascii=False, indent=None if args.compact else 2))
    return 0


def split_target(target: str, symbol_override: str | None) -> tuple[str | None, str | None]:
    if "://" in target:
        return symbol_override, target
    return symbol_override or target, None


if __name__ == "__main__":
    raise SystemExit(main())
