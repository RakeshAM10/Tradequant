# ============================================================
# TRADEQUANT — LIVE SIGNAL ENGINE
# Runs all timeframes, all symbols, every 15 minutes
# Sends Telegram alerts, updates DB, manages paper/live trades
# ============================================================

import os, sys, time, logging, asyncio, sqlite3
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import threading

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import *
from core.data.data_engine import DataDownloader, OptionChainFetcher
from core.features.feature_engineer import FeatureEngineer
from core.models.ensemble import MasterEnsemble
from core.risk.risk_engine import RiskEngine

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOGS_DIR, 'signal_engine.log')),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────
# TELEGRAM ALERTS
# ─────────────────────────────────────────
class TelegramAlerter:
    def __init__(self):
        self.token   = TELEGRAM_BOT_TOKEN
        self.chat_id = TELEGRAM_CHAT_ID
        self.enabled = bool(self.token and self.token != "your_telegram_bot_token")

    def send(self, message: str):
        if not self.enabled:
            logger.info(f"[TELEGRAM] {message}")
            return
        try:
            import requests
            url = f"https://api.telegram.org/bot{self.token}/sendMessage"
            requests.post(url, json={
                'chat_id':    self.chat_id,
                'text':       message,
                'parse_mode': 'HTML',
            }, timeout=5)
        except Exception as e:
            logger.error(f"Telegram error: {e}")

    def format_signal_alert(self, signal: Dict, mode: str = 'PAPER') -> str:
        emoji = {'STRONG BUY': '🟢🟢', 'BUY': '🟢', 'HOLD': '🟡',
                 'SELL': '🔴', 'STRONG SELL': '🔴🔴'}.get(signal['signal'], '⚪')
        mode_tag = '📋 PAPER' if mode == 'PAPER' else '💰 LIVE'

        return (
            f"{emoji} <b>{signal['signal']} — {signal['symbol']}</b>\n"
            f"⏱ Timeframe: {signal['timeframe']}\n"
            f"📊 Confidence: <b>{signal['confidence']:.0f}%</b>\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"💵 Entry:     ₹{signal['entry']:,.2f}\n"
            f"🛑 Stop Loss: ₹{signal['stop_loss']:,.2f}\n"
            f"🎯 Target 1:  ₹{signal['target1']:,.2f}\n"
            f"🎯 Target 2:  ₹{signal['target2']:,.2f}\n"
            f"📐 R:R Ratio: 1:{signal['rr_ratio']}\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🌡 VIX: {signal['regime']['india_vix']} | "
            f"Mode: {signal['regime']['strategy_mode']}\n"
            f"💡 Sentiment: {'+' if signal['sentiment'] > 0 else ''}{signal['sentiment']:.2f}\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"{mode_tag} | {datetime.now().strftime('%H:%M:%S IST')}"
        )

    def format_trade_result(self, trade: Dict) -> str:
        pnl = trade.get('pnl', 0)
        emoji = '✅' if pnl > 0 else '❌'
        return (
            f"{emoji} <b>TRADE CLOSED — {trade['symbol']}</b>\n"
            f"Type: {trade['trade_type']}\n"
            f"Entry: ₹{trade['entry_price']:,.2f} → Exit: ₹{trade['exit_price']:,.2f}\n"
            f"P&L: <b>₹{pnl:,.0f}</b> ({'+' if pnl > 0 else ''}{pnl/trade['entry_price']/trade['quantity']*100:.2f}%)\n"
            f"Reason: {trade.get('reason', 'Signal')}"
        )

# ─────────────────────────────────────────
# PAPER TRADING EXECUTOR
# ─────────────────────────────────────────
class PaperTradingExecutor:
    def __init__(self):
        self.db_path = os.path.join(BASE_DIR, "tradequant.db")

    def open_trade(self, trade_params: Dict, signal_id: int) -> int:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute('''
            INSERT INTO paper_trades
            (signal_id, symbol, trade_type, entry_time, entry_price,
             quantity, stop_loss, target1, target2, status, mode)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', 'PAPER')
        ''', (
            signal_id,
            trade_params['symbol'],
            trade_params['trade_type'],
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            trade_params['entry_price'],
            trade_params['quantity'],
            trade_params['stop_loss'],
            trade_params['target1'],
            trade_params['target2'],
        ))
        trade_id = cursor.lastrowid
        conn.commit()
        conn.close()
        logger.info(f"Paper trade opened: {trade_params['symbol']} "
                    f"{trade_params['trade_type']} x{trade_params['quantity']} "
                    f"@ ₹{trade_params['entry_price']}")
        return trade_id

