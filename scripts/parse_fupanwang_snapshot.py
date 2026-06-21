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

from a_share_risk_adapters.fupanwang import snapshot_to_contracts
from a_share_risk_api.service import AShareRiskApiService


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Parse replayable fupanwang snapshots into adapter contracts.")
    parser.add_argument("snapshot_path", nargs="?", default=str(ROOT / "harness" / "fupanwang_snapshots"))
    parser.add_argument("--db", help="If provided, ingest parsed contracts into this SQLite database.")
    parser.add_argument("--compact", action="store_true")
    args = parser.parse_args(argv)

    contracts = []
    for snapshot in load_snapshots(Path(args.snapshot_path)):
        contracts.extend(snapshot_to_contracts(snapshot))

    result: dict[str, object] = {"contracts": contracts}
    if args.db:
        service = AShareRiskApiService.from_db_path(Path(args.db))
        result["ingest"] = service.ingest_contracts({"contracts": contracts})

    print(json.dumps(result, ensure_ascii=False, indent=None if args.compact else 2))
    return 0


def load_snapshots(path: Path) -> list[dict]:
    paths = sorted(path.glob("*.json")) if path.is_dir() else [path]
    return [json.loads(item.read_text(encoding="utf-8")) for item in paths]


if __name__ == "__main__":
    raise SystemExit(main())
