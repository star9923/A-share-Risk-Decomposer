import { defaultWorkbenchQuery, sampleWorkbenchData } from "./sample-data";
import type { AnalysisSnapshot, BacktestResult, ScanResult, WorkbenchData, WorkbenchQuery } from "./types";

declare const process: {
  env?: Record<string, string | undefined>;
};

export async function loadWorkbenchData(query: Partial<WorkbenchQuery> = {}): Promise<WorkbenchData> {
  const effectiveQuery = normalizeQuery(query);
  const apiBaseUrl = getApiBaseUrl();

  if (!apiBaseUrl) {
    return withSampleFallback(effectiveQuery, "未配置 A_SHARE_API_BASE_URL，当前展示可复现样例数据。");
  }

  try {
    const [analysis, scan, backtest] = await Promise.all([
      postJson<AnalysisSnapshot>(apiBaseUrl, "/analysis/run-from-db", {
        symbol: effectiveQuery.symbol,
        as_of_date: effectiveQuery.asOfDate,
        lookback_days: effectiveQuery.lookbackDays,
      }),
      postJson<ScanResult>(apiBaseUrl, "/scans/run-from-db", {
        as_of_date: effectiveQuery.asOfDate,
        lookback_days: effectiveQuery.lookbackDays,
      }),
      postJson<BacktestResult>(apiBaseUrl, "/backtests/run-from-db", {
        as_of_date: effectiveQuery.asOfDate,
        holding_windows: effectiveQuery.holdingWindows,
        lookback_days: effectiveQuery.lookbackDays,
      }),
    ]);

    return {
      source: "api",
      loadedAt: new Date().toISOString(),
      query: effectiveQuery,
      analysis,
      scan,
      backtest,
    };
  } catch (error) {
    return withSampleFallback(
      effectiveQuery,
      fallbackNotice(error, effectiveQuery),
      [errorMessage(error)],
    );
  }
}

export function getApiBaseUrl(): string {
  const value = process.env?.A_SHARE_API_BASE_URL ?? process.env?.NEXT_PUBLIC_A_SHARE_API_BASE_URL ?? "";
  return value.replace(/\/+$/, "");
}

function normalizeQuery(query: Partial<WorkbenchQuery>): WorkbenchQuery {
  return {
    ...defaultWorkbenchQuery,
    ...query,
    holdingWindows: query.holdingWindows?.length ? query.holdingWindows : defaultWorkbenchQuery.holdingWindows,
  };
}

async function postJson<T>(apiBaseUrl: string, path: string, body: unknown): Promise<T> {
  const response = await fetch(`${apiBaseUrl}${path}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
  });

  if (!response.ok) {
    const message = await response.text();
    throw new ApiRequestError(path, response.status, apiDetail(message));
  }

  return (await response.json()) as T;
}

function withSampleFallback(query: WorkbenchQuery, notice: string, errors: string[] = []): WorkbenchData {
  return {
    ...sampleWorkbenchData,
    loadedAt: new Date().toISOString(),
    query,
    notice,
    errors,
  };
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiRequestError) {
    return `${error.path} failed with ${error.status}: ${error.detail}`;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return String(error);
}

function fallbackNotice(error: unknown, query: WorkbenchQuery): string {
  if (error instanceof ApiRequestError && error.status === 404) {
    if (error.path === "/analysis/run-from-db") {
      return `本地 SQLite 没有找到 ${query.symbol} 的行情数据，已回退到样例数据；输入 6 位股票代码会自动尝试入库，中文名称首次使用请先输入代码完成一次入库。`;
    }
    return "本地 SQLite 缺少当前日期的扫描或回测数据，已回退到样例数据；请先完成行情入库或调整交易日。";
  }
  return "本地 API 暂不可用，已回退到样例数据；启动 FastAPI 并写入 SQLite 后会自动读取真实数据。";
}

function apiDetail(rawBody: string): string {
  try {
    const parsed = JSON.parse(rawBody) as { detail?: unknown };
    if (typeof parsed.detail === "string") {
      return parsed.detail;
    }
  } catch {
    // Keep the original response body when it is not JSON.
  }
  return rawBody;
}

class ApiRequestError extends Error {
  constructor(
    readonly path: string,
    readonly status: number,
    readonly detail: string,
  ) {
    super(`${path} failed with ${status}: ${detail}`);
    this.name = "ApiRequestError";
  }
}
