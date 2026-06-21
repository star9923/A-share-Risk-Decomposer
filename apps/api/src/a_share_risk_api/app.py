from __future__ import annotations

from pathlib import Path
from typing import Any

from a_share_risk_api.service import ApiNotFoundError, AShareRiskApiService

try:
    from fastapi import FastAPI, HTTPException
except ImportError:  # pragma: no cover - optional dependency in current environment
    FastAPI = None
    HTTPException = RuntimeError


def create_app(db_path: str | Path = "data/a_share_risk.db") -> Any:
    if FastAPI is None:
        raise RuntimeError("FastAPI is not installed in the current environment.")

    service = AShareRiskApiService.from_db_path(db_path)
    app = FastAPI(title="A-share Risk Decomposer API")

    @app.get("/health")
    def health() -> dict[str, str]:
        return service.health()

    @app.get("/settings/llm")
    def get_llm_settings() -> dict[str, Any]:
        return service.get_llm_settings()

    @app.post("/settings/llm")
    def save_llm_settings(payload: dict[str, Any]) -> dict[str, Any]:
        return service.save_llm_settings(payload)

    @app.post("/settings/llm/models")
    def fetch_llm_models(payload: dict[str, Any]) -> dict[str, Any]:
        try:
            return service.fetch_llm_models(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @app.post("/settings/llm/test")
    def test_llm_connection(payload: dict[str, Any]) -> dict[str, Any]:
        try:
            return service.test_llm_connection(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @app.post("/analysis/run")
    def run_analysis(payload: dict[str, Any]) -> dict[str, Any]:
        return service.run_analysis(payload)

    @app.get("/signals/{symbol}")
    def get_signal(symbol: str, date: str) -> dict[str, Any]:
        try:
            return service.get_signal(symbol=symbol, date=date)
        except ApiNotFoundError as exc:
            raise HTTPException(status_code=404, detail=exc.detail) from exc

    @app.post("/ingest/bundles")
    def ingest_bundles(payload: dict[str, Any]) -> dict[str, Any]:
        return service.ingest_bundles(payload)

    @app.post("/ingest/contracts")
    def ingest_contracts(payload: dict[str, Any]) -> dict[str, Any]:
        return service.ingest_contracts(payload)

    @app.post("/analysis/run-from-db")
    def run_analysis_from_db(payload: dict[str, Any]) -> dict[str, Any]:
        try:
            return service.run_analysis_from_db(payload)
        except ApiNotFoundError as exc:
            raise HTTPException(status_code=404, detail=exc.detail) from exc

    @app.post("/scans/run")
    def run_scan(payload: dict[str, Any]) -> dict[str, Any]:
        return service.run_scan(payload)

    @app.post("/scans/run-from-db")
    def run_scan_from_db(payload: dict[str, Any]) -> dict[str, Any]:
        return service.run_scan_from_db(payload)

    @app.get("/scans/daily")
    def get_scan(date: str) -> dict[str, Any]:
        try:
            return service.get_scan(date=date)
        except ApiNotFoundError as exc:
            raise HTTPException(status_code=404, detail=exc.detail) from exc

    @app.post("/backtests/run")
    def run_backtest_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
        return service.run_backtest(payload)

    @app.post("/backtests/run-from-db")
    def run_backtest_from_db(payload: dict[str, Any]) -> dict[str, Any]:
        return service.run_backtest_from_db(payload)

    @app.get("/backtests/{run_id}")
    def get_backtest(run_id: str) -> dict[str, Any]:
        try:
            return service.get_backtest(run_id)
        except ApiNotFoundError as exc:
            raise HTTPException(status_code=404, detail=exc.detail) from exc

    return app
