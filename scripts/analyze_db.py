#!/usr/bin/env python3
from __future__ import annotations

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
from a_share_risk_rules.engine import analyze_bundle


def main(argv: list[str] | None = None) -> int:
    args = argv or sys.argv[1:]
    if len(args) < 2:
        print("usage: python3 scripts/analyze_db.py <symbol> <as_of_date> [db_path]", file=sys.stderr)
        return 1
    symbol = args[0]
    as_of_date = args[1]
    db_path = Path(args[2]) if len(args) > 2 else ROOT / "data" / "a_share_risk.db"

    store = SQLiteSnapshotStore(db_path)
    store.initialize()
    bundle = store.get_input_bundle(symbol, as_of_date)
    if bundle is None:
        print(f"input bundle not found for {symbol} {as_of_date}", file=sys.stderr)
        return 2
    snapshot = analyze_bundle(bundle)
    store.save_snapshot(snapshot)
    print(json.dumps(snapshot.to_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

