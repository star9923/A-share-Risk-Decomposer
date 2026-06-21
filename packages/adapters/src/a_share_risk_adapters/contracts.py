from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from a_share_risk_domain.models import CapitalSnapshot, LogicSnapshot


SUPPORTED_KINDS = {"capital_flow", "theme_event"}


@dataclass
class AdapterContract:
    source: str
    kind: str
    symbol: str
    as_of_date: str
    payload: dict[str, Any]
    contract_version: str = "v0"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AdapterContract":
        kind = str(data["kind"])
        if kind not in SUPPORTED_KINDS:
            raise ValueError(f"unsupported adapter contract kind: {kind}")
        payload = data.get("payload")
        if not isinstance(payload, dict):
            raise ValueError("adapter contract payload must be an object")
        return cls(
            source=str(data["source"]),
            kind=kind,
            symbol=str(data["symbol"]),
            as_of_date=str(data["as_of_date"]),
            payload=payload,
            contract_version=str(data.get("contract_version", "v0")),
        )


@dataclass
class ParsedContract:
    contract: AdapterContract
    capital: CapitalSnapshot | None = None
    logic: LogicSnapshot | None = None
    research_note: str = ""


def parse_contract(data: dict[str, Any]) -> ParsedContract:
    contract = AdapterContract.from_dict(data)
    if contract.kind == "capital_flow":
        return ParsedContract(contract=contract, capital=parse_capital_payload(contract.payload))
    if contract.kind == "theme_event":
        logic, note = parse_theme_event_payload(contract.payload)
        return ParsedContract(contract=contract, logic=logic, research_note=note)
    raise ValueError(f"unsupported adapter contract kind: {contract.kind}")


def parse_capital_payload(payload: dict[str, Any]) -> CapitalSnapshot:
    normalized = payload.get("normalized", {})
    if not isinstance(normalized, dict):
        normalized = {}
    return CapitalSnapshot.from_dict(
        {
            "main_net_inflow_wan": coalesce(
                normalized.get("main_net_inflow_wan"),
                payload.get("main_net_inflow_wan"),
                payload.get("main_net_amount_wan"),
                0.0,
            ),
            "large_order_net_wan": coalesce(
                normalized.get("large_order_net_wan"),
                payload.get("large_order_net_wan"),
                payload.get("large_order_amount_wan"),
                0.0,
            ),
            "buy_sell_ratio": coalesce(
                normalized.get("buy_sell_ratio"),
                payload.get("buy_sell_ratio"),
                None,
            ),
            "financing_balance_yi": coalesce(
                normalized.get("financing_balance_yi"),
                payload.get("financing_balance_yi"),
                None,
            ),
            "flow_streak_days": coalesce(
                normalized.get("flow_streak_days"),
                payload.get("flow_streak_days"),
                0,
            ),
        }
    )


def parse_theme_event_payload(payload: dict[str, Any]) -> tuple[LogicSnapshot, str]:
    normalized = payload.get("normalized", {})
    if not isinstance(normalized, dict):
        normalized = {}

    topics = ensure_list(payload.get("hot_topics"))
    limit_up_reasons = ensure_list(payload.get("limit_up_reasons"))
    catalysts = ensure_list(payload.get("fresh_catalysts"))
    warnings = ensure_list(payload.get("fundamental_warnings"))

    logic = LogicSnapshot.from_dict(
        {
            "catalyst_freshness": coalesce(
                normalized.get("catalyst_freshness"),
                derive_catalyst_freshness(catalysts, limit_up_reasons),
            ),
            "sector_resonance": coalesce(
                normalized.get("sector_resonance"),
                derive_sector_resonance(payload),
            ),
            "fundamentals_state": coalesce(
                normalized.get("fundamentals_state"),
                "weakening" if warnings else "unknown",
            ),
            "theme_hotness": coalesce(
                normalized.get("theme_hotness"),
                derive_theme_hotness(payload, topics),
            ),
        }
    )
    return logic, build_research_note(payload, topics, limit_up_reasons, catalysts, warnings)


def derive_catalyst_freshness(catalysts: list[Any], limit_up_reasons: list[Any]) -> str:
    if catalysts:
        return "fresh"
    if limit_up_reasons:
        return "fresh"
    return "unknown"


def derive_sector_resonance(payload: dict[str, Any]) -> str:
    limit_up_count = int(coalesce(payload.get("sector_limit_up_count"), 0))
    leader_count = int(coalesce(payload.get("sector_leader_count"), 0))
    if limit_up_count >= 5 or leader_count >= 3:
        return "strong"
    if limit_up_count >= 2 or leader_count >= 1:
        return "medium"
    return "weak"


def derive_theme_hotness(payload: dict[str, Any], topics: list[Any]) -> str:
    heat_score = float(coalesce(payload.get("theme_heat_score"), 0.0))
    if heat_score >= 85 or len(topics) >= 3:
        return "very_hot"
    if heat_score >= 65 or topics:
        return "hot"
    return "unknown"


def build_research_note(
    payload: dict[str, Any],
    topics: list[Any],
    limit_up_reasons: list[Any],
    catalysts: list[Any],
    warnings: list[Any],
) -> str:
    parts: list[str] = []
    if topics:
        parts.append("热点题材：" + "、".join(str(item) for item in topics[:3]))
    if limit_up_reasons:
        parts.append("涨停/异动原因：" + "；".join(str(item) for item in limit_up_reasons[:2]))
    if catalysts:
        parts.append("新催化：" + "；".join(str(item) for item in catalysts[:2]))
    if warnings:
        parts.append("基本面提醒：" + "；".join(str(item) for item in warnings[:2]))
    if payload.get("source_url"):
        parts.append(f"来源：{payload['source_url']}")
    return "。".join(parts)


def ensure_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def coalesce(*values: Any) -> Any:
    for value in values:
        if value not in (None, "", "--"):
            return value
    return None

