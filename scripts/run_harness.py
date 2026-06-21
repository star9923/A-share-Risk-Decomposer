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


def main() -> int:
    scenario_dir = ROOT / "harness" / "scenarios"
    expected_dir = ROOT / "harness" / "expected"
    failures: list[str] = []

    for scenario_path in sorted(scenario_dir.glob("*.json")):
        expected_path = expected_dir / scenario_path.name
        scenario = json.loads(scenario_path.read_text(encoding="utf-8"))
        expected = json.loads(expected_path.read_text(encoding="utf-8"))
        snapshot = analyze_bundle(InputBundle.from_dict(scenario)).to_dict()

        if snapshot["classification"] != expected["classification"]:
            failures.append(
                f"{scenario_path.name}: classification {snapshot['classification']} != {expected['classification']}"
            )

        for flag in expected["must_include_flags"]:
            if flag not in snapshot["risk_flags"]:
                failures.append(f"{scenario_path.name}: missing risk flag {flag}")

        for phrase in expected["must_include_narrative"]:
            if phrase not in snapshot["narrative"]:
                failures.append(f"{scenario_path.name}: narrative missing phrase {phrase}")

    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        return 1

    print("Harness passed for all scenarios.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

