from __future__ import annotations

from typing import Any


def render_narrative(
    classification: str,
    features: dict[str, Any],
    risk_flags: list[str],
    breakdown: dict[str, str],
    horizon_views: dict[str, str],
    action_states: dict[str, str],
) -> str:
    core_conflict = risk_flags[0] if risk_flags else f"当前更像 `{classification}`，关键要看资金和位置是否匹配。"
    return "\n".join(
        [
            f"一句话：先看 `{core_conflict}`，别急着把现在的波动理解成确定性趋势。",
            "",
            "按这套拆：",
            "",
            f"①位置——{breakdown['position']}",
            f"②性质——{breakdown['nature']}",
            f"③资金——{breakdown['capital']}",
            f"④逻辑——{breakdown['logic']}",
            "⑤周期建议（长期/中期/短期）——",
            f"- 长期：{horizon_views['long']}",
            f"- 中期：{horizon_views['mid']}",
            f"- 短期：{horizon_views['short']}",
            "⑥对策（三态）——",
            f"- 手里有：{action_states['holding']}",
            f"- 手里没有：{action_states['no_position']}",
            f"- 被套：{action_states['trapped']}",
            "",
            "一句话收尾：看资金，看节奏，别只看故事。",
        ]
    )

