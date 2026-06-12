# ============================================================
# TRADEQUANT — FASTAPI BACKEND
# All REST API routes + WebSocket live data streaming
# ============================================================

import os, sys, json, logging, asyncio, sqlite3, random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import uvicorn

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import *
from core.data.data_engine import DataDownloader, OptionChainFetcher
from core.models.ensemble import MasterEnsemble
from core.risk.risk_engine import RiskEngine
from core.execution.signal_engine import SignalEngine, TelegramAlerter
from core.execution.broker_manager import BrokerManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

import yfinance as yf

def clean_json(obj):
    if isinstance(obj, dict):
        return {k: clean_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [clean_json(v) for v in obj]
    elif isinstance(obj, np.ndarray):
        return clean_json(obj.tolist())
    elif isinstance(obj, pd.Series):
        return clean_json(obj.tolist())
    elif isinstance(obj, pd.DataFrame):
        return clean_json(obj.to_dict(orient="records"))
    elif isinstance(obj, np.generic):
        return obj.item()
    elif isinstance(obj, (np.integer, int)):
        return int(obj)
    elif isinstance(obj, (np.floating, float)):
        return float(obj)
    elif isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    try:
        if pd.isna(obj):
            return None
    except:
        pass
    return obj


# ─────────────────────────────────────────
# GLOBAL ENGINE INSTANCES
# ─────────────────────────────────────────
signal_engine:  Optional[SignalEngine] = None
data_dl:        Optional[DataDownloader] = None
oc_fetcher:     Optional[OptionChainFetcher] = None
risk_engine:    Optional[RiskEngine] = None
alerter:        Optional[TelegramAlerter] = None
broker_manager: Optional[BrokerManager] = None

# Global cache for live prices

# Global set to track symbols that failed yfinance fetches to prevent repeated attempts
FAILED_SYMBOLS: set = set()
LIVE_PRICE_CACHE: dict = {}

async def price_refresher():
    """Background task — fetch live prices from BrokerManager (Angel One WS / Zerodha / yfinance).
    Angel One WebSocket feeds prices into broker_manager._prices in real-time.
    This task supplements with yfinance for any symbols not covered by the WS feed.
    """
    global LIVE_PRICE_CACHE
    while True:
        try:
            # 1. Pull prices from BrokerManager (Angel One WebSocket → instant)
            if broker_manager:
                ws_prices = broker_manager.get_live_prices()
                for sym, data in ws_prices.items():
                    LIVE_PRICE_CACHE[sym] = data

            # 2. For any symbols not in the live feed, backfill from yfinance
            symbols_to_fetch = list(FO_INDICES_NSE.keys()) + list(EQUITY_STOCKS.keys())
            # Skip symbols that previously failed to fetch
            missing = [s for s in symbols_to_fetch if s not in LIVE_PRICE_CACHE and s not in FAILED_SYMBOLS]


            if missing:
                yf_tickers = []
                for s in missing:
                    if s in FO_INDICES_NSE:
                        yf_tickers.append(FO_INDICES_NSE[s])
                    elif s in EQUITY_STOCKS:
                        yf_tickers.append(EQUITY_STOCKS[s]["symbol"])

                if yf_tickers:
                    loop = asyncio.get_event_loop()
                    try:
                        df = await loop.run_in_executor(
                            None,
                            lambda: yf.download(
                                " ".join(yf_tickers), period="1d",
                                interval="1m", progress=False, auto_adjust=True,
                            ),
                        )
                    except Exception as e:
                        logger.error(f"yfinance download error for {missing}: {e}")
                        # Mark each ticker as failed to avoid future attempts
                        for s in missing:
                            FAILED_SYMBOLS.add(s)
                        df = None

                    if df is None or df.empty:
                        logger.warning(f"yfinance returned no data for symbols: {missing}")
                        # Record failures and skip processing
                        for s in missing:
                            FAILED_SYMBOLS.add(s)
                        # Continue to next iteration without attempting to parse
                        continue

                    if isinstance(df.columns, pd.MultiIndex):
                        for s in missing:
                            yf_ticker = (
                                FO_INDICES_NSE[s]
                                if s in FO_INDICES_NSE
                                else EQUITY_STOCKS.get(s, {}).get("symbol", "")
                            )
                            try:
                                close_col = ('Close', yf_ticker)
                                high_col  = ('High', yf_ticker)
                                low_col   = ('Low', yf_ticker)
                                vol_col   = ('Volume', yf_ticker)
                                if close_col in df.columns:
                                    sub = df[[close_col, high_col, low_col, vol_col]].dropna()
                                    if not sub.empty:
                                        ltp  = float(sub[close_col].iloc[-1])
                                        prev = float(sub[close_col].iloc[0])
                                        chg  = round(ltp - prev, 2)
                                        LIVE_PRICE_CACHE[s] = {
                                            'price':  round(ltp, 2),
                                            'change': chg,
                                            'pct':    round(chg / prev * 100, 2) if prev else 0.0,
                                            'volume': int(sub[vol_col].iloc[-1]),
                                            'high':   round(float(sub[high_col].max()), 2),
                                            'low':    round(float(sub[low_col].min()), 2),
                                            'source': 'yfinance',
                                        }
                            except Exception as ex:
                                logger.error(f"yfinance parse error {s}: {ex}")
                    else:
                        try:
                            s = missing[0]
                            sub = df[['Close', 'High', 'Low', 'Volume']].dropna()
                            if not sub.empty:
                                ltp  = float(sub['Close'].iloc[-1])
                                prev = float(sub['Close'].iloc[0])
                                chg  = round(ltp - prev, 2)
                                LIVE_PRICE_CACHE[s] = {
                                    'price':  round(ltp, 2),
                                    'change': chg,
                                    'pct':    round(chg / prev * 100, 2) if prev else 0.0,
                                    'volume': int(sub['Volume'].iloc[-1]),
                                    'high':   round(float(sub['High'].max()), 2),
                                    'low':    round(float(sub['Low'].min()), 2),
                                    'source': 'yfinance',
                                }
                        except Exception as e:
                            logger.error(f"yfinance single parse error: {e}")
        except Exception as e:
            logger.error(f"Error in price_refresher: {e}")
        await asyncio.sleep(10)

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active: List[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)
        logger.info(f"WebSocket connected. Total: {len(self.active)}")

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, data: dict):
        disconnected = []
        for ws in self.active:
            try:
                await ws.send_json(data)
            except Exception:
                disconnected.append(ws)
        for ws in disconnected:
            self.disconnect(ws)

manager = ConnectionManager()

