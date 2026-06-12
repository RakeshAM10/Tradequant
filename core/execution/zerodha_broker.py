# ============================================================
# TRADEQUANT — ZERODHA KITE BROKER
# Implements BaseBroker for Zerodha Kite Connect API.
# Used primarily for order execution (and optionally data).
# ============================================================

import os
import sys
import logging
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from config.settings import (
    ZERODHA_API_KEY, ZERODHA_API_SECRET,
    BASE_DIR, EQUITY_STOCKS, FO_INDICES_NSE, TIMEFRAMES,
)
from core.execution.base_broker import BaseBroker

logger = logging.getLogger(__name__)


class ZerodhaBroker(BaseBroker):
    """Zerodha Kite Connect broker implementation.

    Handles authentication via saved access tokens, live quote
    retrieval, order placement, and portfolio / position queries.
    Falls back to yfinance for historical data when Kite
    historical data API is not available.
    """

    def __init__(self):
        self.kite = None
        self._connected = False
        self._prices: Dict[str, Dict] = {}
        self._user_name: str = ""

    # ── Properties ────────────────────────────────────────────

    @property
    def broker_name(self) -> str:
        return "Zerodha Kite"

    # ── Connection ────────────────────────────────────────────

    def connect(self) -> bool:
        if ZERODHA_API_KEY in ("your_api_key_here", "", None):
            logger.warning("Zerodha API key not configured — skipping connection")
            return False
        try:
            from kiteconnect import KiteConnect
            self.kite = KiteConnect(api_key=ZERODHA_API_KEY)

            token_file = os.path.join(BASE_DIR, ".access_token")
            if not os.path.exists(token_file):
                logger.warning(
                    "No Zerodha access token found. "
                    "Complete login from the Settings page first."
                )
                return False

            with open(token_file, "r") as f:
                access_token = f.read().strip()

            self.kite.set_access_token(access_token)
            profile = self.kite.profile()
            self._connected = True
            self._user_name = profile.get("user_name", "")
            logger.info(f"✅ Zerodha connected: {self._user_name}")
            return True

        except Exception as e:
            logger.error(f"Zerodha connection failed: {e}")
            self._connected = False
            return False

    def is_connected(self) -> bool:
        return self._connected

    def disconnect(self):
        self._connected = False
        self.kite = None
        logger.info("Zerodha disconnected")

    # ── Login helpers ─────────────────────────────────────────

    def get_login_url(self) -> str:
        if self.kite:
            return self.kite.login_url()
        try:
            from kiteconnect import KiteConnect
            kite = KiteConnect(api_key=ZERODHA_API_KEY)
            return kite.login_url()
        except Exception:
            return ""

    def complete_login(self, request_token: str) -> bool:
        try:
            if self.kite is None:
                from kiteconnect import KiteConnect
                self.kite = KiteConnect(api_key=ZERODHA_API_KEY)

            data = self.kite.generate_session(
                request_token, api_secret=ZERODHA_API_SECRET
            )
            access_token = data["access_token"]
            self.kite.set_access_token(access_token)

            token_file = os.path.join(BASE_DIR, ".access_token")
            with open(token_file, "w") as f:
                f.write(access_token)

            self._connected = True
            logger.info("✅ Zerodha login completed and token saved")
            return True

        except Exception as e:
            logger.error(f"Zerodha login completion error: {e}")
            return False

    # ── Live prices ───────────────────────────────────────────

    def get_live_prices(self, symbols: Optional[List[str]] = None) -> Dict[str, Dict]:
        if not self._connected or not self.kite:
            return self._prices

        if symbols is None:
            symbols = list(EQUITY_STOCKS.keys())[:20] + list(FO_INDICES_NSE.keys())

        try:
            # Build instrument strings — only equity stocks via NSE
            equity_syms = [s for s in symbols if s in EQUITY_STOCKS]
            instruments = [f"NSE:{s}" for s in equity_syms]

            # Add indices
            idx_map = {
                "NIFTY": "NSE:NIFTY 50",
                "BANKNIFTY": "NSE:NIFTY BANK",
            }
            for idx_name in symbols:
                if idx_name in idx_map:
                    instruments.append(idx_map[idx_name])

            if not instruments:
                return self._prices

            quotes = self.kite.quote(instruments)

            for key, val in quotes.items():
                # Parse symbol from "NSE:RELIANCE" or "NSE:NIFTY 50"
                raw = key.split(":")[1]
                sym = raw.replace(" ", "")
                sym = sym.replace("NIFTY50", "NIFTY").replace("NIFTYBANK", "BANKNIFTY")

                price = float(val["last_price"])
                prev = float(val.get("ohlc", {}).get("close", price))
                change = round(price - prev, 2)

                self._prices[sym] = {
                    "price":  price,
                    "change": change,
                    "pct":    round(change / prev * 100, 2) if prev else 0.0,
                    "high":   float(val["ohlc"]["high"]),
                    "low":    float(val["ohlc"]["low"]),
                    "volume": int(val.get("volume", 0)),
                    "source": "Zerodha Kite",
                }

        except Exception as e:
            logger.error(f"Zerodha quote error: {e}")

        return self._prices

    # ── Historical data (via yfinance fallback) ───────────────

    def get_historical_data(
        self,
        symbol:    str,
        interval:  str = "1day",
        from_date: Optional[str] = None,
        to_date:   Optional[str] = None,
        limit:     int = 500,
    ) -> Optional[pd.DataFrame]:
        try:
            import yfinance as yf

            # Map symbol to yfinance ticker
            if symbol in FO_INDICES_NSE:
                yf_sym = FO_INDICES_NSE[symbol]
            elif symbol in EQUITY_STOCKS:
                yf_sym = EQUITY_STOCKS[symbol]["symbol"]
            else:
                yf_sym = f"{symbol}.NS"

            tf_info = TIMEFRAMES.get(interval)
            if tf_info:
                yf_interval = tf_info["interval"]
                period = tf_info["period"]
            else:
                yf_interval = "1d"
                period = "2y"

            df = yf.download(
                yf_sym,
                period=period,
                interval=yf_interval,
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
            logger.error(f"Zerodha historical data error ({symbol}/{interval}): {e}")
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
        if not self._connected or not self.kite:
            logger.error("Cannot place order — Zerodha not connected")
            return None
        try:
            from kiteconnect import KiteConnect

            txn = (
                KiteConnect.TRANSACTION_TYPE_BUY
                if trade_type.upper() == "BUY"
                else KiteConnect.TRANSACTION_TYPE_SELL
            )
            prod = (
                KiteConnect.PRODUCT_MIS
                if product.upper() == "MIS"
                else KiteConnect.PRODUCT_CNC
            )
            otype = (
                KiteConnect.ORDER_TYPE_MARKET
                if order_type.upper() == "MARKET"
                else KiteConnect.ORDER_TYPE_LIMIT
            )

            kwargs = dict(
                variety=KiteConnect.VARIETY_REGULAR,
                exchange=KiteConnect.EXCHANGE_NSE,
                tradingsymbol=symbol,
                transaction_type=txn,
                quantity=quantity,
                product=prod,
                order_type=otype,
            )
            if order_type.upper() == "LIMIT" and price > 0:
                kwargs["price"] = price

            order_id = self.kite.place_order(**kwargs)
            logger.info(
                f"✅ Zerodha order placed: {trade_type} {quantity}x {symbol} | "
                f"ID={order_id}"
            )
            return str(order_id)

        except Exception as e:
            logger.error(f"Zerodha order placement error: {e}")
            return None

    # ── Portfolio / positions / funds ─────────────────────────

    def get_portfolio(self) -> List[Dict]:
        if not self._connected or not self.kite:
            return []
        try:
            return self.kite.holdings()
        except Exception as e:
            logger.error(f"Zerodha holdings error: {e}")
            return []

    def get_positions(self) -> List[Dict]:
        if not self._connected or not self.kite:
            return []
        try:
            return self.kite.positions().get("net", [])
        except Exception as e:
            logger.error(f"Zerodha positions error: {e}")
            return []

    def get_funds(self) -> Dict:
        if not self._connected or not self.kite:
            return {}
        try:
            margins = self.kite.margins()
            eq = margins.get("equity", {})
            return {
                "available": eq.get("available", {}).get("live_balance", 0),
                "used":      eq.get("utilised", {}).get("debits", 0),
            }
        except Exception as e:
            logger.error(f"Zerodha margins error: {e}")
            return {}

    # ── India VIX ─────────────────────────────────────────────

    def get_vix(self) -> float:
        try:
            import yfinance as yf
            vix = yf.download(
                "^INDIAVIX", period="1d", interval="1m", progress=False
            )
            if not vix.empty:
                close_col = vix.columns[
                    vix.columns.get_level_values(0) == "Close"
                ]
                if len(close_col) > 0:
                    return float(vix[close_col].iloc[-1].values[0])
                return float(vix["Close"].iloc[-1])
        except Exception:
            pass
        return 14.0
