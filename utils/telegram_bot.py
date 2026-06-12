# ============================================================
# TRADEQUANT — TELEGRAM BOT
# Handles incoming commands and sends alerts
# ============================================================
import os, sys, logging
from typing import Optional
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import *

logger = logging.getLogger(__name__)

class TelegramBot:
    def __init__(self):
        self.token   = TELEGRAM_BOT_TOKEN
        self.chat_id = TELEGRAM_CHAT_ID
        self.enabled = (self.token != "your_telegram_bot_token" and bool(self.token))
        self._setup()

    def _setup(self):
        if not self.enabled:
            logger.info("Telegram bot disabled — token not configured")
            return
        try:
            import telegram
            from telegram.ext import Application, CommandHandler, MessageHandler, filters
            self.app = Application.builder().token(self.token).build()
            logger.info("Telegram bot initialized")
        except ImportError:
            logger.warning("python-telegram-bot not installed")
            self.enabled = False

    def send_message(self, text: str, parse_mode: str = 'HTML'):
        if not self.enabled:
            logger.info(f"[BOT MSG] {text[:100]}")
            return
        try:
            import requests
            requests.post(
                f"https://api.telegram.org/bot{self.token}/sendMessage",
                json={'chat_id': self.chat_id, 'text': text, 'parse_mode': parse_mode},
                timeout=5
            )
        except Exception as e:
            logger.error(f"Telegram send error: {e}")

    def send_signal_alert(self, signal: dict, mode: str = 'PAPER'):
        emoji = {'STRONG BUY':'🟢🟢','BUY':'🟢','HOLD':'🟡','SELL':'🔴','STRONG SELL':'🔴🔴'}.get(signal.get('signal',''),'⚪')
        tag   = '📋 PAPER' if mode == 'PAPER' else '💰 LIVE'
        msg = (
            f"{emoji} <b>{signal.get('signal')} — {signal.get('symbol')}</b>\n"
            f"⏱ {signal.get('timeframe')} | Confidence: <b>{signal.get('confidence',0):.0f}%</b>\n"
            f"━━━━━━━━━━━━━\n"
            f"Entry:    ₹{signal.get('entry',0):,.2f}\n"
            f"Stop Loss: ₹{signal.get('stop_loss',0):,.2f}\n"
            f"Target 1: ₹{signal.get('target1',0):,.2f}\n"
            f"Target 2: ₹{signal.get('target2',0):,.2f}\n"
            f"R:R: 1:{signal.get('rr_ratio',0)}\n"
            f"━━━━━━━━━━━━━\n"
            f"VIX: {signal.get('regime',{}).get('india_vix',14)} | {tag}"
        )
        self.send_message(msg)

    def send_daily_report(self, stats: dict, mode: str = 'PAPER'):
        pnl = stats.get('total_pnl', 0)
        msg = (
            f"📊 <b>Daily Report — TradeQuant</b>\n"
            f"Mode: {mode}\n"
            f"Trades: {stats.get('total_trades',0)} | "
            f"Win: {stats.get('wins',0)} | Loss: {stats.get('losses',0)}\n"
            f"Win Rate: {stats.get('win_rate',0):.1f}%\n"
            f"P&L: {'✅' if pnl > 0 else '❌'} ₹{pnl:,.0f}\n"
            f"Sharpe: {stats.get('sharpe_ratio',0):.2f}"
        )
        self.send_message(msg)

    def send_circuit_breaker_alert(self, daily_loss: float, limit: float):
        msg = (
            f"⛔ <b>CIRCUIT BREAKER TRIGGERED</b>\n"
            f"Daily loss: ₹{abs(daily_loss):,.0f}\n"
            f"Limit: ₹{limit:,.0f}\n"
            f"Trading HALTED for today."
        )
        self.send_message(msg)

