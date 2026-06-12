# ============================================================
# TRADEQUANT — ANGEL ONE SMARTAPI BROKER
# Implements BaseBroker for Angel One SmartAPI.
# Primary use: 0-latency live data streaming (free).
# Secondary: order execution if user selects Angel One.
# ============================================================

import os
import sys
import logging
import threading
import time
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from config.settings import (
    ANGEL_ONE_API_KEY, ANGEL_ONE_CLIENT_CODE,
    ANGEL_ONE_PASSWORD, ANGEL_ONE_TOTP_KEY,
    BASE_DIR, EQUITY_STOCKS, FO_INDICES_NSE,
)
from core.execution.base_broker import BaseBroker

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────
# Angel One token map — NSE instrument tokens
# These are the exchange-specific token IDs used by Angel One
# to identify instruments on the live WebSocket feed.
# ─────────────────────────────────────────
ANGEL_TOKEN_MAP: Dict[str, Dict] = {
    # ── F&O Indices ──
    "NIFTY":      {"token": "99926000", "exchange": "NSE", "symbol": "NIFTY"},
    "BANKNIFTY":  {"token": "99926009", "exchange": "NSE", "symbol": "BANKNIFTY"},
    "FINNIFTY":   {"token": "99926037", "exchange": "NSE", "symbol": "FINNIFTY"},
    "MIDCPNIFTY": {"token": "99926074", "exchange": "NSE", "symbol": "MIDCPNIFTY"},
    "SENSEX":     {"token": "99919000", "exchange": "BSE", "symbol": "SENSEX"},
    # ── Large-cap equities ──
    "RELIANCE":   {"token": "2885",  "exchange": "NSE", "symbol": "RELIANCE-EQ"},
    "TCS":        {"token": "11536", "exchange": "NSE", "symbol": "TCS-EQ"},
    "HDFCBANK":   {"token": "1333",  "exchange": "NSE", "symbol": "HDFCBANK-EQ"},
    "INFY":       {"token": "1594",  "exchange": "NSE", "symbol": "INFOSYS-EQ"},
    "ICICIBANK":  {"token": "4963",  "exchange": "NSE", "symbol": "ICICIBANK-EQ"},
    "KOTAKBANK":  {"token": "1922",  "exchange": "NSE", "symbol": "KOTAKBANK-EQ"},
    "SBIN":       {"token": "3045",  "exchange": "NSE", "symbol": "SBIN-EQ"},
    "HINDUNILVR": {"token": "1394",  "exchange": "NSE", "symbol": "HINDUNILVR-EQ"},
    "ITC":        {"token": "1660",  "exchange": "NSE", "symbol": "ITC-EQ"},
    "BHARTIARTL": {"token": "10604", "exchange": "NSE", "symbol": "BHARTIARTL-EQ"},
    "WIPRO":      {"token": "3787",  "exchange": "NSE", "symbol": "WIPRO-EQ"},
    "AXISBANK":   {"token": "5900",  "exchange": "NSE", "symbol": "AXISBANK-EQ"},
    "LT":         {"token": "11483", "exchange": "NSE", "symbol": "LT-EQ"},
    "HCLTECH":    {"token": "7229",  "exchange": "NSE", "symbol": "HCLTECH-EQ"},
    "BAJFINANCE": {"token": "317",   "exchange": "NSE", "symbol": "BAJFINANCE-EQ"},
    "MARUTI":     {"token": "10999", "exchange": "NSE", "symbol": "MARUTI-EQ"},
    "SUNPHARMA":  {"token": "3351",  "exchange": "NSE", "symbol": "SUNPHARMA-EQ"},
    "TITAN":      {"token": "3506",  "exchange": "NSE", "symbol": "TITAN-EQ"},
    "ULTRACEMCO": {"token": "11532", "exchange": "NSE", "symbol": "ULTRACEMCO-EQ"},
    "TECHM":      {"token": "13538", "exchange": "NSE", "symbol": "TECHM-EQ"},
    "ADANIENT":   {"token": "25",    "exchange": "NSE", "symbol": "ADANIENT-EQ"},
    "ADANIPORTS": {"token": "15083", "exchange": "NSE", "symbol": "ADANIPORTS-EQ"},
    "TATASTEEL":  {"token": "3499",  "exchange": "NSE", "symbol": "TATASTEEL-EQ"},
    "JSWSTEEL":   {"token": "11723", "exchange": "NSE", "symbol": "JSWSTEEL-EQ"},
    "INDUSINDBK": {"token": "5258",  "exchange": "NSE", "symbol": "INDUSINDBK-EQ"},
    "M&M":        {"token": "2031",  "exchange": "NSE", "symbol": "M&M-EQ"},
    "POWERGRID":  {"token": "14977", "exchange": "NSE", "symbol": "POWERGRID-EQ"},
    "NTPC":       {"token": "11630", "exchange": "NSE", "symbol": "NTPC-EQ"},
    "ONGC":       {"token": "2475",  "exchange": "NSE", "symbol": "ONGC-EQ"},
}

