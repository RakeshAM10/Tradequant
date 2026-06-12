// ============================================================
// TRADEQUANT — BACKEND DATA HOOK
// Replaces simulation.ts with real backend data
// Falls back to simulation when backend is offline
// ============================================================

import { useState, useEffect, useCallback, useRef } from 'react';
import { Candle, TradeSignal } from '../types';
import {
  checkHealth, fetchSignal, fetchOHLCV, fetchAllTimeframes,
  fetchSignalHistory, fetchSentiment, fetchOptionChain,
  fetchStrategyRecommendation, fetchVix, convertBackendSignal,
  fetchIndices, fetchWatchlist,
  BackendSignal, OptionChain, isBackendOnline
} from './api';

import { computeIndicators, generateSignal } from '../utils/technicalAnalysis';
import { CONFIG } from './config';

// Robust helper to parse "YYYY-MM-DD[ HH:MM:SS]" to a Date object
function parseDateString(dateStr: string): Date {
  const parts = dateStr.split(/[ T]/);
  const dateParts = parts[0].split('-');
  const year = parseInt(dateParts[0], 10);
  const month = parseInt(dateParts[1], 10) - 1;
  const day = parseInt(dateParts[2], 10);
  
  if (parts.length > 1 && parts[1]) {
    const timeParts = parts[1].split(/[+\-Z]/)[0].split(':');
    const hour = parseInt(timeParts[0], 10);
    const minute = parseInt(timeParts[1], 10);
    const second = timeParts.length > 2 ? parseInt(timeParts[2], 10) : 0;
    return new Date(year, month, day, hour, minute, second);
  }
  return new Date(year, month, day);
}

// Helper to normalize frontend symbol names to backend keys
function getBackendSymbolKey(sym: string): string {
  const upper = sym.toUpperCase().split('.')[0].trim();
  if (upper.startsWith('NIFTY') && !upper.includes('BANK') && !upper.includes('FIN') && !upper.includes('MIDCP')) {
    return 'NIFTY';
  }
  if (upper.startsWith('BANKNIFTY') || upper.startsWith('NSEBANK')) {
    return 'BANKNIFTY';
  }
  if (upper.startsWith('FINNIFTY') || upper.startsWith('NIFTY_FIN') || upper.startsWith('NIFTY FIN')) {
    return 'FINNIFTY';
  }
  if (upper.startsWith('MIDCPNIFTY') || upper.startsWith('NSEMDCP')) {
    return 'MIDCPNIFTY';
  }
  if (upper.startsWith('SENSEX') || upper.startsWith('BSESN')) {
    return 'SENSEX';
  }
  return upper;
}

