// ============================================================
// TRADEQUANT FRONTEND — COMPLETE API SERVICE
// All calls to Python FastAPI backend
// Falls back to simulation when backend offline
// ============================================================

import { CONFIG } from './config';
import { Candle, TradeSignal, SignalReason } from '../types';

const BASE = CONFIG.API_BASE_URL;

// ─────────────────────────────────────────
// TYPES — BACKEND RESPONSE SHAPES
// ─────────────────────────────────────────
export interface BackendSignal {
  symbol:       string;
  timeframe:    string;
  signal:       string;
  raw_signal:   string;
  confidence:   number;
  entry:        number;
  stop_loss:    number;
  target1:      number;
  target2:      number;
  rr_ratio:     number;
  current_price: number;
  atr:          number;
  regime: {
    regime:        string;
    strategy_mode: string;
    india_vix:     number;
  };
  sentiment:    number;
  analysis:     Array<{
    indicator: string;
    weight:    number;
    signal:    string;
    score:     number;
    reason:    string;
  }>;
  tradeable:    boolean;
  timestamp:    string;
}

export interface MarketIndex {
  name:      string;
  price:     number;
  change:    number;
  pct:       number;
  sparkline: number[];
  high:      number;
  low:       number;
}

export interface WatchlistItem {
  symbol:     string;
  sector:     string;
  price:      number;
  change:     number;
  pct:        number;
  sparkline:  number[];
  signal:     string;
  confidence: number;
  volume:     number;
}

export interface PortfolioSummary {
  capital:         number;
  realized_pnl:    number;
  unrealized_pnl:  number;
  total_pnl:       number;
  total_value:     number;
  return_pct:      number;
  open_positions:  number;
  win_rate:        number;
  sharpe_ratio:    number;
  max_drawdown:    number;
  profit_factor:   number;
  total_trades:    number;
  mode:            string;
}

export interface Holding {
  id:          number;
  symbol:      string;
  type:        string;
  entry_price: number;
  current:     number;
  quantity:    number;
  pnl:         number;
  pnl_pct:     number;
  stop_loss:   number;
  target1:     number;
  signal:      string;
  entry_time:  string;
}

export interface OptionChain {
  index:        string;
  spot:         number;
  expiry:       string;
  calls:        OptionStrike[];
  puts:         OptionStrike[];
  pcr:          number;
  max_pain:     number;
  resistance:   number;
  support:      number;
  timestamp:    string;
}

export interface OptionStrike {
  strike:    number;
  oi:        number;
  change_oi: number;
  volume:    number;
  iv:        number;
  ltp:       number;
  delta:     number;
  theta:     number;
  gamma:     number;
  vega:      number;
}

export interface BacktestResult {
  symbol:           string;
  timeframe:        string;
  initial_capital:  number;
  final_capital:    number;
  total_return_pct: number;
  total_trades:     number;
  wins:             number;
  losses:           number;
  win_rate:         number;
  avg_win:          number;
  avg_loss:         number;
  profit_factor:    number;
  sharpe_ratio:     number;
  max_drawdown_pct: number;
  equity_curve:     number[];
}

// ─────────────────────────────────────────
// CONNECTION STATE — TRACKS BACKEND STATUS
// ─────────────────────────────────────────
let backendOnline = false;

export const isBackendOnline = () => backendOnline;

// ─────────────────────────────────────────
// HELPER — SAFE FETCH WITH TIMEOUT
// ─────────────────────────────────────────
async function safeFetch<T>(
  url: string,
  options?: RequestInit,
  timeoutMs = 5000
): Promise<T | null> {
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), timeoutMs);
    
    const response = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers: { 'Content-Type': 'application/json', ...options?.headers },
    });
    clearTimeout(timeout);
    
    if (!response.ok) {
      console.warn(`API ${url} returned ${response.status}`);
      return null;
    }
    
    backendOnline = true;
    return await response.json() as T;
  } catch (error) {
    backendOnline = false;
    if ((error as Error).name !== 'AbortError') {
      console.warn(`Backend offline or unreachable: ${url}`);
    }
    return null;
  }
}

