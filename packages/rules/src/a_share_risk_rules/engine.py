from __future__ import annotations

from statistics import mean
from typing import Any

from a_share_risk_domain.models import AnalysisSnapshot, InputBundle
from a_share_risk_llm.context import build_skill_context, render_skill_brief
from a_share_risk_llm.narrative import render_narrative


SIGNAL_VERSION = "v0"


def analyze_bundle(bundle: InputBundle) -> AnalysisSnapshot:
    features = compute_features(bundle)
    classification = classify_setup(features)
    risk_flags = detect_risk_flags(features, bundle)
    scores = score_setup(features, risk_flags)
    breakdown = build_breakdown(bundle, features, classification, risk_flags)
    horizon_views = build_horizon_views(features)
    action_states = build_action_states(features, classification)
    evidence = build_evidence(bundle, features, risk_flags)
    skill_context = build_skill_context(bundle, features, scores, risk_flags)
    ai_summary = render_skill_brief(
        classification=classification,
        risk_flags=risk_flags,
        context=skill_context,
    )
    narrative = render_narrative(
        classification=classification,
        features=features,
        risk_flags=risk_flags,
        breakdown=breakdown,
        horizon_views=horizon_views,
        action_states=action_states,
    )

    return AnalysisSnapshot(
        symbol=bundle.symbol,
        as_of_date=bundle.as_of_date,
        signal_version=SIGNAL_VERSION,
        features=features,
        classification=classification,
        scores=scores,
        risk_flags=risk_flags,
        six_part_breakdown=breakdown,
        horizon_views=horizon_views,
        action_states=action_states,
        evidence=evidence,
        narrative=narrative,
        skill_context=skill_context,
        ai_summary=ai_summary,
        ai_status="local_skill_brief",
    )


