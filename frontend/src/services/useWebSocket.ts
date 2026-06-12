// ============================================================
// TRADEQUANT — WEBSOCKET HOOK
// Connects to Python backend WebSocket for live prices
// Auto-reconnects if connection drops
// Falls back to simulation if backend offline
// ============================================================

import { useEffect, useRef, useState, useCallback } from 'react';
import { CONFIG } from './config';

export interface LivePrice {
  price:  number;
  change: number;
  pct:    number;
  volume: number;
  high:   number;
  low:    number;
}

export interface LatestCandle {
  timestamp: string;
  open:      number;
  high:      number;
  low:       number;
  close:     number;
  volume:    number;
}

export interface WebSocketMessage {
  type:             string;
  data:             Record<string, LivePrice>;
  timestamp:        string;
  vix:              number;
  mode:             string;
  zerodha?:         boolean;
  latest_candles?:  Record<string, LatestCandle>;
}

interface UseWebSocketReturn {
  prices:         Record<string, LivePrice>;
  vix:            number;
  mode:           string;
  connected:      boolean;
  zerodha:        boolean;
  lastUpdate:     string;
  latestCandles:  Record<string, LatestCandle>;
  subscribe:      (symbol: string) => void;
}

export function useWebSocket(
  simulationPrices?: Record<string, { price: number; change: number }>
): UseWebSocketReturn {
  const [prices, setPrices]               = useState<Record<string, LivePrice>>({});
  const [vix, setVix]                     = useState(14.0);
  const [mode, setMode]                   = useState('PAPER');
  const [connected, setConnected]         = useState(false);
  const [zerodha, setZerodha]             = useState(false);
  const [lastUpdate, setLastUpdate]       = useState('');
  const [latestCandles, setLatestCandles]  = useState<Record<string, LatestCandle>>({});

  const wsRef           = useRef<WebSocket | null>(null);
  const reconnectTimer  = useRef<ReturnType<typeof setTimeout>>();
  const reconnectCount  = useRef(0);
  const maxReconnects   = 5;

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    try {
      const ws = new WebSocket(CONFIG.WS_URL);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnected(true);
        reconnectCount.current = 0;
        console.log('✅ WebSocket connected to TradeQuant backend');
      };

      ws.onmessage = (event) => {
        try {
          const msg: WebSocketMessage = JSON.parse(event.data);
          if (msg.type === 'prices') {
            setPrices(msg.data);
            setVix(msg.vix || 14.0);
            setMode(msg.mode || 'PAPER');
            setLastUpdate(msg.timestamp);
            setZerodha(!!msg.zerodha);
            // Parse latest candle data for real-time chart updates
            if (msg.latest_candles) {
              setLatestCandles(msg.latest_candles);
            }
          }
        } catch (e) {
          console.warn('WebSocket parse error:', e);
        }
      };

      ws.onclose = () => {
        setConnected(false);
        setZerodha(false);
        console.log('WebSocket disconnected');

        // Auto-reconnect with exponential backoff
        if (reconnectCount.current < maxReconnects) {
          const delay = Math.min(1000 * Math.pow(2, reconnectCount.current), 30000);
          reconnectCount.current++;
          reconnectTimer.current = setTimeout(connect, delay);
          console.log(`Reconnecting in ${delay}ms (attempt ${reconnectCount.current})`);
        }
      };

      ws.onerror = () => {
        // Error handled in onclose
        ws.close();
      };

    } catch (e) {
      console.warn('WebSocket init failed — using simulation mode');
      setConnected(false);
      setZerodha(false);
    }
  }, []);

  useEffect(() => {
    connect();
    return () => {
      clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
    };
  }, [connect]);

  // When WebSocket is offline, use simulation prices
  useEffect(() => {
    if (!connected && simulationPrices) {
      const converted: Record<string, LivePrice> = {};
      Object.entries(simulationPrices).forEach(([sym, data]) => {
        converted[sym] = {
          price:  data.price,
          change: data.change,
          pct:    data.change,
          volume: 0,
          high:   data.price * 1.005,
          low:    data.price * 0.995,
        };
      });
      setPrices(converted);
    }
  }, [connected, simulationPrices]);

  const subscribe = useCallback((symbol: string) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ action: 'subscribe', symbol }));
    }
  }, []);

  return { prices, vix, mode, connected, zerodha, lastUpdate, latestCandles, subscribe };
}