// ─────────────────────────────────────────
// HEALTH CHECK
// ─────────────────────────────────────────
export async function checkHealth(): Promise<boolean> {
  const result = await safeFetch<{ status: string }>(`${BASE}/health`, {}, 3000);
  backendOnline = result !== null;
  return backendOnline;
}

// ─────────────────────────────────────────
// MARKET DATA
// ─────────────────────────────────────────
export async function fetchIndices(): Promise<Record<string, MarketIndex> | null> {
  return safeFetch(`${BASE}/market/indices`);
}

export async function fetchWatchlist(): Promise<WatchlistItem[] | null> {
  return safeFetch(`${BASE}/market/watchlist`);
}

export async function fetchOHLCV(
  symbol: string,
  timeframe: string = '1day',
  limit: number = 500
): Promise<{ data: Array<{ timestamp: string; open: number; high: number; low: number; close: number; volume: number }> } | null> {
  return safeFetch(`${BASE}/market/ohlcv/${symbol}/${timeframe}?limit=${limit}`, {}, 30000);
}

export async function fetchVix(): Promise<{ india_vix: number; regime: string; strategy_mode: string } | null> {
  return safeFetch(`${BASE}/market/vix`);
}

// ─────────────────────────────────────────
// SIGNALS
// ─────────────────────────────────────────
export async function fetchSignal(
  symbol: string,
  timeframe: string = '15min'
): Promise<BackendSignal | null> {
  return safeFetch(`${BASE}/signals/${symbol}?timeframe=${timeframe}`, {}, 30000);
}

export async function fetchAllTimeframes(
  symbol: string
): Promise<Record<string, { signal: string; confidence: number; entry: number; stop_loss: number; target1: number; rr_ratio: number; tradeable: boolean }> | null> {
  const result = await safeFetch<{ timeframes: Record<string, any> }>(
    `${BASE}/signals/${symbol}/all-timeframes`
  );
  return result?.timeframes || null;
}

export async function fetchSignalHistory(symbol: string, limit = 20) {
  return safeFetch<any[]>(`${BASE}/signals/history/${symbol}?limit=${limit}`);
}

export async function fetchAllSignals() {
  return safeFetch<Record<string, any>>(`${BASE}/signals/scan/all`);
}

// ─────────────────────────────────────────
// F&O DATA
// ─────────────────────────────────────────
export async function fetchOptionChain(index: string): Promise<OptionChain | null> {
  return safeFetch(`${BASE}/fo/option-chain/${index}`);
}

export async function fetchGreeks(index: string) {
  return safeFetch<any>(`${BASE}/fo/greeks/${index}`);
}

export async function fetchStrategyRecommendation(index: string) {
  return safeFetch<any>(`${BASE}/fo/strategy-selector/${index}`);
}

// ─────────────────────────────────────────
// TRADE EXECUTION
// ─────────────────────────────────────────
export interface TradeRequest {
  symbol:     string;
  trade_type: 'BUY' | 'SELL';
  quantity:   number;
  price:      number;
  stop_loss:  number;
  target1:    number;
  target2:    number;
  mode:       'PAPER' | 'LIVE';
}

export async function executePaperTrade(req: TradeRequest) {
  return safeFetch<{ trade_id: number; status: string }>(
    `${BASE}/trade/paper`,
    { method: 'POST', body: JSON.stringify(req) }
  );
}

export async function executeLiveTrade(req: TradeRequest) {
  return safeFetch<{ trade_id: number; order_id: string; status: string }>(
    `${BASE}/trade/live`,
    { method: 'POST', body: JSON.stringify(req) }
  );
}

export async function closeTrade(tradeId: number, exitPrice: number, mode: 'PAPER' | 'LIVE' = 'PAPER') {
  return safeFetch<{ pnl: number; status: string }>(
    `${BASE}/trade/close/${tradeId}?exit_price=${exitPrice}&mode=${mode}`,
    { method: 'POST' }
  );
}

export async function fetchOpenTrades(mode: 'PAPER' | 'LIVE' = 'PAPER') {
  return safeFetch<any[]>(`${BASE}/trade/open?mode=${mode}`);
}