// ─────────────────────────────────────────
// OHLCV DATA HOOK — Real or simulated
// ─────────────────────────────────────────
export function useOHLCV(symbol: string, timeframe: string = '1day', latestCandles?: Record<string, any>) {
  const [candles, setCandles]   = useState<Candle[]>([]);
  const [loading, setLoading]   = useState(true);
  const [isLive, setIsLive]     = useState(false);
  const currentTfRef = useRef(timeframe);
  const currentSymRef = useRef(symbol);

  useEffect(() => {
    // Track current timeframe/symbol to prevent stale data races
    currentTfRef.current = timeframe;
    currentSymRef.current = symbol;
    
    let cancelled = false;
    // Clear old candles immediately so chart shows loading state
    setCandles([]);
    setLoading(true);

    const isIntraday = timeframe !== '1day' && timeframe !== '1week';

    // Helper to convert backend data to chart candles
    const convertToCandles = (rawData: any[]): Candle[] => {
      const converted: Candle[] = rawData.map(d => {
        const dateStr = String(d.timestamp || (d as any).date || '');
        const parsedDate = parseDateString(dateStr);
        let timeVal: string | number;
        
        if (isNaN(parsedDate.getTime())) {
          timeVal = dateStr;
        } else {
          if (isIntraday) {
            timeVal = Math.floor(parsedDate.getTime() / 1000);
          } else {
            const y = parsedDate.getFullYear();
            const m = String(parsedDate.getMonth() + 1).padStart(2, '0');
            const day = String(parsedDate.getDate()).padStart(2, '0');
            timeVal = `${y}-${m}-${day}`;
          }
        }
        
        return {
          date:   timeVal as any,
          open:   d.open,
          high:   d.high,
          low:    d.low,
          close:  d.close,
          volume: d.volume,
        };
      });

      // Sort chronologically (ascending order)
      converted.sort((a, b) => {
        const timeA = typeof a.date === 'number' ? a.date : parseDateString(String(a.date)).getTime();
        const timeB = typeof b.date === 'number' ? b.date : parseDateString(String(b.date)).getTime();
        return timeA - timeB;
      });

      // Deduplicate candles by timestamp
      const uniqueCandles: Candle[] = [];
      const seenTimes = new Set<string | number>();
      for (const c of converted) {
        if (!seenTimes.has(c.date)) {
           seenTimes.add(c.date);
           uniqueCandles.push(c);
        }
      }
      return uniqueCandles;
    };

    const load = async () => {
      // Guard: don't set data if timeframe/symbol has changed since this load started
      if (cancelled || currentTfRef.current !== timeframe || currentSymRef.current !== symbol) return;

      const cleanSym = symbol.split('.')[0];
      const result = await fetchOHLCV(cleanSym, timeframe, 500);

      // Guard again after async fetch
      if (cancelled || currentTfRef.current !== timeframe || currentSymRef.current !== symbol) return;

      if (result && result.data && result.data.length > 0) {
        const uniqueCandles = convertToCandles(result.data);
        setCandles(uniqueCandles);
        setIsLive(true);
        setLoading(false);
        return;
      }

      setCandles([]);
      setIsLive(false);
      setLoading(false);
    };

    load();

    // Adaptive poll interval: faster for intraday, slower for daily
    const pollMs = isIntraday ? 3000 : 15000;
    const interval = setInterval(() => { load(); }, pollMs);

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [symbol, timeframe]);

  // Merge real-time WebSocket candles
  useEffect(() => {
    if (!latestCandles) return;
    const key = `${getBackendSymbolKey(symbol)}_${timeframe}`;
    const wsCandle = latestCandles[key];
    if (!wsCandle) return;

    // Convert wsCandle to the right format
    const isIntraday = timeframe !== '1day' && timeframe !== '1week';
    const dateStr = String(wsCandle.timestamp);
    const parsedDate = parseDateString(dateStr);
    let timeVal: string | number;
    
    if (isNaN(parsedDate.getTime())) {
      timeVal = dateStr;
    } else {
      if (isIntraday) {
        timeVal = Math.floor(parsedDate.getTime() / 1000);
      } else {
        const y = parsedDate.getFullYear();
        const m = String(parsedDate.getMonth() + 1).padStart(2, '0');
        const day = String(parsedDate.getDate()).padStart(2, '0');
        timeVal = `${y}-${m}-${day}`;
      }
    }

    const formattedCandle: Candle = {
      date: timeVal as any,
      open: wsCandle.open,
      high: wsCandle.high,
      low: wsCandle.low,
      close: wsCandle.close,
      volume: wsCandle.volume,
    };

    setCandles(prev => {
      if (prev.length === 0) return [formattedCandle];
      
      const last = prev[prev.length - 1];
      // Check if the timestamp is the same
      if (last.date === formattedCandle.date) {
        // Update the last candle
        return [...prev.slice(0, prev.length - 1), formattedCandle];
      } else if (
        (typeof last.date === 'number' && typeof formattedCandle.date === 'number' && formattedCandle.date > last.date) ||
        (typeof last.date === 'string' && typeof formattedCandle.date === 'string' && formattedCandle.date.localeCompare(last.date) > 0)
      ) {
        // Newer candle, append it
        return [...prev, formattedCandle];
      }
      return prev;
    });
  }, [latestCandles, symbol, timeframe]);

  return { candles, loading, isLive };
}

// ─────────────────────────────────────────
// SIGNAL HOOK — Real ML signal or local calculation
// ─────────────────────────────────────────
export function useSignal(symbol: string, candles: Candle[], timeframe: string = '15min') {
  const [signal, setSignal]         = useState<TradeSignal | null>(null);
  const [backendSignal, setBackendSignal] = useState<BackendSignal | null>(null);
  const [loading, setLoading]       = useState(true);
  const [isLive, setIsLive]         = useState(false);
  const pollTimer = useRef<ReturnType<typeof setInterval>>();

  const loadSignal = useCallback(async () => {
    const cleanSym = symbol.split('.')[0];

    // Try backend signal (XGBoost + LSTM ensemble)
    const bs = await fetchSignal(cleanSym, timeframe);
    if (bs) {
      setBackendSignal(bs);
      setSignal(convertBackendSignal(bs));
      setIsLive(true);
      setLoading(false);
      return;
    }

    // Fallback: calculate signal locally from candles
    if (candles.length > 0) {
      const indicators = computeIndicators(candles);
      const localSignal = generateSignal(candles, indicators);
      setSignal(localSignal);
      setIsLive(false);
    }
    setLoading(false);
  }, [symbol, timeframe, candles.length]);

  useEffect(() => {
    loadSignal();

    // Poll for new signals every 15 minutes
    pollTimer.current = setInterval(loadSignal, CONFIG.SIGNAL_POLL_INTERVAL);
    return () => clearInterval(pollTimer.current);
  }, [loadSignal]);

  return { signal, backendSignal, loading, isLive, refresh: loadSignal };
}

// ─────────────────────────────────────────
// MULTI-TIMEFRAME ANALYSIS HOOK
// ─────────────────────────────────────────
export function useMultiTimeframe(symbol: string) {
  const [data, setData]     = useState<Record<string, any>>({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const cleanSym = symbol.split('.')[0];

    fetchAllTimeframes(cleanSym).then(result => {
      if (!cancelled && result) {
        setData(result);
      }
      setLoading(false);
    });

    return () => { cancelled = true; };
  }, [symbol]);

  return { data, loading };
}

// ─────────────────────────────────────────
// SIGNAL HISTORY HOOK
// ─────────────────────────────────────────
export function useSignalHistory(symbol: string) {
  const [history, setHistory] = useState<any[]>([]);

  useEffect(() => {
    const cleanSym = symbol.split('.')[0];
    fetchSignalHistory(cleanSym, 10).then(result => {
      if (result) setHistory(result);
    });
  }, [symbol]);

  return history;
}

export function useIndices() {
  const [indices, setIndices] = useState<Record<string, any> | null>(null);
  useEffect(() => {
    const load = async () => {
      const data = await fetchIndices();
      if (data) setIndices(data);
    };
    load();
    const interval = setInterval(load, 3000);
    return () => clearInterval(interval);
  }, []);
  return indices;
}

export function useWatchlist() {
  const [watchlist, setWatchlist] = useState<any[] | null>(null);
  useEffect(() => {
    const load = async () => {
      const data = await fetchWatchlist();
      if (data) setWatchlist(data);
    };
    load();
    const interval = setInterval(load, 3000);
    return () => clearInterval(interval);
  }, []);
  return watchlist;
}

// ─────────────────────────────────────────
// VIX + REGIME HOOK
// ─────────────────────────────────────────
export function useVixData() {
  const [vix, setVix]               = useState(14.0);
  const [regime, setRegime]         = useState('NORMAL');
  const [strategyMode, setStrategyMode] = useState('SPREADS');

  useEffect(() => {
    const load = async () => {
      const result = await fetchVix();
      if (result) {
        setVix(result.india_vix);
        setRegime(result.regime);
        setStrategyMode(result.strategy_mode);
      }
    };
    load();
    const timer = setInterval(load, 60000); // Refresh every minute
    return () => clearInterval(timer);
  }, []);

  return { vix, regime, strategyMode };
}

// ─────────────────────────────────────────
// OPTION CHAIN HOOK
// ─────────────────────────────────────────
export function useOptionChain(index: string) {
  const [chain, setChain]   = useState<OptionChain | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!index) return;
    setLoading(true);
    fetchOptionChain(index).then(result => {
      if (result) setChain(result);
      setLoading(false);
    });

    const timer = setInterval(() => {
      fetchOptionChain(index).then(result => {
        if (result) setChain(result);
      });
    }, 30000); // Refresh every 30 seconds

    return () => clearInterval(timer);
  }, [index]);

  return { chain, loading };
}

