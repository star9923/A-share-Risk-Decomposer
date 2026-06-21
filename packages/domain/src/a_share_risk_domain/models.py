from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class MarketBar:
    date: str
    open: float
    close: float
    high: float
    low: float
    volume_hands: int

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "MarketBar":
        return cls(
            date=str(payload["date"]),
            open=float(payload["open"]),
            close=float(payload["close"]),
            high=float(payload["high"]),
            low=float(payload["low"]),
            volume_hands=int(payload["volume_hands"]),
        )


@dataclass
class QuoteSnapshot:
    name: str
    code: str
    price: float
    prev_close: float
    turnover_rate_pct: float
    amount_wan: float
    market_cap_yi: float | None = None
    circulating_market_cap_yi: float | None = None
    pe_ttm: float | None = None
    pb: float | None = None
    high: float | None = None
    low: float | None = None
    update_time: str | None = None

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "QuoteSnapshot":
        return cls(
            name=str(payload.get("name", "")),
            code=str(payload["code"]),
            price=float(payload["price"]),
            prev_close=float(payload["prev_close"]),
            turnover_rate_pct=float(payload.get("turnover_rate_pct", 0.0)),
            amount_wan=float(payload.get("amount_wan", 0.0)),
            market_cap_yi=_to_optional_float(payload.get("market_cap_yi")),
            circulating_market_cap_yi=_to_optional_float(payload.get("circulating_market_cap_yi")),
            pe_ttm=_to_optional_float(payload.get("pe_ttm")),
            pb=_to_optional_float(payload.get("pb")),
            high=_to_optional_float(payload.get("high")),
            low=_to_optional_float(payload.get("low")),
            update_time=payload.get("update_time"),
        )


@dataclass
class CapitalSnapshot:
    main_net_inflow_wan: float = 0.0
    large_order_net_wan: float = 0.0
    buy_sell_ratio: float | None = None
    financing_balance_yi: float | None = None
    flow_streak_days: int = 0

    @classmethod
    def from_dict(cls, payload: dict[str, Any] | None) -> "CapitalSnapshot":
        payload = payload or {}
        return cls(
            main_net_inflow_wan=float(payload.get("main_net_inflow_wan", 0.0)),
            large_order_net_wan=float(payload.get("large_order_net_wan", 0.0)),
            buy_sell_ratio=_to_optional_float(payload.get("buy_sell_ratio")),
            financing_balance_yi=_to_optional_float(payload.get("financing_balance_yi")),
            flow_streak_days=int(payload.get("flow_streak_days", 0)),
        )


@dataclass
class LogicSnapshot:
    catalyst_freshness: str = "unknown"
    sector_resonance: str = "unknown"
    fundamentals_state: str = "unknown"
    theme_hotness: str = "unknown"

    @classmethod
    def from_dict(cls, payload: dict[str, Any] | None) -> "LogicSnapshot":
        payload = payload or {}
        return cls(
            catalyst_freshness=str(payload.get("catalyst_freshness", "unknown")),
            sector_resonance=str(payload.get("sector_resonance", "unknown")),
            fundamentals_state=str(payload.get("fundamentals_state", "unknown")),
            theme_hotness=str(payload.get("theme_hotness", "unknown")),
        )


@dataclass
class InputBundle:
    symbol: str
    as_of_date: str
    quote: QuoteSnapshot
    kline_days: list[MarketBar]
    capital: CapitalSnapshot = field(default_factory=CapitalSnapshot)
    logic: LogicSnapshot = field(default_factory=LogicSnapshot)
    research_note: str = ""

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "InputBundle":
        return cls(
            symbol=str(payload["symbol"]),
            as_of_date=str(payload["as_of_date"]),
            quote=QuoteSnapshot.from_dict(payload["quote"]),
            kline_days=[MarketBar.from_dict(item) for item in payload.get("kline_days", [])],
            capital=CapitalSnapshot.from_dict(payload.get("capital")),
            logic=LogicSnapshot.from_dict(payload.get("logic")),
            research_note=str(payload.get("research_note", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AnalysisSnapshot:
    symbol: str
    as_of_date: str
    signal_version: str
    features: dict[str, Any]
    classification: str
    scores: dict[str, float]
    risk_flags: list[str]
    six_part_breakdown: dict[str, str]
    horizon_views: dict[str, str]
    action_states: dict[str, str]
    evidence: list[str]
    narrative: str
    skill_context: dict[str, Any] = field(default_factory=dict)
    ai_summary: str = ""
    ai_status: str = "local_skill_brief"
    ai_model: str | None = None
    ai_error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ScanItem:
    symbol: str
    name: str
    classification: str
    composite_risk: float
    confidence: float
    risk_flags: list[str]
    rank_reason: str
    evidence: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ScanResult:
    as_of_date: str
    signal_version: str
    universe_size: int
    buckets: dict[str, list[ScanItem]]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["buckets"] = {
            name: [item.to_dict() for item in items]
            for name, items in self.buckets.items()
        }
        return payload


@dataclass
class BacktestCase:
    bundle: InputBundle
    future_closes: list[MarketBar]

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "BacktestCase":
        return cls(
            bundle=InputBundle.from_dict(payload["bundle"]),
            future_closes=[MarketBar.from_dict(item) for item in payload.get("future_closes", [])],
        )


@dataclass
class BacktestSpec:
    name: str
    signal_version: str
    holding_windows: list[int]
    cases: list[BacktestCase]

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "BacktestSpec":
        return cls(
            name=str(payload.get("name", "adhoc-backtest")),
            signal_version=str(payload.get("signal_version", "v0")),
            holding_windows=[int(item) for item in payload.get("holding_windows", [3, 5, 10, 20])],
            cases=[BacktestCase.from_dict(item) for item in payload.get("cases", [])],
        )


@dataclass
class BacktestTrade:
    symbol: str
    as_of_date: str
    classification: str
    composite_risk: float
    risk_flags: list[str]
    entry_close: float
    returns_pct: dict[str, float | None]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BacktestResult:
    run_id: str
    name: str
    signal_version: str
    case_count: int
    holding_windows: list[int]
    trades: list[BacktestTrade]
    summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["trades"] = [trade.to_dict() for trade in self.trades]
        return payload


def _to_optional_float(value: Any) -> float | None:
    if value in (None, "", "--"):
        return None
    return float(value)
