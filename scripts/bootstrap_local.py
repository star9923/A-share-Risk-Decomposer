#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
for src in (
    ROOT / "apps" / "api" / "src",
    ROOT / "packages" / "domain" / "src",
    ROOT / "packages" / "adapters" / "src",
    ROOT / "packages" / "rules" / "src",
    ROOT / "packages" / "llm" / "src",
    ROOT / "packages" / "reports" / "src",
):
    src_text = str(src)
    if src.exists() and src_text not in sys.path:
        sys.path.insert(0, src_text)

from a_share_risk_api.service import AShareRiskApiService
from a_share_risk_reports.workbench import render_workbench


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prepare a reproducible local A-share risk workbench.")
    parser.add_argument("--symbol", default="600001")
    parser.add_argument("--as-of-date", default="2026-06-19")
    parser.add_argument("--db", default=str(ROOT / "data" / "a_share_risk.db"))
    parser.add_argument("--output", default=str(ROOT / "data" / "workbench.html"))
    parser.add_argument("--manifest", default=str(ROOT / "data" / "bootstrap_manifest.json"))
    parser.add_argument("--scenario-dir", default=str(ROOT / "harness" / "scenarios"))
    parser.add_argument("--contract-dir", default=str(ROOT / "harness" / "contracts"))
    parser.add_argument("--backtest-spec", default=str(ROOT / "harness" / "backtests" / "sample_backtest.json"))
    parser.add_argument("--windows", default="3,5")
    parser.add_argument("--lookback-days", type=int, default=80)
    args = parser.parse_args(argv)

    windows = [int(item) for item in args.windows.split(",") if item]
    service = AShareRiskApiService.from_db_path(Path(args.db))

    scenario_payloads = load_json_dir(Path(args.scenario_dir))
    contract_payloads = load_json_dir(Path(args.contract_dir))
    backtest_history_payloads = build_future_history_payloads(Path(args.backtest_spec))

    ingest_result = service.ingest_bundles({"source": "bootstrap-fixture", "bundles": scenario_payloads})
    contract_result = service.ingest_contracts({"contracts": contract_payloads})
    history_result = service.ingest_bundles({"source": "bootstrap-backtest-history", "bundles": backtest_history_payloads})
    analysis = service.run_analysis_from_db(
        {
            "symbol": args.symbol,
            "as_of_date": args.as_of_date,
            "lookback_days": args.lookback_days,
        }
    )
    scan = service.run_scan_from_db({"as_of_date": args.as_of_date, "lookback_days": args.lookback_days})
    backtest = service.run_backtest_from_db(
        {
            "as_of_date": args.as_of_date,
            "holding_windows": windows,
            "name": "bootstrap-backtest",
            "lookback_days": args.lookback_days,
        }
    )

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_workbench(analysis, scan, backtest), encoding="utf-8")

    manifest = build_manifest(
        args=args,
        ingest_result=ingest_result,
        contract_result=contract_result,
        history_result=history_result,
        analysis=analysis,
        scan=scan,
        backtest=backtest,
        output_path=output_path,
    )
    manifest_path = Path(args.manifest)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


def build_manifest(
    *,
    args: argparse.Namespace,
    ingest_result: dict[str, Any],
    contract_result: dict[str, Any],
    history_result: dict[str, Any],
    analysis: dict[str, Any],
    scan: dict[str, Any],
    backtest: dict[str, Any],
    output_path: Path,
) -> dict[str, Any]:
    scores = analysis.get("scores", {})
    return {
        "db_path": str(Path(args.db)),
        "workbench_path": str(output_path),
        "manifest_path": str(Path(args.manifest)),
        "ingestion": {
            "fixtures": ingest_result,
            "contracts": contract_result,
            "backtest_history": history_result,
        },
        "analysis": {
            "symbol": analysis.get("symbol"),
            "as_of_date": analysis.get("as_of_date"),
            "classification": analysis.get("classification"),
            "composite_risk": scores.get("composite_risk"),
            "risk_flags": analysis.get("risk_flags", []),
        },
        "scan": {
            "as_of_date": scan.get("as_of_date"),
            "universe_size": scan.get("universe_size"),
            "bucket_counts": {
                name: len(items)
                for name, items in scan.get("buckets", {}).items()
            },
        },
        "backtest": {
            "run_id": backtest.get("run_id"),
            "case_count": backtest.get("case_count"),
            "holding_windows": backtest.get("holding_windows"),
        },
        "next_steps": {
            "serve_api": f"python3 scripts/serve_api.py --db {args.db}",
            "web_env": "A_SHARE_API_BASE_URL=http://127.0.0.1:8000",
            "workbench": str(output_path),
        },
    }


def load_json_dir(path: Path) -> list[dict[str, Any]]:
    return [load_json(item) for item in sorted(path.glob("*.json"))]


def build_future_history_payloads(spec_path: Path) -> list[dict[str, Any]]:
    spec = load_json(spec_path)
    payloads = []
    for case in spec.get("cases", []):
        scenario_path = (spec_path.parent / case["scenario_file"]).resolve()
        base_payload = load_json(scenario_path)
        future_rows = case.get("future_closes", [])
        if future_rows:
            payloads.append(build_extended_payload(base_payload, future_rows))
    return payloads


def build_extended_payload(base_payload: dict[str, Any], future_rows: list[dict[str, Any]]) -> dict[str, Any]:
    last_future = future_rows[-1]
    previous_close = future_rows[-2]["close"] if len(future_rows) >= 2 else base_payload["quote"]["price"]
    return {
        **base_payload,
        "as_of_date": last_future["date"],
        "quote": {
            **base_payload["quote"],
            "price": last_future["close"],
            "prev_close": previous_close,
        },
        "kline_days": base_payload["kline_days"] + future_rows,
    }


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    raise SystemExit(main())