# ─────────────────────────────────────────
# ZERODHA LIVE EXECUTOR
# ─────────────────────────────────────────
class ZerodhaExecutor:
    def __init__(self):
        self.kite      = None
        self.connected = False
        self._connect()

    def _connect(self):
        if ZERODHA_API_KEY == "your_api_key_here":
            logger.info("Zerodha API key not set — live trading disabled")
            return
        try:
            from kiteconnect import KiteConnect
            self.kite = KiteConnect(api_key=ZERODHA_API_KEY)
            # Load saved access token
            token_file = os.path.join(BASE_DIR, ".access_token")
            if os.path.exists(token_file):
                with open(token_file, 'r') as f:
                    access_token = f.read().strip()
                self.kite.set_access_token(access_token)
                # Verify connection
                profile = self.kite.profile()
                self.connected = True
                logger.info(f"✅ Zerodha connected: {profile['user_name']}")
            else:
                logger.warning("No access token found. Run zerodha_login.py first.")
        except Exception as e:
            logger.error(f"Zerodha connection failed: {e}")

    def get_live_price(self, symbol: str) -> Optional[float]:
        if not self.connected:
            return None
        try:
            quote = self.kite.quote(f"NSE:{symbol}")
            return float(quote[f"NSE:{symbol}"]['last_price'])
        except Exception:
            return None

    def place_order(self, trade_params: Dict) -> Optional[str]:
        if not self.connected:
            return None
        try:
            from kiteconnect import KiteConnect
            transaction = (KiteConnect.TRANSACTION_TYPE_BUY
                           if trade_params['trade_type'] == 'BUY'
                           else KiteConnect.TRANSACTION_TYPE_SELL)
            order_id = self.kite.place_order(
                variety=KiteConnect.VARIETY_REGULAR,
                exchange=KiteConnect.EXCHANGE_NSE,
                tradingsymbol=trade_params['symbol'],
                transaction_type=transaction,
                quantity=trade_params['quantity'],
                product=KiteConnect.PRODUCT_MIS,  # Intraday
                order_type=KiteConnect.ORDER_TYPE_MARKET,
            )
            logger.info(f"Zerodha order placed: {order_id}")
            return str(order_id)
        except Exception as e:
            logger.error(f"Order placement error: {e}")
            return None

    def get_login_url(self) -> str:
        if self.kite:
            return self.kite.login_url()
        return ""

    def complete_login(self, request_token: str) -> bool:
        try:
            data = self.kite.generate_session(request_token, api_secret=ZERODHA_API_SECRET)
            access_token = data['access_token']
            self.kite.set_access_token(access_token)
            token_file = os.path.join(BASE_DIR, ".access_token")
            with open(token_file, 'w') as f:
                f.write(access_token)
            self.connected = True
            return True
        except Exception as e:
            logger.error(f"Login completion error: {e}")
            return False