def compute_features(bundle: InputBundle) -> dict[str, Any]:
    closes = [bar.close for bar in bundle.kline_days]
    highs = [bar.high for bar in bundle.kline_days]
    lows = [bar.low for bar in bundle.kline_days]
    volumes = [bar.volume_hands for bar in bundle.kline_days]

    latest_close = closes[-1]
    recent_high = max(highs)
    recent_low = min(lows)
    recent_window = bundle.kline_days[-7:]
    recent_avg_volume = mean(bar.volume_hands for bar in recent_window)
    window_start_close = recent_window[0].close

    ma5 = moving_average(closes, 5)
    ma10 = moving_average(closes, 10)
    ma20 = moving_average(closes, 20)
    ma60 = moving_average(closes, 60)

    position_pct = 0.0
    if recent_high != recent_low:
        position_pct = round((latest_close - recent_low) / (recent_high - recent_low), 4)

    volume_ratio_7d = round(volumes[-1] / recent_avg_volume, 4) if recent_avg_volume else 0.0
    price_change_7d = pct_change(window_start_close, latest_close)
    drawdown_from_recent_high_pct = pct_change(recent_high, latest_close)
    rebound_from_recent_low_pct = pct_change(recent_low, latest_close)
    day_change_pct = pct_change(bundle.quote.prev_close, latest_close)
    distance_to_ma20_pct = pct_change(ma20, latest_close) if ma20 else None
    distance_to_ma60_pct = pct_change(ma60, latest_close) if ma60 else None

    capital_confirmed = bundle.capital.main_net_inflow_wan > 0 and bundle.capital.large_order_net_wan > 0
    capital_divergence = price_change_7d > 0 and bundle.capital.main_net_inflow_wan < 0
    trend_damage = (
        ma20 is not None
        and latest_close < ma20
        and (ma60 is None or latest_close < ma60)
        and drawdown_from_recent_high_pct <= -15
        and price_change_7d <= 0
    )
    rebound_setup = rebound_from_recent_low_pct >= 12 and drawdown_from_recent_high_pct <= -10 and price_change_7d > 0
    high_position = position_pct >= 0.72
    high_turnover = bundle.quote.turnover_rate_pct >= 15
    shrink_volume = volume_ratio_7d < 0.9
    volume_stall = volume_ratio_7d >= 1.2 and price_change_7d <= 3
    theme_hot = bundle.logic.theme_hotness in {"hot", "very_hot"}
    fresh_catalyst = bundle.logic.catalyst_freshness == "fresh"
    stale_catalyst = bundle.logic.catalyst_freshness in {"stale", "unknown"}
    strong_resonance = bundle.logic.sector_resonance in {"medium", "strong"}
    fundamentals_weak = bundle.logic.fundamentals_state == "weakening"
    note_mentions_bottom_fishing = "低吸" in bundle.research_note
    distribution_pressure = (
        high_position
        and high_turnover
        and bundle.capital.main_net_inflow_wan < 0
        and (price_change_7d <= 3 or drawdown_from_recent_high_pct < 0)
    )

    return {
        "latest_close": latest_close,
        "recent_high": recent_high,
        "recent_low": recent_low,
        "ma5": ma5,
        "ma10": ma10,
        "ma20": ma20,
        "ma60": ma60,
        "position_pct": position_pct,
        "volume_ratio_7d": volume_ratio_7d,
        "price_change_7d": price_change_7d,
        "drawdown_from_recent_high_pct": drawdown_from_recent_high_pct,
        "rebound_from_recent_low_pct": rebound_from_recent_low_pct,
        "day_change_pct": day_change_pct,
        "distance_to_ma20_pct": distance_to_ma20_pct,
        "distance_to_ma60_pct": distance_to_ma60_pct,
        "above_ma5": latest_close >= ma5 if ma5 is not None else None,
        "above_ma10": latest_close >= ma10 if ma10 is not None else None,
        "above_ma20": latest_close >= ma20 if ma20 is not None else None,
        "above_ma60": latest_close >= ma60 if ma60 is not None else None,
        "capital_confirmed": capital_confirmed,
        "capital_divergence": capital_divergence,
        "trend_damage": trend_damage,
        "rebound_setup": rebound_setup,
        "high_position": high_position,
        "high_turnover": high_turnover,
        "shrink_volume": shrink_volume,
        "volume_stall": volume_stall,
        "distribution_pressure": distribution_pressure,
        "theme_hot": theme_hot,
        "fresh_catalyst": fresh_catalyst,
        "stale_catalyst": stale_catalyst,
        "strong_resonance": strong_resonance,
        "fundamentals_weak": fundamentals_weak,
        "note_mentions_bottom_fishing": note_mentions_bottom_fishing,
        "main_net_inflow_wan": round(bundle.capital.main_net_inflow_wan, 2),
        "large_order_net_wan": round(bundle.capital.large_order_net_wan, 2),
        "buy_sell_ratio": bundle.capital.buy_sell_ratio,
        "financing_balance_yi": bundle.capital.financing_balance_yi,
        "flow_streak_days": bundle.capital.flow_streak_days,
        "turnover_rate_pct": round(bundle.quote.turnover_rate_pct, 2),
        "amount_wan": round(bundle.quote.amount_wan, 2),
        "market_cap_yi": bundle.quote.market_cap_yi,
        "circulating_market_cap_yi": bundle.quote.circulating_market_cap_yi,
        "pe_ttm": bundle.quote.pe_ttm,
        "pb": bundle.quote.pb,
    }


def classify_setup(features: dict[str, Any]) -> str:
    if features["distribution_pressure"]:
        return "派发嫌疑"
    if features["trend_damage"] and features["shrink_volume"]:
        return "下跌中继"
    if features["fundamentals_weak"] and features["theme_hot"]:
        return "基本面拖后腿"
    if features["rebound_setup"] and features["capital_divergence"]:
        return "反弹票"
    if (
        features["capital_confirmed"]
        and features["strong_resonance"]
        and not features["trend_damage"]
        and not features["high_position"]
    ):
        return "趋势票"
    if features["theme_hot"] and features["fresh_catalyst"] and features["strong_resonance"]:
        return "情绪票"
    if features["fundamentals_weak"]:
        return "基本面拖后腿"
    if features["rebound_setup"]:
        return "反弹票"
    return "下跌中继" if features["trend_damage"] else "趋势票"