# ─────────────────────────────────────────
# BACKGROUND SIGNAL CYCLE
# ─────────────────────────────────────────
async def background_signal_cycle():
    """Run signal predictions every 2 minutes during market hours.
    Keeps signal_engine.signals_cache fresh so AI Analyst panel is never stale.
    """
    while True:
        try:
            now = datetime.now()
            # Market hours: 9:15 AM to 3:30 PM IST (weekdays)
            is_market_hours = (
                now.weekday() < 5 and
                (now.hour > 9 or (now.hour == 9 and now.minute >= 15)) and
                (now.hour < 15 or (now.hour == 15 and now.minute <= 30))
            )
            if is_market_hours and signal_engine:
                logger.info("⚡ Running background signal cycle...")
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, signal_engine.run_signal_cycle)
                logger.info(f"✅ Signal cycle complete — {len(signal_engine.signals_cache)} signals cached")
            else:
                logger.debug("Signal cycle skipped — outside market hours")
        except Exception as e:
            logger.error(f"Background signal cycle error: {e}")
        await asyncio.sleep(120)  # Every 2 minutes

# ─────────────────────────────────────────
# APP LIFECYCLE
# ─────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    global signal_engine, data_dl, oc_fetcher, risk_engine, alerter, broker_manager
    logger.info("Initializing TradeQuant backend...")
    data_dl     = DataDownloader()
    oc_fetcher  = OptionChainFetcher()
    risk_engine = RiskEngine()
    alerter     = TelegramAlerter()
    signal_engine = SignalEngine()

    # Initialize BrokerManager (Angel One data + user-choice execution)
    broker_manager = BrokerManager()
    broker_status  = broker_manager.initialize()
    logger.info(f"Broker status: {broker_status}")

    logger.info("✅ TradeQuant backend ready")
    # Start background tasks
    asyncio.create_task(price_refresher())
    asyncio.create_task(price_broadcaster())
    asyncio.create_task(background_signal_cycle())  # Keep AI signals fresh
    yield
    if broker_manager:
        broker_manager.disconnect_all()
    logger.info("TradeQuant backend shutting down...")

