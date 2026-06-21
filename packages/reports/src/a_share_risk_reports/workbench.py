from __future__ import annotations

from html import escape
from typing import Any


def render_workbench(analysis: dict[str, Any], scan: dict[str, Any], backtest: dict[str, Any]) -> str:
    symbol = analysis.get("symbol", "")
    as_of_date = analysis.get("as_of_date", "")
    classification = analysis.get("classification", "")
    scores = analysis.get("scores", {})
    risk_flags = analysis.get("risk_flags", [])
    narrative = analysis.get("narrative", "")
    features = analysis.get("features", {})

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html(symbol)} A股风险拆解工作台</title>
  <style>
    :root {{
      --ink: #1c2326;
      --muted: #667276;
      --line: #d9e0de;
      --paper: #f7f6f0;
      --panel: #ffffff;
      --teal: #176f6a;
      --teal-soft: #d8efea;
      --amber: #a96512;
      --amber-soft: #f5dfbd;
      --red: #b13d32;
      --red-soft: #f2d5d1;
      --blue: #2f5f8f;
      --green: #437048;
    }}

    * {{ box-sizing: border-box; }}

    body {{
      margin: 0;
      color: var(--ink);
      background: linear-gradient(180deg, #f7f6f0 0%, #eef3f1 54%, #f7f6f0 100%);
      font-family: "Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", sans-serif;
      line-height: 1.5;
    }}

    .shell {{
      width: min(1480px, calc(100vw - 32px));
      margin: 0 auto;
      padding: 24px 0 40px;
    }}

    .topbar {{
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 20px;
      align-items: end;
      padding: 0 0 18px;
      border-bottom: 2px solid var(--ink);
    }}

    h1 {{
      margin: 0;
      font-family: "Noto Serif CJK SC", "Songti SC", Georgia, serif;
      font-size: clamp(26px, 4vw, 44px);
      font-weight: 780;
      letter-spacing: 0;
    }}

    .meta, .fine {{
      color: var(--muted);
      font-size: 13px;
    }}

    .toolbar {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      justify-content: flex-end;
    }}

    .chip, .flag {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      border: 1px solid var(--line);
      background: var(--panel);
      padding: 5px 9px;
      font-size: 12px;
      white-space: nowrap;
    }}

    .chip.strong {{ border-color: var(--teal); color: var(--teal); background: var(--teal-soft); }}
    .chip.warn {{ border-color: var(--amber); color: var(--amber); background: var(--amber-soft); }}
    .chip.danger {{ border-color: var(--red); color: var(--red); background: var(--red-soft); }}

    .kpis {{
      display: grid;
      grid-template-columns: repeat(5, minmax(130px, 1fr));
      gap: 10px;
      margin: 16px 0;
    }}

    .kpi, .panel, .card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 6px;
    }}

    .kpi {{
      padding: 12px;
      min-height: 84px;
    }}

    .label {{
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 6px;
    }}

    .value {{
      font-size: 24px;
      font-weight: 760;
      letter-spacing: 0;
    }}

    .tabs {{
      display: grid;
      gap: 12px;
    }}

    .tab-input {{
      position: absolute;
      opacity: 0;
      pointer-events: none;
    }}

    .tabbar {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      border-bottom: 1px solid var(--line);
      padding-bottom: 8px;
    }}

    .tabbar label {{
      cursor: pointer;
      border: 1px solid var(--line);
      background: #fbfbf7;
      padding: 8px 12px;
      border-radius: 6px;
      font-size: 14px;
    }}

    #tab-analysis:checked ~ .tabbar label[for="tab-analysis"],
    #tab-scan:checked ~ .tabbar label[for="tab-scan"],
    #tab-backtest:checked ~ .tabbar label[for="tab-backtest"] {{
      color: #fff;
      background: var(--ink);
      border-color: var(--ink);
    }}

    .view {{ display: none; }}
    #tab-analysis:checked ~ .views .analysis-view,
    #tab-scan:checked ~ .views .scan-view,
    #tab-backtest:checked ~ .views .backtest-view {{ display: block; }}

    .grid-2 {{
      display: grid;
      grid-template-columns: minmax(0, 1.1fr) minmax(360px, 0.9fr);
      gap: 14px;
    }}

    .panel {{
      padding: 16px;
    }}

    .panel h2, .panel h3 {{
      margin: 0 0 12px;
      font-size: 18px;
      letter-spacing: 0;
    }}

    .narrative {{
      white-space: pre-wrap;
      font-size: 15px;
    }}

    .flags {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin: 8px 0 14px;
    }}

    .flag {{
      border-color: var(--red);
      color: var(--red);
      background: var(--red-soft);
    }}

    .metric-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
    }}

    .metric {{
      padding: 10px;
      border: 1px solid var(--line);
      border-radius: 4px;
      background: #fbfbf7;
    }}

    .bucket-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
    }}

    .card {{
      padding: 12px;
      margin-bottom: 10px;
    }}

    .card-head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 8px;
    }}

    .score {{
      font-variant-numeric: tabular-nums;
      font-weight: 760;
      color: var(--red);
    }}

    table {{
      width: 100%;
      border-collapse: collapse;
      background: var(--panel);
      border: 1px solid var(--line);
    }}

    th, td {{
      text-align: left;
      border-bottom: 1px solid var(--line);
      padding: 9px 10px;
      font-size: 13px;
      vertical-align: top;
    }}

    th {{
      color: var(--muted);
      background: #fbfbf7;
      font-weight: 680;
    }}

    .negative {{ color: var(--red); }}
    .positive {{ color: var(--green); }}

    @media (max-width: 980px) {{
      .topbar, .grid-2, .bucket-grid {{
        grid-template-columns: 1fr;
      }}

      .toolbar {{
        justify-content: flex-start;
      }}

      .kpis {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }}
    }}

    @media (max-width: 560px) {{
      .shell {{
        width: min(100vw - 20px, 1480px);
        padding-top: 14px;
      }}

      .kpis, .metric-grid {{
        grid-template-columns: 1fr;
      }}

      th, td {{
        padding: 8px 6px;
      }}
    }}
  </style>