// ─────────────────────────────────────────
// SENTIMENT HOOK
// ─────────────────────────────────────────
export function useSentiment() {
  const [score, setScore]     = useState(0);
  const [label, setLabel]     = useState('NEUTRAL');
  const [headlines, setHeadlines] = useState<string[]>([]);

  useEffect(() => {
    const load = async () => {
      const result = await fetchSentiment();
      if (result) {
        setScore(result.score);
        setLabel(result.label);
        setHeadlines(result.headlines);
      }
    };
    load();
    const timer = setInterval(load, 15 * 60 * 1000); // Every 15 min
    return () => clearInterval(timer);
  }, []);

  return { score, label, headlines };
}

// ─────────────────────────────────────────
// BACKEND STATUS HOOK
// ─────────────────────────────────────────
export function useBackendStatus() {
  const [online, setOnline]       = useState(false);
  const [checking, setChecking]   = useState(true);
  const [lastChecked, setLastChecked] = useState('');

  useEffect(() => {
    const check = async () => {
      const result = await checkHealth();
      setOnline(result);
      setChecking(false);
      setLastChecked(new Date().toLocaleTimeString('en-IN'));
    };

    check();
    const timer = setInterval(check, 30000); // Check every 30 seconds
    return () => clearInterval(timer);
  }, []);

  return { online, checking, lastChecked };
}
