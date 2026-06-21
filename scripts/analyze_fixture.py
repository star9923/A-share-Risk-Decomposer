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
from a_share_risk_rules.engine import analyze_bundle


def main(argv: list[str] | None = None) -> int:
    args = argv or sys.argv[1:]
    if not args:
        print("usage: python3 scripts/analyze_fixture.py <fixture.json>", file=sys.stderr)
        return 1

    fixture_path = Path(args[0])
    payload = json.loads(fixture_path.read_text(encoding="utf-8"))
    bundle = InputBundle.from_dict(payload)
    snapshot = analyze_bundle(bundle)
    print(json.dumps(snapshot.to_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

