from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from a_share_risk_api.service import ApiNotFoundError, AShareRiskApiService


JsonPayload = dict[str, Any]


def create_handler(service: AShareRiskApiService) -> type[BaseHTTPRequestHandler]:
    class AShareRiskRequestHandler(BaseHTTPRequestHandler):
        server_version = "AShareRiskDevAPI/0.1"

        def do_GET(self) -> None:  # noqa: N802 - stdlib naming
            self._dispatch("GET")

        def do_POST(self) -> None:  # noqa: N802 - stdlib naming
            self._dispatch("POST")

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _dispatch(self, method: str) -> None:
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}

            try:
                if method == "GET":
                    payload = route_get(service, path, query)
                elif method == "POST":
                    payload = route_post(service, path, self._read_json())
                else:
                    self._send_json({"detail": "method not allowed"}, status=405)
                    return
                self._send_json(payload)
            except ApiNotFoundError as exc:
                self._send_json({"detail": exc.detail}, status=404)
            except KeyError as exc:
                self._send_json({"detail": f"missing required field: {exc.args[0]}"}, status=400)
            except ValueError as exc:
                self._send_json({"detail": str(exc)}, status=400)
            except RuntimeError as exc:
                self._send_json({"detail": str(exc)}, status=502)

        def _read_json(self) -> JsonPayload:
            length = int(self.headers.get("content-length", "0"))
            if length == 0:
                return {}
            raw_body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(raw_body)
            if not isinstance(payload, dict):
                raise ValueError("request body must be a JSON object")
            return payload

        def _send_json(self, payload: JsonPayload, status: int = 200) -> None:
            encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("content-type", "application/json; charset=utf-8")
            self.send_header("content-length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    return AShareRiskRequestHandler


def route_get(service: AShareRiskApiService, path: str, query: dict[str, str]) -> JsonPayload:
    if path == "/health":
        return service.health()
    if path == "/settings/llm":
        return service.get_llm_settings()
    if path.startswith("/signals/"):
        return service.get_signal(
            symbol=path.removeprefix("/signals/"),
            date=query["date"],
            signal_version=query.get("signal_version", "v0"),
        )
    if path == "/scans/daily":
        return service.get_scan(date=query["date"], signal_version=query.get("signal_version", "v0"))
    if path.startswith("/backtests/"):
        return service.get_backtest(path.removeprefix("/backtests/"))
    raise ApiNotFoundError("route not found")


def route_post(service: AShareRiskApiService, path: str, payload: JsonPayload) -> JsonPayload:
    routes: dict[str, Callable[[JsonPayload], JsonPayload]] = {
        "/ingest/bundles": service.ingest_bundles,
        "/ingest/contracts": service.ingest_contracts,
        "/settings/llm": service.save_llm_settings,
        "/settings/llm/models": service.fetch_llm_models,
        "/settings/llm/test": service.test_llm_connection,
        "/analysis/run": service.run_analysis,
        "/analysis/run-from-db": service.run_analysis_from_db,
        "/scans/run": service.run_scan,
        "/scans/run-from-db": service.run_scan_from_db,
        "/backtests/run": service.run_backtest,
        "/backtests/run-from-db": service.run_backtest_from_db,
    }
    route = routes.get(path)
    if route is None:
        raise ApiNotFoundError("route not found")
    return route(payload)


def create_server(db_path: str | Path, host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    service = AShareRiskApiService.from_db_path(db_path)
    return ThreadingHTTPServer((host, port), create_handler(service))