</head>
<body>
  <main class="shell">
    <section class="topbar">
      <div>
        <div class="meta">{html(as_of_date)} / signal {html(analysis.get("signal_version", ""))}</div>
        <h1>{html(symbol)} {html(classification)}</h1>
      </div>
      <div class="toolbar">
        <span class="chip strong">扫描 {html(scan.get("universe_size", 0))} 只</span>
        <span class="chip warn">回测 {html(backtest.get("case_count", 0))} 组</span>
        <span class="{risk_chip(scores.get("composite_risk"))}">风险 {fmt(scores.get("composite_risk"))}</span>
      </div>
    </section>

    <section class="kpis">
      {kpi("综合风险", fmt(scores.get("composite_risk")), "composite")}
      {kpi("置信度", fmt(scores.get("confidence")), "confidence")}
      {kpi("近7日涨跌", pct(features.get("price_change_7d")), "7d")}
      {kpi("主力净额", money_wan(features.get("main_net_inflow_wan")), "capital")}
      {kpi("换手率", pct(features.get("turnover_rate_pct"), suffix="%"), "turnover")}
    </section>

    <section class="tabs">
      <input class="tab-input" id="tab-analysis" name="tab" type="radio" checked>
      <input class="tab-input" id="tab-scan" name="tab" type="radio">
      <input class="tab-input" id="tab-backtest" name="tab" type="radio">
      <div class="tabbar">
        <label for="tab-analysis">单票拆解</label>
        <label for="tab-scan">扫描榜单</label>
        <label for="tab-backtest">回测摘要</label>
      </div>
      <div class="views">
        <section class="view analysis-view">
          <div class="grid-2">
            <article class="panel">
              <h2>六维拆解</h2>
              <div class="flags">{render_flags(risk_flags)}</div>
              <div class="narrative">{html(narrative)}</div>
            </article>
            <aside class="panel">
              <h2>证据</h2>
              {render_evidence(analysis.get("evidence", []))}
              <h3>关键特征</h3>
              {render_metrics(features)}
            </aside>
          </div>
        </section>
        <section class="view scan-view">
          {render_scan(scan)}
        </section>
        <section class="view backtest-view">
          {render_backtest(backtest)}
        </section>
      </div>
    </section>
  </main>