def detect_risk_flags(features: dict[str, Any], bundle: InputBundle) -> list[str]:
    flags: list[str] = []
    if features["capital_divergence"]:
        flags.append("价格反弹 + 主力净流出")
    if features["distribution_pressure"] and features["volume_stall"]:
        flags.append("高位 + 巨量换手 + 放量不涨")
    elif features["distribution_pressure"]:
        flags.append("高位 + 巨量换手 + 放量不涨")
    if features["trend_damage"] and features["shrink_volume"] and not features["capital_confirmed"]:
        flags.append("趋势破坏 + 缩量阴跌 + 无承接")
    if features["theme_hot"] and features["fundamentals_weak"]:
        flags.append("题材很热 + 基本面变差")
    if features["stale_catalyst"] and not features["fresh_catalyst"]:
        flags.append("没有新催化 + 靠故事续命")
    if features["high_position"] and features["drawdown_from_recent_high_pct"] < 0 and features["note_mentions_bottom_fishing"]:
        flags.append("高位回落中幻想低吸")
    if "周期" in bundle.research_note and features["theme_hot"] and features["high_position"]:
        flags.append("周期股在人气最热时接盘")
    return flags


def score_setup(features: dict[str, Any], risk_flags: list[str]) -> dict[str, float]:
    position_score = 35.0
    capital_score = 30.0
    logic_score = 25.0

    if features["high_position"]:
        position_score += 20
    if features["trend_damage"]:
        position_score += 25
    if features["rebound_setup"]:
        position_score += 10

    if features["capital_divergence"]:
        capital_score += 35
    if features["main_net_inflow_wan"] < 0:
        capital_score += 15
    if features["capital_confirmed"]:
        capital_score -= 15

    if features["stale_catalyst"]:
        logic_score += 20
    if features["fundamentals_weak"]:
        logic_score += 25
    if features["fresh_catalyst"] and features["strong_resonance"]:
        logic_score -= 10

    composite_risk = clamp(0.35 * position_score + 0.40 * capital_score + 0.25 * logic_score + len(risk_flags) * 3)
    confidence = round(
        clamp(
            45
            + (10 if features["ma20"] is not None else 0)
            + (10 if features["ma60"] is not None else 0)
            + (10 if features["turnover_rate_pct"] > 0 else 0)
            + (10 if features["main_net_inflow_wan"] != 0 else 0)
            + (5 if features["fresh_catalyst"] or features["stale_catalyst"] else 0),
            0,
            100,
        ),
        1,
    )

    return {
        "position_score": round(clamp(position_score), 1),
        "capital_score": round(clamp(capital_score), 1),
        "logic_score": round(clamp(logic_score), 1),
        "composite_risk": round(composite_risk, 1),
        "confidence": confidence,
    }


def build_breakdown(
    bundle: InputBundle,
    features: dict[str, Any],
    classification: str,
    risk_flags: list[str],
) -> dict[str, str]:
    position = (
        f"当前价位处在近段波动区间的 {features['position_pct']:.0%}，"
        f"距近期高点回撤 {features['drawdown_from_recent_high_pct']:.2f}%，"
        f"自近期低点反弹 {features['rebound_from_recent_low_pct']:.2f}%。"
    )
    nature = f"盘面更像 `{classification}`，关键不在故事本身，而在这个位置是否还有增量承接。"
    capital = (
        f"主力净额 {features['main_net_inflow_wan']:.2f} 万，"
        f"大单净额 {features['large_order_net_wan']:.2f} 万，"
        f"近 7 日量比 {features['volume_ratio_7d']:.2f}。"
    )
    logic = (
        "题材和催化需要和位置拆开看。"
        if not risk_flags
        else f"当前最需要先处理的矛盾是：{'；'.join(risk_flags)}。"
    )
    return {
        "position": position,
        "nature": nature,
        "capital": capital,
        "logic": logic,
        "cycle": "长期看产业与基本面，中期看趋势是否修复，短期看资金是否回流。",
        "action": "先让盘面回答主力回没回来，再决定是否继续跟踪。"
    }


