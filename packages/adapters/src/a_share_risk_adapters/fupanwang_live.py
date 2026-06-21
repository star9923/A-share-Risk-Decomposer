from __future__ import annotations

import html
import json
import re
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlparse

from a_share_risk_adapters.fupanwang import snapshot_to_contracts


DEFAULT_URL_TEMPLATE = "https://{symbol}.fupanwang.com/"
FetchUrl = Callable[..., Any]


@dataclass
class FupanwangFetch:
    url: str
    snapshot: dict[str, Any]
    contracts: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "url": self.url,
            "snapshot": self.snapshot,
            "contracts": self.contracts,
        }


def fetch_fupanwang_contracts(
    *,
    symbol: str | None = None,
    url: str | None = None,
    as_of_date: str | None = None,
    timeout: float = 10.0,
    fetch_url: FetchUrl = urllib.request.urlopen,
) -> FupanwangFetch:
    target_url = url or build_fupanwang_url(require_symbol(symbol))
    response = fetch_url(
        urllib.request.Request(target_url, headers={"User-Agent": "a-share-risk-decomposer/0.1"}),
        timeout=timeout,
    )
    raw = response.read()
    charset = getattr(response.headers, "get_content_charset", lambda: None)() or "utf-8"
    document = raw.decode(charset, errors="replace")
    snapshot = parse_fupanwang_document(
        document,
        source_url=getattr(response, "url", target_url),
        symbol=symbol,
        as_of_date=as_of_date,
    )
    return FupanwangFetch(url=target_url, snapshot=snapshot, contracts=snapshot_to_contracts(snapshot))


def build_fupanwang_url(symbol: str, template: str = DEFAULT_URL_TEMPLATE) -> str:
    return template.format(symbol=normalize_symbol(symbol))


def parse_fupanwang_document(
    document: str,
    *,
    source_url: str,
    symbol: str | None = None,
    as_of_date: str | None = None,
) -> dict[str, Any]:
    parsed_json = parse_json_document(document)
    if isinstance(parsed_json, dict):
        snapshot = snapshot_from_payload(parsed_json, source_url=source_url, symbol=symbol, as_of_date=as_of_date)
        if snapshot is not None:
            return snapshot

    embedded_snapshot = snapshot_from_embedded_json(
        document,
        source_url=source_url,
        symbol=symbol,
        as_of_date=as_of_date,
    )
    if embedded_snapshot is not None:
        return embedded_snapshot

    return snapshot_from_visible_text(
        document,
        source_url=source_url,
        symbol=symbol,
        as_of_date=as_of_date,
    )


def snapshot_from_payload(
    payload: dict[str, Any],
    *,
    source_url: str,
    symbol: str | None,
    as_of_date: str | None,
) -> dict[str, Any] | None:
    candidate = unwrap_payload(payload)
    if not isinstance(candidate, dict):
        return None

    capital_flow = first_dict(candidate, "capital_flow", "capitalFlow", "fund_flow", "资金流", "资金流向")
    theme_event = first_dict(candidate, "theme_event", "themeEvent", "theme", "题材事件", "题材")
    normalized_symbol = coalesce(symbol, candidate.get("symbol"), candidate.get("code"), find_symbol(source_url))
    normalized_date = coalesce(as_of_date, candidate.get("as_of_date"), candidate.get("date"), find_date(json.dumps(candidate, ensure_ascii=False)))

    if not capital_flow and not theme_event:
        return None

    return build_snapshot(
        symbol=str(normalized_symbol or ""),
        as_of_date=str(normalized_date or ""),
        source_url=str(candidate.get("source_url") or source_url),
        capital_flow=capital_flow,
        theme_event=theme_event,
    )


def snapshot_from_embedded_json(
    document: str,
    *,
    source_url: str,
    symbol: str | None,
    as_of_date: str | None,
) -> dict[str, Any] | None:
    for payload in iter_embedded_json(document):
        snapshot = snapshot_from_payload(payload, source_url=source_url, symbol=symbol, as_of_date=as_of_date)
        if snapshot is not None:
            return snapshot
    return None


def snapshot_from_visible_text(
    document: str,
    *,
    source_url: str,
    symbol: str | None,
    as_of_date: str | None,
) -> dict[str, Any]:
    text = html_to_text(document)
    normalized_symbol = coalesce(symbol, find_symbol(source_url), find_symbol(text))
    normalized_date = coalesce(as_of_date, find_date(text))
    capital_flow = {
        key: value
        for key, value in {
            "主力净额": extract_label(text, "主力净额", "主力净流入", "主力资金"),
            "大单净额": extract_label(text, "大单净额", "大单净流入"),
            "买卖比": extract_label(text, "买卖比", "买卖盘比"),
            "连续流向天数": extract_label(text, "连续流向天数", "资金连续天数"),
            "融资余额": extract_label(text, "融资余额"),
        }.items()
        if value is not None
    }
    theme_event = {
        key: value
        for key, value in {
            "热点题材": extract_label(text, "热点题材", "题材"),
            "异动原因": extract_label(text, "异动原因", "涨停原因"),
            "新催化": extract_label(text, "新催化", "催化"),
            "板块涨停数": extract_label(text, "板块涨停数"),
            "龙头数量": extract_label(text, "龙头数量"),
            "题材热度": extract_label(text, "题材热度"),
            "基本面提醒": extract_label(text, "基本面提醒", "风险提示"),
        }.items()
        if value is not None
    }
    return build_snapshot(
        symbol=str(normalized_symbol or ""),
        as_of_date=str(normalized_date or ""),
        source_url=source_url,
        capital_flow=capital_flow,
        theme_event=theme_event,
    )


