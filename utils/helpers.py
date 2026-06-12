# ============================================================
# TRADEQUANT — UTILITY HELPERS
# ============================================================
import os, sys, json, logging
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

def format_inr(amount: float) -> str:
    """Format number in Indian number system: ₹1,23,456.78"""
    if abs(amount) >= 1e7:
        return f"₹{amount/1e7:.2f}Cr"
    elif abs(amount) >= 1e5:
        return f"₹{amount/1e5:.2f}L"
    else:
        s = f"{abs(amount):,.2f}"
        parts = s.split('.')
        integer = parts[0].replace(',', '')
        if len(integer) > 3:
            last3 = integer[-3:]
            rest  = integer[:-3]
            groups = []
            while len(rest) > 2:
                groups.insert(0, rest[-2:])
                rest = rest[:-2]
            if rest:
                groups.insert(0, rest)
            integer = ','.join(groups) + ',' + last3
        result = f"₹{'-' if amount < 0 else ''}{integer}.{parts[1]}"
        return result

def is_market_open() -> bool:
    now = datetime.now()
    if now.weekday() >= 5:  # Saturday or Sunday
        return False
    market_open  = now.replace(hour=9,  minute=15, second=0, microsecond=0)
    market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)
    return market_open <= now <= market_close

def get_next_expiry(index: str = 'NIFTY') -> date:
    """Returns next weekly expiry date for the given index"""
    expiry_days = {
        'NIFTY':      3,   # Thursday
        'BANKNIFTY':  2,   # Wednesday
        'FINNIFTY':   1,   # Tuesday
        'MIDCPNIFTY': 0,   # Monday
    }
    target_weekday = expiry_days.get(index.upper(), 3)
    today = date.today()
    days_ahead = target_weekday - today.weekday()
    if days_ahead <= 0:
        days_ahead += 7
    return today + timedelta(days=days_ahead)

def days_to_expiry(index: str = 'NIFTY') -> int:
    expiry = get_next_expiry(index)
    return (expiry - date.today()).days

def calculate_sharpe(returns: List[float], risk_free: float = 0.065) -> float:
    if len(returns) < 2:
        return 0.0
    arr = np.array(returns)
    excess = arr - risk_free / 252
    if np.std(excess) == 0:
        return 0.0
    return float(np.mean(excess) / np.std(excess) * np.sqrt(252))

def calculate_max_drawdown(equity_curve: List[float]) -> float:
    if len(equity_curve) < 2:
        return 0.0
    arr  = np.array(equity_curve)
    peak = np.maximum.accumulate(arr)
    dd   = (peak - arr) / peak
    return float(np.max(dd)) * 100

def calculate_profit_factor(pnls: List[float]) -> float:
    wins   = sum(p for p in pnls if p > 0)
    losses = abs(sum(p for p in pnls if p < 0))
    return wins / losses if losses > 0 else 999.0

def get_market_breadth(symbols: List[str], data_fn) -> Dict:
    advancing = declining = unchanged = 0
    for sym in symbols:
        try:
            df = data_fn(sym, '1day', limit=2)
            if df is not None and len(df) >= 2:
                change = df['close'].iloc[-1] - df['close'].iloc[-2]
                if change > 0:    advancing += 1
                elif change < 0:  declining  += 1
                else:             unchanged  += 1
        except Exception:
            pass
    total = advancing + declining + unchanged
    return {
        'advancing':  advancing,
        'declining':  declining,
        'unchanged':  unchanged,
        'adv_ratio':  round(advancing / total * 100, 1) if total > 0 else 50,
        'dec_ratio':  round(declining / total * 100, 1) if total > 0 else 50,
        'breadth':    'BULLISH' if advancing > declining * 1.5 else
                      ('BEARISH' if declining > advancing * 1.5 else 'NEUTRAL'),
    }

def round_to_tick(price: float, tick_size: float = 0.05) -> float:
    return round(round(price / tick_size) * tick_size, 2)

def get_atm_strike(spot: float, step: int = 50) -> int:
    return int(round(spot / step) * step)

def get_option_strikes(spot: float, step: int = 50, count: int = 5) -> List[int]:
    atm = get_atm_strike(spot, step)
    return [atm + i * step for i in range(-count, count + 1)]
