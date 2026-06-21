from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from a_share_risk_domain.models import (
    AnalysisSnapshot,
    BacktestCase,
    BacktestResult,
    BacktestSpec,
    CapitalSnapshot,
    InputBundle,
    LogicSnapshot,
    MarketBar,
    QuoteSnapshot,
    ScanResult,
)


class SQLiteSnapshotStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS raw_ingest (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    as_of_date TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS market_daily (
                    symbol TEXT NOT NULL,
                    trade_date TEXT NOT NULL,
                    name TEXT NOT NULL,
                    open REAL NOT NULL,
                    close REAL NOT NULL,
                    high REAL NOT NULL,
                    low REAL NOT NULL,
                    volume_hands INTEGER NOT NULL,
                    prev_close REAL,
                    turnover_rate_pct REAL,
                    amount_wan REAL,
                    market_cap_yi REAL,
                    circulating_market_cap_yi REAL,
                    pe_ttm REAL,
                    pb REAL,
                    quote_json TEXT,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (symbol, trade_date)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS capital_daily (
                    symbol TEXT NOT NULL,
                    as_of_date TEXT NOT NULL,
                    main_net_inflow_wan REAL NOT NULL,
                    large_order_net_wan REAL NOT NULL,
                    buy_sell_ratio REAL,
                    financing_balance_yi REAL,
                    flow_streak_days INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (symbol, as_of_date)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS theme_event_daily (
                    symbol TEXT NOT NULL,
                    as_of_date TEXT NOT NULL,
                    catalyst_freshness TEXT NOT NULL,
                    sector_resonance TEXT NOT NULL,
                    fundamentals_state TEXT NOT NULL,
                    theme_hotness TEXT NOT NULL,
                    research_note TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (symbol, as_of_date)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS signal_snapshots (
                    symbol TEXT NOT NULL,
                    as_of_date TEXT NOT NULL,
                    signal_version TEXT NOT NULL,
                    classification TEXT NOT NULL,
                    composite_risk REAL NOT NULL,
                    confidence REAL NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (symbol, as_of_date, signal_version)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS analysis_notes (
                    symbol TEXT NOT NULL,
                    as_of_date TEXT NOT NULL,
                    note TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scan_results (
                    as_of_date TEXT NOT NULL,
                    signal_version TEXT NOT NULL,
                    universe_size INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (as_of_date, signal_version)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS backtest_runs (
                    run_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    signal_version TEXT NOT NULL,
                    case_count INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS llm_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    api_protocol TEXT NOT NULL,
                    api_endpoint TEXT NOT NULL,
                    models_endpoint TEXT NOT NULL DEFAULT '',
                    api_key TEXT NOT NULL,
                    send_user_agent INTEGER NOT NULL,
                    models_json TEXT NOT NULL,
                    default_model TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            ensure_column(conn, "llm_settings", "models_endpoint", "TEXT NOT NULL DEFAULT ''")

    def save_input_bundle(
        self,
        bundle: InputBundle,
        source: str = "manual",
        raw_payload: dict[str, Any] | None = None,
    ) -> None:
        payload = raw_payload or bundle.to_dict()
        latest_date = bundle.kline_days[-1].date if bundle.kline_days else bundle.as_of_date
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO raw_ingest (source, symbol, as_of_date, payload_json)
                VALUES (?, ?, ?, ?)
                """,
                (
                    source,
                    bundle.symbol,
                    bundle.as_of_date,
                    json.dumps(payload, ensure_ascii=False),
                ),
            )
            for bar in bundle.kline_days:
                is_latest_quote_row = bar.date == latest_date
                conn.execute(
                    """
                    INSERT INTO market_daily (
                        symbol, trade_date, name, open, close, high, low,
                        volume_hands, prev_close, turnover_rate_pct, amount_wan,
                        market_cap_yi, circulating_market_cap_yi, pe_ttm, pb,
                        quote_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(symbol, trade_date) DO UPDATE SET
                        name=excluded.name,
                        open=excluded.open,
                        close=excluded.close,
                        high=excluded.high,
                        low=excluded.low,
                        volume_hands=excluded.volume_hands,
                        prev_close=COALESCE(excluded.prev_close, market_daily.prev_close),
                        turnover_rate_pct=COALESCE(excluded.turnover_rate_pct, market_daily.turnover_rate_pct),
                        amount_wan=COALESCE(excluded.amount_wan, market_daily.amount_wan),
                        market_cap_yi=COALESCE(excluded.market_cap_yi, market_daily.market_cap_yi),
                        circulating_market_cap_yi=COALESCE(excluded.circulating_market_cap_yi, market_daily.circulating_market_cap_yi),
                        pe_ttm=COALESCE(excluded.pe_ttm, market_daily.pe_ttm),
                        pb=COALESCE(excluded.pb, market_daily.pb),
                        quote_json=COALESCE(excluded.quote_json, market_daily.quote_json),
                        updated_at=CURRENT_TIMESTAMP
                    """,
                    (
                        bundle.symbol,
                        bar.date,
                        bundle.quote.name,
                        bar.open,
                        bar.close,
                        bar.high,
                        bar.low,
                        bar.volume_hands,
                        bundle.quote.prev_close if is_latest_quote_row else None,
                        bundle.quote.turnover_rate_pct if is_latest_quote_row else None,
                        bundle.quote.amount_wan if is_latest_quote_row else None,
                        bundle.quote.market_cap_yi if is_latest_quote_row else None,
                        bundle.quote.circulating_market_cap_yi if is_latest_quote_row else None,
                        bundle.quote.pe_ttm if is_latest_quote_row else None,
                        bundle.quote.pb if is_latest_quote_row else None,
                        json.dumps(bundle.quote.__dict__, ensure_ascii=False) if is_latest_quote_row else None,
                    ),
                )
            conn.execute(
                """
                INSERT INTO capital_daily (
                    symbol, as_of_date, main_net_inflow_wan, large_order_net_wan,
                    buy_sell_ratio, financing_balance_yi, flow_streak_days, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, as_of_date) DO UPDATE SET
                    main_net_inflow_wan=excluded.main_net_inflow_wan,
                    large_order_net_wan=excluded.large_order_net_wan,
                    buy_sell_ratio=excluded.buy_sell_ratio,
                    financing_balance_yi=excluded.financing_balance_yi,
                    flow_streak_days=excluded.flow_streak_days,
                    payload_json=excluded.payload_json,
                    updated_at=CURRENT_TIMESTAMP
                """,
                (
                    bundle.symbol,
                    bundle.as_of_date,
                    bundle.capital.main_net_inflow_wan,
                    bundle.capital.large_order_net_wan,
                    bundle.capital.buy_sell_ratio,
                    bundle.capital.financing_balance_yi,
                    bundle.capital.flow_streak_days,
                    json.dumps(bundle.capital.__dict__, ensure_ascii=False),
                ),
            )
            self._save_logic_snapshot(
                conn,
                symbol=bundle.symbol,
                as_of_date=bundle.as_of_date,
                logic=bundle.logic,
                research_note=bundle.research_note,
                raw_payload=bundle.logic.__dict__,
            )

    def save_capital_snapshot(
        self,
        symbol: str,
        as_of_date: str,
        capital: CapitalSnapshot,
        source: str = "supplemental",
        raw_payload: dict[str, Any] | None = None,
    ) -> None:
        payload = raw_payload or capital.__dict__
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO raw_ingest (source, symbol, as_of_date, payload_json)
                VALUES (?, ?, ?, ?)
                """,
                (source, symbol, as_of_date, json.dumps(payload, ensure_ascii=False)),
            )
            conn.execute(
                """
                INSERT INTO capital_daily (
                    symbol, as_of_date, main_net_inflow_wan, large_order_net_wan,
                    buy_sell_ratio, financing_balance_yi, flow_streak_days, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, as_of_date) DO UPDATE SET
                    main_net_inflow_wan=excluded.main_net_inflow_wan,
                    large_order_net_wan=excluded.large_order_net_wan,
                    buy_sell_ratio=excluded.buy_sell_ratio,
                    financing_balance_yi=excluded.financing_balance_yi,
                    flow_streak_days=excluded.flow_streak_days,
                    payload_json=excluded.payload_json,
                    updated_at=CURRENT_TIMESTAMP
                """,
                (
                    symbol,
                    as_of_date,
                    capital.main_net_inflow_wan,
                    capital.large_order_net_wan,
                    capital.buy_sell_ratio,
                    capital.financing_balance_yi,
                    capital.flow_streak_days,
                    json.dumps(capital.__dict__, ensure_ascii=False),
                ),
            )

    def save_logic_snapshot(
        self,
        symbol: str,
        as_of_date: str,
        logic: LogicSnapshot,
        research_note: str = "",
        source: str = "supplemental",
        raw_payload: dict[str, Any] | None = None,
    ) -> None:
        payload = raw_payload or logic.__dict__
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO raw_ingest (source, symbol, as_of_date, payload_json)
                VALUES (?, ?, ?, ?)
                """,
                (source, symbol, as_of_date, json.dumps(payload, ensure_ascii=False)),
            )
            self._save_logic_snapshot(
                conn,
                symbol=symbol,
                as_of_date=as_of_date,
                logic=logic,
                research_note=research_note,
                raw_payload=payload,
            )

    def _save_logic_snapshot(
        self,
        conn: sqlite3.Connection,
        symbol: str,
        as_of_date: str,
        logic: LogicSnapshot,
        research_note: str,
        raw_payload: dict[str, Any],
    ) -> None:
        conn.execute(
            """
            INSERT INTO theme_event_daily (
                symbol, as_of_date, catalyst_freshness, sector_resonance,
                fundamentals_state, theme_hotness, research_note, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol, as_of_date) DO UPDATE SET
                catalyst_freshness=excluded.catalyst_freshness,
                sector_resonance=excluded.sector_resonance,
                fundamentals_state=excluded.fundamentals_state,
                theme_hotness=excluded.theme_hotness,
                research_note=excluded.research_note,
                payload_json=excluded.payload_json,
                updated_at=CURRENT_TIMESTAMP
            """,
            (
                symbol,
                as_of_date,
                logic.catalyst_freshness,
                logic.sector_resonance,
                logic.fundamentals_state,
                logic.theme_hotness,
                research_note,
                json.dumps(raw_payload, ensure_ascii=False),
            ),
        )

    def get_input_bundle(
        self,
        symbol: str,
        as_of_date: str,
        lookback_days: int = 80,
    ) -> InputBundle | None:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            market_rows = conn.execute(
                """
                SELECT *
                FROM market_daily
                WHERE symbol = ? AND trade_date <= ?
                ORDER BY trade_date DESC
                LIMIT ?
                """,
                (symbol, as_of_date, lookback_days),
            ).fetchall()
            if not market_rows:
                return None
            market_rows = list(reversed(market_rows))
            latest_row = market_rows[-1]
            previous_row = market_rows[-2] if len(market_rows) >= 2 else None
            capital_row = conn.execute(
                """
                SELECT *
                FROM capital_daily
                WHERE symbol = ? AND as_of_date = ?
                """,
                (symbol, as_of_date),
            ).fetchone()
            logic_row = conn.execute(
                """
                SELECT *
                FROM theme_event_daily
                WHERE symbol = ? AND as_of_date = ?
                """,
                (symbol, as_of_date),
            ).fetchone()

        quote_payload = json.loads(latest_row["quote_json"]) if latest_row["quote_json"] else {}
        prev_close = (
            latest_row["prev_close"]
            if latest_row["prev_close"] is not None
            else (previous_row["close"] if previous_row is not None else latest_row["close"])
        )
        quote = QuoteSnapshot.from_dict(
            {
                **quote_payload,
                "name": latest_row["name"],
                "code": symbol,
                "price": latest_row["close"],
                "prev_close": prev_close,
                "turnover_rate_pct": latest_row["turnover_rate_pct"] or 0.0,
                "amount_wan": latest_row["amount_wan"] or 0.0,
                "market_cap_yi": latest_row["market_cap_yi"],
                "circulating_market_cap_yi": latest_row["circulating_market_cap_yi"],
                "pe_ttm": latest_row["pe_ttm"],
                "pb": latest_row["pb"],
                "high": latest_row["high"],
                "low": latest_row["low"],
            }
        )
        capital = (
            CapitalSnapshot.from_dict(dict(capital_row))
            if capital_row is not None
            else CapitalSnapshot()
        )
        logic = (
            LogicSnapshot.from_dict(dict(logic_row))
            if logic_row is not None
            else LogicSnapshot()
        )
        return InputBundle(
            symbol=symbol,
            as_of_date=as_of_date,
            quote=quote,
            kline_days=[
                MarketBar(
                    date=row["trade_date"],
                    open=row["open"],
                    close=row["close"],
                    high=row["high"],
                    low=row["low"],
                    volume_hands=row["volume_hands"],
                )
                for row in market_rows
            ],
            capital=capital,
            logic=logic,
            research_note=logic_row["research_note"] if logic_row is not None else "",
        )

    def list_input_bundles(
        self,
        as_of_date: str,
        lookback_days: int = 80,
    ) -> list[InputBundle]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT symbol
                FROM market_daily
                WHERE trade_date = ?
                ORDER BY symbol
                """,
                (as_of_date,),
            ).fetchall()
        bundles: list[InputBundle] = []
        for row in rows:
            bundle = self.get_input_bundle(row[0], as_of_date, lookback_days=lookback_days)
            if bundle is not None:
                bundles.append(bundle)
        return bundles

    def resolve_symbol(self, query: str, as_of_date: str | None = None) -> str | None:
        value = query.strip()
        if not value:
            return None
        symbol_candidates = _symbol_candidates(value)
        placeholders = ",".join("?" for _ in symbol_candidates)
        date_clause = "AND trade_date <= ?" if as_of_date else ""
        date_params: list[Any] = [as_of_date] if as_of_date else []
        with self._connect() as conn:
            exact_symbol = conn.execute(
                f"""
                SELECT symbol
                FROM market_daily
                WHERE symbol IN ({placeholders}) {date_clause}
                GROUP BY symbol
                ORDER BY MAX(trade_date) DESC
                LIMIT 1
                """,
                [*symbol_candidates, *date_params],
            ).fetchone()
            if exact_symbol is not None:
                return exact_symbol[0]

            exact_name = conn.execute(
                f"""
                SELECT symbol
                FROM market_daily
                WHERE name = ? {date_clause}
                GROUP BY symbol
                ORDER BY MAX(trade_date) DESC
                LIMIT 1
                """,
                [value, *date_params],
            ).fetchone()
            if exact_name is not None:
                return exact_name[0]

            partial_name = conn.execute(
                f"""
                SELECT symbol
                FROM market_daily
                WHERE name LIKE ? {date_clause}
                GROUP BY symbol
                ORDER BY MAX(trade_date) DESC, symbol ASC
                LIMIT 1
                """,
                [f"%{value}%", *date_params],
            ).fetchone()
            return partial_name[0] if partial_name is not None else None

    def list_market_dates(
        self,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
        min_symbols: int = 1,
        limit: int | None = None,
    ) -> list[str]:
        conditions: list[str] = []
        params: list[Any] = []
        if start_date:
            conditions.append("trade_date >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("trade_date <= ?")
            params.append(end_date)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f"""
            SELECT trade_date, COUNT(DISTINCT symbol) AS symbol_count
            FROM market_daily
            {where}
            GROUP BY trade_date
            HAVING symbol_count >= ?
            ORDER BY trade_date ASC
        """
        params.append(min_symbols)
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [row[0] for row in rows]

    def get_future_bars(
        self,
        symbol: str,
        after_date: str,
        limit: int,
    ) -> list[MarketBar]:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT trade_date, open, close, high, low, volume_hands
                FROM market_daily
                WHERE symbol = ? AND trade_date > ?
                ORDER BY trade_date ASC
                LIMIT ?
                """,
                (symbol, after_date, limit),
            ).fetchall()
        return [
            MarketBar(
                date=row["trade_date"],
                open=row["open"],
                close=row["close"],
                high=row["high"],
                low=row["low"],
                volume_hands=row["volume_hands"],
            )
            for row in rows
        ]

    def build_backtest_spec_from_db(
        self,
        as_of_date: str,
        holding_windows: list[int],
        name: str = "db-backtest",
        signal_version: str = "v0",
        symbols: list[str] | None = None,
        lookback_days: int = 80,
    ) -> BacktestSpec:
        if not holding_windows:
            raise ValueError("holding_windows must not be empty")

        selected_symbols = symbols or self._symbols_for_date(as_of_date)
        cases: list[BacktestCase] = []
        max_window = max(holding_windows)
        for symbol in selected_symbols:
            bundle = self.get_input_bundle(symbol, as_of_date, lookback_days=lookback_days)
            if bundle is None:
                continue
            cases.append(
                BacktestCase(
                    bundle=bundle,
                    future_closes=self.get_future_bars(symbol, after_date=as_of_date, limit=max_window),
                )
            )
        return BacktestSpec(
            name=name,
            signal_version=signal_version,
            holding_windows=holding_windows,
            cases=cases,
        )

    def _symbols_for_date(self, as_of_date: str) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT symbol
                FROM market_daily
                WHERE trade_date = ?
                ORDER BY symbol
                """,
                (as_of_date,),
            ).fetchall()
        return [row[0] for row in rows]

    def save_snapshot(self, snapshot: AnalysisSnapshot) -> None:
        payload = snapshot.to_dict()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO signal_snapshots (
                    symbol, as_of_date, signal_version, classification,
                    composite_risk, confidence, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, as_of_date, signal_version) DO UPDATE SET
                    classification=excluded.classification,
                    composite_risk=excluded.composite_risk,
                    confidence=excluded.confidence,
                    payload_json=excluded.payload_json
                """,
                (
                    snapshot.symbol,
                    snapshot.as_of_date,
                    snapshot.signal_version,
                    snapshot.classification,
                    snapshot.scores["composite_risk"],
                    snapshot.scores["confidence"],
                    json.dumps(payload, ensure_ascii=False),
                ),
            )

    def get_snapshot(self, symbol: str, as_of_date: str, signal_version: str = "v0") -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT payload_json
                FROM signal_snapshots
                WHERE symbol = ? AND as_of_date = ? AND signal_version = ?
                """,
                (symbol, as_of_date, signal_version),
            ).fetchone()
        if row is None:
            return None
        return json.loads(row[0])

    def save_scan_result(self, result: ScanResult) -> None:
        payload = result.to_dict()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO scan_results (
                    as_of_date, signal_version, universe_size, payload_json
                ) VALUES (?, ?, ?, ?)
                ON CONFLICT(as_of_date, signal_version) DO UPDATE SET
                    universe_size=excluded.universe_size,
                    payload_json=excluded.payload_json
                """,
                (
                    result.as_of_date,
                    result.signal_version,
                    result.universe_size,
                    json.dumps(payload, ensure_ascii=False),
                ),
            )

    def get_scan_result(self, as_of_date: str, signal_version: str = "v0") -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT payload_json
                FROM scan_results
                WHERE as_of_date = ? AND signal_version = ?
                """,
                (as_of_date, signal_version),
            ).fetchone()
        if row is None:
            return None
        return json.loads(row[0])

    def save_backtest_result(self, result: BacktestResult) -> None:
        payload = result.to_dict()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO backtest_runs (
                    run_id, name, signal_version, case_count, payload_json
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    name=excluded.name,
                    signal_version=excluded.signal_version,
                    case_count=excluded.case_count,
                    payload_json=excluded.payload_json
                """,
                (
                    result.run_id,
                    result.name,
                    result.signal_version,
                    result.case_count,
                    json.dumps(payload, ensure_ascii=False),
                ),
            )

    def get_backtest_result(self, run_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT payload_json
                FROM backtest_runs
                WHERE run_id = ?
                """,
                (run_id,),
            ).fetchone()
        if row is None:
            return None
        return json.loads(row[0])

    def get_llm_settings(self, *, include_secret: bool = False) -> dict[str, Any]:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                """
                SELECT api_protocol, api_endpoint, models_endpoint, api_key, send_user_agent,
                       models_json, default_model, updated_at
                FROM llm_settings
                WHERE id = 1
                """
            ).fetchone()
        if row is None:
            settings = default_llm_settings()
        else:
            settings = {
                "api_protocol": row["api_protocol"],
                "api_endpoint": row["api_endpoint"],
                "models_endpoint": row["models_endpoint"],
                "api_key": row["api_key"],
                "send_user_agent": bool(row["send_user_agent"]),
                "models": json.loads(row["models_json"]),
                "default_model": row["default_model"],
                "updated_at": row["updated_at"],
            }
        return sanitize_llm_settings(settings, include_secret=include_secret)

    def save_llm_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        current = self.get_llm_settings(include_secret=True)
        models = normalize_models(payload.get("models", current["models"]))
        default_model = str(payload.get("default_model") or current.get("default_model") or "")
        if not default_model and models:
            default_model = str(models[0]["id"])
        if default_model and all(model["id"] != default_model for model in models):
            models.insert(0, {"id": default_model, "name": default_model})

        api_key = current.get("api_key", "")
        if payload.get("clear_api_key"):
            api_key = ""
        elif "api_key" in payload and str(payload.get("api_key") or "").strip():
            api_key = str(payload["api_key"]).strip()

        settings = {
            "api_protocol": str(payload.get("api_protocol") or current["api_protocol"]),
            "api_endpoint": str(payload.get("api_endpoint") or current["api_endpoint"]).strip(),
            "models_endpoint": (
                str(payload["models_endpoint"]).strip()
                if "models_endpoint" in payload
                else str(current.get("models_endpoint") or "").strip()
            ),
            "api_key": api_key,
            "send_user_agent": bool(payload.get("send_user_agent", current["send_user_agent"])),
            "models": models,
            "default_model": default_model,
        }
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO llm_settings (
                    id, api_protocol, api_endpoint, models_endpoint, api_key, send_user_agent,
                    models_json, default_model
                ) VALUES (1, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    api_protocol=excluded.api_protocol,
                    api_endpoint=excluded.api_endpoint,
                    models_endpoint=excluded.models_endpoint,
                    api_key=excluded.api_key,
                    send_user_agent=excluded.send_user_agent,
                    models_json=excluded.models_json,
                    default_model=excluded.default_model,
                    updated_at=CURRENT_TIMESTAMP
                """,
                (
                    settings["api_protocol"],
                    settings["api_endpoint"],
                    settings["models_endpoint"],
                    settings["api_key"],
                    int(settings["send_user_agent"]),
                    json.dumps(settings["models"], ensure_ascii=False),
                    settings["default_model"],
                ),
            )
        return self.get_llm_settings(include_secret=False)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)


def _symbol_candidates(value: str) -> list[str]:
    normalized = value.strip().lower()
    candidates: list[str] = []

    def add(symbol: str) -> None:
        if symbol and symbol not in candidates:
            candidates.append(symbol)

    if re.fullmatch(r"(sh|sz)\d{6}", normalized):
        add(normalized)
        add(normalized[2:])
        return candidates

    if re.fullmatch(r"\d{6}\.(sh|sz)", normalized):
        code, market = normalized.split(".")
        add(f"{market}{code}")
        add(code)
        return candidates

    code_match = re.search(r"(?<!\d)(\d{6})(?!\d)", normalized)
    if code_match:
        code = code_match.group(1)
        add(code)
        market = "sh" if code.startswith(("5", "6", "9")) else "sz"
        add(f"{market}{code}")
        return candidates

    add(value.strip())
    return candidates


def default_llm_settings() -> dict[str, Any]:
    return {
        "api_protocol": "openai_chat_completions",
        "api_endpoint": "https://api.openai.com/v1/chat/completions",
        "models_endpoint": "",
        "api_key": "",
        "send_user_agent": False,
        "models": [{"id": "gpt-4.1-mini", "name": "GPT-4.1 mini"}],
        "default_model": "gpt-4.1-mini",
        "updated_at": None,
    }


def sanitize_llm_settings(settings: dict[str, Any], *, include_secret: bool) -> dict[str, Any]:
    payload = dict(settings)
    api_key = str(payload.get("api_key") or "")
    payload["api_key_set"] = bool(api_key)
    payload["api_key_preview"] = mask_secret(api_key)
    if not include_secret:
        payload.pop("api_key", None)
    return payload


def mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "****"
    return f"{value[:3]}...{value[-4:]}"


def ensure_column(conn: sqlite3.Connection, table_name: str, column_name: str, definition: str) -> None:
    columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()}
    if column_name not in columns:
        conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")


def normalize_models(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        value = []
    models: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, dict):
            continue
        model_id = str(item.get("id") or "").strip()
        if not model_id or model_id in seen:
            continue
        seen.add(model_id)
        models.append(
            {
                "id": model_id,
                "name": str(item.get("name") or model_id).strip() or model_id,
            }
        )
    return models or [{"id": "gpt-4.1-mini", "name": "GPT-4.1 mini"}]
