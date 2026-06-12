# ============================================================
# TRADEQUANT — FULL BACKTESTING ENGINE
# ============================================================
import os, sys, logging
import numpy as np
import pandas as pd
from datetime import datetime
from typing import Dict, List, Optional
import warnings
warnings.filterwarnings('ignore')

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import *
from core.data.data_engine import DataDownloader
from core.features.feature_engineer import FeatureEngineer
from core.models.ensemble import MasterEnsemble
from utils.helpers import calculate_sharpe, calculate_max_drawdown, calculate_profit_factor

logger = logging.getLogger(__name__)

class Backtester:
    def __init__(self):
        self.data_dl    = DataDownloader()
        self.feat_eng   = FeatureEngineer()
        self.ensemble   = MasterEnsemble()
        self.ensemble.load_models()

    def run(
        self,
        symbol:         str,
        timeframe:      str = '15min',
        initial_capital: float = 100000,
        risk_pct:       float = 0.015,
        min_confidence: float = 65.0,
        india_vix:      float = 14.0,
    ) -> Dict:
        logger.info(f"Backtesting {symbol}/{timeframe}...")
        df = self.data_dl.get_ohlcv(symbol, timeframe, limit=1000)
        if df is None or len(df) < 100:
            return {'error': 'Insufficient data'}

        capital   = initial_capital
        equity    = [capital]
        trades    = []
        position  = None

        for i in range(60, len(df) - 5):
            chunk = df.iloc[:i].copy()
            row   = df.iloc[i]
            price = float(row['close'])

            # Manage open position
            if position:
                if position['type'] == 'BUY':
                    if price <= position['sl']:
                        pnl = (price - position['entry']) * position['qty']
                        capital += pnl
                        trades.append({**position, 'exit': price, 'pnl': pnl,
                                       'outcome': 'LOSS', 'reason': 'Stop Loss'})
                        position = None
                    elif price >= position['t2']:
                        pnl = (price - position['entry']) * position['qty']
                        capital += pnl
                        trades.append({**position, 'exit': price, 'pnl': pnl,
                                       'outcome': 'WIN', 'reason': 'Target 2'})
                        position = None
                    elif price >= position['t1']:
                        position['sl'] = position['entry']  # Trail to breakeven
                elif position['type'] == 'SELL':
                    if price >= position['sl']:
                        pnl = (position['entry'] - price) * position['qty']
                        capital += pnl
                        trades.append({**position, 'exit': price, 'pnl': pnl,
                                       'outcome': 'LOSS', 'reason': 'Stop Loss'})
                        position = None
                    elif price <= position['t2']:
                        pnl = (position['entry'] - price) * position['qty']
                        capital += pnl
                        trades.append({**position, 'exit': price, 'pnl': pnl,
                                       'outcome': 'WIN', 'reason': 'Target 2'})
                        position = None
                equity.append(round(capital, 2))
                continue

            # Generate signal
            try:
                sig = self.ensemble.predict(
                    df=chunk, symbol=symbol, timeframe=timeframe,
                    india_vix=india_vix, fii_net=0.0,
                )
                direction  = sig.get('raw_signal', 'HOLD')
                confidence = sig.get('confidence', 0)
                entry      = sig.get('entry', price)
                sl         = sig.get('stop_loss', price * 0.98)
                t1         = sig.get('target1', price * 1.03)
                t2         = sig.get('target2', price * 1.05)
                rr         = sig.get('rr_ratio', 0)

                if (direction in ['BUY', 'SELL'] and
                    confidence >= min_confidence and
                    rr >= RISK['min_rr_ratio'] and
                    position is None):

                    risk_amt  = capital * risk_pct
                    risk_per  = abs(entry - sl)
                    qty       = max(1, int(risk_amt / risk_per)) if risk_per > 0 else 1

                    position = {
                        'symbol': symbol, 'type': direction,
                        'entry': entry, 'sl': sl, 't1': t1, 't2': t2,
                        'qty': qty, 'confidence': confidence,
                        'entry_idx': i,
                    }
            except Exception:
                pass

            equity.append(round(capital, 2))

        # Close any open position at end
        if position:
            last_price = float(df['close'].iloc[-1])
            if position['type'] == 'BUY':
                pnl = (last_price - position['entry']) * position['qty']
            else:
                pnl = (position['entry'] - last_price) * position['qty']
            capital += pnl
            trades.append({**position, 'exit': last_price, 'pnl': pnl,
                           'outcome': 'WIN' if pnl > 0 else 'LOSS', 'reason': 'End'})
            equity.append(round(capital, 2))

        # Calculate stats
        pnls     = [t['pnl'] for t in trades]
        wins     = [p for p in pnls if p > 0]
        losses   = [p for p in pnls if p <= 0]
        total    = len(trades)
        win_rate = len(wins) / total * 100 if total > 0 else 0

        rets   = np.diff(equity) / np.array(equity[:-1])
        sharpe = calculate_sharpe(rets.tolist())
        mdd    = calculate_max_drawdown(equity)
        pf     = calculate_profit_factor(pnls)

        return {
            'symbol':          symbol,
            'timeframe':       timeframe,
            'initial_capital': initial_capital,
            'final_capital':   round(capital, 2),
            'total_return_pct': round((capital - initial_capital) / initial_capital * 100, 2),
            'total_trades':    total,
            'wins':            len(wins),
            'losses':          len(losses),
            'win_rate':        round(win_rate, 1),
            'avg_win':         round(np.mean(wins) if wins else 0, 2),
            'avg_loss':        round(np.mean(losses) if losses else 0, 2),
            'profit_factor':   round(pf, 2),
            'sharpe_ratio':    round(sharpe, 2),
            'max_drawdown_pct': round(mdd, 2),
            'equity_curve':    equity,
            'trades':          trades[-50:],
        }

    def run_all_symbols(self, timeframe: str = '15min') -> Dict:
        all_results = {}
        symbols = list(FO_INDICES_NSE.keys()) + list(EQUITY_STOCKS.keys())[:10]
        for sym in symbols:
            try:
                result = self.run(sym, timeframe)
                if 'error' not in result:
                    all_results[sym] = result
                    logger.info(f"{sym}: WR={result['win_rate']:.1f}% "
                                f"Return={result['total_return_pct']:.1f}% "
                                f"Sharpe={result['sharpe_ratio']:.2f}")
            except Exception as e:
                logger.error(f"Backtest error {sym}: {e}")
        return all_results

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    bt = Backtester()
    result = bt.run('NIFTY', '15min', initial_capital=500000)
    print(f"\nNIFTY 15min Backtest:")
    print(f"Win Rate:    {result['win_rate']}%")
    print(f"Total Return: {result['total_return_pct']}%")
    print(f"Sharpe Ratio: {result['sharpe_ratio']}")
    print(f"Max Drawdown: {result['max_drawdown_pct']}%")
    print(f"Profit Factor: {result['profit_factor']}")