app = FastAPI(
    title="TradeQuant API",
    description="World's No.1 AI Stock Prediction System",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────
# PYDANTIC MODELS
# ─────────────────────────────────────────
class TradeRequest(BaseModel):
    symbol:     str
    trade_type: str
    quantity:   int
    price:      float
    stop_loss:  float
    target1:    float
    target2:    float
    mode:       str = "PAPER"

class AlertRequest(BaseModel):
    symbol:    str
    condition: str
    value:     float

class ModeSwitch(BaseModel):
    mode: str  # PAPER or LIVE

class ZerodhaLogin(BaseModel):
    request_token: str

class ApiKeyUpdate(BaseModel):
    api_key:    str
    api_secret: str

# ─────────────────────────────────────────
# HELPER — DB CONNECTION
# ─────────────────────────────────────────
def get_db():
    return sqlite3.connect(os.path.join(BASE_DIR, "tradequant.db"))

def db_to_dict(cursor) -> List[Dict]:
    cols = [d[0] for d in cursor.description]
    return [dict(zip(cols, row)) for row in cursor.fetchall()]

# ─────────────────────────────────────────
# BACKGROUND TASK — PRICE BROADCASTER
# ─────────────────────────────────────────
def get_batch_live_prices(symbols: List[str]) -> Dict[str, Dict]:
    """Get live prices from BrokerManager → LIVE_PRICE_CACHE → fallback."""
    prices = {}

    # 1. Prices from BrokerManager (Angel One WebSocket — 0 latency)
    if broker_manager:
        try:
            bm_prices = broker_manager.get_live_prices(symbols)
            for sym, data in bm_prices.items():
                prices[sym] = {
                    'price':  data.get('price', 0),
                    'change': data.get('change', 0),
                    'pct':    data.get('pct', 0),
                    'volume': data.get('volume', 0),
                    'high':   data.get('high', 0),
                    'low':    data.get('low', 0),
                }
        except Exception as e:
            logger.error(f"BrokerManager price error: {e}")

    # 2. Fill gaps from LIVE_PRICE_CACHE (yfinance backfill)
    for s in symbols:
        if s in prices:
            continue
        if s in LIVE_PRICE_CACHE:
            cached = LIVE_PRICE_CACHE[s]
            prices[s] = {
                'price':  cached['price'],
                'change': cached['change'],
                'pct':    cached['pct'],
                'volume': cached.get('volume', 0),
                'high':   cached.get('high', cached['price']),
                'low':    cached.get('low', cached['price']),
            }

    # 3. Final fallback — static seed values
    for s in symbols:
        if s not in prices:
            base_prices = {
                "RELIANCE": 2950, "TCS": 3890, "INFY": 1685,
                "HDFCBANK": 1510, "WIPRO": 485, "ITC": 436,
                "NIFTY": 22960, "BANKNIFTY": 48950, "SENSEX": 75410,
            }
            base = base_prices.get(s, 1000)
            prices[s] = {
                'price': base, 'change': 0, 'pct': 0,
                'volume': 0, 'high': base, 'low': base,
            }

    return prices

# Counter to throttle candle pushes (every 5th broadcast = ~1.25s)
_broadcast_counter = 0

async def price_broadcaster():
    """Broadcasts live prices to all WebSocket clients every 250ms.
    This is the core 0-latency path: Angel One WS → BrokerManager → here → frontend.
    Also pushes latest candle data every ~1.25s so the chart updates in real-time.
    """
    global _broadcast_counter
    while True:
        try:
            if manager.active:
                all_syms = list(FO_INDICES_NSE.keys()) + list(EQUITY_STOCKS.keys())[:10]
                prices = get_batch_live_prices(all_syms)

                broker_status = broker_manager.get_status() if broker_manager else {}
                
                msg = {
                    'type':        'prices',
                    'data':        prices,
                    'timestamp':   datetime.now().strftime('%H:%M:%S.%f')[:-3],
                    'vix':         signal_engine.india_vix if signal_engine else 14.0,
                    'mode':        TRADING_MODE,
                    'data_broker': broker_status.get('data_broker', 'Unknown'),
                    'exec_broker': broker_status.get('exec_broker', 'Unknown'),
                }
                
                # Push latest candle data every 5th cycle (~1.25s) to update chart
                _broadcast_counter += 1
                if _broadcast_counter % 5 == 0:
                    latest_candles = {}
                    for sym in all_syms:
                        for tf in ['5min', '15min', '1day']:
                            cache_key = f"{sym}_{tf}"
                            if cache_key in _ohlcv_cache:
                                cached_df = _ohlcv_cache[cache_key]["df"]
                                if cached_df is not None and not cached_df.empty:
                                    last_row = cached_df.iloc[-1]
                                    latest_candles[f"{sym}_{tf}"] = {
                                        'timestamp': str(last_row.get('timestamp', '')),
                                        'open':      float(last_row['open']),
                                        'high':      float(last_row['high']),
                                        'low':       float(last_row['low']),
                                        'close':     float(last_row['close']),
                                        'volume':    int(last_row.get('volume', 0)),
                                    }
                    if latest_candles:
                        msg['latest_candles'] = latest_candles

                await manager.broadcast(clean_json(msg))
        except Exception as e:
            logger.error(f"Broadcaster error: {e}")
        await asyncio.sleep(0.25)  # 250ms — 4 updates/second for 0-lag feel

# ─────────────────────────────────────────
# WEBSOCKET ENDPOINT
# ─────────────────────────────────────────
@app.websocket("/ws/live")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Handle client messages (subscribe/unsubscribe)
            try:
                msg = json.loads(data)
                if msg.get('action') == 'subscribe':
                    symbol = msg.get('symbol', 'NIFTY')
                    await websocket.send_json({'type': 'subscribed', 'symbol': symbol})
            except Exception:
                pass
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info("WebSocket disconnected")

# ─────────────────────────────────────────
# HEALTH CHECK
# ─────────────────────────────────────────
@app.get("/")
async def root():
    return {
        "app":     "TradeQuant",
        "version": "1.0.0",
        "status":  "running",
        "mode":    TRADING_MODE,
        "time":    datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }

@app.get("/health")
async def health():
    broker_status = broker_manager.get_status() if broker_manager else {}
    return {
        "status":          "healthy",
        "models_loaded":   signal_engine.ensemble.models_loaded if signal_engine else False,
        "data_broker":     broker_status.get('data_broker', 'None'),
        "data_connected":  broker_status.get('data_connected', False),
        "exec_broker":     broker_status.get('exec_broker', 'None'),
        "exec_connected":  broker_status.get('exec_connected', False),
        "trading_mode":    TRADING_MODE,
        "circuit_breaker": risk_engine.circuit_broken if risk_engine else False,
        "india_vix":       signal_engine.india_vix if signal_engine else 0,
    }

# ─────────────────────────────────────────
# IN-MEMORY OHLCV CACHE (TTL-based, bypasses stale DB)
# ─────────────────────────────────────────
import time as _time
_ohlcv_cache: Dict[str, dict] = {}  # key -> {"df": DataFrame, "ts": epoch}
_OHLCV_TTL = {
    "1min": 60, "3min": 120, "5min": 180, "10min": 300,
    "15min": 600, "30min": 900, "1hr": 1800, "1day": 3600, "1week": 7200,
}

def _yf_ticker(symbol: str) -> str:
    """Map internal symbol name to yfinance ticker."""
    if symbol in FO_INDICES_NSE:
        return FO_INDICES_NSE[symbol]
    if symbol in EQUITY_STOCKS:
        return EQUITY_STOCKS[symbol]["symbol"]
    return symbol + ".NS"

def _get_fresh_ohlcv(symbol: str, timeframe: str, limit: int = 500):
    # Skip fetching for symbols known to fail
    if symbol in FAILED_SYMBOLS:
        logger.debug(f"Skipping fetch for known failing symbol {symbol}")
        return data_dl.get_ohlcv(symbol, timeframe, limit) if data_dl else None

    """Fetch OHLCV from yfinance with short in-memory cache."""
    cache_key = f"{symbol}_{timeframe}"
    ttl = _OHLCV_TTL.get(timeframe, 600)
    
    # Check cache
    if cache_key in _ohlcv_cache:
        cached = _ohlcv_cache[cache_key]
        if _time.time() - cached["ts"] < ttl:
            return cached["df"].tail(limit).copy()
    
    # Fetch fresh from yfinance
    tf_info = TIMEFRAMES.get(timeframe)
    if not tf_info:
        tf_info = {"interval": "1d", "period": "6mo"}
    
    yf_sym = _yf_ticker(symbol)
    try:
        df = yf.download(
            yf_sym,
            period=tf_info["period"],
            interval=tf_info["interval"],
            progress=False,
            auto_adjust=True,
        )
        if df is None or df.empty:
            # Record failure and fallback to cached DB if possible
            FAILED_SYMBOLS.add(symbol)
            logger.warning(f"yfinance returned no data for {symbol}/{timeframe}")
            return data_dl.get_ohlcv(symbol, timeframe, limit) if data_dl else None
        
        df.reset_index(inplace=True)
        # Handle MultiIndex columns from yfinance
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
        
        col_map = {
            'Datetime': 'timestamp', 'Date': 'timestamp',
            'Open': 'open', 'High': 'high', 'Low': 'low',
            'Close': 'close', 'Volume': 'volume',
        }
        df.rename(columns=col_map, inplace=True)
        
        keep = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        df = df[[c for c in keep if c in df.columns]]
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df.dropna(subset=['close'], inplace=True)
        
        if df.empty:
            return data_dl.get_ohlcv(symbol, timeframe, limit) if data_dl else None
        
        _ohlcv_cache[cache_key] = {"df": df, "ts": _time.time()}
        logger.info(f"Fresh OHLCV: {symbol}/{timeframe} -> {len(df)} candles from yfinance")
        return df.tail(limit).copy()
    except Exception as e:
        logger.error(f"yfinance OHLCV error {symbol}/{timeframe}: {e}")
        return data_dl.get_ohlcv(symbol, timeframe, limit) if data_dl else None


@app.get("/market/indices")
async def get_indices():
    result = {}
    for name in FO_INDICES_NSE:
        try:
            # Use live price from cache first
            live = LIVE_PRICE_CACHE.get(name)
            if live:
                # Get sparkline from fresh OHLCV
                df = _get_fresh_ohlcv(name, '5min', 50)
                sparkline = []
                if df is not None and not df.empty:
                    sparkline = [round(float(p), 2) for p in df['close'].tolist()[-30:]]
                result[name] = {
                    'name':      name,
                    'price':     live['price'],
                    'change':    live['change'],
                    'pct':       live['pct'],
                    'sparkline': sparkline,
                    'high':      live['high'],
                    'low':       live['low'],
                }
            else:
                df = _get_fresh_ohlcv(name, '5min', 50)
                if df is not None and not df.empty:
                    prices = df['close'].tolist()
                    last   = float(df['close'].iloc[-1])
                    prev   = float(df['close'].iloc[-2]) if len(df) > 1 else last
                    result[name] = {
                        'name':      name,
                        'price':     round(last, 2),
                        'change':    round(last - prev, 2),
                        'pct':       round((last - prev) / prev * 100, 2),
                        'sparkline': [round(p, 2) for p in prices[-30:]],
                        'high':      round(float(df['high'].iloc[-1]), 2),
                        'low':       round(float(df['low'].iloc[-1]), 2),
                    }
        except Exception as e:
            result[name] = {'name': name, 'price': 0, 'change': 0, 'pct': 0, 'sparkline': []}
    return clean_json(result)

@app.get("/market/watchlist")
async def get_watchlist():
    result = []
    top_stocks = list(EQUITY_STOCKS.keys())[:20]
    live_prices = get_batch_live_prices(top_stocks)
    
    for sym in top_stocks:
        try:
            df = _get_fresh_ohlcv(sym, '1day', 30)
            if df is not None and not df.empty:
                info = EQUITY_STOCKS[sym]
                signal_key = f"{sym}_15min"
                sig = signal_engine.signals_cache.get(signal_key, {}) if signal_engine else {}
                p = live_prices.get(sym, {})
                result.append({
                    'symbol':    sym,
                    'sector':    info['sector'],
                    'price':     p.get('price', float(df['close'].iloc[-1])),
                    'change':    p.get('change', 0.0),
                    'pct':       p.get('pct', 0.0),
                    'sparkline': [round(float(x), 2) for x in df['close'].tolist()[-15:]],
                    'signal':    sig.get('signal', 'HOLD'),
                    'confidence': sig.get('confidence', 0),
                    'volume':    p.get('volume', int(df['volume'].iloc[-1])),
                })
        except Exception:
            pass
    return clean_json(sorted(result, key=lambda x: abs(x['pct']), reverse=True))

@app.get("/market/ohlcv/{symbol}/{timeframe}")
async def get_ohlcv(symbol: str, timeframe: str, limit: int = 500):
    df = _get_fresh_ohlcv(symbol, timeframe, limit)
    if df is None or df.empty:
        raise HTTPException(404, f"No data for {symbol}/{timeframe}")
    return clean_json({
        'symbol':    symbol,
        'timeframe': timeframe,
        'data':      df.to_dict(orient='records'),
        'count':     len(df),
    })

@app.get("/market/vix")
async def get_vix():
    vix = oc_fetcher.get_india_vix()
    regime = signal_engine.ensemble.vol_detector.detect_regime(
        pd.Series([0.0] * 50), vix
    ) if signal_engine else {'regime': 'NORMAL', 'strategy_mode': 'SPREADS'}
    return clean_json({
        'india_vix':     vix,
        'regime':        regime['regime'],
        'strategy_mode': regime['strategy_mode'],
        'timestamp':     datetime.now().strftime('%H:%M:%S'),
    })

# ─────────────────────────────────────────
# SIGNAL ROUTES
# ─────────────────────────────────────────
@app.get("/signals/{symbol}")
async def get_signal(symbol: str, timeframe: str = "15min"):
    if signal_engine is None:
        raise HTTPException(503, "Signal engine not ready")
    signal = signal_engine.get_signal(symbol, timeframe)
    if signal is None:
        # Generate fresh signal
        df = _get_fresh_ohlcv(symbol, timeframe, 300)
        if df is None:
            raise HTTPException(404, f"No data for {symbol}")
        option_data = None
        if symbol in FO_INDICES:
            option_data = oc_fetcher.get_option_chain(symbol)
        signal = signal_engine.ensemble.predict(
            df=df, symbol=symbol, timeframe=timeframe,
            news_headlines=signal_engine.last_news,
            option_data=option_data,
            india_vix=signal_engine.india_vix,
            fii_net=signal_engine.fii_net,
        )
        signal_engine.signals_cache[f"{symbol}_{timeframe}"] = signal
    return clean_json(signal)

@app.get("/signals/{symbol}/all-timeframes")
async def get_all_timeframes(symbol: str):
    """Get signals for all timeframes for a symbol — multi-timeframe analysis"""
    if signal_engine is None:
        raise HTTPException(503, "Signal engine not ready")

    results = {}
    for tf in TIMEFRAMES:
        key = f"{symbol}_{tf}"
        sig = signal_engine.signals_cache.get(key)
        if sig is None:
            try:
                df = _get_fresh_ohlcv(symbol, tf, 300)
                if df is not None and len(df) >= 60:
                    sig = signal_engine.ensemble.predict(
                        df=df, symbol=symbol, timeframe=tf,
                        india_vix=signal_engine.india_vix,
                        fii_net=signal_engine.fii_net,
                    )
                    signal_engine.signals_cache[key] = sig
            except Exception as e:
                logger.error(f"Signal error {symbol}/{tf}: {e}")
        if sig:
            results[tf] = {
                'signal':     sig['signal'],
                'confidence': sig['confidence'],
                'entry':      sig['entry'],
                'stop_loss':  sig['stop_loss'],
                'target1':    sig['target1'],
                'rr_ratio':   sig['rr_ratio'],
                'tradeable':  sig['tradeable'],
            }
    return clean_json({'symbol': symbol, 'timeframes': results})

@app.get("/signals/history/{symbol}")
async def get_signal_history(symbol: str, limit: int = 20):
    conn = get_db()
    cursor = conn.execute(
        "SELECT * FROM signals WHERE symbol=? ORDER BY timestamp DESC LIMIT ?",
        (symbol, limit)
    )
    result = db_to_dict(cursor)
    conn.close()
    return clean_json(result)

@app.get("/signals/scan/all")
async def scan_all_signals():
    """Return all latest signals across all symbols — for dashboard overview"""
    if signal_engine is None:
        return {}
    result = {}
    for key, sig in signal_engine.signals_cache.items():
        symbol, tf = key.rsplit('_', 1) if '_' in key else (key, '15min')
        if symbol not in result:
            result[symbol] = {}
        result[symbol][tf] = {
            'signal':     sig.get('signal', 'HOLD'),
            'confidence': sig.get('confidence', 0),
            'tradeable':  sig.get('tradeable', False),
        }
    return clean_json(result)

# ─────────────────────────────────────────
# F&O ROUTES
# ─────────────────────────────────────────
@app.get("/fo/option-chain/{index}")
async def get_option_chain(index: str):
    data = oc_fetcher.get_option_chain(index.upper())
    return data

@app.get("/fo/greeks/{index}")
async def get_greeks(index: str, expiry: Optional[str] = None):
    chain = oc_fetcher.get_option_chain(index.upper())
    spot  = chain.get('spot', 24000)

    # Calculate Greeks for ATM ±5 strikes
    try:
        import py_vollib.black_scholes.implied_volatility as iv_calc
        import py_vollib.black_scholes.greeks.analytical as greeks_calc
        vix    = oc_fetcher.get_india_vix()
        iv     = vix / 100
        r      = 0.065  # Risk-free rate
        T      = 7 / 365  # Days to expiry

        greeks_data = []
        strikes = [int(spot - 200 + i * 50) for i in range(9)]

        for strike in strikes:
            try:
                call_greeks = {
                    'strike': strike,
                    'type':   'CE',
                    'delta':  round(float(greeks_calc.delta('c', spot, strike, T, r, iv)), 3),
                    'gamma':  round(float(greeks_calc.gamma('c', spot, strike, T, r, iv)), 4),
                    'theta':  round(float(greeks_calc.theta('c', spot, strike, T, r, iv)), 2),
                    'vega':   round(float(greeks_calc.vega('c', spot, strike, T, r, iv)), 2),
                }
                put_greeks = {
                    'strike': strike,
                    'type':   'PE',
                    'delta':  round(float(greeks_calc.delta('p', spot, strike, T, r, iv)), 3),
                    'gamma':  round(float(greeks_calc.gamma('p', spot, strike, T, r, iv)), 4),
                    'theta':  round(float(greeks_calc.theta('p', spot, strike, T, r, iv)), 2),
                    'vega':   round(float(greeks_calc.vega('p', spot, strike, T, r, iv)), 2),
                }
                greeks_data.extend([call_greeks, put_greeks])
            except Exception:
                pass

        return {
            'index':   index,
            'spot':    spot,
            'iv':      round(iv * 100, 2),
            'greeks':  greeks_data,
            'pcr':     chain.get('pcr', 1.0),
            'max_pain': chain.get('max_pain', spot),
        }
    except ImportError:
        return {
            'index':    index,
            'spot':     spot,
            'message':  'py_vollib not installed — run: pip install py_vollib',
            'pcr':      chain.get('pcr', 1.0),
            'max_pain': chain.get('max_pain', spot),
        }

@app.get("/fo/strategy-selector/{index}")
async def get_strategy(index: str):
    """AI recommends the best options strategy based on current market conditions"""
    chain  = oc_fetcher.get_option_chain(index.upper())
    vix    = oc_fetcher.get_india_vix()
    pcr    = chain.get('pcr', 1.0)
    spot   = chain.get('spot', 24000)
    sig_key = f"{index}_15min"
    sig    = signal_engine.signals_cache.get(sig_key, {}) if signal_engine else {}
    direction = sig.get('raw_signal', 'HOLD')
    confidence = sig.get('confidence', 50)

    # Strategy selection logic
    if vix > 20:
        vol_regime = 'HIGH'
    elif vix < 13:
        vol_regime = 'LOW'
    else:
        vol_regime = 'NORMAL'

    strategies = []

    if direction == 'BUY' and vol_regime == 'LOW' and confidence >= 65:
        strategies.append({
            'name':        'Buy ATM Call',
            'description': f'Buy {index} ATM CE — Low IV, strong bullish signal',
            'legs':        [{'action': 'BUY', 'type': 'CE', 'strike': 'ATM', 'qty': 1}],
            'max_loss':    'Premium paid',
            'max_profit':  'Unlimited',
            'confidence':  confidence,
            'recommended': True,
        })
    elif direction == 'SELL' and vol_regime == 'LOW' and confidence >= 65:
        strategies.append({
            'name':        'Buy ATM Put',
            'description': f'Buy {index} ATM PE — Low IV, strong bearish signal',
            'legs':        [{'action': 'BUY', 'type': 'PE', 'strike': 'ATM', 'qty': 1}],
            'max_loss':    'Premium paid',
            'max_profit':  'Unlimited',
            'confidence':  confidence,
            'recommended': True,
        })
    elif direction == 'HOLD' and vol_regime == 'HIGH':
        strategies.append({
            'name':        'Iron Condor',
            'description': 'Sell OTM Strangle + Buy farther OTM for protection — Range-bound + High IV',
            'legs':        [
                {'action': 'SELL', 'type': 'CE', 'strike': 'ATM+200', 'qty': 1},
                {'action': 'SELL', 'type': 'PE', 'strike': 'ATM-200', 'qty': 1},
                {'action': 'BUY',  'type': 'CE', 'strike': 'ATM+400', 'qty': 1},
                {'action': 'BUY',  'type': 'PE', 'strike': 'ATM-400', 'qty': 1},
            ],
            'max_loss':    'Width of spread - premium received',
            'max_profit':  'Net premium received',
            'confidence':  65,
            'recommended': True,
        })
    elif vol_regime == 'LOW' and confidence < 65:
        strategies.append({
            'name':        'Long Straddle',
            'description': 'Buy ATM Call + Put — Low IV, breakout expected',
            'legs':        [
                {'action': 'BUY', 'type': 'CE', 'strike': 'ATM', 'qty': 1},
                {'action': 'BUY', 'type': 'PE', 'strike': 'ATM', 'qty': 1},
            ],
            'max_loss':    'Total premium paid',
            'max_profit':  'Unlimited (both sides)',
            'confidence':  55,
            'recommended': True,
        })
    else:
        if direction in ['BUY', 'HOLD']:
            strategies.append({
                'name':        'Bull Put Spread',
                'description': 'Sell lower PE + Buy even lower PE — Moderately bullish, high IV',
                'legs':        [
                    {'action': 'SELL', 'type': 'PE', 'strike': 'ATM-100', 'qty': 1},
                    {'action': 'BUY',  'type': 'PE', 'strike': 'ATM-200', 'qty': 1},
                ],
                'max_loss':    'Spread width - premium received',
                'max_profit':  'Net premium received',
                'confidence':  60,
                'recommended': True,
            })
        else:
            strategies.append({
                'name':        'Bear Call Spread',
                'description': 'Sell lower CE + Buy higher CE — Moderately bearish, high IV',
                'legs':        [
                    {'action': 'SELL', 'type': 'CE', 'strike': 'ATM+100', 'qty': 1},
                    {'action': 'BUY',  'type': 'CE', 'strike': 'ATM+200', 'qty': 1},
                ],
                'max_loss':    'Spread width - premium received',
                'max_profit':  'Net premium received',
                'confidence':  60,
                'recommended': True,
            })

    return {
        'index':       index,
        'spot':        spot,
        'direction':   direction,
        'confidence':  confidence,
        'vol_regime':  vol_regime,
        'vix':         vix,
        'pcr':         pcr,
        'strategies':  strategies,
        'timestamp':   datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }

# ─────────────────────────────────────────
# TRADE ROUTES
# ─────────────────────────────────────────
@app.post("/trade/paper")
async def open_paper_trade(req: TradeRequest):
    conn = get_db()
    cursor = conn.execute('''
        INSERT INTO paper_trades
        (symbol, trade_type, entry_time, entry_price,
         quantity, stop_loss, target1, target2, status, mode)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', 'PAPER')
    ''', (
        req.symbol, req.trade_type,
        datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        req.price, req.quantity,
        req.stop_loss, req.target1, req.target2,
    ))
    trade_id = cursor.lastrowid
    conn.commit()
    conn.close()

    alerter.send(
        f"📋 Paper Trade Opened\n"
        f"{req.symbol} {req.trade_type} x{req.quantity} @ ₹{req.price:,.2f}\n"
        f"SL: ₹{req.stop_loss:,.2f} | T1: ₹{req.target1:,.2f}"
    )
    return {"trade_id": trade_id, "status": "opened", "mode": "PAPER"}

@app.post("/trade/live")
async def open_live_trade(req: TradeRequest):
    if TRADING_MODE != 'LIVE':
        raise HTTPException(400, "App is in PAPER mode. Switch to LIVE first.")
    if not broker_manager or not broker_manager.exec_broker.is_connected():
        raise HTTPException(503, "Execution broker not connected")

    order_id = broker_manager.place_order(
        symbol=req.symbol,
        trade_type=req.trade_type,
        quantity=req.quantity,
        order_type="MARKET",
        price=req.price,
        product="MIS",
    )
    if not order_id:
        raise HTTPException(500, "Order placement failed — check broker connection")

    conn = get_db()
    cursor = conn.execute('''
        INSERT INTO live_trades
        (symbol, trade_type, entry_time, entry_price,
         quantity, stop_loss, target1, target2,
         zerodha_order_id, status, mode)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', 'LIVE')
    ''', (
        req.symbol, req.trade_type,
        datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        req.price, req.quantity,
        req.stop_loss, req.target1, req.target2,
        order_id,
    ))
    trade_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return {
        "trade_id":  trade_id,
        "order_id":  order_id,
        "status":    "placed",
        "mode":      "LIVE",
        "broker":    broker_manager.exec_broker.broker_name,
    }

@app.get("/trade/open")
async def get_open_trades(mode: str = "PAPER"):
    conn = get_db()
    table = 'paper_trades' if mode == 'PAPER' else 'live_trades'
    cursor = conn.execute(f"SELECT * FROM {table} WHERE status='OPEN' ORDER BY entry_time DESC")
    result = db_to_dict(cursor)
    conn.close()
    return result

@app.get("/trade/history")
async def get_trade_history(mode: str = "PAPER", limit: int = 50):
    conn = get_db()
    table = 'paper_trades' if mode == 'PAPER' else 'live_trades'
    cursor = conn.execute(
        f"SELECT * FROM {table} WHERE status='CLOSED' ORDER BY exit_time DESC LIMIT ?",
        (limit,)
    )
    result = db_to_dict(cursor)
    conn.close()
    return result

@app.post("/trade/close/{trade_id}")
async def close_trade(trade_id: int, exit_price: float, mode: str = "PAPER"):
    conn = get_db()
    table = 'paper_trades' if mode == 'PAPER' else 'live_trades'
    cursor = conn.execute(f"SELECT * FROM {table} WHERE id=?", (trade_id,))
    rows = db_to_dict(cursor)
    if not rows:
        conn.close()
        raise HTTPException(404, "Trade not found")

    trade = rows[0]
    if trade['trade_type'] == 'BUY':
        pnl = (exit_price - trade['entry_price']) * trade['quantity']
    else:
        pnl = (trade['entry_price'] - exit_price) * trade['quantity']

    conn.execute(
        f"UPDATE {table} SET status='CLOSED', exit_time=?, exit_price=?, pnl=? WHERE id=?",
        (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), exit_price, pnl, trade_id)
    )
    conn.commit()
    conn.close()

    alerter.send(
        f"{'✅' if pnl > 0 else '❌'} Trade Closed: {trade['symbol']}\n"
        f"P&L: ₹{pnl:,.0f}"
    )
    return {"trade_id": trade_id, "pnl": pnl, "status": "closed"}

