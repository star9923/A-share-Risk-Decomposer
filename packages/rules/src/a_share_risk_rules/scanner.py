from __future__ import annotations

from a_share_risk_domain.models import InputBundle, ScanItem, ScanResult
from a_share_risk_rules.engine import SIGNAL_VERSION, analyze_bundle


def scan_bundles(bundles: list[InputBundle], as_of_date: str | None = None) -> ScanResult:
    snapshots = [analyze_bundle(bundle) for bundle in bundles]
    effective_date = as_of_date or (snapshots[0].as_of_date if snapshots else "")
    buckets: dict[str, list[ScanItem]] = {
        "high_risk": [],
        "capital_divergence": [],
        "distribution_suspicion": [],
        "downtrend_continuation": [],
        "trend_watch": [],
    }

    for bundle, snapshot in zip(bundles, snapshots):
        item = ScanItem(
            symbol=snapshot.symbol,
            name=bundle.quote.name,
            classification=snapshot.classification,
            composite_risk=snapshot.scores["composite_risk"],
            confidence=snapshot.scores["confidence"],
            risk_flags=snapshot.risk_flags,
            rank_reason=rank_reason(snapshot.classification, snapshot.risk_flags),
            evidence=snapshot.evidence[:5],
        )
        if item.composite_risk >= 60 or len(item.risk_flags) >= 2:
            buckets["high_risk"].append(item)
        if "价格反弹 + 主力净流出" in item.risk_flags:
            buckets["capital_divergence"].append(item)
        if snapshot.classification == "派发嫌疑":
            buckets["distribution_suspicion"].append(item)
        if snapshot.classification == "下跌中继":
            buckets["downtrend_continuation"].append(item)
        if snapshot.classification in {"趋势票", "情绪票"} and item.composite_risk <= 55:
            buckets["trend_watch"].append(item)

    return ScanResult(
        as_of_date=effective_date,
        signal_version=SIGNAL_VERSION,
        universe_size=len(bundles),
        buckets={name: sort_bucket(items) for name, items in buckets.items()},
    )


def sort_bucket(items: list[ScanItem]) -> list[ScanItem]:
    return sorted(items, key=lambda item: (item.composite_risk, item.confidence), reverse=True)


def rank_reason(classification: str, risk_flags: list[str]) -> str:
    if risk_flags:
        return risk_flags[0]
    return f"分类为 {classification}，当前风险旗标较少。"

