# ============================================================
# TRADEQUANT — RISK MANAGEMENT ENGINE
# ATR stops + Kelly sizing + circuit breakers
# ============================================================

import logging
import sqlite3
import numpy as np
from datetime import datetime, date
from typing import Dict, List, Optional, Tuple
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from config.settings import *

logger = logging.getLogger(__name__)

class RiskEngine:
    def __init__(self):
        self.db_path        = os.path.join(BASE_DIR, "tradequant.db")
        self.daily_pnl      = 0.0
        self.open_positions = []
        self.circuit_broken = False
        self.trading_halted = False

    def _get_conn(self):
        return sqlite3.connect(self.db_path)

    # ─────────────────────────────────────
    # POSITION SIZING — QUARTER KELLY
    # ─────────────────────────────────────
    def calculate_position_size(
        self,
        capital: float,
        win_rate: float,
        avg_win: float,
        avg_loss: float,
        entry: float,
        stop_loss: float,
        signal_confidence: float,
    ) -> Dict:
        risk_per_trade = capital * RISK['max_risk_per_trade']
        risk_per_share = abs(entry - stop_loss)

        if risk_per_share <= 0:
            return {'quantity': 0, 'risk_amount': 0, 'position_value': 0}

        # Quarter Kelly formula
        if avg_loss > 0:
            win_loss_ratio = avg_win / avg_loss
            kelly_full = win_rate - ((1 - win_rate) / win_loss_ratio)
            kelly_fraction = max(0, kelly_full * RISK['kelly_fraction'])
        else:
            kelly_fraction = 0.02

        # Confidence-adjusted sizing (reduce size for lower confidence)
        confidence_factor = signal_confidence / 100
        adjusted_fraction = kelly_fraction * confidence_factor

        # Position value from Kelly
        position_value_kelly = capital * adjusted_fraction
        # Position value from max risk rule
        position_value_risk  = risk_per_trade / (risk_per_share / entry)

        # Take the minimum (most conservative)
        position_value = min(position_value_kelly, position_value_risk)
        quantity       = int(position_value / entry)

        actual_risk   = quantity * risk_per_share
        actual_pct    = actual_risk / capital * 100

        return {
            'quantity':       max(1, quantity),
            'risk_amount':    round(actual_risk, 2),
            'risk_pct':       round(actual_pct, 2),
            'position_value': round(quantity * entry, 2),
            'kelly_fraction': round(kelly_fraction, 4),
        }

    # ─────────────────────────────────────
    # TRADE VALIDATION — ALL CHECKS
    # ─────────────────────────────────────
    def validate_trade(
        self,
        signal: Dict,
        capital: float,
        mode: str = 'PAPER',
    ) -> Tuple[bool, str, Dict]:
        checks = []

        # 1. Circuit breaker check
        if self.circuit_broken or self.trading_halted:
            return False, "CIRCUIT_BREAKER: Daily loss limit hit. Trading halted.", {}

        # 2. Confidence check
        confidence = signal.get('confidence', 0)
        if confidence < RISK['min_confidence']:
            return False, f"LOW_CONFIDENCE: {confidence:.1f}% < {RISK['min_confidence']}% minimum", {}

        # 3. Risk/Reward check
        rr = signal.get('rr_ratio', 0)
        if rr < RISK['min_rr_ratio']:
            return False, f"POOR_RR: R:R {rr:.2f} < {RISK['min_rr_ratio']:.1f} minimum", {}

        # 4. Market timing check
        now = datetime.now()
        market_open  = now.replace(hour=9, minute=15, second=0)
        market_close = now.replace(hour=15, minute=30, second=0)
        no_trade_start = now.replace(hour=9, minute=15, second=0)
        no_trade_after = now.replace(hour=15, minute=15, second=0)

        if now < no_trade_start + timedelta(minutes=RISK['no_trade_first_mins']):
            return False, f"TIMING: No trades in first {RISK['no_trade_first_mins']} minutes", {}

        if now > no_trade_after:
            return False, f"TIMING: No new trades in last {RISK['no_trade_last_mins']} minutes", {}

        # 5. Open positions check
        open_pos = self._get_open_positions(mode)
        if len(open_pos) >= RISK['max_open_positions']:
            return False, f"MAX_POSITIONS: {len(open_pos)} positions open (max {RISK['max_open_positions']})", {}

        # 6. Daily P&L check
        daily_pnl = self._get_daily_pnl(mode)
        daily_loss_limit = capital * RISK['max_daily_loss']
        if daily_pnl < -daily_loss_limit:
            self.circuit_broken = True
            return False, f"DAILY_LIMIT: Loss ₹{abs(daily_pnl):.0f} exceeds limit ₹{daily_loss_limit:.0f}", {}

        # 7. Correlation check
        same_direction = sum(
            1 for p in open_pos
            if p.get('trade_type') == signal.get('raw_signal')
        )
        if same_direction >= RISK['max_correlated']:
            return False, f"CORRELATION: {same_direction} positions already in same direction", {}

        # All checks passed
        entry     = signal['entry']
        stop_loss = signal['stop_loss']

        # Calculate position size
        sizing = self.calculate_position_size(
            capital=capital,
            win_rate=0.62,       # Estimated based on backtest
            avg_win=entry * 0.04,
            avg_loss=entry * 0.02,
            entry=entry,
            stop_loss=stop_loss,
            signal_confidence=confidence,
        )

        trade_params = {
            'symbol':        signal['symbol'],
            'trade_type':    signal['raw_signal'],
            'entry_price':   entry,
            'stop_loss':     stop_loss,
            'target1':       signal['target1'],
            'target2':       signal['target2'],
            'quantity':      sizing['quantity'],
            'risk_amount':   sizing['risk_amount'],
            'risk_pct':      sizing['risk_pct'],
            'position_value': sizing['position_value'],
            'confidence':    confidence,
            'rr_ratio':      rr,
        }

        logger.info(f"✅ Trade validated: {signal['symbol']} {signal['raw_signal']} | "
                    f"Qty: {sizing['quantity']} | Risk: ₹{sizing['risk_amount']:.0f}")

        return True, "APPROVED", trade_params

    # ─────────────────────────────────────
    # TRADE MANAGEMENT — STOP LOSS MONITORING
    # ─────────────────────────────────────
    def monitor_positions(self, current_prices: Dict[str, float], mode: str = 'PAPER') -> List[Dict]:
        actions = []
        open_pos = self._get_open_positions(mode)

        for pos in open_pos:
            symbol  = pos['symbol']
            price   = current_prices.get(symbol, pos['entry_price'])
            entry   = pos['entry_price']
            sl      = pos['stop_loss']
            t1      = pos['target1']
            t2      = pos['target2']
            qty     = pos['quantity']
            trade_type = pos['trade_type']

            action = None

            if trade_type == 'BUY':
                pnl = (price - entry) * qty
                if price <= sl:
                    action = {'id': pos['id'], 'action': 'STOP_LOSS', 'exit_price': price,
                              'pnl': pnl, 'reason': 'Stop loss hit'}
                elif price >= t2:
                    action = {'id': pos['id'], 'action': 'TARGET2', 'exit_price': price,
                              'pnl': pnl, 'reason': 'Target 2 achieved'}
                elif price >= t1:
                    action = {'id': pos['id'], 'action': 'TARGET1_TRAIL', 'exit_price': None,
                              'pnl': None, 'reason': 'Target 1 hit — trail stop loss up',
                              'new_sl': entry}  # Move SL to breakeven

            elif trade_type == 'SELL':
                pnl = (entry - price) * qty
                if price >= sl:
                    action = {'id': pos['id'], 'action': 'STOP_LOSS', 'exit_price': price,
                              'pnl': pnl, 'reason': 'Stop loss hit'}
                elif price <= t2:
                    action = {'id': pos['id'], 'action': 'TARGET2', 'exit_price': price,
                              'pnl': pnl, 'reason': 'Target 2 achieved'}
                elif price <= t1:
                    action = {'id': pos['id'], 'action': 'TARGET1_TRAIL', 'exit_price': None,
                              'pnl': None, 'reason': 'Target 1 hit — trail stop loss down',
                              'new_sl': entry}

            if action:
                actions.append(action)
                if action.get('exit_price'):
                    self._close_position(pos['id'], action['exit_price'], action['pnl'], mode)
                    self.daily_pnl += action['pnl']
                    if self.daily_pnl < -(RISK['capital'] * RISK['max_daily_loss']):
                        self.circuit_broken = True
                        logger.warning("⛔ CIRCUIT BREAKER TRIGGERED — Daily loss limit reached")

        return actions

    def force_close_all(self, current_prices: Dict[str, float], mode: str = 'PAPER', reason: str = "EOD"):
        open_pos = self._get_open_positions(mode)
        for pos in open_pos:
            price = current_prices.get(pos['symbol'], pos['entry_price'])
            if pos['trade_type'] == 'BUY':
                pnl = (price - pos['entry_price']) * pos['quantity']
            else:
                pnl = (pos['entry_price'] - price) * pos['quantity']
            self._close_position(pos['id'], price, pnl, mode)
            logger.info(f"Force closed {pos['symbol']} @ {price} | P&L: ₹{pnl:.0f} | Reason: {reason}")

    def reset_daily(self):
        self.daily_pnl     = 0.0
        self.circuit_broken = False
        logger.info("Daily risk counters reset")

    def _get_open_positions(self, mode: str) -> List[Dict]:
        conn  = self._get_conn()
        table = 'paper_trades' if mode == 'PAPER' else 'live_trades'
        cursor = conn.execute(
            f"SELECT * FROM {table} WHERE status = 'OPEN'"
        )
        cols = [d[0] for d in cursor.description]
        rows = [dict(zip(cols, row)) for row in cursor.fetchall()]
        conn.close()
        return rows

    def _get_daily_pnl(self, mode: str) -> float:
        conn  = self._get_conn()
        table = 'paper_trades' if mode == 'PAPER' else 'live_trades'
        today = date.today().strftime('%Y-%m-%d')
        cursor = conn.execute(
            f"SELECT COALESCE(SUM(pnl), 0) FROM {table} "
            f"WHERE date(exit_time) = ? AND status = 'CLOSED'",
            (today,)
        )
        result = cursor.fetchone()[0]
        conn.close()
        return float(result)

    def _close_position(self, pos_id: int, exit_price: float, pnl: float, mode: str):
        conn  = self._get_conn()
        table = 'paper_trades' if mode == 'PAPER' else 'live_trades'
        conn.execute(
            f"UPDATE {table} SET status='CLOSED', exit_time=?, exit_price=?, pnl=? WHERE id=?",
            (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), exit_price, pnl, pos_id)
        )
        conn.commit()
        conn.close()

    def get_performance_stats(self, mode: str = 'PAPER') -> Dict:
        conn  = self._get_conn()
        table = 'paper_trades' if mode == 'PAPER' else 'live_trades'
        cursor = conn.execute(
            f"SELECT pnl, trade_type, entry_price, exit_price FROM {table} WHERE status='CLOSED'"
        )
        trades = cursor.fetchall()
        conn.close()

        if not trades:
            return {
                'total_trades': 0, 'wins': 0, 'losses': 0,
                'win_rate': 0, 'avg_win': 0, 'avg_loss': 0,
                'profit_factor': 0, 'total_pnl': 0,
                'max_drawdown': 0, 'sharpe_ratio': 0,
            }

        pnls = [t[0] for t in trades if t[0] is not None]
        wins  = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p < 0]

        total    = len(pnls)
        n_wins   = len(wins)
        n_losses = len(losses)
        win_rate = n_wins / total * 100 if total > 0 else 0

        avg_win  = np.mean(wins)  if wins   else 0
        avg_loss = abs(np.mean(losses)) if losses else 0
        profit_factor = (sum(wins) / abs(sum(losses))) if losses else 999

        # Max drawdown
        cumulative = np.cumsum(pnls)
        peak = np.maximum.accumulate(cumulative)
        drawdown = (peak - cumulative)
        max_dd = float(np.max(drawdown)) if len(drawdown) > 0 else 0

        # Sharpe ratio
        if len(pnls) > 1:
            sharpe = (np.mean(pnls) / (np.std(pnls) + 1e-9)) * np.sqrt(252)
        else:
            sharpe = 0

        return {
            'total_trades':  total,
            'wins':          n_wins,
            'losses':        n_losses,
            'win_rate':      round(win_rate, 1),
            'avg_win':       round(avg_win, 2),
            'avg_loss':      round(avg_loss, 2),
            'profit_factor': round(profit_factor, 2),
            'total_pnl':     round(sum(pnls), 2),
            'max_drawdown':  round(max_dd, 2),
            'sharpe_ratio':  round(sharpe, 2),
        }

from datetime import timedelta
