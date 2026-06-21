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

from a_share_risk_domain.models import InputBundle
from a_share_risk_domain.storage import SQLiteSnapshotStore
from a_share_risk_rules.scanner import scan_bundles


def main(argv: list[str] | None = None) -> int:
    args = argv or sys.argv[1:]
    scenario_dir = Path(args[0]) if args else ROOT / "harness" / "scenarios"
    db_path = Path(args[1]) if len(args) > 1 else None

    bundles = [
        InputBundle.from_dict(json.loads(path.read_text(encoding="utf-8")))
        for path in sorted(scenario_dir.glob("*.json"))
    ]
    result = scan_bundles(bundles)
    if db_path is not None:
        store = SQLiteSnapshotStore(db_path)
        store.initialize()
        store.save_scan_result(result)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

