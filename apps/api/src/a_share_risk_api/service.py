from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable

from a_share_risk_adapters.contracts import parse_contract
from a_share_risk_adapters.tencent import fetch_symbol
from a_share_risk_adapters.tencent_batch import input_bundle_from_tencent_raw
from a_share_risk_domain.models import BacktestSpec, InputBundle
from a_share_risk_domain.storage import SQLiteSnapshotStore
from a_share_risk_llm.ai import enhance_with_configured_ai, fallback_model_catalog, fetch_model_list, test_chat_connection
from a_share_risk_rules.backtest import run_backtest
from a_share_risk_rules.engine import analyze_bundle
from a_share_risk_rules.scanner import scan_bundles


FetchSymbol = Callable[..., dict[str, Any]]


class ApiNotFoundError(Exception):
    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class AShareRiskApiService:
    def __init__(self, store: SQLiteSnapshotStore, fetcher: FetchSymbol = fetch_symbol) -> None:
        self.store = store
        self.fetcher = fetcher
        self.store.initialize()

    @classmethod
    def from_db_path(cls, db_path: str | Path, fetcher: FetchSymbol = fetch_symbol) -> "AShareRiskApiService":
        return cls(SQLiteSnapshotStore(Path(db_path)), fetcher=fetcher)

    def health(self) -> dict[str, str]:
        return {"status": "ok"}

    def get_llm_settings(self) -> dict[str, Any]:
        return self.store.get_llm_settings(include_secret=False)

    def save_llm_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.store.save_llm_settings(payload)

    def fetch_llm_models(self, payload: dict[str, Any]) -> dict[str, Any]:
        current = self.store.get_llm_settings(include_secret=True)
        api_endpoint = str(payload.get("api_endpoint") or current.get("api_endpoint") or "").strip()
        models_endpoint = str(payload.get("models_endpoint") or current.get("models_endpoint") or "").strip()
        api_key = str(payload.get("api_key") or current.get("api_key") or "").strip()
        if not api_endpoint:
            raise ValueError("api_endpoint is required to fetch model list")
        if not api_key:
            raise ValueError("api_key is required to fetch model list")
        try:
            models = fetch_model_list(
                api_key=api_key,
                api_endpoint=api_endpoint,
                models_endpoint=models_endpoint,
                send_user_agent=bool(payload.get("send_user_agent", current.get("send_user_agent", False))),
                timeout=float(payload.get("timeout", 20.0)),
            )
            return {"models": models, "source": "provider"}
        except RuntimeError as exc:
            fallback_models = fallback_model_catalog(
                api_endpoint,
                existing_models=payload.get("models") or current.get("models"),
                default_model=str(payload.get("default_model") or current.get("default_model") or ""),
            )
            if fallback_models:
                return {
                    "models": fallback_models,
                    "source": "preset_fallback",
                    "warning": (
                        "供应商未开放标准模型列表接口，已回退到本地 Claude Code 预设和当前手动模型；"
                        "请确认默认模型是否与该 API Key 可用。"
                    ),
                }
            raise exc

    def test_llm_connection(self, payload: dict[str, Any]) -> dict[str, Any]:
        current = self.store.get_llm_settings(include_secret=True)
        api_endpoint = str(payload.get("api_endpoint") or current.get("api_endpoint") or "").strip()
        api_key = str(payload.get("api_key") or current.get("api_key") or "").strip()
        model = str(payload.get("default_model") or current.get("default_model") or "").strip()
        if not api_endpoint:
            raise ValueError("api_endpoint is required to test model connection")
        if not api_key:
            raise ValueError("api_key is required to test model connection")
        if not model:
            raise ValueError("default_model is required to test model connection")
        return test_chat_connection(
            api_key=api_key,
            model=model,
            api_endpoint=api_endpoint,
            send_user_agent=bool(payload.get("send_user_agent", current.get("send_user_agent", False))),
            timeout=float(payload.get("timeout", 20.0)),
        )

    def run_analysis(self, payload: dict[str, Any]) -> dict[str, Any]:
        bundle = InputBundle.from_dict(payload)
        snapshot = analyze_bundle(bundle)
        snapshot = enhance_with_configured_ai(snapshot, bundle, self.store.get_llm_settings(include_secret=True))
        self.store.save_snapshot(snapshot)
        return snapshot.to_dict()

    def get_signal(self, symbol: str, date: str, signal_version: str = "v0") -> dict[str, Any]:
        snapshot = self.store.get_snapshot(symbol=symbol, as_of_date=date, signal_version=signal_version)
        if snapshot is None:
            raise ApiNotFoundError("signal snapshot not found")
        return snapshot

    def ingest_bundles(self, payload: dict[str, Any]) -> dict[str, Any]:
        source = str(payload.get("source", "api"))
        bundles = [InputBundle.from_dict(item) for item in payload.get("bundles", [])]
        for bundle in bundles:
            self.store.save_input_bundle(bundle, source=source)
        return {"ingested": len(bundles), "source": source}

    def ingest_contracts(self, payload: dict[str, Any]) -> dict[str, Any]:
        contracts = payload.get("contracts", [])
        applied = []
        for item in contracts:
            parsed = parse_contract(item)
            if parsed.capital is not None:
                self.store.save_capital_snapshot(
                    symbol=parsed.contract.symbol,
                    as_of_date=parsed.contract.as_of_date,
                    capital=parsed.capital,
                    source=parsed.contract.source,
                    raw_payload=item,
                )
            if parsed.logic is not None:
                self.store.save_logic_snapshot(
                    symbol=parsed.contract.symbol,
                    as_of_date=parsed.contract.as_of_date,
                    logic=parsed.logic,
                    research_note=parsed.research_note,
                    source=parsed.contract.source,
                    raw_payload=item,
                )
            applied.append(
                {
                    "source": parsed.contract.source,
                    "kind": parsed.contract.kind,
                    "symbol": parsed.contract.symbol,
                    "as_of_date": parsed.contract.as_of_date,
                }
            )
        return {"applied": applied}

    def run_analysis_from_db(self, payload: dict[str, Any]) -> dict[str, Any]:
        as_of_date = str(payload["as_of_date"])
        query = str(payload["symbol"])
        symbol = self.store.resolve_symbol(query, as_of_date=as_of_date)
        if symbol is None and _auto_ingest_enabled(payload):
            symbol = self._auto_ingest_code_query(query, payload, as_of_date=as_of_date)
        if symbol is None:
            raise ApiNotFoundError(f"symbol or name not found: {query}")
        bundle = self.store.get_input_bundle(
            symbol=symbol,
            as_of_date=as_of_date,
            lookback_days=int(payload.get("lookback_days", 80)),
        )
        if bundle is None:
            raise ApiNotFoundError("input bundle not found")
        snapshot = analyze_bundle(bundle)
        snapshot = enhance_with_configured_ai(snapshot, bundle, self.store.get_llm_settings(include_secret=True))
        self.store.save_snapshot(snapshot)
        return snapshot.to_dict()

    def _auto_ingest_code_query(
        self,
        query: str,
        payload: dict[str, Any],
        *,
        as_of_date: str,
    ) -> str | None:
        code = _a_share_code_from_query(query)
        if code is None:
            return None
        try:
            raw = self.fetcher(
                symbol=code,
                days=int(payload.get("ingest_days", 120)),
                adjust=str(payload.get("adjust", "qfq")),
                timeout=float(payload.get("ingest_timeout", 10.0)),
            )
            bundle = input_bundle_from_tencent_raw(raw)
            self.store.save_input_bundle(bundle, source="tencent:auto", raw_payload=raw)
        except Exception as exc:
            raise ApiNotFoundError(f"symbol not found locally and auto-ingest failed for {query}: {exc}") from exc
        return self.store.resolve_symbol(query, as_of_date=as_of_date) or bundle.symbol

    def run_scan(self, payload: dict[str, Any]) -> dict[str, Any]:
        bundles = [InputBundle.from_dict(item) for item in payload.get("bundles", [])]
        scan_result = scan_bundles(bundles, as_of_date=payload.get("as_of_date"))
        self.store.save_scan_result(scan_result)
        return scan_result.to_dict()

    def run_scan_from_db(self, payload: dict[str, Any]) -> dict[str, Any]:
        bundles = self.store.list_input_bundles(
            as_of_date=str(payload["as_of_date"]),
            lookback_days=int(payload.get("lookback_days", 80)),
        )
        scan_result = scan_bundles(bundles, as_of_date=str(payload["as_of_date"]))
        self.store.save_scan_result(scan_result)
        return scan_result.to_dict()

    def get_scan(self, date: str, signal_version: str = "v0") -> dict[str, Any]:
        scan_result = self.store.get_scan_result(as_of_date=date, signal_version=signal_version)
        if scan_result is None:
            raise ApiNotFoundError("scan result not found")
        return scan_result

    def run_backtest(self, payload: dict[str, Any]) -> dict[str, Any]:
        result = run_backtest(BacktestSpec.from_dict(payload))
        self.store.save_backtest_result(result)
        return result.to_dict()

    def run_backtest_from_db(self, payload: dict[str, Any]) -> dict[str, Any]:
        spec = self.store.build_backtest_spec_from_db(
            as_of_date=str(payload["as_of_date"]),
            holding_windows=[int(item) for item in payload.get("holding_windows", [3, 5, 10, 20])],
            name=str(payload.get("name", "db-backtest")),
            signal_version=str(payload.get("signal_version", "v0")),
            symbols=[str(item) for item in payload["symbols"]] if "symbols" in payload else None,
            lookback_days=int(payload.get("lookback_days", 80)),
        )
        result = run_backtest(spec)
        self.store.save_backtest_result(result)
        return result.to_dict()

    def get_backtest(self, run_id: str) -> dict[str, Any]:
        result = self.store.get_backtest_result(run_id)
        if result is None:
            raise ApiNotFoundError("backtest result not found")
        return result


def _auto_ingest_enabled(payload: dict[str, Any]) -> bool:
    value = payload.get("auto_ingest", True)
    return value not in (False, 0, "0", "false", "False")


def _a_share_code_from_query(query: str) -> str | None:
    value = query.strip().lower()
    if match := re.fullmatch(r"(sh|sz)(\d{6})", value):
        return match.group(2)
    if match := re.fullmatch(r"(\d{6})\.(sh|sz)", value):
        return match.group(1)
    if match := re.search(r"(?<!\d)(\d{6})(?!\d)", value):
        return match.group(1)
    return None