# ─────────────────────────────────────────
# PORTFOLIO ROUTES
# ─────────────────────────────────────────
@app.get("/portfolio/summary")
async def get_portfolio_summary(mode: str = "PAPER"):
    stats = risk_engine.get_performance_stats(mode) if risk_engine else {}
    conn  = get_db()
    table = 'paper_trades' if mode == 'PAPER' else 'live_trades'

    # Open positions with current P&L
    open_cursor = conn.execute(f"SELECT * FROM {table} WHERE status='OPEN'")
    open_trades = db_to_dict(open_cursor)

    unrealized = 0
    for t in open_trades:
        sym = t['symbol']
        try:
            df = data_dl.get_ohlcv(sym, '5min', limit=1)
            if df is not None and not df.empty:
                current_price = float(df['close'].iloc[-1])
                if t['trade_type'] == 'BUY':
                    unrealized += (current_price - t['entry_price']) * t['quantity']
                else:
                    unrealized += (t['entry_price'] - current_price) * t['quantity']
        except Exception:
            pass

    conn.close()

    capital    = RISK['capital']
    realized   = stats.get('total_pnl', 0)
    total_val  = capital + realized + unrealized

    return {
        'capital':       capital,
        'realized_pnl':  round(realized, 2),
        'unrealized_pnl': round(unrealized, 2),
        'total_pnl':     round(realized + unrealized, 2),
        'total_value':   round(total_val, 2),
        'return_pct':    round((total_val - capital) / capital * 100, 2),
        'open_positions': len(open_trades),
        'win_rate':      stats.get('win_rate', 0),
        'sharpe_ratio':  stats.get('sharpe_ratio', 0),
        'max_drawdown':  stats.get('max_drawdown', 0),
        'profit_factor': stats.get('profit_factor', 0),
        'total_trades':  stats.get('total_trades', 0),
        'mode':          mode,
    }

