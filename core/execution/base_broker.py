# ============================================================
# TRADEQUANT — BASE BROKER INTERFACE
# All brokers must implement these methods.
# This enables seamless switching between Zerodha, Angel One,
# and any future broker without changing application logic.
# ============================================================

from abc import ABC, abstractmethod
from typing import Dict, List, Optional
import pandas as pd


class BaseBroker(ABC):
    """Abstract base class for all broker integrations.

    Every broker connector (Zerodha Kite, Angel One SmartAPI,
    Upstox, Fyers, etc.) must implement this interface so the
    BrokerManager can delegate calls uniformly.
    """

    @abstractmethod
    def connect(self) -> bool:
        """Connect / authenticate with the broker API.

        Returns:
            True if authentication succeeds, False otherwise.
        """
        pass

    @abstractmethod
    def get_live_prices(self, symbols: Optional[List[str]] = None) -> Dict[str, Dict]:
        """Fetch live LTP / quote data for the given symbols.

        Args:
            symbols: Optional list of internal symbol names
                     (e.g. ["RELIANCE", "TCS", "NIFTY"]).
                     If None, return prices for all subscribed symbols.

        Returns:
            Dict mapping symbol -> {price, change, pct, high, low, volume, source}.
        """
        pass

    @abstractmethod
    def get_historical_data(
        self,
        symbol:    str,
        interval:  str,
        from_date: Optional[str] = None,
        to_date:   Optional[str] = None,
        limit:     int = 500,
    ) -> Optional[pd.DataFrame]:
        """Fetch OHLCV historical candle data.

        Args:
            symbol:    Internal symbol name (e.g. "RELIANCE").
            interval:  Timeframe string — "1min", "5min", "15min",
                       "1hr", "1day", etc.
            from_date: Start date string (yyyy-mm-dd). Optional.
            to_date:   End date string (yyyy-mm-dd). Optional.
            limit:     Maximum number of candles to return.

        Returns:
            DataFrame with columns [timestamp, open, high, low, close, volume]
            or None on failure.
        """
        pass

    @abstractmethod
    def place_order(
        self,
        symbol:     str,
        trade_type: str,       # "BUY" or "SELL"
        quantity:   int,
        order_type: str = "MARKET",   # "MARKET" or "LIMIT"
        price:      float = 0.0,
        product:    str = "MIS",      # "MIS" (intraday) or "CNC" (delivery)
    ) -> Optional[str]:
        """Place an order with the broker.

        Returns:
            Order ID string if successful, None otherwise.
        """
        pass

    @abstractmethod
    def get_portfolio(self) -> List[Dict]:
        """Return current holdings / delivery positions."""
        pass

    @abstractmethod
    def get_positions(self) -> List[Dict]:
        """Return open intraday positions."""
        pass

    @abstractmethod
    def get_funds(self) -> Dict:
        """Return available funds and margin utilisation."""
        pass

    @abstractmethod
    def is_connected(self) -> bool:
        """Return True if broker session is active and authenticated."""
        pass

    @abstractmethod
    def get_vix(self) -> float:
        """Return current India VIX value."""
        pass

    @property
    @abstractmethod
    def broker_name(self) -> str:
        """Human-readable broker name (e.g. 'Zerodha Kite')."""
        pass

    # ── Optional overridable helpers ──────────────────────────

    def get_login_url(self) -> str:
        """Return OAuth / redirect login URL if applicable."""
        return ""

    def complete_login(self, request_token: str) -> bool:
        """Complete OAuth login flow with a request token."""
        return False

    def disconnect(self):
        """Gracefully disconnect from broker."""
        pass
