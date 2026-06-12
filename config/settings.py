# ============================================================
# TRADEQUANT — PRODUCTION CONFIG
# World's No.1 AI Trading System
# ============================================================

from dataclasses import dataclass, field
from typing import List, Dict

# ─────────────────────────────────────────
# BROKER CREDENTIALS (fill after getting keys)
# ─────────────────────────────────────────
import os
from dotenv import load_dotenv
# Load the .env from the project root (which is one folder up from this config folder)
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

ZERODHA_API_KEY    = os.getenv("ZERODHA_API_KEY", "your_api_key_here")
ZERODHA_API_SECRET = os.getenv("ZERODHA_API_SECRET", "your_api_secret_here")
ZERODHA_USER_ID    = os.getenv("ZERODHA_USER_ID", "your_user_id_here")
ZERODHA_PASSWORD   = os.getenv("ZERODHA_PASSWORD", "your_password_here")
ZERODHA_TOTP_KEY   = os.getenv("ZERODHA_TOTP_KEY", "your_totp_secret_here")  # For auto-login

# ─────────────────────────────────────────
# ANGEL ONE SMARTAPI CREDENTIALS
# ─────────────────────────────────────────
ANGEL_ONE_API_KEY     = os.getenv("ANGEL_ONE_API_KEY",     "your_angel_api_key")
ANGEL_ONE_CLIENT_CODE = os.getenv("ANGEL_ONE_CLIENT_CODE", "your_client_code")
ANGEL_ONE_PASSWORD    = os.getenv("ANGEL_ONE_PASSWORD",    "your_angel_password")
ANGEL_ONE_TOTP_KEY    = os.getenv("ANGEL_ONE_TOTP_KEY",    "your_totp_key")

# ─────────────────────────────────────────
# ACTIVE BROKER FOR EXECUTION
# "angel" = Angel One (default, free)
# "zerodha" = Zerodha Kite (₹20/order)
# ─────────────────────────────────────────
ACTIVE_BROKER = os.getenv("ACTIVE_BROKER", "angel")

# ─────────────────────────────────────────
# TELEGRAM ALERTS
# ─────────────────────────────────────────
TELEGRAM_BOT_TOKEN = "your_telegram_bot_token"
TELEGRAM_CHAT_ID   = "your_chat_id"

# ─────────────────────────────────────────
# ALL F&O INDICES — COMPLETE LIST
# ─────────────────────────────────────────
FO_INDICES = [
    "NIFTY",       # Weekly expiry Thursday
    "BANKNIFTY",   # Weekly expiry Wednesday
    "FINNIFTY",    # Weekly expiry Tuesday
    "MIDCPNIFTY",  # Weekly expiry Monday
    "SENSEX",      # Weekly expiry Friday (BSE)
]

# NSE symbols for data download
FO_INDICES_NSE = {
    "NIFTY":      "^NSEI",
    "BANKNIFTY":  "^NSEBANK",
    "FINNIFTY":   "NIFTY_FIN_SERVICE.NS",
    "MIDCPNIFTY": "^NSEMDCP50",
    "SENSEX":     "^BSESN",
}

# ─────────────────────────────────────────
# MAJOR EQUITY STOCKS — F&O ELIGIBLE + HIGH VOLUME
# ─────────────────────────────────────────
EQUITY_STOCKS = {
    # LARGE CAP — NIFTY 50 Core
    "RELIANCE":   {"sector": "Energy",        "lot": 250,  "symbol": "RELIANCE.NS"},
    "TCS":        {"sector": "IT",            "lot": 175,  "symbol": "TCS.NS"},
    "HDFCBANK":   {"sector": "Banking",       "lot": 550,  "symbol": "HDFCBANK.NS"},
    "INFY":       {"sector": "IT",            "lot": 300,  "symbol": "INFY.NS"},
    "ICICIBANK":  {"sector": "Banking",       "lot": 700,  "symbol": "ICICIBANK.NS"},
    "KOTAKBANK":  {"sector": "Banking",       "lot": 400,  "symbol": "KOTAKBANK.NS"},
    "SBIN":       {"sector": "Banking",       "lot": 1500, "symbol": "SBIN.NS"},
    "HINDUNILVR": {"sector": "FMCG",         "lot": 300,  "symbol": "HINDUNILVR.NS"},
    "ITC":        {"sector": "FMCG",         "lot": 1600, "symbol": "ITC.NS"},
    "BHARTIARTL": {"sector": "Telecom",       "lot": 950,  "symbol": "BHARTIARTL.NS"},
    "WIPRO":      {"sector": "IT",            "lot": 1500, "symbol": "WIPRO.NS"},
    "AXISBANK":   {"sector": "Banking",       "lot": 625,  "symbol": "AXISBANK.NS"},
    "LT":         {"sector": "Infrastructure","lot": 150,  "symbol": "LT.NS"},
    "HCLTECH":    {"sector": "IT",            "lot": 700,  "symbol": "HCLTECH.NS"},
    "BAJFINANCE": {"sector": "Finance",       "lot": 125,  "symbol": "BAJFINANCE.NS"},
    "MARUTI":     {"sector": "Auto",          "lot": 100,  "symbol": "MARUTI.NS"},
    "SUNPHARMA":  {"sector": "Pharma",        "lot": 700,  "symbol": "SUNPHARMA.NS"},
    "TITAN":      {"sector": "Consumer",      "lot": 375,  "symbol": "TITAN.NS"},
    "ULTRACEMCO": {"sector": "Cement",        "lot": 100,  "symbol": "ULTRACEMCO.NS"},
    "TECHM":      {"sector": "IT",            "lot": 600,  "symbol": "TECHM.NS"},
    # HIGH VOLATILITY — BEST FOR F&O
    "ADANIENT":   {"sector": "Conglomerate",  "lot": 625,  "symbol": "ADANIENT.NS"},
    "ADANIPORTS": {"sector": "Infrastructure","lot": 1150, "symbol": "ADANIPORTS.NS"},
    # "TATAMOTORS": removed — yfinance reports as delisted
    "TATASTEEL":  {"sector": "Metals",        "lot": 5500, "symbol": "TATASTEEL.NS"},
    "JSWSTEEL":   {"sector": "Metals",        "lot": 1350, "symbol": "JSWSTEEL.NS"},
    "INDUSINDBK": {"sector": "Banking",       "lot": 500,  "symbol": "INDUSINDBK.NS"},
    "M&M":        {"sector": "Auto",          "lot": 700,  "symbol": "M&M.NS"},
    "POWERGRID":  {"sector": "Power",         "lot": 2700, "symbol": "POWERGRID.NS"},
    "NTPC":       {"sector": "Power",         "lot": 2700, "symbol": "NTPC.NS"},
    "ONGC":       {"sector": "Energy",        "lot": 1925, "symbol": "ONGC.NS"},
}