@app.get("/portfolio/holdings")
async def get_holdings(mode: str = "PAPER"):
    conn  = get_db()
    table = 'paper_trades' if mode == 'PAPER' else 'live_trades'
    cursor = conn.execute(f"SELECT * FROM {table} WHERE status='OPEN'")
    trades = db_to_dict(cursor)
    conn.close()

    holdings = []
    for t in trades:
        try:
            df = data_dl.get_ohlcv(t['symbol'], '5min', limit=1)
            current_price = float(df['close'].iloc[-1]) if df is not None and not df.empty else t['entry_price']
            if t['trade_type'] == 'BUY':
                pnl = (current_price - t['entry_price']) * t['quantity']
            else:
                pnl = (t['entry_price'] - current_price) * t['quantity']
            pnl_pct = pnl / (t['entry_price'] * t['quantity']) * 100

            sig = signal_engine.signals_cache.get(f"{t['symbol']}_15min", {}) if signal_engine else {}

            holdings.append({
                'id':          t['id'],
                'symbol':      t['symbol'],
                'type':        t['trade_type'],
                'entry_price': t['entry_price'],
                'current':     round(current_price, 2),
                'quantity':    t['quantity'],
                'pnl':         round(pnl, 2),
                'pnl_pct':     round(pnl_pct, 2),
                'stop_loss':   t['stop_loss'],
                'target1':     t['target1'],
                'signal':      sig.get('signal', 'HOLD'),
                'entry_time':  t['entry_time'],
            })
        except Exception:
            pass

    return sorted(holdings, key=lambda x: x['pnl'], reverse=True)

