// ============================================================
// TRADEQUANT FRONTEND — BACKEND CONFIGURATION
// Change API_BASE_URL if deploying to server
// ============================================================

export const CONFIG = {
  // Python FastAPI backend URL
  API_BASE_URL: (import.meta as any).env.VITE_API_URL || 'http://localhost:8000',
  
  // WebSocket URL for live prices
  WS_URL: (import.meta as any).env.VITE_WS_URL || 'ws://localhost:8000/ws/live',
  
  // How often to poll for signals when WebSocket is not available (ms)
  SIGNAL_POLL_INTERVAL: 60 * 1000, // 60 seconds — fast AI updates
  
  // Price update interval fallback (ms)
  PRICE_POLL_INTERVAL: 3000, // 3 seconds
  
  // Whether to use backend or simulation
  // Auto-detects: tries backend first, falls back to simulation
  USE_SIMULATION_FALLBACK: true,
};

// All F&O indices
export const FO_INDICES = [
  'NIFTY', 'BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY'
];

// All equity stocks
export const EQUITY_STOCKS = [
  'RELIANCE', 'TCS', 'HDFCBANK', 'INFY', 'ICICIBANK',
  'KOTAKBANK', 'SBIN', 'HINDUNILVR', 'ITC', 'BHARTIARTL',
  'WIPRO', 'AXISBANK', 'LT', 'HCLTECH', 'BAJFINANCE',
  'MARUTI', 'SUNPHARMA', 'TITAN', 'TATAMOTORS', 'ADANIENT'
];

// Timeframes available
export const TIMEFRAMES = [
  '1min', '3min', '5min', '10min', '15min', '30min', '1hr', '2hr', '4hr', '1day', '1week'
];
