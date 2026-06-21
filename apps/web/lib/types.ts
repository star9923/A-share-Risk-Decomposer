export type SourceKind = "api" | "sample";

export type ScoreMap = {
  composite_risk: number;
  confidence: number;
  position_score?: number;
  capital_score?: number;
  logic_score?: number;
};

export type FeatureMap = {
  latest_close?: number;
  recent_high?: number;
  recent_low?: number;
  ma5?: number | null;
  ma10?: number | null;
  ma20?: number | null;
  ma60?: number | null;
  position_pct?: number;
  volume_ratio_7d?: number;
  price_change_7d?: number;
  drawdown_from_recent_high_pct?: number;
  rebound_from_recent_low_pct?: number;
  main_net_inflow_wan?: number;
  large_order_net_wan?: number;
  turnover_rate_pct?: number;
  amount_wan?: number;
  [key: string]: boolean | number | string | null | undefined;
};

export type SkillContext = {
  data_coverage?: string[];
  quote?: Record<string, boolean | number | string | null | undefined>;
  trend?: Record<string, boolean | number | string | null | undefined>;
  capital?: Record<string, boolean | number | string | null | undefined>;
  logic?: Record<string, boolean | number | string | null | undefined>;
  recent_days?: Array<Record<string, boolean | number | string | null | undefined>>;
  risk_flags?: string[];
  [key: string]: unknown;
};

export type AnalysisSnapshot = {
  symbol: string;
  as_of_date: string;
  signal_version: string;
  features: FeatureMap;
  classification: string;
  scores: ScoreMap;
  risk_flags: string[];
  six_part_breakdown?: Record<string, string>;
  horizon_views?: {
    long?: string;
    mid?: string;
    short?: string;
  };
  action_states?: {
    holding?: string;
    no_position?: string;
    trapped?: string;
  };
  evidence?: string[];
  narrative: string;
  skill_context?: SkillContext;
  ai_summary?: string;
  ai_status?: string;
  ai_model?: string | null;
  ai_error?: string | null;
};

export type ScanItem = {
  symbol: string;
  name: string;
  classification: string;
  composite_risk: number;
  confidence: number;
  risk_flags: string[];
  rank_reason: string;
  evidence: string[];
};

export type ScanBuckets = {
  high_risk: ScanItem[];
  capital_divergence: ScanItem[];
  distribution_suspicion: ScanItem[];
  downtrend_continuation: ScanItem[];
  trend_watch: ScanItem[];
  [key: string]: ScanItem[];
};

export type ScanResult = {
  as_of_date: string;
  signal_version: string;
  universe_size: number;
  buckets: ScanBuckets;
};

export type BacktestWindowSummary = {
  sample_size: number;
  avg_return_pct: number | null;
  win_rate_pct: number | null;
  worst_return_pct: number | null;
  best_return_pct: number | null;
};

export type BacktestSummaryGroup = {
  count: number;
  [windowKey: `window_${string}`]: BacktestWindowSummary | number;
};

export type BacktestTrade = {
  symbol: string;
  as_of_date: string;
  classification: string;
  composite_risk: number;
  risk_flags: string[];
  entry_close: number;
  returns_pct: Record<string, number | null>;
};

export type BacktestResult = {
  run_id: string;
  name: string;
  signal_version: string;
  case_count: number;
  holding_windows: number[];
  trades: BacktestTrade[];
  summary: {
    overall: BacktestSummaryGroup;
    by_classification: Record<string, BacktestSummaryGroup>;
    by_risk_flag: Record<string, BacktestSummaryGroup>;
  };
};

export type WorkbenchQuery = {
  symbol: string;
  asOfDate: string;
  lookbackDays: number;
  holdingWindows: number[];
};

export type WorkbenchData = {
  source: SourceKind;
  loadedAt: string;
  query: WorkbenchQuery;
  analysis: AnalysisSnapshot;
  scan: ScanResult;
  backtest: BacktestResult;
  notice?: string;
  errors?: string[];
};
