from __future__ import annotations

import re
from typing import Any


SOURCE = "fupanwang"
CONTRACT_VERSION = "v0"


def snapshot_to_contracts(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    symbol = str(snapshot["symbol"])
    as_of_date = str(snapshot["as_of_date"])
    source_url = snapshot.get("source_url")
    contracts: list[dict[str, Any]] = []

    capital_payload = build_capital_payload(snapshot.get("capital_flow"), source_url)
    if capital_payload is not None:
        contracts.append(
            build_contract(
                kind="capital_flow",
                symbol=symbol,
                as_of_date=as_of_date,
                payload=capital_payload,
            )
        )

    theme_payload = build_theme_payload(snapshot.get("theme_event"), source_url)
    if theme_payload is not None:
        contracts.append(
            build_contract(
                kind="theme_event",
                symbol=symbol,
                as_of_date=as_of_date,
                payload=theme_payload,
            )
        )

    return contracts


def build_contract(kind: str, symbol: str, as_of_date: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "contract_version": CONTRACT_VERSION,
        "source": SOURCE,
        "kind": kind,
        "symbol": symbol,
        "as_of_date": as_of_date,
        "payload": payload,
    }


def build_capital_payload(raw: Any, source_url: Any = None) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    main_net = coalesce_key(raw, "main_net_amount_wan", "main_net_inflow_wan", "主力净额", "主力净流入")
    large_order = coalesce_key(raw, "large_order_amount_wan", "large_order_net_wan", "大单净额", "大单净流入")
    buy_sell_ratio = coalesce_key(raw, "buy_sell_ratio", "买卖比", "买卖盘比")
    flow_streak = coalesce_key(raw, "flow_streak_days", "连续流向天数", "资金连续天数")
    financing_balance = coalesce_key(raw, "financing_balance_yi", "融资余额")

    payload: dict[str, Any] = {}
    if source_url:
        payload["source_url"] = source_url
    if main_net is not None:
        payload["main_net_amount_wan"] = parse_money_wan(main_net)
    if large_order is not None:
        payload["large_order_amount_wan"] = parse_money_wan(large_order)
    if buy_sell_ratio is not None:
        payload["buy_sell_ratio"] = parse_number(buy_sell_ratio)
    if flow_streak is not None:
        payload["flow_streak_days"] = int(parse_number(flow_streak))
    if financing_balance is not None:
        payload["financing_balance_yi"] = parse_money_yi(financing_balance)

    return payload if len(payload) > (1 if source_url else 0) else None


def build_theme_payload(raw: Any, source_url: Any = None) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    payload: dict[str, Any] = {}
    if source_url:
        payload["source_url"] = source_url

    list_fields = {
        "hot_topics": ("hot_topics", "热点题材", "题材"),
        "limit_up_reasons": ("limit_up_reasons", "涨停原因", "异动原因"),
        "fresh_catalysts": ("fresh_catalysts", "新催化", "催化"),
        "fundamental_warnings": ("fundamental_warnings", "基本面提醒", "风险提示"),
    }
    for normalized_key, aliases in list_fields.items():
        value = coalesce_key(raw, *aliases)
        items = parse_list(value)
        if items:
            payload[normalized_key] = items

    numeric_fields = {
        "sector_limit_up_count": ("sector_limit_up_count", "板块涨停数"),
        "sector_leader_count": ("sector_leader_count", "龙头数量"),
        "theme_heat_score": ("theme_heat_score", "题材热度"),
    }
    for normalized_key, aliases in numeric_fields.items():
        value = coalesce_key(raw, *aliases)
        if value is not None:
            parsed = parse_number(value)
            payload[normalized_key] = int(parsed) if normalized_key.endswith("_count") else parsed

    normalized = coalesce_key(raw, "normalized")
    if isinstance(normalized, dict):
        payload["normalized"] = normalized

    return payload if len(payload) > (1 if source_url else 0) else None


def coalesce_key(payload: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = payload.get(key)
        if value not in (None, "", "--"):
            return value
    return None


def parse_money_wan(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    text = normalize_text(value)
    number = parse_number(text)
    if "亿" in text:
        return number * 10000
    return number


def parse_money_yi(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    text = normalize_text(value)
    number = parse_number(text)
    if "万" in text and "亿" not in text:
        return number / 10000
    return number


def parse_number(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    text = normalize_text(value)
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    if not match:
        raise ValueError(f"cannot parse number from {value!r}")
    return float(match.group(0))


def parse_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    if not text:
        return []
    return [
        item.strip()
        for item in re.split(r"[、,，;；\n]+", text)
        if item.strip()
    ]


def normalize_text(value: Any) -> str:
    return str(value).replace(",", "").replace("，", "").strip()