export async function fetchTradeHistory(mode: 'PAPER' | 'LIVE' = 'PAPER', limit = 50) {
  return safeFetch<any[]>(`${BASE}/trade/history?mode=${mode}&limit=${limit}`);
}

// ─────────────────────────────────────────
// PORTFOLIO
// ─────────────────────────────────────────
export async function fetchPortfolioSummary(mode: 'PAPER' | 'LIVE' = 'PAPER'): Promise<PortfolioSummary | null> {
  return safeFetch(`${BASE}/portfolio/summary?mode=${mode}`);
}

export async function fetchHoldings(mode: 'PAPER' | 'LIVE' = 'PAPER'): Promise<Holding[] | null> {
  return safeFetch(`${BASE}/portfolio/holdings?mode=${mode}`);
}

export async function fetchPerformanceChart(mode: 'PAPER' | 'LIVE' = 'PAPER') {
  return safeFetch<Array<{ date: string; daily_pnl: number; cumulative: number }>>(
    `${BASE}/portfolio/performance-chart?mode=${mode}`
  );
}

// ─────────────────────────────────────────
// BACKTESTING
// ─────────────────────────────────────────
export async function runBacktest(symbol: string, timeframe = '15min', days = 180): Promise<BacktestResult | null> {
  return safeFetch(`${BASE}/backtest/${symbol}?timeframe=${timeframe}&days=${days}`);
}

// ─────────────────────────────────────────
// ALERTS
// ─────────────────────────────────────────
export async function createAlert(symbol: string, condition: string, value: number) {
  return safeFetch(`${BASE}/alerts/create`, {
    method: 'POST',
    body: JSON.stringify({ symbol, condition, value })
  });
}

export async function fetchAlerts() {
  return safeFetch<any[]>(`${BASE}/alerts/list`);
}

// ─────────────────────────────────────────
// SETTINGS / ZERODHA
// ─────────────────────────────────────────
export async function getZerodhaLoginUrl(): Promise<{ login_url: string } | null> {
  return safeFetch(`${BASE}/settings/zerodha-login-url`);
}

export async function completeZerodhaLogin(requestToken: string) {
  return safeFetch(`${BASE}/settings/zerodha-complete-login`, {
    method: 'POST',
    body: JSON.stringify({ request_token: requestToken })
  });
}

export async function saveZerodhaKeys(apiKey: string, apiSecret: string) {
  return safeFetch<{ success: boolean; message: string }>(`${BASE}/settings/zerodha-keys`, {
    method: 'POST',
    body: JSON.stringify({ api_key: apiKey, api_secret: apiSecret })
  });
}

export async function fetchZerodhaKeys() {
  return safeFetch<{ api_key: string; api_secret: string }>(`${BASE}/settings/zerodha-keys`);
}

export async function switchTradingMode(mode: 'PAPER' | 'LIVE') {
  return safeFetch(`${BASE}/settings/mode`, {
    method: 'POST',
    body: JSON.stringify({ mode })
  });
}

export async function fetchPerformanceStats(mode: 'PAPER' | 'LIVE' = 'PAPER') {
  return safeFetch<any>(`${BASE}/settings/performance?mode=${mode}`);
}

// ─────────────────────────────────────────
// NEWS / SENTIMENT
// ─────────────────────────────────────────
export async function fetchSentiment() {
  return safeFetch<{ score: number; label: string; headlines: string[] }>(`${BASE}/news/sentiment`);
}

// ─────────────────────────────────────────
// CONVERTER — Backend signal → Frontend TradeSignal
// ─────────────────────────────────────────
export function convertBackendSignal(bs: BackendSignal): TradeSignal {
  const reasons: SignalReason[] = bs.analysis.map(a => ({
    indicator: a.indicator,
    condition: a.reason,
    signal:    a.signal === 'BUY' ? 'BUY' : a.signal === 'SELL' ? 'SELL' : 'NEUTRAL',
    weight:    a.weight,
  }));

  return {
    signal:      bs.signal as any,
    confidence:  bs.confidence,
    reasons,
    entry:       bs.entry,
    stopLoss:    bs.stop_loss,
    target:      bs.target1,
    riskReward:  bs.rr_ratio,
  };
}