def build_horizon_views(features: dict[str, Any]) -> dict[str, str]:
    long_view = (
        "如果后续基本面和产业逻辑能继续验证，长期才有跟踪价值；"
        "没看到经营改善前，更适合当观察对象。"
    )
    mid_view = (
        "中期要先看趋势是否修复。"
        if features["trend_damage"]
        else "中期可以看催化是否扩散成板块共振，但不能只靠情绪续命。"
    )
    short_view = (
        "短期先看量价和资金是否同步修复，没出现增量确认前不把反抽当反转。"
        if features["capital_divergence"] or features["trend_damage"]
        else "短期可以观察压力位附近是否放量突破，并跟踪资金是否继续净流入。"
    )
    return {"long": long_view, "mid": mid_view, "short": short_view}


def build_action_states(features: dict[str, Any], classification: str) -> dict[str, str]:
    return {
        "holding": (
            "如果后续放量不涨、主力继续净流出，就说明持有逻辑要收紧。"
            if classification in {"派发嫌疑", "反弹票"}
            else "如果趋势线和资金同步维持，才说明持有纪律还有效。"
        ),
        "no_position": "没出现结构修复和资金确认前，先别把故事当成进场理由。",
        "trapped": (
            "被套状态先看反弹质量，弱反抽更适合重估仓位，而不是先加仓摊平。"
            if features["trend_damage"]
            else "如果只是反弹票，先等承接是否持续，再决定是否继续观察。"
        ),
    }


def build_evidence(bundle: InputBundle, features: dict[str, Any], risk_flags: list[str]) -> list[str]:
    evidence = [
        f"最新收盘 {features['latest_close']:.2f}",
        f"当日涨跌 {features['day_change_pct']:.2f}%",
        f"换手率 {features['turnover_rate_pct']:.2f}%",
        f"成交额 {features['amount_wan']:.2f} 万",
        f"近 7 日涨跌幅 {features['price_change_7d']:.2f}%",
        f"区间高低 {features['recent_high']:.2f}/{features['recent_low']:.2f}",
        f"位置百分位 {features['position_pct']:.0%}",
        f"MA5/10/20/60 {fmt_optional(features['ma5'])}/{fmt_optional(features['ma10'])}/{fmt_optional(features['ma20'])}/{fmt_optional(features['ma60'])}",
        f"距 MA20 {fmt_optional(features['distance_to_ma20_pct'], suffix='%')}",
        f"主力净额 {features['main_net_inflow_wan']:.2f} 万",
        f"大单净额 {features['large_order_net_wan']:.2f} 万",
    ]
    if features["market_cap_yi"] is not None:
        evidence.append(f"总市值 {features['market_cap_yi']:.2f} 亿")
    if features["pe_ttm"] is not None or features["pb"] is not None:
        evidence.append(f"PE/PB {fmt_optional(features['pe_ttm'])}/{fmt_optional(features['pb'])}")
    if features["buy_sell_ratio"] is not None:
        evidence.append(f"买卖比 {fmt_optional(features['buy_sell_ratio'])}")
    if features["financing_balance_yi"] is not None:
        evidence.append(f"融资余额 {fmt_optional(features['financing_balance_yi'])} 亿")
    if bundle.logic.catalyst_freshness != "unknown":
        evidence.append(f"催化新鲜度 {bundle.logic.catalyst_freshness}")
    if bundle.logic.sector_resonance != "unknown":
        evidence.append(f"板块共振 {bundle.logic.sector_resonance}")
    if bundle.logic.fundamentals_state != "unknown":
        evidence.append(f"基本面状态 {bundle.logic.fundamentals_state}")
    if bundle.logic.theme_hotness != "unknown":
        evidence.append(f"题材热度 {bundle.logic.theme_hotness}")
    evidence.extend(risk_flags)
    return evidence


def moving_average(values: list[float], window: int) -> float | None:
    if len(values) < window:
        return None
    return round(mean(values[-window:]), 4)


def pct_change(start: float, end: float) -> float:
    if start == 0:
        return 0.0
    return round((end / start - 1) * 100, 4)


def fmt_optional(value: Any, suffix: str = "") -> str:
    if value is None:
        return "NA"
    if isinstance(value, float):
        return f"{value:.2f}{suffix}"
    return f"{value}{suffix}"


def clamp(value: float, lower: float = 0.0, upper: float = 100.0) -> float:
    return max(lower, min(upper, value))