def build_snapshot(
    *,
    symbol: str,
    as_of_date: str,
    source_url: str,
    capital_flow: dict[str, Any] | None,
    theme_event: dict[str, Any] | None,
) -> dict[str, Any]:
    if not symbol:
        raise ValueError("fupanwang snapshot is missing symbol; pass --symbol when fetching a URL without a 6-digit code")
    if not as_of_date:
        raise ValueError("fupanwang snapshot is missing as_of_date; pass --as-of-date when the page has no date")
    if not capital_flow and not theme_event:
        raise ValueError("fupanwang page did not contain capital_flow or theme_event fields")
    return {
        "source": "fupanwang",
        "source_url": source_url,
        "symbol": normalize_symbol(symbol),
        "as_of_date": as_of_date,
        "capital_flow": capital_flow or {},
        "theme_event": theme_event or {},
    }


def parse_json_document(document: str) -> Any:
    text = document.strip()
    if not text or text[0] not in "[{":
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def iter_embedded_json(document: str) -> list[dict[str, Any]]:
    candidates: list[str] = []
    candidates.extend(
        match.group(1)
        for match in re.finditer(
            r"<script[^>]+(?:type=[\"']application/json[\"'][^>]*)?[^>]*>(.*?)</script>",
            document,
            flags=re.IGNORECASE | re.DOTALL,
        )
    )
    candidates.extend(
        match.group(1)
        for match in re.finditer(
            r"window\.__(?:FUPANWANG_SNAPSHOT|INITIAL_STATE)__\s*=\s*({.*?})\s*;",
            document,
            flags=re.IGNORECASE | re.DOTALL,
        )
    )

    parsed: list[dict[str, Any]] = []
    for candidate in candidates:
        text = html.unescape(candidate).strip()
        if not text:
            continue
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            parsed.append(payload)
    return parsed


def unwrap_payload(payload: dict[str, Any]) -> dict[str, Any] | None:
    if "symbol" in payload and ("capital_flow" in payload or "theme_event" in payload):
        return payload
    for key in ("snapshot", "data", "result", "pageProps", "props"):
        value = payload.get(key)
        if isinstance(value, dict):
            found = unwrap_payload(value)
            if found is not None:
                return found
    return payload


def html_to_text(document: str) -> str:
    without_script = re.sub(r"<script\b.*?</script>", " ", document, flags=re.IGNORECASE | re.DOTALL)
    without_style = re.sub(r"<style\b.*?</style>", " ", without_script, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", without_style)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def extract_label(text: str, *labels: str) -> str | None:
    boundaries = (
        "主力净额|主力净流入|主力资金|大单净额|大单净流入|买卖比|买卖盘比|连续流向天数|资金连续天数|融资余额|"
        "热点题材|题材|异动原因|涨停原因|新催化|催化|板块涨停数|龙头数量|题材热度|基本面提醒|风险提示"
    )
    for label in labels:
        match = re.search(
            rf"{re.escape(label)}\s*[:：]\s*(.+?)(?=\s+(?:{boundaries})\s*[:：]|$)",
            text,
        )
        if match:
            return match.group(1).strip(" ;；")
    return None


def first_dict(payload: dict[str, Any], *keys: str) -> dict[str, Any] | None:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, dict):
            return value
    return None


def find_symbol(value: Any) -> str | None:
    text = str(value)
    parsed = urlparse(text)
    haystack = f"{parsed.netloc} {parsed.path}" if parsed.netloc else text
    match = re.search(r"(?<!\d)(\d{6})(?!\d)", haystack)
    return match.group(1) if match else None


def find_date(value: Any) -> str | None:
    match = re.search(r"20\d{2}[-/]\d{1,2}[-/]\d{1,2}", str(value))
    if not match:
        return None
    parts = re.split(r"[-/]", match.group(0))
    return f"{int(parts[0]):04d}-{int(parts[1]):02d}-{int(parts[2]):02d}"


def require_symbol(symbol: str | None) -> str:
    if not symbol:
        raise ValueError("symbol is required when url is not provided")
    return symbol


def normalize_symbol(symbol: str) -> str:
    match = re.search(r"(?<!\d)(\d{6})(?!\d)", str(symbol))
    if not match:
        raise ValueError(f"invalid A-share symbol: {symbol!r}")
    return match.group(1)


def coalesce(*values: Any) -> Any:
    for value in values:
        if value not in (None, "", "--"):
            return value
    return None
