from __future__ import annotations

from typing import Any

from a_share_risk_domain.models import InputBundle


def build_skill_context(
    bundle: InputBundle,
    features: dict[str, Any],
    scores: dict[str, float],
    risk_flags: list[str],
) -> dict[str, Any]:
    recent_days = bundle.kline_days[-7:]
    return {
        "data_coverage": data_coverage(bundle),
        "quote": {
            "name": bundle.quote.name,
            "code": bundle.quote.code,
            "latest_close": features.get("latest_close"),
            "prev_close": bundle.quote.prev_close,
            "day_change_pct": features.get("day_change_pct"),
            "turnover_rate_pct": features.get("turnover_rate_pct"),
            "amount_wan": features.get("amount_wan"),
            "market_cap_yi": features.get("market_cap_yi"),
            "circulating_market_cap_yi": features.get("circulating_market_cap_yi"),
            "pe_ttm": features.get("pe_ttm"),
            "pb": features.get("pb"),
            "update_time": bundle.quote.update_time,
        },
        "trend": {
            "lookback_days": len(bundle.kline_days),
            "recent_high": features.get("recent_high"),
            "recent_low": features.get("recent_low"),
            "position_pct": features.get("position_pct"),
            "price_change_7d": features.get("price_change_7d"),
            "drawdown_from_recent_high_pct": features.get("drawdown_from_recent_high_pct"),
            "rebound_from_recent_low_pct": features.get("rebound_from_recent_low_pct"),
            "ma5": features.get("ma5"),
            "ma10": features.get("ma10"),
            "ma20": features.get("ma20"),
            "ma60": features.get("ma60"),
            "distance_to_ma20_pct": features.get("distance_to_ma20_pct"),
            "distance_to_ma60_pct": features.get("distance_to_ma60_pct"),
            "above_ma20": features.get("above_ma20"),
            "above_ma60": features.get("above_ma60"),
        },
        "capital": {
            "main_net_inflow_wan": features.get("main_net_inflow_wan"),
            "large_order_net_wan": features.get("large_order_net_wan"),
            "buy_sell_ratio": features.get("buy_sell_ratio"),
            "financing_balance_yi": features.get("financing_balance_yi"),
            "flow_streak_days": features.get("flow_streak_days"),
            "volume_ratio_7d": features.get("volume_ratio_7d"),
            "capital_confirmed": features.get("capital_confirmed"),
            "capital_divergence": features.get("capital_divergence"),
            "capital_score": scores.get("capital_score"),
        },
        "logic": {
            "catalyst_freshness": bundle.logic.catalyst_freshness,
            "sector_resonance": bundle.logic.sector_resonance,
            "fundamentals_state": bundle.logic.fundamentals_state,
            "theme_hotness": bundle.logic.theme_hotness,
            "research_note": bundle.research_note,
            "logic_score": scores.get("logic_score"),
        },
        "recent_days": [
            {
                "date": bar.date,
                "open": bar.open,
                "close": bar.close,
                "high": bar.high,
                "low": bar.low,
                "volume_hands": bar.volume_hands,
                "close_change_pct": _day_change_pct(recent_days, index),
            }
            for index, bar in enumerate(recent_days)
        ],
        "risk_flags": risk_flags,
    }


def render_skill_brief(
    *,
    classification: str,
    risk_flags: list[str],
    context: dict[str, Any],
) -> str:
    quote = context["quote"]
    trend = context["trend"]
    capital = context["capital"]
    logic = context["logic"]
    risk_line = "；".join(risk_flags) if risk_flags else f"当前更像{classification}，需要继续看资金和趋势确认"
    return "\n".join(
        [
            f"AI/Skill增强视角：{quote.get('name') or quote.get('code')} 当前核心矛盾是「{risk_line}」。",
            (
                "位置："
                f"近段区间位置约 {_pct(trend.get('position_pct'))}，"
                f"距高点 {trend.get('drawdown_from_recent_high_pct')}%，"
                f"自低点反弹 {trend.get('rebound_from_recent_low_pct')}%，"
                f"与 MA20 偏离 {trend.get('distance_to_ma20_pct')}%。"
            ),
            (
                "资金："
                f"主力净额 {capital.get('main_net_inflow_wan')} 万，"
                f"大单净额 {capital.get('large_order_net_wan')} 万，"
                f"量比 {capital.get('volume_ratio_7d')}，"
                f"资金确认={capital.get('capital_confirmed')}。"
            ),
            (
                "逻辑："
                f"催化={logic.get('catalyst_freshness')}，"
                f"板块共振={logic.get('sector_resonance')}，"
                f"基本面={logic.get('fundamentals_state')}，"
                f"题材热度={logic.get('theme_hotness')}。"
            ),
            "结论：题材和AI归纳只能解释“为什么被关注”，能不能参与仍要回到位置、成交结构和资金确认。该输出用于风险拆解，不构成个性化买卖建议。",
        ]
    )


def data_coverage(bundle: InputBundle) -> list[str]:
    coverage = [
        f"K线 {len(bundle.kline_days)} 日",
        "腾讯行情",
        "换手/成交额" if bundle.quote.turnover_rate_pct or bundle.quote.amount_wan else "缺少换手/成交额",
    ]
    if bundle.capital.main_net_inflow_wan or bundle.capital.large_order_net_wan:
        coverage.append("资金流")
    else:
        coverage.append("缺少实时资金流")
    if bundle.logic.catalyst_freshness != "unknown" or bundle.logic.theme_hotness != "unknown":
        coverage.append("题材/逻辑")
    else:
        coverage.append("缺少题材/逻辑")
    if bundle.quote.pe_ttm is not None or bundle.quote.pb is not None:
        coverage.append("估值")
    else:
        coverage.append("缺少估值")
    return coverage


def _day_change_pct(days: list[Any], index: int) -> float | None:
    if index == 0:
        return None
    previous_close = days[index - 1].close
    if previous_close == 0:
        return None
    return round((days[index].close / previous_close - 1) * 100, 4)


def _pct(value: Any) -> str:
    if not isinstance(value, (int, float)):
        return "未知"
    return f"{value * 100:.0f}%"
