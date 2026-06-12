export interface Candle {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface TechnicalIndicators {
  ma20: (number | null)[];
  ma50: (number | null)[];
  ma200: (number | null)[];
  rsi: (number | null)[];
  macd: {
    macdLine: (number | null)[];
    signalLine: (number | null)[];
    histogram: (number | null)[];
  };
  bollinger: {
    upper: (number | null)[];
    middle: (number | null)[];
    lower: (number | null)[];
  };
}

export type SignalType = 'STRONG BUY' | 'BUY' | 'HOLD' | 'SELL' | 'STRONG SELL';

export interface SignalReason {
  indicator: string;
  condition: string;
  signal: 'BUY' | 'SELL' | 'NEUTRAL';
  weight: number;
}

export interface TradeSignal {
  signal: SignalType;
  confidence: number; // 0-100
  reasons: SignalReason[];
  entry: number;
  stopLoss: number;
  target: number;
  riskReward: number;
}

export interface Position {
  symbol: string;
  qty: number;
  avgPrice: number;
  cmp: number;
  todayPnL: number;
  signal: string;
}

export interface ExecutedTrade {
  id: string;
  symbol: string;
  type: 'BUY' | 'SELL';
  qty: number;
  product: 'MIS' | 'CNC';
  price: number;
  time: string;
  status: 'FILLED' | 'REJECTED';
}

export interface AppState {
  selectedSymbol: string;
  view: 'dashboard' | 'portfolio' | 'alerts' | 'settings';
}
