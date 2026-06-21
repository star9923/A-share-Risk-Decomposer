#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
for src in (
    ROOT / "packages" / "domain" / "src",
    ROOT / "packages" / "adapters" / "src",
):
    src_text = str(src)
    if src.exists() and src_text not in sys.path:
        sys.path.insert(0, src_text)

from a_share_risk_adapters.contracts import parse_contract
from a_share_risk_domain.storage import SQLiteSnapshotStore


def main(argv: list[str] | None = None) -> int:
    args = argv or sys.argv[1:]
    contract_path = Path(args[0]) if args else ROOT / "harness" / "contracts"
    db_path = Path(args[1]) if len(args) > 1 else ROOT / "data" / "a_share_risk.db"

    store = SQLiteSnapshotStore(db_path)
    store.initialize()
    paths = sorted(contract_path.glob("*.json")) if contract_path.is_dir() else [contract_path]
    applied: list[dict[str, str]] = []
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        parsed = parse_contract(data)
        if parsed.capital is not None:
            store.save_capital_snapshot(
                symbol=parsed.contract.symbol,
                as_of_date=parsed.contract.as_of_date,
                capital=parsed.capital,
                source=parsed.contract.source,
                raw_payload=data,
            )
        if parsed.logic is not None:
            store.save_logic_snapshot(
                symbol=parsed.contract.symbol,
                as_of_date=parsed.contract.as_of_date,
                logic=parsed.logic,
                research_note=parsed.research_note,
                source=parsed.contract.source,
                raw_payload=data,
            )
        applied.append(
            {
                "file": str(path),
                "source": parsed.contract.source,
                "kind": parsed.contract.kind,
                "symbol": parsed.contract.symbol,
                "as_of_date": parsed.contract.as_of_date,
            }
        )

    print(json.dumps({"applied": applied, "db_path": str(db_path)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