@app.get("/portfolio/performance-chart")
async def get_performance_chart(mode: str = "PAPER", days: int = 30):
    conn  = get_db()
    table = 'paper_trades' if mode == 'PAPER' else 'live_trades'
    cursor = conn.execute(
        f"SELECT date(exit_time) as date, SUM(pnl) as daily_pnl "
        f"FROM {table} WHERE status='CLOSED' AND exit_time IS NOT NULL "
        f"GROUP BY date(exit_time) ORDER BY date"
    )
    rows = db_to_dict(cursor)
    conn.close()

    cumulative = 0
    chart_data = []
    for row in rows:
        cumulative += row['daily_pnl'] or 0
        chart_data.append({
            'date':       row['date'],
            'daily_pnl':  round(row['daily_pnl'] or 0, 2),
            'cumulative': round(cumulative, 2),
        })
    return chart_data

# ─────────────────────────────────────────
# BACKTESTING ROUTE
# ─────────────────────────────────────────
@app.get("/backtest/{symbol}")
async def run_backtest(symbol: str, timeframe: str = "15min", days: int = 180):
    """Quick backtest of current model signals on historical data"""
    df = data_dl.get_ohlcv(symbol, timeframe, limit=500)
    if df is None or len(df) < 100:
        raise HTTPException(404, f"Insufficient data for {symbol}")

    results = []
    capital  = 100000
    equity   = [capital]
    wins = losses = 0

    for i in range(60, len(df) - 5):
        chunk = df.iloc[:i].copy()
        if len(chunk) < 60:
            continue

        try:
            sig = signal_engine.ensemble.predict(
                df=chunk, symbol=symbol, timeframe=timeframe,
                india_vix=14.0, fii_net=0.0,
            ) if signal_engine else {}

            direction  = sig.get('raw_signal', 'HOLD')
            entry      = sig.get('entry', 0)
            stop_loss  = sig.get('stop_loss', 0)
            target     = sig.get('target1', 0)
            confidence = sig.get('confidence', 0)

            if direction in ['BUY', 'SELL'] and confidence >= 65:
                # Check outcome in next 5 candles
                future = df.iloc[i:i+5]
                if direction == 'BUY':
                    hit_target = any(future['high'] >= target)
                    hit_sl     = any(future['low'] <= stop_loss)
                    if hit_target:
                        pnl = abs(target - entry) / entry * 100
                        wins += 1
                    elif hit_sl:
                        pnl = -abs(entry - stop_loss) / entry * 100
                        losses += 1
                    else:
                        pnl = (float(future['close'].iloc[-1]) - entry) / entry * 100
                        if pnl > 0: wins += 1
                        else: losses += 1
                else:
                    hit_target = any(future['low'] <= target)
                    hit_sl     = any(future['high'] >= stop_loss)
                    if hit_target:
                        pnl = abs(entry - target) / entry * 100
                        wins += 1
                    elif hit_sl:
                        pnl = -abs(stop_loss - entry) / entry * 100
                        losses += 1
                    else:
                        pnl = (entry - float(future['close'].iloc[-1])) / entry * 100
                        if pnl > 0: wins += 1
                        else: losses += 1

                capital *= (1 + pnl / 100)
                equity.append(round(capital, 2))
                results.append({
                    'date':       str(df['timestamp'].iloc[i]),
                    'signal':     direction,
                    'confidence': confidence,
                    'entry':      entry,
                    'pnl_pct':    round(pnl, 2),
                    'outcome':    'WIN' if pnl > 0 else 'LOSS',
                })
        except Exception:
            pass

    total    = wins + losses
    win_rate = wins / total * 100 if total > 0 else 0
    returns  = [(equity[i] - equity[i-1]) / equity[i-1]
                for i in range(1, len(equity))]
    sharpe   = (np.mean(returns) / (np.std(returns) + 1e-9) * np.sqrt(252)) if returns else 0

    return {
        'symbol':      symbol,
        'timeframe':   timeframe,
        'total_trades': total,
        'wins':        wins,
        'losses':      losses,
        'win_rate':    round(win_rate, 1),
        'total_return': round((capital - 100000) / 100000 * 100, 2),
        'sharpe_ratio': round(sharpe, 2),
        'equity_curve': equity,
        'trades':       results[-50:],  # Last 50 trades
    }