</body>
</html>
"""


def render_flags(flags: list[Any]) -> str:
    if not flags:
        return '<span class="chip strong">暂无红旗</span>'
    return "".join(f'<span class="flag">{html(flag)}</span>' for flag in flags)


def render_evidence(evidence: list[Any]) -> str:
    if not evidence:
        return '<p class="fine">暂无证据</p>'
    items = "".join(f"<li>{html(item)}</li>" for item in evidence)
    return f"<ul>{items}</ul>"


def render_metrics(features: dict[str, Any]) -> str:
    metrics = [
        ("位置百分位", pct(features.get("position_pct"), scale=100, suffix="%")),
        ("近期高点回撤", pct(features.get("drawdown_from_recent_high_pct"), suffix="%")),
        ("近期低点反弹", pct(features.get("rebound_from_recent_low_pct"), suffix="%")),
        ("近7日量比", fmt(features.get("volume_ratio_7d"))),
        ("大单净额", money_wan(features.get("large_order_net_wan"))),
        ("成交额", money_wan(features.get("amount_wan"))),
    ]
    body = "".join(
        f'<div class="metric"><div class="label">{html(label)}</div><div>{html(value)}</div></div>'
        for label, value in metrics
    )
    return f'<div class="metric-grid">{body}</div>'


def render_scan(scan: dict[str, Any]) -> str:
    buckets = scan.get("buckets", {})
    labels = {
        "high_risk": "高风险",
        "capital_divergence": "资金背离",
        "distribution_suspicion": "派发嫌疑",
        "downtrend_continuation": "下跌中继",
        "trend_watch": "趋势观察",
    }
    columns = []
    for key, label in labels.items():
        items = buckets.get(key, [])
        cards = "".join(render_scan_item(item) for item in items) or '<p class="fine">暂无样本</p>'
        columns.append(f'<section class="panel"><h2>{html(label)} · {len(items)}</h2>{cards}</section>')
    return f'<div class="bucket-grid">{"".join(columns)}</div>'


def render_scan_item(item: dict[str, Any]) -> str:
    flags = item.get("risk_flags", [])
    first_flag = flags[0] if flags else item.get("rank_reason", "")
    return f"""
    <article class="card">
      <div class="card-head">
        <strong>{html(item.get("symbol", ""))} {html(item.get("name", ""))}</strong>
        <span class="score">{fmt(item.get("composite_risk"))}</span>
      </div>
      <div class="meta">{html(item.get("classification", ""))}</div>
      <p>{html(first_flag)}</p>
    </article>
    """


def render_backtest(backtest: dict[str, Any]) -> str:
    summary = backtest.get("summary", {})
    overall = summary.get("overall", {})
    trades = backtest.get("trades", [])
    windows = backtest.get("holding_windows", [])
    return f"""
    <div class="grid-2">
      <section class="panel">
        <h2>窗口表现</h2>
        {render_window_table(overall, windows)}
      </section>
      <section class="panel">
        <h2>分类表现</h2>
        {render_group_summary(summary.get("by_classification", {}), windows)}
      </section>
    </div>
    <section class="panel" style="margin-top: 12px;">
      <h2>交易样本</h2>
      {render_trade_table(trades, windows)}
    </section>
    """


def render_window_table(group: dict[str, Any], windows: list[Any]) -> str:
    rows = []
    for window in windows:
        data = group.get(f"window_{window}", {})
        rows.append(
            "<tr>"
            f"<td>{html(window)}日</td>"
            f"<td>{html(data.get('sample_size', 0))}</td>"
            f"<td class='{return_class(data.get('avg_return_pct'))}'>{pct(data.get('avg_return_pct'), suffix='%')}</td>"
            f"<td>{pct(data.get('win_rate_pct'), suffix='%')}</td>"
            f"<td class='{return_class(data.get('worst_return_pct'))}'>{pct(data.get('worst_return_pct'), suffix='%')}</td>"
            f"<td class='{return_class(data.get('best_return_pct'))}'>{pct(data.get('best_return_pct'), suffix='%')}</td>"
            "</tr>"
        )
    return table(["窗口", "样本", "均值", "胜率", "最弱", "最强"], rows)


def render_group_summary(groups: dict[str, Any], windows: list[Any]) -> str:
    rows = []
    first_window = windows[0] if windows else ""
    for name, data in groups.items():
        window = data.get(f"window_{first_window}", {})
        rows.append(
            "<tr>"
            f"<td>{html(name)}</td>"
            f"<td>{html(data.get('count', 0))}</td>"
            f"<td class='{return_class(window.get('avg_return_pct'))}'>{pct(window.get('avg_return_pct'), suffix='%')}</td>"
            f"<td>{pct(window.get('win_rate_pct'), suffix='%')}</td>"
            "</tr>"
        )
    return table(["分类", "样本", f"{html(first_window)}日均值", "胜率"], rows)


def render_trade_table(trades: list[dict[str, Any]], windows: list[Any]) -> str:
    headers = ["股票", "分类", "风险", *[f"{window}日" for window in windows]]
    rows = []
    for trade in trades:
        return_cells = "".join(
            f"<td class='{return_class(trade.get('returns_pct', {}).get(str(window)))}'>"
            f"{pct(trade.get('returns_pct', {}).get(str(window)), suffix='%')}</td>"
            for window in windows
        )
        rows.append(
            "<tr>"
            f"<td>{html(trade.get('symbol', ''))}</td>"
            f"<td>{html(trade.get('classification', ''))}</td>"
            f"<td>{fmt(trade.get('composite_risk'))}</td>"
            f"{return_cells}"
            "</tr>"
        )
    return table(headers, rows)


def table(headers: list[Any], rows: list[str]) -> str:
    head = "".join(f"<th>{html(header)}</th>" for header in headers)
    body = "".join(rows) if rows else f'<tr><td colspan="{len(headers)}">暂无样本</td></tr>'
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def kpi(label: str, value: str, key: str) -> str:
    return (
        f'<article class="kpi" data-key="{html(key)}">'
        f'<div class="label">{html(label)}</div>'
        f'<div class="value">{html(value)}</div>'
        "</article>"
    )


def risk_chip(value: Any) -> str:
    numeric = to_float(value)
    if numeric is None:
        return "chip"
    if numeric >= 65:
        return "chip danger"
    if numeric >= 55:
        return "chip warn"
    return "chip strong"


def return_class(value: Any) -> str:
    numeric = to_float(value)
    if numeric is None:
        return ""
    return "positive" if numeric > 0 else "negative" if numeric < 0 else ""


def money_wan(value: Any) -> str:
    numeric = to_float(value)
    if numeric is None:
        return "-"
    return f"{numeric:.0f}万"


def pct(value: Any, scale: float = 1.0, suffix: str = "") -> str:
    numeric = to_float(value)
    if numeric is None:
        return "-"
    return f"{numeric * scale:.2f}{suffix}"


def fmt(value: Any) -> str:
    numeric = to_float(value)
    if numeric is None:
        return "-"
    if numeric.is_integer():
        return str(int(numeric))
    return f"{numeric:.1f}"


def html(value: Any) -> str:
    return escape(str(value))


def to_float(value: Any) -> float | None:
    if value in (None, "", "--"):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

