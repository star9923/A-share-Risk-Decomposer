from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote
from urllib.request import Request, urlopen


QUOTE_URL = "https://qt.gtimg.cn/q={symbol}"
KLINE_URL = (
    "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
    "?param={symbol},day,,,{days},{adjust}"
)


def normalize_symbol(symbol: str) -> str:
    value = symbol.strip().lower()
    if re.fullmatch(r"(sh|sz)\d{6}", value):
        return value
    if re.fullmatch(r"\d{6}\.(sh|sz)", value):
        code, market = value.split(".")
        return f"{market}{code}"
    if re.fullmatch(r"\d{6}", value):
        market = "sh" if value.startswith(("5", "6", "9")) else "sz"
        return f"{market}{value}"
    raise ValueError(f"Unsupported A-share symbol: {symbol}")


def fetch_symbol(
    symbol: str,
    days: int = 80,
    adjust: str = "qfq",
    recent_window: int = 7,
    timeout: float = 10.0,
) -> dict[str, Any]:
    normalized = normalize_symbol(symbol)
    effective_days = max(days, recent_window)

    quote_payload = _fetch_bytes(QUOTE_URL.format(symbol=quote(normalized)), timeout)
    quote_fields = _extract_tencent_fields(quote_payload)
    quote_data = _parse_quote(quote_fields)

    kline_payload = _fetch_bytes(
        KLINE_URL.format(
            symbol=quote(normalized),
            days=effective_days,
            adjust="" if adjust == "none" else adjust,
        ),
        timeout,
    )
    kline_json = json.loads(kline_payload.decode("utf-8"))
    symbol_data = kline_json.get("data", {}).get(normalized, {})
    rows = symbol_data.get(_kline_key(adjust)) or symbol_data.get("day") or []
    parsed_days = [_parse_kline_day(row) for row in rows]

    return {
        "source": "tencent",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "symbol": normalized,
        "quote": quote_data,
        "kline_days": parsed_days,
    }


def cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch Tencent A-share quote and K-line data as JSON.")
    parser.add_argument("symbols", nargs="+", help="A-share symbols, e.g. 600416")
    parser.add_argument("--days", type=int, default=80)
    parser.add_argument("--recent-window", type=int, default=7)
    parser.add_argument("--adjust", choices=("qfq", "hfq", "none"), default="qfq")
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--compact", action="store_true")
    args = parser.parse_args(argv)

    payload = {
        "source": "tencent",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "symbols": [
            fetch_symbol(
                symbol=symbol,
                days=args.days,
                adjust=args.adjust,
                recent_window=args.recent_window,
                timeout=args.timeout,
            )
            for symbol in args.symbols
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=None if args.compact else 2))
    return 0


def _fetch_bytes(url: str, timeout: float) -> bytes:
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Referer": "https://gu.qq.com/",
        },
    )
    with urlopen(request, timeout=timeout) as response:
        return response.read()


def _extract_tencent_fields(payload: bytes) -> list[str]:
    text = payload.decode("gb18030", errors="replace")
    match = re.search(r'="(.*)"\s*;?\s*$', text)
    if not match:
        raise ValueError(f"Unexpected Tencent quote payload: {text[:120]}")
    return match.group(1).split("~")


def _parse_quote(fields: list[str]) -> dict[str, Any]:
    return {
        "name": _field(fields, 1),
        "code": _field(fields, 2),
        "price": _to_float(_field(fields, 3)),
        "prev_close": _to_float(_field(fields, 4)),
        "open": _to_float(_field(fields, 5)),
        "volume_hands": _to_int(_field(fields, 6)),
        "buy_volume_hands": _to_int(_field(fields, 7)),
        "sell_volume_hands": _to_int(_field(fields, 8)),
        "update_time": _field(fields, 30),
        "change": _to_float(_field(fields, 31)),
        "change_pct": _to_float(_field(fields, 32)),
        "high": _to_float(_field(fields, 33)),
        "low": _to_float(_field(fields, 34)),
        "volume_hands_confirm": _to_int(_field(fields, 36)),
        "amount_wan": _to_float(_field(fields, 37)),
        "turnover_rate_pct": _to_float(_field(fields, 38)),
        "pe_ttm": _to_float(_field(fields, 39)),
        "amplitude_pct": _to_float(_field(fields, 43)),
        "circulating_market_cap_yi": _to_float(_field(fields, 44)),
        "market_cap_yi": _to_float(_field(fields, 45)),
        "pb": _to_float(_field(fields, 46)),
        "limit_up": _to_float(_field(fields, 47)),
        "limit_down": _to_float(_field(fields, 48)),
    }


def _parse_kline_day(row: list[str]) -> dict[str, Any]:
    return {
        "date": row[0],
        "open": _to_float(row[1]),
        "close": _to_float(row[2]),
        "high": _to_float(row[3]),
        "low": _to_float(row[4]),
        "volume_hands": _to_int(row[5]),
    }


def _kline_key(adjust: str) -> str:
    return {"qfq": "qfqday", "hfq": "hfqday", "none": "day"}[adjust]


def _field(fields: list[str], index: int) -> str | None:
    return fields[index] if index < len(fields) else None


def _to_float(value: str | None) -> float | None:
    if value in (None, "", "--"):
        return None
    return float(value)


def _to_int(value: str | None) -> int | None:
    parsed = _to_float(value)
    return int(parsed) if parsed is not None else None