# Reverse map: token string -> internal symbol name
_TOKEN_TO_SYMBOL = {v["token"]: k for k, v in ANGEL_TOKEN_MAP.items()}

# Angel One interval mapping
_INTERVAL_MAP = {
    "1min":  "ONE_MINUTE",
    "3min":  "THREE_MINUTE",
    "5min":  "FIVE_MINUTE",
    "10min": "TEN_MINUTE",
    "15min": "FIFTEEN_MINUTE",
    "30min": "THIRTY_MINUTE",
    "1hr":   "ONE_HOUR",
    "1day":  "ONE_DAY",
}


class AngelOneBroker(BaseBroker):
    """Angel One SmartAPI broker implementation.

    Provides free 0-latency live market data via WebSocket and
    full order execution capabilities via REST API.
    """

    def __init__(self):
        self.smart_api = None
        self._connected = False
        self._prices: Dict[str, Dict] = {}
        self._user_name: str = ""
        self._auth_token: str = ""
        self._feed_token: str = ""
        self._ws_thread: Optional[threading.Thread] = None
        self._ws_running = False

    # ── Properties ────────────────────────────────────────────

    @property
    def broker_name(self) -> str:
        return "Angel One SmartAPI"

    # ── Connection ────────────────────────────────────────────

    def connect(self) -> bool:
        if ANGEL_ONE_API_KEY in ("your_angel_api_key", "", None):
            logger.warning("Angel One API key not configured — skipping connection")
            return False

        if ANGEL_ONE_CLIENT_CODE in ("your_client_code", "", None):
            logger.warning("Angel One Client Code not configured — skipping connection")
            return False

        try:
            from SmartApi import SmartConnect
            import pyotp

            self.smart_api = SmartConnect(api_key=ANGEL_ONE_API_KEY)

            # Generate TOTP code for 2FA
            totp = ""
            if ANGEL_ONE_TOTP_KEY and ANGEL_ONE_TOTP_KEY != "your_totp_key":
                totp = pyotp.TOTP(ANGEL_ONE_TOTP_KEY).now()

            # Authenticate
            data = self.smart_api.generateSession(
                ANGEL_ONE_CLIENT_CODE,
                ANGEL_ONE_PASSWORD,
                totp,
            )

            if data.get("status") is False:
                logger.error(f"Angel One login failed: {data.get('message', 'Unknown error')}")
                return False

            self._auth_token = data["data"]["jwtToken"]
            self._feed_token = data["data"].get("feedToken", "")
            self._user_name = data["data"].get("name", ANGEL_ONE_CLIENT_CODE)

            profile = self.smart_api.getProfile(self._auth_token)
            self._connected = True
            logger.info(f"✅ Angel One connected: {self._user_name}")

            # Start live WebSocket feed in background
            self._start_websocket_feed()

            return True

        except Exception as e:
            logger.error(f"Angel One connection failed: {e}")
            self._connected = False
            return False

    def is_connected(self) -> bool:
        return self._connected

    def disconnect(self):
        self._ws_running = False
        self._connected = False
        self.smart_api = None
        logger.info("Angel One disconnected")

    # ── WebSocket live feed ───────────────────────────────────

    def _start_websocket_feed(self):
        """Start background thread for Angel One WebSocket streaming."""
        if self._ws_thread and self._ws_thread.is_alive():
            return

        self._ws_running = True
        self._ws_thread = threading.Thread(
            target=self._websocket_loop,
            daemon=True,
            name="AngelOneWS",
        )
        self._ws_thread.start()
        logger.info("Angel One WebSocket feed thread started")

    def _websocket_loop(self):
        """Background WebSocket connection loop with auto-reconnect."""
        while self._ws_running:
            try:
                self._run_websocket()
            except Exception as e:
                logger.error(f"Angel One WebSocket error: {e}")
            if self._ws_running:
                logger.info("Angel One WS: reconnecting in 5 seconds...")
                time.sleep(5)

    def _run_websocket(self):
        """Connect to Angel One SmartWebSocket and subscribe to ticks."""
        try:
            from SmartApi.smartWebSocketV2 import SmartWebSocketV2

            correlation_id = "tradequant_feed"
            action = 1   # Subscribe
            mode = 1     # LTP mode (use 2 for Quote, 3 for SnapQuote)

            # Build subscription token list
            nse_tokens = []
            bse_tokens = []
            nse_idx_tokens = []

            for sym, info in ANGEL_TOKEN_MAP.items():
                token = info["token"]
                exchange = info["exchange"]
                # Angel One exchange segment IDs:
                # NSE Cash = 1, NSE F&O = 2, BSE Cash = 3
                # Index tokens on NSE start with 99926xxx
                if exchange == "BSE":
                    bse_tokens.append(token)
                elif token.startswith("999"):
                    nse_idx_tokens.append(token)
                else:
                    nse_tokens.append(token)

            token_list = []
            if nse_tokens:
                token_list.append({
                    "exchangeType": 1,  # NSE Cash
                    "tokens": nse_tokens,
                })
            if nse_idx_tokens:
                token_list.append({
                    "exchangeType": 1,  # NSE (indices are also segment 1)
                    "tokens": nse_idx_tokens,
                })
            if bse_tokens:
                token_list.append({
                    "exchangeType": 3,  # BSE Cash
                    "tokens": bse_tokens,
                })

            sws = SmartWebSocketV2(
                self._auth_token,
                ANGEL_ONE_API_KEY,
                ANGEL_ONE_CLIENT_CODE,
                self._feed_token,
            )

            def on_data(wsapp, message):
                try:
                    if isinstance(message, dict):
                        token = str(message.get("token", ""))
                        sym = _TOKEN_TO_SYMBOL.get(token)
                        if sym and "last_traded_price" in message:
                            ltp = message["last_traded_price"] / 100.0
                            close = message.get("close_price", ltp * 100) / 100.0
                            change = round(ltp - close, 2)
                            self._prices[sym] = {
                                "price":  round(ltp, 2),
                                "change": change,
                                "pct":    round(change / close * 100, 2) if close else 0.0,
                                "high":   message.get("high_price", ltp * 100) / 100.0,
                                "low":    message.get("low_price", ltp * 100) / 100.0,
                                "volume": message.get("volume_trade_for_the_day", 0),
                                "source": "Angel One WS",
                            }
                except Exception as e:
                    logger.debug(f"WS tick parse error: {e}")

            def on_open(wsapp):
                logger.info("Angel One WebSocket opened — subscribing...")
                sws.subscribe(correlation_id, mode, token_list)

            def on_error(wsapp, error):
                logger.error(f"Angel One WS error: {error}")

            def on_close(wsapp):
                logger.info("Angel One WebSocket closed")

            sws.on_data = on_data
            sws.on_open = on_open
            sws.on_error = on_error
            sws.on_close = on_close

            sws.connect()

        except ImportError:
            logger.warning(
                "SmartApi WebSocket V2 not available — "
                "falling back to REST polling for live prices"
            )
            self._rest_polling_fallback()
        except Exception as e:
            logger.error(f"Angel One WebSocket setup error: {e}")
            self._rest_polling_fallback()

    def _rest_polling_fallback(self):
        """Fallback: poll Angel One REST API for LTP every 2 seconds."""
        logger.info("Angel One: using REST polling fallback for live prices")
        while self._ws_running and self._connected:
            try:
                for sym, info in ANGEL_TOKEN_MAP.items():
                    try:
                        ltp_data = self.smart_api.ltpData(
                            info["exchange"],
                            info["symbol"],
                            info["token"],
                        )
                        if ltp_data and ltp_data.get("data"):
                            d = ltp_data["data"]
                            ltp = float(d.get("ltp", 0))
                            close = float(d.get("close", ltp))
                            change = round(ltp - close, 2)
                            self._prices[sym] = {
                                "price":  round(ltp, 2),
                                "change": change,
                                "pct":    round(change / close * 100, 2) if close else 0.0,
                                "high":   float(d.get("high", ltp)),
                                "low":    float(d.get("low", ltp)),
                                "volume": int(d.get("volume", 0)),
                                "source": "Angel One REST",
                            }
                    except Exception:
                        pass
            except Exception as e:
                logger.error(f"Angel One REST poll error: {e}")
            time.sleep(2)

    # ── Live prices ───────────────────────────────────────────

    def get_live_prices(self, symbols: Optional[List[str]] = None) -> Dict[str, Dict]:
        """Return cached prices from WebSocket / REST polling."""
        if symbols is None:
            return dict(self._prices)
        return {s: self._prices[s] for s in symbols if s in self._prices}

    # ── Historical data ───────────────────────────────────────

    def get_historical_data(
        self,
        symbol:    str,
        interval:  str = "1day",
        from_date: Optional[str] = None,
        to_date:   Optional[str] = None,
        limit:     int = 500,
    ) -> Optional[pd.DataFrame]:
        """Fetch candle data from Angel One API, fallback to yfinance."""

        # Try Angel One candle API first
        if self._connected and self.smart_api and symbol in ANGEL_TOKEN_MAP:
            try:
                info = ANGEL_TOKEN_MAP[symbol]
                angel_interval = _INTERVAL_MAP.get(interval, "ONE_DAY")

                if to_date is None:
                    to_dt = datetime.now()
                else:
                    to_dt = datetime.strptime(to_date, "%Y-%m-%d")

                if from_date is None:
                    # Calculate reasonable from_date based on interval
                    period_days = {
                        "1min": 5, "3min": 5, "5min": 10, "10min": 15,
                        "15min": 30, "30min": 60, "1hr": 90, "1day": 730,
                    }
                    days_back = period_days.get(interval, 365)
                    from_dt = to_dt - timedelta(days=days_back)
                else:
                    from_dt = datetime.strptime(from_date, "%Y-%m-%d")

                params = {
                    "exchange":    info["exchange"],
                    "symboltoken": info["token"],
                    "interval":    angel_interval,
                    "fromdate":    from_dt.strftime("%Y-%m-%d %H:%M"),
                    "todate":      to_dt.strftime("%Y-%m-%d %H:%M"),
                }

                result = self.smart_api.getCandleData(params)

                if result and result.get("data"):
                    rows = result["data"]
                    df = pd.DataFrame(
                        rows,
                        columns=["timestamp", "open", "high", "low", "close", "volume"],
                    )
                    df["timestamp"] = pd.to_datetime(df["timestamp"])
                    df.dropna(subset=["close"], inplace=True)
                    if not df.empty:
                        logger.info(
                            f"Angel One candles: {symbol}/{interval} → {len(df)} rows"
                        )
                        return df.tail(limit).copy()

            except Exception as e:
                logger.warning(f"Angel One candle API error ({symbol}): {e}")

        # Fallback to yfinance
        return self._yfinance_fallback(symbol, interval, limit)

    def _yfinance_fallback(
        self, symbol: str, interval: str, limit: int
    ) -> Optional[pd.DataFrame]:
        """yfinance fallback for historical data."""
        try:
            import yfinance as yf
            from config.settings import TIMEFRAMES

            if symbol in FO_INDICES_NSE:
                yf_sym = FO_INDICES_NSE[symbol]
            elif symbol in EQUITY_STOCKS:
                yf_sym = EQUITY_STOCKS[symbol]["symbol"]
            else:
                yf_sym = f"{symbol}.NS"

            tf_info = TIMEFRAMES.get(interval, {"interval": "1d", "period": "2y"})
            df = yf.download(
                yf_sym,
                period=tf_info["period"],
                interval=tf_info["interval"],
                progress=False,
                auto_adjust=True,
            )
            if df is None or df.empty:
                return None

            df.reset_index(inplace=True)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]

            df.rename(columns={
                "Datetime": "timestamp", "Date": "timestamp",
                "Open": "open", "High": "high",
                "Low": "low", "Close": "close", "Volume": "volume",
            }, inplace=True)

            keep = ["timestamp", "open", "high", "low", "close", "volume"]
            df = df[[c for c in keep if c in df.columns]]
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df.dropna(subset=["close"], inplace=True)
            return df.tail(limit).copy()

        except Exception as e:
            logger.error(f"yfinance fallback error ({symbol}): {e}")
            return None

    # ── Order execution ───────────────────────────────────────

    def place_order(
        self,
        symbol:     str,
        trade_type: str,
        quantity:   int,
        order_type: str = "MARKET",
        price:      float = 0.0,
        product:    str = "MIS",
    ) -> Optional[str]:
        if not self._connected or not self.smart_api:
            logger.error("Cannot place order — Angel One not connected")
            return None

        if symbol not in ANGEL_TOKEN_MAP:
            logger.error(f"Unknown symbol for Angel One: {symbol}")
            return None

        try:
            info = ANGEL_TOKEN_MAP[symbol]

            # Map product type
            product_map = {
                "MIS":      "INTRADAY",
                "CNC":      "DELIVERY",
                "INTRADAY": "INTRADAY",
                "DELIVERY": "DELIVERY",
            }
            angel_product = product_map.get(product.upper(), "INTRADAY")

            # Map order type
            order_type_map = {
                "MARKET": "MARKET",
                "LIMIT":  "LIMIT",
                "SL":     "STOPLOSS_LIMIT",
                "SLM":    "STOPLOSS_MARKET",
            }
            angel_order_type = order_type_map.get(order_type.upper(), "MARKET")

            params = {
                "variety":          "NORMAL",
                "tradingsymbol":    info["symbol"],
                "symboltoken":      info["token"],
                "transactiontype":  trade_type.upper(),
                "exchange":         info["exchange"],
                "ordertype":        angel_order_type,
                "producttype":      angel_product,
                "duration":         "DAY",
                "quantity":         str(quantity),
            }

            if angel_order_type == "LIMIT" and price > 0:
                params["price"] = str(price)
            else:
                params["price"] = "0"

            result = self.smart_api.placeOrder(params)

            if result:
                logger.info(
                    f"✅ Angel One order placed: {trade_type} {quantity}x {symbol} "
                    f"| ID={result}"
                )
                return str(result)
            else:
                logger.error("Angel One order returned None")
                return None

        except Exception as e:
            logger.error(f"Angel One order error: {e}")
            return None

    # ── Portfolio / positions / funds ─────────────────────────

    def get_portfolio(self) -> List[Dict]:
        if not self._connected or not self.smart_api:
            return []
        try:
            result = self.smart_api.holding()
            if result and result.get("data"):
                return result["data"]
            return []
        except Exception as e:
            logger.error(f"Angel One holdings error: {e}")
            return []

    def get_positions(self) -> List[Dict]:
        if not self._connected or not self.smart_api:
            return []
        try:
            result = self.smart_api.position()
            if result and result.get("data"):
                return result["data"]
            return []
        except Exception as e:
            logger.error(f"Angel One positions error: {e}")
            return []

    def get_funds(self) -> Dict:
        if not self._connected or not self.smart_api:
            return {}
        try:
            result = self.smart_api.rmsLimit()
            if result and result.get("data"):
                d = result["data"]
                return {
                    "available": float(d.get("availablecash", 0)),
                    "used":      float(d.get("utiliseddebits", 0)),
                }
            return {}
        except Exception as e:
            logger.error(f"Angel One funds error: {e}")
            return {}

    # ── India VIX ─────────────────────────────────────────────

    def get_vix(self) -> float:
        """Get VIX from Angel One or fallback to yfinance."""
        if self._connected and self.smart_api:
            try:
                ltp = self.smart_api.ltpData("NSE", "India VIX", "99926004")
                if ltp and ltp.get("data"):
                    return float(ltp["data"].get("ltp", 14.0))
            except Exception:
                pass

        try:
            import yfinance as yf
            vix = yf.download("^INDIAVIX", period="1d", interval="1m", progress=False)
            if not vix.empty:
                close_col = vix.columns[vix.columns.get_level_values(0) == "Close"]
                if len(close_col) > 0:
                    return float(vix[close_col].iloc[-1].values[0])
                return float(vix["Close"].iloc[-1])
        except Exception:
            pass
        return 14.0