# ─────────────────────────────────────────
# TIMEFRAMES — INTRADAY TO SWING
# ─────────────────────────────────────────
TIMEFRAMES = {
    # Intraday timeframes
    "1min":   {"interval": "1m",  "period": "5d",   "candles": 390, "type": "intraday"},
    "3min":   {"interval": "3m",  "period": "5d",   "candles": 130, "type": "intraday"},
    "5min":   {"interval": "5m",  "period": "5d",   "candles": 78,  "type": "intraday"},
    "10min":  {"interval": "10m", "period": "5d",   "candles": 39,  "type": "intraday"},
    "15min":  {"interval": "15m", "period": "30d",  "candles": 26,  "type": "intraday"},
    "30min":  {"interval": "30m", "period": "60d",  "candles": 13,  "type": "intraday"},
    "1hr":    {"interval": "1h",  "period": "90d",  "candles": 7,   "type": "intraday"},
    "2hr":    {"interval": "2h",  "period": "180d", "candles": 4,   "type": "intraday"},
    "4hr":    {"interval": "4h",  "period": "180d", "candles": 2,   "type": "swing"},
    # Swing timeframes
    "1day":   {"interval": "1d",  "period": "2y",   "candles": 1,   "type": "swing"},
    "1week":  {"interval": "1wk", "period": "5y",   "candles": 1,   "type": "swing"},
}

# ─────────────────────────────────────────
# TRADING MODE
# ─────────────────────────────────────────
TRADING_MODE = "PAPER"  # "PAPER" or "LIVE" — change to LIVE only after 60 days paper trading

# ─────────────────────────────────────────
# RISK MANAGEMENT — NON-NEGOTIABLE
# ─────────────────────────────────────────
RISK = {
    "capital":              500000,   # Starting capital ₹5,00,000
    "max_risk_per_trade":   0.015,    # 1.5% max risk per trade
    "max_daily_loss":       0.03,     # 3% daily circuit breaker
    "max_open_positions":   5,        # Max simultaneous positions
    "min_confidence":       65,       # Minimum signal confidence to trade
    "min_rr_ratio":         2.0,      # Minimum risk:reward ratio
    "kelly_fraction":       0.25,     # Quarter Kelly position sizing
    "max_correlated":       3,        # Max positions in same direction
    "atr_sl_multiplier":    1.5,      # Stop loss = ATR × 1.5
    "atr_target_multiplier":3.5,      # Target = ATR × 3.5
    "no_trade_last_mins":   15,       # No new trades 15 min before close
    "no_trade_first_mins":  15,       # No new trades first 15 min after open
}

# ─────────────────────────────────────────
# MODEL WEIGHTS IN ENSEMBLE
# ─────────────────────────────────────────
MODEL_WEIGHTS = {
    "xgboost":   0.30,
    "lightgbm":  0.25,
    "catboost":  0.20,
    "lstm":      0.15,
    "sentiment": 0.10,
}

# ─────────────────────────────────────────
# INDICATOR WEIGHTS IN SIGNAL MATRIX
# ─────────────────────────────────────────
INDICATOR_WEIGHTS = {
    "moving_average":     0.25,
    "rsi":                0.20,
    "macd":               0.20,
    "bollinger":          0.15,
    "volume":             0.10,
    "support_resistance": 0.10,
}

# ─────────────────────────────────────────
# DATABASE
# ─────────────────────────────────────────
DATABASE_URL = "sqlite:///tradequant.db"  # Switch to PostgreSQL in production
REDIS_URL    = "redis://localhost:6379"

# ─────────────────────────────────────────
# API SERVER
# ─────────────────────────────────────────
API_HOST = "0.0.0.0"
API_PORT = 8000
CORS_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"]

# ─────────────────────────────────────────
# PATHS
# ─────────────────────────────────────────
import os
BASE_DIR     = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR     = os.path.join(BASE_DIR, "data")
MODELS_DIR   = os.path.join(BASE_DIR, "models", "saved")
LOGS_DIR     = os.path.join(BASE_DIR, "logs")
