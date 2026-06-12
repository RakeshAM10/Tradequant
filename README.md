<div align="center">

# 📈 TradeQuant

### AI-Powered Indian Stock Market Trading Platform

*Real-time NSE/BSE data · ML signal engine · F&O analytics · Paper & Live trading*

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=flat&logo=react&logoColor=black)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=flat&logo=typescript&logoColor=white)](https://typescriptlang.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## 🌟 Overview

TradeQuant is a professional-grade, full-stack algorithmic trading platform built specifically for the Indian stock market (NSE/BSE). It combines real-time data streaming, ensemble machine learning models, options analytics, and a risk engine — all accessible through a sleek React dashboard.

> **Default mode is PAPER trading** — no real money at risk until you explicitly switch to LIVE mode.

---

## ✨ Features

| Feature | Description |
|---|---|
| 📡 **Real-time Prices** | WebSocket streaming via Angel One API (250ms refresh) |
| 🤖 **AI Signal Engine** | XGBoost + CatBoost + LightGBM + RF ensemble, multi-timeframe |
| 📊 **Live Charts** | Candlestick + volume charts (Lightweight-Charts) for all timeframes |
| 🎯 **F&O Analytics** | Option chain, PCR, Max Pain, Delta/Gamma/Theta/Vega Greeks |
| 🛡️ **Risk Engine** | Position sizing, circuit breaker, VaR, max drawdown limits |
| 📱 **Telegram Alerts** | Auto-alerts on high-confidence BUY/SELL signals |
| 💼 **Dual Broker** | Angel One (primary) + Zerodha Kite (secondary) |
| 🧪 **Backtesting** | Vectorbt-powered strategy backtester with QuantStats reports |
| 📰 **News Sentiment** | RSS feed NLP sentiment incorporated into signals |
| 🔄 **Paper + Live** | Switch between paper simulation and live execution |

---

## 🏗️ Architecture

```
tradequant/
│
├── api/
│   └── main.py                  # FastAPI REST + WebSocket server
│
├── config/
│   └── settings.py              # Symbols, timeframes, broker config
│
├── core/
│   ├── data/
│   │   └── data_engine.py       # DataDownloader + OptionChainFetcher
│   │
│   ├── models/
│   │   └── ensemble.py          # ML ensemble (XGB + CatBoost + LGBM + RF)
│   │
│   ├── features/                # Technical indicator feature engineering
│   │   └── feature_engine.py
│   │
│   ├── risk/
│   │   └── risk_engine.py       # Risk management + circuit breaker
│   │
│   └── execution/
│       ├── signal_engine.py     # Signal generation + Telegram alerts
│       ├── broker_manager.py    # Broker abstraction layer
│       ├── angel_broker.py      # Angel One SmartAPI integration
│       ├── zerodha_broker.py    # Zerodha Kite integration
│       └── base_broker.py      # Base broker interface
│
├── frontend/                    # React + TypeScript + Vite
│   └── src/
│       ├── components/
│       │   ├── Dashboard.tsx    # Main layout
│       │   ├── ChartPanel.tsx   # Real-time OHLCV charts
│       │   ├── Watchlist.tsx    # Live stock watchlist
│       │   ├── OptionsChain.tsx # F&O option chain
│       │   ├── AIAnalyst.tsx    # ML signal display
│       │   └── RiskPanel.tsx    # Risk management UI
│       ├── api/                 # API client hooks
│       └── hooks/               # Custom React hooks
│
├── scripts/
│   ├── train_models.py          # ML model training
│   ├── backtest.py              # Strategy backtesting
│   ├── download_data.py         # Historical data downloader
│   ├── weekly_retrain.py        # Scheduled model retraining
│   └── test_*.py                # Test scripts
│
├── start.py                     # One-command launcher
├── requirements.txt
└── .env.example
```

---

## ⚙️ Tech Stack

| Layer | Technology |
|---|---|
| **Backend API** | Python 3.11, FastAPI, Uvicorn |
| **Real-time** | WebSocket (Angel One SmartWebSocket) |
| **ML Models** | XGBoost, CatBoost, LightGBM, RandomForest, TensorFlow, PyTorch |
| **Feature Eng.** | pandas-ta, ta-lib (60+ technical indicators) |
| **Options** | py_vollib (Black-Scholes Greeks), NSE Option Chain |
| **Backtesting** | VectorBT, QuantStats |
| **Sentiment** | HuggingFace Transformers (FinBERT) |
| **Frontend** | React 18, TypeScript, Vite |
| **Charts** | TradingView Lightweight-Charts |
| **Database** | SQLite (via SQLAlchemy) |
| **Alerts** | Telegram Bot API |
| **Brokers** | Angel One SmartAPI, Zerodha Kite Connect |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- Angel One / Zerodha broker account (optional for paper trading)

### 1. Clone & Install

```bash
git clone https://github.com/YOUR_USERNAME/tradequant.git
cd tradequant

# Backend
pip install -r requirements.txt

# Frontend
cd frontend
npm install
cd ..
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your broker API keys
```

### 3. Launch

```bash
# Starts both backend (port 8000) + frontend (port 3000)
python start.py
```

Then open **http://localhost:3000** in your browser.

---

## 🔑 Environment Variables

| Variable | Required | Description |
|---|---|---|
| `TRADING_MODE` | Yes | `PAPER` or `LIVE` |
| `CAPITAL` | Yes | Starting capital in INR |
| `ANGEL_ONE_API_KEY` | For live data | Angel One SmartAPI key |
| `ANGEL_ONE_CLIENT_ID` | For live data | Angel One client ID |
| `ANGEL_ONE_PASSWORD` | For live data | Angel One MPIN |
| `ANGEL_ONE_TOTP_SECRET` | For live data | TOTP secret for 2FA |
| `ZERODHA_API_KEY` | Optional | Zerodha Kite API key |
| `ZERODHA_API_SECRET` | Optional | Zerodha Kite API secret |
| `TELEGRAM_BOT_TOKEN` | Optional | Telegram bot for alerts |
| `TELEGRAM_CHAT_ID` | Optional | Telegram chat/channel ID |

---

## 🤖 ML Signal Engine

The ensemble model uses **5 base learners** trained on 60+ features:

- **Price action**: OHLCV, returns, gaps
- **Momentum**: RSI, MACD, Stochastic, Williams %R
- **Trend**: EMA crossovers, ADX, Supertrend
- **Volatility**: Bollinger Bands, ATR, GARCH
- **Volume**: OBV, VWAP, Volume profile
- **Options flow**: PCR, Max Pain, IV percentile
- **Macro**: India VIX, FII/DII net flows
- **Sentiment**: News NLP score

Signals: **BUY / SELL / HOLD** with confidence score (0–100%)

---

## 📊 Supported Instruments

**Indices**: NIFTY 50, Bank Nifty, Fin Nifty, Midcap 50, SENSEX

**Equity (Top 50 NSE)**: RELIANCE, TCS, INFY, HDFCBANK, ICICIBANK, WIPRO, ITC, SBIN, AXISBANK, BHARTIARTL, and more

**Derivatives**: All NSE F&O stocks + index options

---

## 🛡️ Risk Management

- **Per-trade max risk**: 1–2% of capital
- **Daily loss limit**: Circuit breaker at -3%
- **Max open positions**: Configurable limit
- **VaR calculation**: 95% confidence, 1-day horizon
- **Position sizing**: Kelly criterion + volatility-adjusted

---

## 📁 Scripts

```bash
# Train ML models on historical data
python scripts/train_models.py

# Run backtest on a strategy
python scripts/backtest.py --symbol RELIANCE --timeframe 15min

# Download historical data
python scripts/download_data.py

# Test Angel One connection
python scripts/test_angel_login.py

# Weekly model retraining (schedule with cron)
python scripts/weekly_retrain.py
```

---

## ⚠️ Disclaimer

> This software is for **educational and research purposes only**. Trading in financial markets involves substantial risk. Past performance of the ML models does not guarantee future results. Always use PAPER mode to test strategies before going live. The authors are not responsible for any financial losses.

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 🤝 Contributing

Pull requests are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) first.

---

<div align="center">
Built with ❤️ for the Indian trading community
</div>
