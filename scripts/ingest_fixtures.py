#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
for src in (
    ROOT / "packages" / "domain" / "src",
):
    src_text = str(src)
    if src.exists() and src_text not in sys.path:
        sys.path.insert(0, src_text)

from a_share_risk_domain.models import InputBundle
from a_share_risk_domain.storage import SQLiteSnapshotStore


def main(argv: list[str] | None = None) -> int:
    args = argv or sys.argv[1:]
    scenario_dir = Path(args[0]) if args else ROOT / "harness" / "scenarios"
    db_path = Path(args[1]) if len(args) > 1 else ROOT / "data" / "a_share_risk.db"

    store = SQLiteSnapshotStore(db_path)
    store.initialize()
    ingested = 0
    for path in sorted(scenario_dir.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        bundle = InputBundle.from_dict(payload)
        store.save_input_bundle(bundle, source="fixture", raw_payload=payload)
        ingested += 1

    print(json.dumps({"ingested": ingested, "db_path": str(db_path)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

