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

from a_share_risk_adapters.tencent_batch import ingest_tencent_universe


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch a symbol universe from Tencent and store normalized rows in SQLite.")
    parser.add_argument("universe_path", help="Text/CSV/JSON file containing A-share symbols.")
    parser.add_argument("--db", default=str(ROOT / "data" / "a_share_risk.db"))
    parser.add_argument("--days", type=int, default=80)
    parser.add_argument("--adjust", choices=("qfq", "hfq", "none"), default="qfq")
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--fail-fast", action="store_true")
    parser.add_argument("--compact", action="store_true")
    args = parser.parse_args(argv)

    result = ingest_tencent_universe(
        universe_path=Path(args.universe_path),
        db_path=Path(args.db),
        days=args.days,
        adjust=args.adjust,
        timeout=args.timeout,
        continue_on_error=not args.fail_fast,
    )
    print(json.dumps(result, ensure_ascii=False, indent=None if args.compact else 2))
    return 1 if result["failed"] and args.fail_fast else 0


if __name__ == "__main__":
    raise SystemExit(main())
