import ModelSettingsPanel from "./ModelSettingsPanel";
import { getApiBaseUrl, loadWorkbenchData } from "../lib/api";
import type { BacktestSummaryGroup, BacktestWindowSummary, ScanResult, SkillContext, SourceKind } from "../lib/types";

export const dynamic = "force-dynamic";

type PageSearchParams = Record<string, string | string[] | undefined>;
type RecentDayRow = {
  date: string;
  close: number | null;
  closeChangePct: number | null;
  volumeHands: number | null;
};

const bucketConfig = [
  ["high_risk", "高风险"],
  ["capital_divergence", "资金背离"],
  ["distribution_suspicion", "派发嫌疑"],
  ["downtrend_continuation", "下跌中继"],
  ["trend_watch", "趋势观察"],
] as const;

export default async function Home({ searchParams }: { searchParams?: Promise<PageSearchParams> }) {
  const params = (await searchParams) ?? {};
  const symbolQuery = searchValue(params.symbol) || "600001";
  const asOfDate = searchValue(params.date) || "2026-06-19";
  const lookbackDays = parsePositiveInt(searchValue(params.lookback), 80);
  const apiBaseUrl = getApiBaseUrl();
  const workbench = await loadWorkbenchData({
    symbol: symbolQuery,
    asOfDate,
    lookbackDays,
    holdingWindows: [3, 5],
  });
  const { analysis, scan, backtest } = workbench;
  const narrativeLines = splitNarrative(analysis.narrative);
  const aiSummaryLines = splitNarrative(analysis.ai_summary || "");
  const skillContext = analysis.skill_context ?? {};
  const dataCoverage = stringList(skillContext.data_coverage);
  const recentDays = recentDayRows(skillContext);
  const primaryWindow = backtest.holding_windows[0] ?? 3;
  const backtestRows = buildBacktestRows(backtest.summary.overall, backtest.summary.by_classification, primaryWindow);

  return (
    <main className="workbench-shell">
      <header className="top-strip">
        <div>
          <p className="eyebrow">
            {analysis.as_of_date} / signal {analysis.signal_version}
          </p>
          <h1>
            {analysis.symbol} <span>{analysis.classification}</span>
          </h1>
        </div>
        <div className="toolbar" aria-label="工作台状态">
          <span className={`status-pill ${workbench.source === "api" ? "strong" : "warn"}`}>
            {sourceLabel(workbench.source)}
          </span>
          <span className="status-pill warn">扫描 {scan.universe_size} 只</span>
          <span className="status-pill danger">风险 {formatNumber(analysis.scores.composite_risk, 1)}</span>
        </div>
      </header>

      <form className="scan-search" action="/" aria-label="股票扫描">
        <label>
          <span>代码/名称</span>
          <input name="symbol" defaultValue={symbolQuery} placeholder="600001 或 样例反弹票" />
        </label>
        <label>
          <span>交易日</span>
          <input name="date" defaultValue={asOfDate} inputMode="numeric" />
        </label>
        <input type="hidden" name="lookback" value={lookbackDays} />
        <button type="submit">扫描</button>
      </form>

      {(workbench.notice || workbench.errors?.length) && (
        <section className="notice-panel" role="status">
          <strong>{workbench.notice}</strong>
          {workbench.errors?.map((error) => (
            <p key={error}>{error}</p>
          ))}
        </section>
      )}

      <section className="kpi-grid" aria-label="核心指标">
        <Kpi label="综合风险" value={formatNumber(analysis.scores.composite_risk, 1)} tone="danger" />
        <Kpi label="置信度" value={formatNumber(analysis.scores.confidence, 0)} tone="strong" />
        <Kpi label="近7日涨跌" value={formatPct(analysis.features.price_change_7d)} tone="warn" />
        <Kpi label="主力净额" value={formatMoneyWan(analysis.features.main_net_inflow_wan)} tone="danger" />
        <Kpi label="换手率" value={formatPct(analysis.features.turnover_rate_pct)} tone="neutral" />
      </section>

      <section className="tabs">
        <input id="tab-analysis" name="tab" type="radio" defaultChecked />
        <input id="tab-scan" name="tab" type="radio" />
        <input id="tab-backtest" name="tab" type="radio" />
        <input id="tab-settings" name="tab" type="radio" />

        <nav className="tab-list" aria-label="工作台视图">
          <label htmlFor="tab-analysis">单票拆解</label>
          <label htmlFor="tab-scan">扫描榜单</label>
          <label htmlFor="tab-backtest">回测摘要</label>
          <label htmlFor="tab-settings">模型设置</label>
        </nav>

        <div className="tab-panels">
          <section className="tab-panel analysis-panel">
            <div className="analysis-grid">
              <article className="panel major-panel">
                <div className="section-head">
                  <p className="eyebrow">Six-part risk map</p>
                  <h2>六维拆解</h2>
                </div>
                <div className="flag-row">
                  {analysis.risk_flags.map((flag) => (
                    <span className="risk-flag" key={flag}>
                      {flag}
                    </span>
                  ))}
                </div>
                <div className="narrative">
                  {narrativeLines.map((line) => (
                    <p key={line}>{line}</p>
                  ))}
                </div>
              </article>

              <aside className="panel evidence-panel">
                <div className="section-head">
                  <p className="eyebrow">Evidence</p>
                  <h2>证据与特征</h2>
                </div>
                <dl className="feature-list">
                  <Feature label="最新收盘" value={formatNumber(analysis.features.latest_close, 2)} />
                  <Feature label="当日涨跌" value={formatPct(analysis.features.day_change_pct)} />
                  <Feature label="位置百分位" value={formatRatioPct(analysis.features.position_pct)} />
                  <Feature label="近期高点回撤" value={formatPct(analysis.features.drawdown_from_recent_high_pct)} />
                  <Feature label="MA20偏离" value={formatPct(analysis.features.distance_to_ma20_pct)} />
                  <Feature label="MA5/20" value={`${formatNumber(analysis.features.ma5, 2)} / ${formatNumber(analysis.features.ma20, 2)}`} />
                  <Feature label="大单净额" value={formatMoneyWan(analysis.features.large_order_net_wan)} />
                  <Feature label="成交额" value={formatMoneyWan(analysis.features.amount_wan)} />
                  <Feature label="总市值" value={formatYi(analysis.features.market_cap_yi)} />
                  <Feature label="PE/PB" value={`${formatNumber(analysis.features.pe_ttm, 2)} / ${formatNumber(analysis.features.pb, 2)}`} />
                  <Feature label="资金分" value={formatNumber(analysis.scores.capital_score, 0)} />
                  <Feature label="位置分" value={formatNumber(analysis.scores.position_score, 0)} />
                  <Feature label="逻辑分" value={formatNumber(analysis.scores.logic_score, 0)} />
                  <Feature label="近7日量比" value={formatNumber(analysis.features.volume_ratio_7d, 2)} />
                </dl>
              </aside>

              <article className="panel ai-panel">
                <div className="section-head">
                  <p className="eyebrow">AI / Skill Enhanced</p>
                  <h2>AI增强与数据覆盖</h2>
                </div>
                <div className="ai-status-row">
                  <span className={`status-pill ${analysis.ai_status === "ai_enhanced" ? "strong" : "warn"}`}>
                    {aiStatusLabel(analysis.ai_status)}
                  </span>
                  {analysis.ai_model && <span className="status-pill strong">{analysis.ai_model}</span>}
                </div>
                {dataCoverage.length > 0 && (
                  <div className="coverage-row" aria-label="数据覆盖">
                    {dataCoverage.map((item) => (
                      <span key={item}>{item}</span>
                    ))}
                  </div>
                )}
                <div className="ai-summary">
                  {(aiSummaryLines.length ? aiSummaryLines : ["暂无 AI/Skill 增强摘要。"]).map((line) => (
                    <p key={line}>{line}</p>
                  ))}
                </div>
                {analysis.ai_error && <p className="ai-error">AI调用失败，已使用本地Skill摘要：{analysis.ai_error}</p>}
                <div className="evidence-block">
                  <h3>扩展证据</h3>
                  <ul className="evidence-list">
                    {(analysis.evidence ?? []).slice(0, 14).map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
                {recentDays.length > 0 && (
                  <div className="mini-table-wrap">
                    <h3>近7日K线</h3>
                    <table className="mini-table">
                      <thead>
                        <tr>
                          <th>日期</th>
                          <th>收盘</th>
                          <th>涨跌</th>
                          <th>成交量</th>
                        </tr>
                      </thead>
                      <tbody>
                        {recentDays.map((row) => (
                          <tr key={row.date}>
                            <td>{row.date}</td>
                            <td>{formatNumber(row.close, 2)}</td>
                            <td className={returnClass(row.closeChangePct)}>{formatPct(row.closeChangePct)}</td>
                            <td>{formatHands(row.volumeHands)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </article>
            </div>
          </section>

          <section className="tab-panel scan-panel">
            <div className="bucket-grid">
              {bucketConfig.map(([key, title]) => (
                <section className="panel bucket" key={key}>
                  <div className="bucket-head">
                    <h2>{title}</h2>
                    <span>{bucketItems(scan, key).length}</span>
                  </div>
                  {bucketItems(scan, key).length === 0 ? (
                    <p className="empty-state">暂无命中，继续观察结构变化。</p>
                  ) : (
                    bucketItems(scan, key).map((item) => (
                      <article className="scan-item" key={`${key}-${item.symbol}`}>
                        <div>
                          <strong>{item.symbol}</strong>
                          <span>{item.name || "未命名"}</span>
                        </div>
                        <b>{formatNumber(item.composite_risk, 1)}</b>
                        <p>{item.classification}</p>
                        <small>{item.rank_reason || item.risk_flags[0] || "暂无风险旗标"}</small>
                      </article>
                    ))
                  )}
                </section>
              ))}
            </div>
          </section>

          <section className="tab-panel backtest-panel">
            <div className="panel">
              <div className="section-head">
                <p className="eyebrow">Holding window {primaryWindow}d</p>
                <h2>回测摘要</h2>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>分组</th>
                      <th>样本</th>
                      <th>均值收益</th>
                      <th>胜率</th>
                      <th>最弱</th>
                      <th>最强</th>
                    </tr>
                  </thead>
                  <tbody>
                    {backtestRows.map((row) => (
                      <tr key={row.group}>
                        <td>{row.group}</td>
                        <td>{row.count}</td>
                        <td className={returnClass(row.avgReturn)}>{formatPct(row.avgReturn)}</td>
                        <td>{formatPct(row.winRate)}</td>
                        <td className={returnClass(row.worstReturn)}>{formatPct(row.worstReturn)}</td>
                        <td className={returnClass(row.bestReturn)}>{formatPct(row.bestReturn)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>

          <section className="tab-panel settings-panel">
            <ModelSettingsPanel apiBaseUrl={apiBaseUrl} />
          </section>
        </div>
      </section>
    </main>
  );
}

function Kpi({
  label,
  value,
  tone,
}: {
  label: string;
  value: string | number;
  tone: "danger" | "warn" | "strong" | "neutral";
}) {
  return (
    <article className={`kpi ${tone}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </article>
  );
}

function Feature({ label, value }: { label: string; value: string | number }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

function sourceLabel(source: SourceKind): string {
  return source === "api" ? "SQLite 本地" : "样例回退";
}

function searchValue(value: string | string[] | undefined): string {
  return Array.isArray(value) ? value[0] ?? "" : value ?? "";
}

function parsePositiveInt(value: string, fallback: number): number {
  const parsed = Number.parseInt(value, 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback;
}

function bucketItems(scan: ScanResult, key: string) {
  return scan.buckets[key] ?? [];
}

function splitNarrative(narrative: string): string[] {
  return narrative
    .split(/\n+/)
    .map((line) => line.trim())
    .filter(Boolean);
}

function stringList(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

function recentDayRows(context: SkillContext): RecentDayRow[] {
  const rows = context.recent_days;
  if (!Array.isArray(rows)) {
    return [];
  }
  return rows
    .map((row) => ({
      date: typeof row.date === "string" ? row.date : "",
      close: typeof row.close === "number" ? row.close : null,
      closeChangePct: typeof row.close_change_pct === "number" ? row.close_change_pct : null,
      volumeHands: typeof row.volume_hands === "number" ? row.volume_hands : null,
    }))
    .filter((row) => row.date);
}

function aiStatusLabel(status: string | undefined): string {
  if (status === "ai_enhanced") {
    return "AI增强";
  }
  if (status === "ai_failed_fallback") {
    return "AI失败/本地兜底";
  }
  return "本地Skill摘要";
}

function buildBacktestRows(
  overall: BacktestSummaryGroup,
  byClassification: Record<string, BacktestSummaryGroup>,
  window: number,
) {
  return [
    toBacktestRow("整体", overall, window),
    ...Object.entries(byClassification).map(([group, summary]) => toBacktestRow(group, summary, window)),
  ];
}

function toBacktestRow(group: string, summary: BacktestSummaryGroup, window: number) {
  const windowSummary = getWindowSummary(summary, window);
  return {
    group,
    count: summary.count,
    avgReturn: windowSummary?.avg_return_pct ?? null,
    winRate: windowSummary?.win_rate_pct ?? null,
    worstReturn: windowSummary?.worst_return_pct ?? null,
    bestReturn: windowSummary?.best_return_pct ?? null,
  };
}

function getWindowSummary(summary: BacktestSummaryGroup, window: number): BacktestWindowSummary | undefined {
  const value = summary[`window_${window}`];
  return typeof value === "object" && value !== null ? value : undefined;
}

function formatNumber(value: unknown, digits = 1): string {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "--";
}

function formatPct(value: unknown, digits = 2): string {
  return typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(digits)}%` : "--";
}

function formatRatioPct(value: unknown): string {
  return typeof value === "number" && Number.isFinite(value) ? `${(value * 100).toFixed(0)}%` : "--";
}

function formatMoneyWan(value: unknown): string {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "--";
  }
  if (Math.abs(value) >= 10000) {
    return `${(value / 10000).toFixed(2)}亿`;
  }
  return `${value.toFixed(0)}万`;
}

function formatYi(value: unknown): string {
  return typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(2)}亿` : "--";
}

function formatHands(value: unknown): string {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "--";
  }
  if (Math.abs(value) >= 10000) {
    return `${(value / 10000).toFixed(2)}万手`;
  }
  return `${value.toFixed(0)}手`;
}

function returnClass(value: number | null): "negative" | "positive" | undefined {
  if (value === null) {
    return undefined;
  }
  if (value < 0) {
    return "negative";
  }
  if (value > 0) {
    return "positive";
  }
  return undefined;
}
