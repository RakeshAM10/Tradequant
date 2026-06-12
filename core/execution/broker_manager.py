# ============================================================
# TRADEQUANT — BROKER MANAGER
# Orchestrates split data / execution architecture:
#   • Data Feed   → Angel One (0-latency WebSocket)
#   • Execution   → User's choice (Zerodha or Angel One)
# ============================================================

import logging
from typing import Dict, List, Optional
import pandas as pd

from core.execution.base_broker import BaseBroker
from core.execution.angel_broker import AngelOneBroker
from core.execution.zerodha_broker import ZerodhaBroker

logger = logging.getLogger(__name__)


class BrokerManager:
    """Manages dual-broker architecture: separate data & execution feeds.

    Architecture:
    ┌─────────────────────────────────────────┐
    │           BrokerManager                 │
    │                                         │
    │   data_broker  → Angel One (always)     │
    │   exec_broker  → User's choice          │
    │                  (Zerodha / Angel One)   │
    └─────────────────────────────────────────┘

    All price/data calls go through data_broker.
    All order/portfolio/position calls go through exec_broker.
    """

    def __init__(self):
        self.angel_broker  = AngelOneBroker()
        self.zerodha_broker = ZerodhaBroker()

        # data_broker is always Angel One for 0-latency streaming
        self.data_broker: BaseBroker = self.angel_broker

        # exec_broker defaults to Angel One but can be switched
        self.exec_broker: BaseBroker = self.angel_broker

        # Track which broker is selected for execution
        self._active_exec = "angel"   # "angel" or "zerodha"

    # ── Initialization ────────────────────────────────────────

    def initialize(self) -> Dict[str, bool]:
        """Connect both brokers. Returns connection status for each."""
        results = {}

        # Always connect Angel One (primary data feed)
        try:
            results["angel"] = self.angel_broker.connect()
            if results["angel"]:
                logger.info("✅ Angel One data feed connected (primary)")
            else:
                logger.warning("⚠️ Angel One data feed not connected — will use Zerodha fallback")
        except Exception as e:
            logger.error(f"Angel One init error: {e}")
            results["angel"] = False

        # Connect Zerodha (execution + fallback data)
        try:
            results["zerodha"] = self.zerodha_broker.connect()
            if results["zerodha"]:
                logger.info("✅ Zerodha execution broker connected")
        except Exception as e:
            logger.error(f"Zerodha init error: {e}")
            results["zerodha"] = False

        # If Angel One failed, fall back to Zerodha for data too
        if not results["angel"] and results["zerodha"]:
            self.data_broker = self.zerodha_broker
            logger.info("📡 Data feed fallback → Zerodha REST")

        # Set exec broker based on saved preference
        if self._active_exec == "zerodha" and results["zerodha"]:
            self.exec_broker = self.zerodha_broker
        elif results["angel"]:
            self.exec_broker = self.angel_broker
        elif results["zerodha"]:
            self.exec_broker = self.zerodha_broker
            self._active_exec = "zerodha"

        logger.info(
            f"BrokerManager ready | Data: {self.data_broker.broker_name} | "
            f"Execution: {self.exec_broker.broker_name}"
        )
        return results

    # ── Broker switching ──────────────────────────────────────

    def switch_execution_broker(self, broker_name: str) -> bool:
        """Switch the execution broker. Data always stays on Angel One."""
        broker_name = broker_name.lower().strip()

        if broker_name in ("angel", "angelone", "angel_one", "smartapi"):
            if self.angel_broker.is_connected():
                self.exec_broker = self.angel_broker
                self._active_exec = "angel"
                logger.info("🔄 Execution broker switched to Angel One")
                return True
            else:
                logger.warning("Cannot switch to Angel One — not connected")
                return False

        elif broker_name in ("zerodha", "kite"):
            if self.zerodha_broker.is_connected():
                self.exec_broker = self.zerodha_broker
                self._active_exec = "zerodha"
                logger.info("🔄 Execution broker switched to Zerodha Kite")
                return True
            else:
                logger.warning("Cannot switch to Zerodha — not connected")
                return False
        else:
            logger.error(f"Unknown broker: {broker_name}")
            return False

    def get_status(self) -> Dict:
        """Return current broker connection status."""
        return {
            "data_broker":      self.data_broker.broker_name,
            "data_connected":   self.data_broker.is_connected(),
            "exec_broker":      self.exec_broker.broker_name,
            "exec_connected":   self.exec_broker.is_connected(),
            "active_exec":      self._active_exec,
            "available": {
                "angel": {
                    "name":      self.angel_broker.broker_name,
                    "connected": self.angel_broker.is_connected(),
                    "type":      "WebSocket",
                },
                "zerodha": {
                    "name":      self.zerodha_broker.broker_name,
                    "connected": self.zerodha_broker.is_connected(),
                    "type":      "REST",
                },
            },
        }

    # ── DATA operations (→ data_broker) ───────────────────────

    def get_live_prices(self, symbols=None) -> Dict[str, Dict]:
        """Get live prices from the data broker (Angel One by default)."""
        try:
            prices = self.data_broker.get_live_prices(symbols)
            if prices:
                return prices
        except Exception as e:
            logger.error(f"Data broker price error: {e}")

        # Fallback: try the other broker
        if self.data_broker is not self.zerodha_broker:
            try:
                return self.zerodha_broker.get_live_prices(symbols)
            except Exception:
                pass

        return {}

    def get_historical_data(
        self,
        symbol:    str,
        interval:  str = "1day",
        from_date: Optional[str] = None,
        to_date:   Optional[str] = None,
        limit:     int = 500,
    ) -> Optional[pd.DataFrame]:
        """Get historical OHLCV data from data broker with fallback."""
        try:
            df = self.data_broker.get_historical_data(
                symbol, interval, from_date, to_date, limit
            )
            if df is not None and not df.empty:
                return df
        except Exception as e:
            logger.error(f"Data broker historical error: {e}")

        # Fallback
        if self.data_broker is not self.zerodha_broker:
            try:
                return self.zerodha_broker.get_historical_data(
                    symbol, interval, from_date, to_date, limit
                )
            except Exception:
                pass

        return None

    def get_vix(self) -> float:
        """Get India VIX from data broker."""
        try:
            return self.data_broker.get_vix()
        except Exception:
            return 14.0

    # ── EXECUTION operations (→ exec_broker) ──────────────────

    def place_order(
        self,
        symbol:     str,
        trade_type: str,
        quantity:   int,
        order_type: str = "MARKET",
        price:      float = 0.0,
        product:    str = "MIS",
    ) -> Optional[str]:
        """Place order via the execution broker."""
        logger.info(
            f"📤 Order via {self.exec_broker.broker_name}: "
            f"{trade_type} {quantity}x {symbol}"
        )
        return self.exec_broker.place_order(
            symbol, trade_type, quantity, order_type, price, product
        )

    def get_portfolio(self) -> List[Dict]:
        """Get holdings from execution broker."""
        return self.exec_broker.get_portfolio()

    def get_positions(self) -> List[Dict]:
        """Get positions from execution broker."""
        return self.exec_broker.get_positions()

    def get_funds(self) -> Dict:
        """Get available funds from execution broker."""
        return self.exec_broker.get_funds()

    # ── Convenience ───────────────────────────────────────────

    def get_login_url(self) -> str:
        """Get Zerodha login URL (Angel uses auto-TOTP)."""
        return self.zerodha_broker.get_login_url()

    def complete_zerodha_login(self, request_token: str) -> bool:
        """Complete Zerodha OAuth flow."""
        return self.zerodha_broker.complete_login(request_token)

    @property
    def is_any_connected(self) -> bool:
        """True if at least one broker is connected."""
        return (
            self.angel_broker.is_connected()
            or self.zerodha_broker.is_connected()
        )

    def disconnect_all(self):
        """Disconnect both brokers gracefully."""
        self.angel_broker.disconnect()
        self.zerodha_broker.disconnect()
        logger.info("All brokers disconnected")
