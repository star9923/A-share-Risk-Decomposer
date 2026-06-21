from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_universe_symbols(path: str | Path) -> list[str]:
    source = Path(path)
    if source.suffix.lower() == ".json":
        symbols = symbols_from_json(json.loads(source.read_text(encoding="utf-8")))
    else:
        symbols = symbols_from_text(source.read_text(encoding="utf-8"))
    return dedupe_preserve_order(symbols)


def symbols_from_json(payload: Any) -> list[str]:
    if isinstance(payload, list):
        return [symbol_from_item(item) for item in payload]
    if isinstance(payload, dict):
        for key in ("symbols", "universe", "items"):
            value = payload.get(key)
            if isinstance(value, list):
                return [symbol_from_item(item) for item in value]
    raise ValueError("universe json must be a list or contain symbols/universe/items list")


def symbols_from_text(text: str) -> list[str]:
    symbols: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        first_cell = stripped.split(",")[0].strip()
        if first_cell.lower() in {"symbol", "code"}:
            continue
        symbols.append(first_cell)
    return symbols


def symbol_from_item(item: Any) -> str:
    if isinstance(item, str):
        return item.strip()
    if isinstance(item, dict):
        for key in ("symbol", "code", "ticker"):
            value = item.get(key)
            if value:
                return str(value).strip()
    raise ValueError(f"cannot read symbol from universe item: {item!r}")


def dedupe_preserve_order(symbols: list[str]) -> list[str]:
    seen: set[str] = set()
    result = []
    for symbol in symbols:
        if not symbol or symbol in seen:
            continue
        seen.add(symbol)
        result.append(symbol)
    return result
