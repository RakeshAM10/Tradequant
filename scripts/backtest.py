# ============================================================
# TRADEQUANT — BACKTESTING ENGINE
# Full historical backtest with performance reporting
# python scripts/backtest.py --symbol NIFTY --timeframe 15min
# ============================================================

import os, sys, logging, warnings
import numpy as np
import pandas as pd
from datetime import datetime
from typing import Dict, List, Optional
warnings.filterwarnings('ignore')

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import *
from core.data.data_engine import DataDownloader
from core.features.feature_engineer import FeatureEngineer
from core.models.ensemble import MasterEnsemble
from core.risk.risk_engine import RiskEngine

logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(message)s')
logger = logging.getLogger(__name__)

class BacktestEngine:
    def __init__(self):
        self.downloader = DataDownloader()
        self.engineer   = FeatureEngineer()
        self.ensemble   = MasterEnsemble()
        self.risk       = RiskEngine()
        self.ensemble.load_models()

    def run(
        self,
        symbol:      str,
        timeframe:   str  = '15min',
        start_date:  Optional[str] = None,
        capital:     float = 100000,
        commission:  float = 20.0,  # ₹20 per order (Zerodha flat fee)
        slippage:    float = 0.0005, # 0.05% slippage
    ) -> Dict:
        logger.info(f"Running backtest: {symbol} | {timeframe}")

        df = self.downloader.get_ohlcv(symbol, timeframe, limit=2000)
        if df is None or len(df) < 100:
            raise ValueError(f"Insufficient data for {symbol}/{timeframe}")

        df_feat = self.engineer.build_features(df)
        feature_cols = self.engineer.get_feature_columns()

        trades      = []
        equity      = [capital]
        current_cap = capital
        open_trade  = None
        signals_gen = 0
        wins = losses = 0

        logger.info(f"Backtesting {len(df_feat)} candles...")

        for i in range(100, len(df_feat) - 5):
            chunk = df_feat.iloc[:i]
            row   = df_feat.iloc[i]
            price = float(row['close'])
            ts    = str(row.get('timestamp', i))

            # Check open trade first
            if open_trade:
                entry  = open_trade['entry']
                sl     = open_trade['stop_loss']
                t1     = open_trade['target1']
                t2     = open_trade['target2']
                qty    = open_trade['quantity']
                ttype  = open_trade['type']

                high = float(row['high'])
                low  = float(row['low'])

                closed = False
                reason = ''
                exit_price = price

                if ttype == 'BUY':
                    if low <= sl:
                        exit_price = sl * (1 - slippage)
                        reason = 'STOP_LOSS'
                        closed = True
                    elif high >= t2:
                        exit_price = t2 * (1 - slippage)
                        reason = 'TARGET2'
                        closed = True
                    elif high >= t1 and not open_trade.get('t1_hit'):
                        open_trade['t1_hit'] = True
                        open_trade['stop_loss'] = entry  # Trail to breakeven
                else:  # SELL
                    if high >= sl:
                        exit_price = sl * (1 + slippage)
                        reason = 'STOP_LOSS'
                        closed = True
                    elif low <= t2:
                        exit_price = t2 * (1 + slippage)
                        reason = 'TARGET2'
                        closed = True

                # Force close after 20 candles (max hold time)
                if not closed and i - open_trade['entry_idx'] >= 20:
                    exit_price = price
                    reason = 'MAX_HOLD'
                    closed = True

                if closed:
                    if ttype == 'BUY':
                        pnl = (exit_price - entry) * qty - (commission * 2)
                    else:
                        pnl = (entry - exit_price) * qty - (commission * 2)

                    current_cap += pnl
                    equity.append(round(current_cap, 2))

                    if pnl > 0:
                        wins += 1
                    else:
                        losses += 1

                    trades.append({
                        'entry_time':  open_trade['entry_time'],
                        'exit_time':   ts,
                        'symbol':      symbol,
                        'type':        ttype,
                        'entry':       round(entry, 2),
                        'exit':        round(exit_price, 2),
                        'quantity':    qty,
                        'pnl':         round(pnl, 2),
                        'pnl_pct':     round(pnl / (entry * qty) * 100, 2),
                        'reason':      reason,
                        'outcome':     'WIN' if pnl > 0 else 'LOSS',
                    })
                    open_trade = None
                    continue

            # Generate new signal if no open trade
            if open_trade is None and i % 5 == 0:
                try:
                    sig = self.ensemble.predict(
                        df=chunk,
                        symbol=symbol,
                        timeframe=timeframe,
                        india_vix=14.0,
                        fii_net=0.0,
                    )
                    signals_gen += 1

                    direction  = sig.get('raw_signal', 'HOLD')
                    confidence = sig.get('confidence', 0)
                    rr         = sig.get('rr_ratio', 0)

                    if (direction in ['BUY', 'SELL'] and
                        confidence >= RISK['min_confidence'] and
                        rr >= RISK['min_rr_ratio']):

                        entry_price = price * (1 + slippage if direction == 'BUY' else 1 - slippage)
                        qty = max(1, int((current_cap * RISK['max_risk_per_trade']) /
                                        abs(entry_price - sig['stop_loss'])))

                        open_trade = {
                            'type':       direction,
                            'entry':      entry_price,
                            'stop_loss':  sig['stop_loss'],
                            'target1':    sig['target1'],
                            'target2':    sig['target2'],
                            'quantity':   qty,
                            'entry_time': ts,
                            'entry_idx':  i,
                            'confidence': confidence,
                        }
                except Exception:
                    pass

        # Performance metrics
        total  = wins + losses
        wr     = wins / total * 100 if total > 0 else 0
        pnls   = [t['pnl'] for t in trades]
        gross_wins   = sum(p for p in pnls if p > 0)
        gross_losses = abs(sum(p for p in pnls if p < 0))
        pf     = gross_wins / gross_losses if gross_losses > 0 else 999

        # Sharpe ratio
        if len(pnls) > 1:
            returns = [(equity[i] - equity[i-1]) / equity[i-1] for i in range(1, len(equity))]
            sharpe  = (np.mean(returns) / (np.std(returns) + 1e-9)) * np.sqrt(252)
        else:
            sharpe = 0

        # Max drawdown
        eq_arr = np.array(equity)
        peak   = np.maximum.accumulate(eq_arr)
        dd     = (peak - eq_arr) / peak * 100
        max_dd = float(np.max(dd))

        total_return = (current_cap - capital) / capital * 100

        results = {
            'symbol':        symbol,
            'timeframe':     timeframe,
            'start_capital': capital,
            'end_capital':   round(current_cap, 2),
            'total_return':  round(total_return, 2),
            'total_trades':  total,
            'signals_generated': signals_gen,
            'wins':          wins,
            'losses':        losses,
            'win_rate':      round(wr, 1),
            'avg_win':       round(np.mean([p for p in pnls if p > 0]) if wins else 0, 2),
            'avg_loss':      round(abs(np.mean([p for p in pnls if p < 0])) if losses else 0, 2),
            'profit_factor': round(pf, 2),
            'max_drawdown':  round(max_dd, 2),
            'sharpe_ratio':  round(sharpe, 2),
            'equity_curve':  equity,
            'trades':        trades,
        }

        self._print_report(results)
        return results

    def _print_report(self, r: Dict):
        logger.info("=" * 60)
        logger.info(f"BACKTEST REPORT — {r['symbol']} | {r['timeframe']}")
        logger.info("=" * 60)
        logger.info(f"Total return:    {r['total_return']:+.2f}%")
        logger.info(f"Total trades:    {r['total_trades']}")
        logger.info(f"Win rate:        {r['win_rate']:.1f}%")
        logger.info(f"Profit factor:   {r['profit_factor']:.2f}")
        logger.info(f"Sharpe ratio:    {r['sharpe_ratio']:.2f}")
        logger.info(f"Max drawdown:    {r['max_drawdown']:.2f}%")
        logger.info(f"Avg win:        ₹{r['avg_win']:,.2f}")
        logger.info(f"Avg loss:       ₹{r['avg_loss']:,.2f}")
        logger.info("=" * 60)

        if r['win_rate'] >= 60 and r['profit_factor'] >= 1.5 and r['max_drawdown'] <= 15:
            logger.info("✅ STRATEGY APPROVED — Ready for paper trading")
        elif r['win_rate'] >= 55 and r['profit_factor'] >= 1.2:
            logger.info("⚠️  STRATEGY MARGINAL — Monitor closely during paper trading")
        else:
            logger.warning("❌ STRATEGY FAILED — Do not trade live with these results")

    def run_all_symbols(self):
        all_results = {}
        symbols = list(FO_INDICES_NSE.keys()) + list(EQUITY_STOCKS.keys())[:10]
        for sym in symbols:
            try:
                result = self.run(sym, '15min')
                all_results[sym] = {
                    'win_rate':     result['win_rate'],
                    'total_return': result['total_return'],
                    'sharpe_ratio': result['sharpe_ratio'],
                    'max_drawdown': result['max_drawdown'],
                }
            except Exception as e:
                logger.error(f"Backtest failed for {sym}: {e}")

        # Summary table
        df_results = pd.DataFrame(all_results).T
        df_results = df_results.sort_values('total_return', ascending=False)
        logger.info("\n" + "=" * 60)
        logger.info("BACKTEST SUMMARY — ALL SYMBOLS")
        logger.info("=" * 60)
        logger.info(df_results.to_string())
        return all_results

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--symbol',    default='NIFTY',  help='Symbol to backtest')
    parser.add_argument('--timeframe', default='15min',  help='Timeframe')
    parser.add_argument('--capital',   default=100000, type=float)
    parser.add_argument('--all',       action='store_true', help='Backtest all symbols')
    args = parser.parse_args()

    engine = BacktestEngine()
    if args.all:
        engine.run_all_symbols()
    else:
        engine.run(args.symbol, args.timeframe, capital=args.capital)