# ─────────────────────────────────────────
# MAIN SIGNAL ENGINE
# ─────────────────────────────────────────
class SignalEngine:
    def __init__(self, broker_manager=None):
        self.data_dl    = DataDownloader()
        self.oc_fetcher = OptionChainFetcher()
        self.ensemble   = MasterEnsemble()
        self.risk       = RiskEngine()
        self.alerter    = TelegramAlerter()
        self.paper      = PaperTradingExecutor()
        self.zerodha    = ZerodhaExecutor()   # Legacy — kept for backward compat
        self.broker_mgr = broker_manager       # New multi-broker manager
        self.mode       = TRADING_MODE
        self.running    = False
        self.signals_cache: Dict = {}
        self.last_news:  List[str] = []
        self.india_vix:  float = 14.0
        self.fii_net:    float = 0.0

        # Load models
        logger.info("Loading AI models...")
        self.ensemble.load_models()

    def startup(self):
        logger.info("=" * 60)
        logger.info(f"TradeQuant Signal Engine Starting — MODE: {self.mode}")
        logger.info("=" * 60)

        # Reset daily risk counters
        self.risk.reset_daily()

        # Fetch macro data
        self._refresh_macro_data()

        # Send startup alert
        self.alerter.send(
            f"🚀 <b>TradeQuant Started</b>\n"
            f"Mode: {self.mode}\n"
            f"India VIX: {self.india_vix}\n"
            f"FII Net: ₹{self.fii_net:.0f} Cr\n"
            f"Strategy: {self.ensemble.vol_detector.current_regime}\n"
            f"Time: {datetime.now().strftime('%H:%M:%S IST')}"
        )

        logger.info("✅ Startup complete. Monitoring all symbols...")

    def _refresh_macro_data(self):
        try:
            self.india_vix = self.oc_fetcher.get_india_vix()
            fii_data       = self.oc_fetcher.get_fii_dii_data()
            self.fii_net   = fii_data.get('fii_net', 0)
            logger.info(f"Macro data refreshed — VIX: {self.india_vix}, FII: {self.fii_net:.0f} Cr")
        except Exception as e:
            logger.error(f"Macro refresh error: {e}")

    def _fetch_news(self) -> List[str]:
        try:
            import feedparser
            headlines = []
            feeds = [
                "https://www.moneycontrol.com/rss/marketreports.xml",
                "https://economictimes.indiatimes.com/markets/rss.cms",
            ]
            for url in feeds:
                feed = feedparser.parse(url)
                for entry in feed.entries[:3]:
                    headlines.append(entry.title)
            return headlines[:8]
        except Exception:
            return []

    def run_signal_cycle(self, symbols: Optional[List[str]] = None):
        if symbols is None:
            symbols = list(FO_INDICES_NSE.keys()) + list(EQUITY_STOCKS.keys())

        # Only intraday timeframes for live cycle
        active_tfs = ['5min', '15min', '1hr']

        for symbol in symbols:
            for tf in active_tfs:
                try:
                    df = self.data_dl.get_ohlcv(symbol, tf, limit=300)
                    if df is None or len(df) < 60:
                        continue

                    # Get option chain for F&O indices
                    option_data = None
                    if symbol in FO_INDICES:
                        option_data = self.oc_fetcher.get_option_chain(symbol)

                    signal = self.ensemble.predict(
                        df=df,
                        symbol=symbol,
                        timeframe=tf,
                        news_headlines=self.last_news,
                        option_data=option_data,
                        india_vix=self.india_vix,
                        fii_net=self.fii_net,
                    )

                    # Cache signal for API
                    self.signals_cache[f"{symbol}_{tf}"] = signal

                    # Save to DB
                    self._save_signal(signal)

                    # Check if tradeable
                    if signal['tradeable'] and signal['raw_signal'] in ['BUY', 'SELL']:
                        self._process_trade_signal(signal)

                except Exception as e:
                    logger.error(f"Signal error {symbol}/{tf}: {e}")

    def _process_trade_signal(self, signal: Dict):
        capital = RISK['capital']

        # Validate with risk engine
        approved, reason, trade_params = self.risk.validate_trade(
            signal, capital, self.mode
        )

        if not approved:
            logger.info(f"Trade rejected: {signal['symbol']} — {reason}")
            return

        # Send alert
        alert_msg = self.alerter.format_signal_alert(signal, self.mode)
        self.alerter.send(alert_msg)

        # Execute trade
        if self.mode == 'PAPER':
            signal_id = self._get_last_signal_id(signal['symbol'])
            self.paper.open_trade(trade_params, signal_id)
            logger.info(f"📋 Paper trade: {signal['symbol']} {signal['raw_signal']} "
                        f"x{trade_params['quantity']} @ ₹{trade_params['entry_price']}")

        elif self.mode == 'LIVE':
            # Use BrokerManager if available, else fall back to legacy Zerodha
            if self.broker_mgr and self.broker_mgr.exec_broker.is_connected():
                order_id = self.broker_mgr.place_order(
                    symbol=trade_params['symbol'],
                    trade_type=trade_params['trade_type'],
                    quantity=trade_params['quantity'],
                    order_type='MARKET',
                    price=trade_params['entry_price'],
                    product='MIS',
                )
                if order_id:
                    self._save_live_trade(trade_params, signal, order_id)
                    logger.info(f"💰 Live order placed via {self.broker_mgr.exec_broker.broker_name}: {order_id}")
            elif self.zerodha.connected:
                order_id = self.zerodha.place_order(trade_params)
                if order_id:
                    self._save_live_trade(trade_params, signal, order_id)
                    logger.info(f"💰 Live order placed via Zerodha: {order_id}")
            else:
                logger.warning("Live mode but no broker connected — trade skipped")

    def _save_signal(self, signal: Dict) -> int:
        import json
        class NumpyEncoder(json.JSONEncoder):
            def default(self, obj):
                if isinstance(obj, np.integer):
                    return int(obj)
                if isinstance(obj, np.floating):
                    return float(obj)
                if isinstance(obj, np.ndarray):
                    return obj.tolist()
                return super(NumpyEncoder, self).default(obj)
                
        conn = sqlite3.connect(os.path.join(BASE_DIR, "tradequant.db"))
        cursor = conn.execute('''
            INSERT INTO signals
            (symbol, timeframe, timestamp, signal, confidence,
             entry, stop_loss, target1, target2, rr_ratio, reasons, model_votes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            signal['symbol'], signal['timeframe'],
            signal['timestamp'], signal['signal'],
            float(signal['confidence']) if signal.get('confidence') is not None else None,
            float(signal['entry']) if signal.get('entry') is not None else None,
            float(signal['stop_loss']) if signal.get('stop_loss') is not None else None,
            float(signal['target1']) if signal.get('target1') is not None else None,
            float(signal['target2']) if signal.get('target2') is not None else None,
            float(signal['rr_ratio']) if signal.get('rr_ratio') is not None else None,
            json.dumps([a['reason'] for a in signal.get('analysis', [])], cls=NumpyEncoder),
            json.dumps(signal.get('votes', {}), cls=NumpyEncoder),
        ))
        signal_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return signal_id

    def _get_last_signal_id(self, symbol: str) -> int:
        conn = sqlite3.connect(os.path.join(BASE_DIR, "tradequant.db"))
        cursor = conn.execute(
            "SELECT MAX(id) FROM signals WHERE symbol = ?", (symbol,)
        )
        result = cursor.fetchone()[0]
        conn.close()
        return result or 0

    def _save_live_trade(self, params: Dict, signal: Dict, order_id: str):
        conn = sqlite3.connect(os.path.join(BASE_DIR, "tradequant.db"))
        conn.execute('''
            INSERT INTO live_trades
            (symbol, trade_type, entry_time, entry_price, quantity,
             stop_loss, target1, target2, zerodha_order_id, mode)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'LIVE')
        ''', (
            params['symbol'], params['trade_type'],
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            params['entry_price'], params['quantity'],
            params['stop_loss'], params['target1'], params['target2'],
            order_id,
        ))
        conn.commit()
        conn.close()

    def start_live_monitoring(self):
        self.running = True
        self.startup()

        logger.info("Starting live monitoring loop...")

        while self.running:
            try:
                now = datetime.now()

                # Market hours check (9:15 AM to 3:30 PM IST)
                market_open  = now.replace(hour=9,  minute=15, second=0)
                market_close = now.replace(hour=15, minute=30, second=0)

                if market_open <= now <= market_close:
                    logger.info(f"Running signal cycle — {now.strftime('%H:%M:%S')}")

                    # Refresh macro data every 30 minutes
                    if now.minute % 30 == 0:
                        self._refresh_macro_data()

                    # Refresh news every 15 minutes
                    if now.minute % 15 == 0:
                        self.last_news = self._fetch_news()

                    # Update latest data
                    for symbol in list(FO_INDICES_NSE.keys())[:3]:  # Start with indices
                        self.data_dl.update_latest(symbol)

                    # Run signal cycle
                    self.run_signal_cycle()

                    # Monitor open positions
                    current_prices = {}
                    for symbol in list(FO_INDICES_NSE.keys()):
                        try:
                            df = self.data_dl.get_ohlcv(symbol, '5min', limit=1)
                            if df is not None and not df.empty:
                                current_prices[symbol] = float(df['close'].iloc[-1])
                        except Exception:
                            pass

                    actions = self.risk.monitor_positions(current_prices, self.mode)
                    for action in actions:
                        if action.get('pnl') is not None:
                            self.alerter.send(
                                f"{'✅' if action['pnl'] > 0 else '❌'} Trade closed\n"
                                f"Reason: {action['reason']}\n"
                                f"P&L: ₹{action['pnl']:,.0f}"
                            )

                    # End of day cleanup
                    eod_time = now.replace(hour=15, minute=15, second=0)
                    if abs((now - eod_time).total_seconds()) < 60:
                        self.risk.force_close_all(current_prices, self.mode, "End of Day")
                        stats = self.risk.get_performance_stats(self.mode)
                        self.alerter.send(
                            f"📊 <b>End of Day Report</b>\n"
                            f"Mode: {self.mode}\n"
                            f"Trades: {stats['total_trades']}\n"
                            f"Win Rate: {stats['win_rate']}%\n"
                            f"Today P&L: ₹{stats['total_pnl']:,.0f}\n"
                            f"Sharpe: {stats['sharpe_ratio']}"
                        )

                else:
                    logger.info(f"Market closed — waiting... ({now.strftime('%H:%M')})")
                    time.sleep(300)  # Check every 5 min outside market hours
                    continue

                # Wait 15 minutes between cycles
                time.sleep(900)

            except KeyboardInterrupt:
                logger.info("Signal engine stopped by user")
                self.running = False
                break
            except Exception as e:
                logger.error(f"Signal cycle error: {e}", exc_info=True)
                time.sleep(60)

    def get_all_signals(self) -> Dict:
        return self.signals_cache

    def get_signal(self, symbol: str, timeframe: str = '15min') -> Optional[Dict]:
        key = f"{symbol}_{timeframe}"
        return self.signals_cache.get(key)

    def switch_mode(self, new_mode: str):
        if new_mode in ['PAPER', 'LIVE']:
            self.mode = new_mode
            logger.info(f"Trading mode switched to: {new_mode}")
            self.alerter.send(f"⚙️ Trading mode changed to <b>{new_mode}</b>")


if __name__ == "__main__":
    engine = SignalEngine()
    engine.start_live_monitoring()