# ─────────────────────────────────────────
# ALERTS ROUTES
# ─────────────────────────────────────────
@app.post("/alerts/create")
async def create_alert(req: AlertRequest):
    conn = get_db()
    conn.execute(
        "CREATE TABLE IF NOT EXISTS alerts "
        "(id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT, "
        "condition TEXT, value REAL, status TEXT DEFAULT 'ACTIVE', "
        "created_at TEXT, triggered_at TEXT)"
    )
    conn.execute(
        "INSERT INTO alerts (symbol, condition, value, created_at) VALUES (?, ?, ?, ?)",
        (req.symbol, req.condition, req.value, datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    )
    conn.commit()
    conn.close()
    return {"status": "created", "symbol": req.symbol, "condition": req.condition}

@app.get("/alerts/list")
async def list_alerts():
    conn = get_db()
    try:
        cursor = conn.execute("SELECT * FROM alerts ORDER BY created_at DESC")
        result = db_to_dict(cursor)
    except Exception:
        result = []
    conn.close()
    return result

# ─────────────────────────────────────────
# SETTINGS ROUTES
# ─────────────────────────────────────────
@app.post("/settings/mode")
async def switch_mode(req: ModeSwitch):
    global TRADING_MODE
    if req.mode not in ['PAPER', 'LIVE']:
        raise HTTPException(400, "Mode must be PAPER or LIVE")
    if req.mode == 'LIVE':
        if not broker_manager or not broker_manager.exec_broker.is_connected():
            raise HTTPException(400, "Cannot switch to LIVE — execution broker not connected")
        stats = risk_engine.get_performance_stats('PAPER') if risk_engine else {}
        if stats.get('total_trades', 0) < 20:
            raise HTTPException(400,
                f"Need at least 20 paper trades before going live. "
                f"Current: {stats.get('total_trades', 0)}")
        if stats.get('win_rate', 0) < 50:
            raise HTTPException(400,
                f"Win rate {stats.get('win_rate', 0):.1f}% too low for live. Need 50%+")
    TRADING_MODE = req.mode
    if signal_engine:
        signal_engine.switch_mode(req.mode)
    return {"mode": req.mode, "status": "switched"}

@app.get("/settings/zerodha-keys")
async def get_keys():
    import config.settings
    return {"api_key": config.settings.ZERODHA_API_KEY, "api_secret": config.settings.ZERODHA_API_SECRET}

@app.post("/settings/zerodha-keys")
async def save_keys(req: ApiKeyUpdate):
    import config.settings
    import core.execution.signal_engine
    
    config.settings.ZERODHA_API_KEY = req.api_key
    config.settings.ZERODHA_API_SECRET = req.api_secret
    core.execution.signal_engine.ZERODHA_API_KEY = req.api_key
    core.execution.signal_engine.ZERODHA_API_SECRET = req.api_secret
    
    # Save to .env file in the base directory
    env_path = os.path.join(BASE_DIR, ".env")
    lines = []
    if os.path.exists(env_path):
        with open(env_path, "r") as f:
            lines = f.readlines()
            
    updated_key = False
    updated_secret = False
    for i, line in enumerate(lines):
        if line.strip().startswith("ZERODHA_API_KEY="):
            lines[i] = f"ZERODHA_API_KEY={req.api_key}\n"
            updated_key = True
        elif line.strip().startswith("ZERODHA_API_SECRET="):
            lines[i] = f"ZERODHA_API_SECRET={req.api_secret}\n"
            updated_secret = True
            
    if not updated_key:
        lines.append(f"ZERODHA_API_KEY={req.api_key}\n")
    if not updated_secret:
        lines.append(f"ZERODHA_API_SECRET={req.api_secret}\n")
        
    with open(env_path, "w") as f:
        f.writelines(lines)
        
    # Re-trigger connection via BrokerManager
    if broker_manager:
        broker_manager.zerodha_broker.connect()
        
    return {"success": True, "message": "Keys updated and saved to .env"}

@app.get("/settings/zerodha-login-url")
async def get_login_url():
    if not broker_manager:
        raise HTTPException(503, "Engine not ready")
    url = broker_manager.get_login_url()
    return {"login_url": url}

@app.post("/settings/zerodha-complete-login")
async def complete_zerodha_login(req: ZerodhaLogin):
    if not broker_manager:
        raise HTTPException(503, "Engine not ready")
    success = broker_manager.complete_zerodha_login(req.request_token)
    if success:
        return {"status": "connected", "message": "Zerodha connected successfully"}
    raise HTTPException(400, "Login failed — invalid request token")

# ─────────────────────────────────────────
# BROKER MANAGEMENT ENDPOINTS
# ─────────────────────────────────────────
class BrokerSwitch(BaseModel):
    broker: str  # "angel" or "zerodha"

class AngelKeyUpdate(BaseModel):
    client_code: str
    password: str
    api_key: str
    totp_key: str

@app.get("/settings/brokers")
async def get_broker_status():
    """Return current broker configuration and connection status."""
    if not broker_manager:
        return {"error": "BrokerManager not initialized"}
    return broker_manager.get_status()

@app.post("/settings/switch-broker")
async def switch_broker(req: BrokerSwitch):
    """Switch the execution broker (data always stays on Angel One)."""
    if not broker_manager:
        raise HTTPException(503, "BrokerManager not initialized")
    success = broker_manager.switch_execution_broker(req.broker)
    if success:
        return {
            "status":      "switched",
            "exec_broker": broker_manager.exec_broker.broker_name,
            "data_broker": broker_manager.data_broker.broker_name,
        }
    raise HTTPException(400, f"Cannot switch to {req.broker} — not connected")

@app.post("/settings/angel-keys")
async def save_angel_keys(req: AngelKeyUpdate):
    """Save Angel One credentials to .env and reconnect."""
    import config.settings

    config.settings.ANGEL_ONE_API_KEY     = req.api_key
    config.settings.ANGEL_ONE_CLIENT_CODE = req.client_code
    config.settings.ANGEL_ONE_PASSWORD    = req.password
    config.settings.ANGEL_ONE_TOTP_KEY    = req.totp_key

    # Persist to .env
    env_path = os.path.join(BASE_DIR, ".env")
    lines = []
    if os.path.exists(env_path):
        with open(env_path, "r") as f:
            lines = f.readlines()

    env_map = {
        "ANGEL_ONE_API_KEY":     req.api_key,
        "ANGEL_ONE_CLIENT_CODE": req.client_code,
        "ANGEL_ONE_PASSWORD":    req.password,
        "ANGEL_ONE_TOTP_KEY":    req.totp_key,
    }
    for key, val in env_map.items():
        found = False
        for i, line in enumerate(lines):
            if line.strip().startswith(f"{key}="):
                lines[i] = f"{key}={val}\n"
                found = True
                break
        if not found:
            lines.append(f"{key}={val}\n")

    with open(env_path, "w") as f:
        f.writelines(lines)

    # Reconnect Angel One
    if broker_manager:
        success = broker_manager.angel_broker.connect()
        return {
            "success":   success,
            "message":   "Angel One connected" if success else "Connection failed — check credentials",
            "connected": success,
        }
    return {"success": False, "message": "BrokerManager not initialized"}

@app.get("/settings/angel-status")
async def get_angel_status():
    """Return Angel One connection status."""
    if not broker_manager:
        return {"connected": False, "message": "BrokerManager not initialized"}
    return {
        "connected": broker_manager.angel_broker.is_connected(),
        "broker":    broker_manager.angel_broker.broker_name,
        "is_data":   broker_manager.data_broker is broker_manager.angel_broker,
        "prices":    len(broker_manager.angel_broker._prices),
    }

@app.get("/settings/performance")
async def get_performance(mode: str = "PAPER"):
    if not risk_engine:
        raise HTTPException(503, "Risk engine not ready")
    return risk_engine.get_performance_stats(mode)

# ─────────────────────────────────────────
# NEWS / SENTIMENT
# ─────────────────────────────────────────
@app.get("/news/sentiment")
async def get_sentiment():
    if signal_engine is None:
        return {"score": 0.0, "headlines": []}
    headlines = signal_engine.last_news
    score     = signal_engine.ensemble.sentiment.get_sentiment_score(headlines)
    return {
        "score":     round(score, 3),
        "label":     "POSITIVE" if score > 0.1 else ("NEGATIVE" if score < -0.1 else "NEUTRAL"),
        "headlines": headlines,
        "timestamp": datetime.now().strftime('%H:%M:%S'),
    }

# ─────────────────────────────────────────
# MAIN ENTRY POINT
# ─────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=API_HOST,
        port=API_PORT,
        reload=False,
        log_level="info",
    )
