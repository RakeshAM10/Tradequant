# ============================================================
# TRADEQUANT — FEATURE ENGINEERING ENGINE
# Calculates all 70+ features from raw OHLCV data
# ============================================================

import numpy as np
import pandas as pd
from typing import Dict, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')

# ─────────────────────────────────────────
# PURE MATH TECHNICAL INDICATORS
# (No ta-lib dependency — pure numpy/pandas)
# ─────────────────────────────────────────

def calculate_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain  = delta.clip(lower=0)
    loss  = -delta.clip(upper=0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs  = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50)

def calculate_macd(
    close: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    ema_fast   = close.ewm(span=fast, adjust=False).mean()
    ema_slow   = close.ewm(span=slow, adjust=False).mean()
    macd_line  = ema_fast - ema_slow
    signal_line= macd_line.ewm(span=signal, adjust=False).mean()
    histogram  = macd_line - signal_line
    return macd_line, signal_line, histogram

def calculate_bollinger_bands(
    close: pd.Series,
    period: int = 20,
    std_dev: float = 2.0
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    sma   = close.rolling(window=period).mean()
    std   = close.rolling(window=period).std()
    upper = sma + (std * std_dev)
    lower = sma - (std * std_dev)
    return upper, sma, lower

def calculate_atr(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14
) -> pd.Series:
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low  - close.shift(1)).abs()
    tr  = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.ewm(com=period - 1, min_periods=period).mean()
    return atr

def calculate_adx(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14
) -> pd.Series:
    atr   = calculate_atr(high, low, close, period)
    up    = high.diff()
    down  = -low.diff()
    plus_dm  = np.where((up > down) & (up > 0), up, 0)
    minus_dm = np.where((down > up) & (down > 0), down, 0)
    plus_di  = 100 * pd.Series(plus_dm, index=close.index).ewm(
        com=period-1, min_periods=period).mean() / atr.replace(0, np.nan)
    minus_di = 100 * pd.Series(minus_dm, index=close.index).ewm(
        com=period-1, min_periods=period).mean() / atr.replace(0, np.nan)
    dx = (100 * (plus_di - minus_di).abs() /
          (plus_di + minus_di).replace(0, np.nan))
    adx = dx.ewm(com=period-1, min_periods=period).mean()
    return adx.fillna(25)

def calculate_ema(close: pd.Series, period: int) -> pd.Series:
    return close.ewm(span=period, adjust=False).mean()

def calculate_sma(close: pd.Series, period: int) -> pd.Series:
    return close.rolling(window=period).mean()

def calculate_vwap(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    volume: pd.Series
) -> pd.Series:
    typical_price = (high + low + close) / 3
    vwap = (typical_price * volume).cumsum() / volume.cumsum()
    return vwap

def calculate_stochastic(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    k_period: int = 14,
    d_period: int = 3
) -> Tuple[pd.Series, pd.Series]:
    lowest_low   = low.rolling(window=k_period).min()
    highest_high = high.rolling(window=k_period).max()
    k = 100 * (close - lowest_low) / (highest_high - lowest_low).replace(0, np.nan)
    d = k.rolling(window=d_period).mean()
    return k.fillna(50), d.fillna(50)

def calculate_obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    obv = (np.sign(close.diff()) * volume).fillna(0).cumsum()
    return obv

def calculate_support_resistance(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    window: int = 20
) -> Tuple[float, float]:
    recent_high = high.tail(window).max()
    recent_low  = low.tail(window).min()
    current     = close.iloc[-1]
    distance_to_resistance = (recent_high - current) / current * 100
    distance_to_support    = (current - recent_low) / current * 100
    return recent_high, recent_low

def calculate_ichimoku(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
) -> Dict:
    tenkan   = (high.rolling(9).max() + low.rolling(9).min()) / 2
    kijun    = (high.rolling(26).max() + low.rolling(26).min()) / 2
    senkou_a = ((tenkan + kijun) / 2).shift(26)
    senkou_b = ((high.rolling(52).max() + low.rolling(52).min()) / 2).shift(26)
    chikou   = close.shift(-26)

    current = close.iloc[-1]
    above_cloud = current > max(
        senkou_a.iloc[-1] if not pd.isna(senkou_a.iloc[-1]) else 0,
        senkou_b.iloc[-1] if not pd.isna(senkou_b.iloc[-1]) else 0
    )
    return {
        'above_cloud': int(above_cloud),
        'tenkan':      tenkan.iloc[-1] if not pd.isna(tenkan.iloc[-1]) else current,
        'kijun':       kijun.iloc[-1]  if not pd.isna(kijun.iloc[-1]) else current,
    }

def calculate_williams_r(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14
) -> pd.Series:
    highest_high = high.rolling(window=period).max()
    lowest_low   = low.rolling(window=period).min()
    wr = -100 * (highest_high - close) / (highest_high - lowest_low).replace(0, np.nan)
    return wr.fillna(-50)

def calculate_cci(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 20
) -> pd.Series:
    typical = (high + low + close) / 3
    sma     = typical.rolling(window=period).mean()
    mad     = typical.rolling(window=period).apply(
        lambda x: np.abs(x - x.mean()).mean()
    )
    cci = (typical - sma) / (0.015 * mad.replace(0, np.nan))
    return cci.fillna(0)

def calculate_momentum(close: pd.Series, period: int = 10) -> pd.Series:
    return close.diff(period).fillna(0)

def calculate_roc(close: pd.Series, period: int = 10) -> pd.Series:
    return ((close - close.shift(period)) / close.shift(period).replace(0, np.nan) * 100).fillna(0)

# ─────────────────────────────────────────
# MAIN FEATURE ENGINEERING CLASS
# ─────────────────────────────────────────

class FeatureEngineer:
    def __init__(self):
        self.feature_names = []

    def build_features(
        self,
        df: pd.DataFrame,
        option_data: Optional[Dict] = None,
        sentiment_score: float = 0.0,
        india_vix: float = 14.0,
        fii_net: float = 0.0,
    ) -> pd.DataFrame:
        """
        Build all 70+ features from OHLCV + optional F&O data.
        Returns DataFrame with feature columns added.
        """
        if len(df) < 60:
            return df

        df = df.copy()
        close  = df['close']
        high   = df['high']
        low    = df['low']
        volume = df['volume']
        open_  = df['open']

        # ── PRICE FEATURES (15) ──────────────────────────
        df['returns_1d']    = close.pct_change(1).fillna(0)
        df['returns_3d']    = close.pct_change(3).fillna(0)
        df['returns_5d']    = close.pct_change(5).fillna(0)
        df['returns_10d']   = close.pct_change(10).fillna(0)
        df['returns_20d']   = close.pct_change(20).fillna(0)
        df['log_returns']   = np.log(close / close.shift(1)).fillna(0)
        df['hl_ratio']      = (high - low) / close            # Candle range
        df['oc_ratio']      = (close - open_) / open_          # Candle direction
        df['gap']           = (open_ - close.shift(1)) / close.shift(1).replace(0, np.nan)
        df['gap'].fillna(0, inplace=True)

        high_52w = close.rolling(252).max()
        low_52w  = close.rolling(252).min()
        df['dist_52w_high'] = (high_52w - close) / close
        df['dist_52w_low']  = (close - low_52w) / close
        df['price_lag1']    = close.shift(1)
        df['price_lag2']    = close.shift(2)
        df['price_lag3']    = close.shift(3)

        # ── MOVING AVERAGES (10) ─────────────────────────
        for period in [5, 10, 20, 50, 200]:
            df[f'ma{period}']      = calculate_sma(close, period)
            df[f'ema{period}']     = calculate_ema(close, period)
            df[f'price_vs_ma{period}'] = (close - df[f'ma{period}']) / df[f'ma{period}']

        df['ma20_vs_ma50']  = (df['ma20'] - df['ma50']) / df['ma50']
        df['ma50_vs_ma200'] = (df['ma50'] - df['ma200']) / df['ma200']
        df['golden_cross']  = ((df['ma20'] > df['ma50']) &
                               (df['ma20'].shift(1) <= df['ma50'].shift(1))).astype(int)
        df['death_cross']   = ((df['ma20'] < df['ma50']) &
                               (df['ma20'].shift(1) >= df['ma50'].shift(1))).astype(int)

        # ── MOMENTUM INDICATORS (12) ─────────────────────
        df['rsi_14']  = calculate_rsi(close, 14)
        df['rsi_7']   = calculate_rsi(close, 7)
        df['rsi_21']  = calculate_rsi(close, 21)
        df['rsi_oversold']   = (df['rsi_14'] < 30).astype(int)
        df['rsi_overbought'] = (df['rsi_14'] > 70).astype(int)

        macd_line, signal_line, histogram = calculate_macd(close)
        df['macd']          = macd_line
        df['macd_signal']   = signal_line
        df['macd_hist']     = histogram
        df['macd_bullish']  = ((histogram > 0) & (histogram.shift(1) <= 0)).astype(int)
        df['macd_bearish']  = ((histogram < 0) & (histogram.shift(1) >= 0)).astype(int)
        df['macd_above_signal'] = (macd_line > signal_line).astype(int)

        df['stoch_k'], df['stoch_d'] = calculate_stochastic(high, low, close)
        df['momentum_10'] = calculate_momentum(close, 10)
        df['roc_10']      = calculate_roc(close, 10)
        df['williams_r']  = calculate_williams_r(high, low, close)
        df['cci_20']      = calculate_cci(high, low, close)

        # ── VOLATILITY INDICATORS (8) ────────────────────
        bb_upper, bb_mid, bb_lower = calculate_bollinger_bands(close)
        df['bb_upper']   = bb_upper
        df['bb_mid']     = bb_mid
        df['bb_lower']   = bb_lower
        df['bb_width']   = (bb_upper - bb_lower) / bb_mid.replace(0, np.nan)
        df['bb_pct']     = (close - bb_lower) / (bb_upper - bb_lower).replace(0, np.nan)
        df['bb_squeeze'] = (df['bb_width'] < df['bb_width'].rolling(20).mean()).astype(int)
        df['near_upper_bb'] = (close >= bb_upper * 0.99).astype(int)
        df['near_lower_bb'] = (close <= bb_lower * 1.01).astype(int)

        df['atr_14']     = calculate_atr(high, low, close, 14)
        df['atr_pct']    = df['atr_14'] / close * 100
        df['adx_14']     = calculate_adx(high, low, close, 14)
        df['strong_trend'] = (df['adx_14'] > 25).astype(int)

        df['volatility_20d'] = df['returns_1d'].rolling(20).std() * np.sqrt(252) * 100

        # ── VOLUME FEATURES (8) ──────────────────────────
        df['volume_ma20']     = volume.rolling(20).mean()
        df['volume_ratio']    = volume / df['volume_ma20'].replace(0, np.nan)
        df['high_volume']     = (df['volume_ratio'] > 1.5).astype(int)
        df['obv']             = calculate_obv(close, volume)
        df['obv_ma20']        = df['obv'].rolling(20).mean()
        df['obv_signal']      = (df['obv'] > df['obv_ma20']).astype(int)
        df['vwap']            = calculate_vwap(high, low, close, volume)
        df['price_vs_vwap']   = (close - df['vwap']) / df['vwap']

        # ── ICHIMOKU (3) ─────────────────────────────────
        ichimoku = calculate_ichimoku(high, low, close)
        df['ichimoku_above_cloud'] = ichimoku['above_cloud']

        # ── SUPPORT / RESISTANCE (4) ─────────────────────
        resistance, support = calculate_support_resistance(high, low, close)
        df['resistance_level']      = resistance
        df['support_level']         = support
        df['dist_to_resistance']    = (resistance - close) / close * 100
        df['dist_to_support']       = (close - support) / close * 100
        df['near_resistance']       = (df['dist_to_resistance'] < 0.5).astype(int)
        df['near_support']          = (df['dist_to_support'] < 0.5).astype(int)

        # ── PATTERN DETECTION (5) ────────────────────────
        df['bullish_engulfing'] = (
            (open_.shift(1) > close.shift(1)) &
            (close > open_) &
            (open_ < close.shift(1)) &
            (close > open_.shift(1))
        ).astype(int)

        df['bearish_engulfing'] = (
            (close.shift(1) > open_.shift(1)) &
            (open_ > close) &
            (close < open_.shift(1)) &
            (open_ > close.shift(1))
        ).astype(int)

        df['doji'] = (
            (df['oc_ratio'].abs() < 0.001)
        ).astype(int)

        df['hammer'] = (
            (close > open_) &
            ((close - low) / (high - low + 0.0001) > 0.6) &
            (df['hl_ratio'] > 0.02)
        ).astype(int)

        df['shooting_star'] = (
            (close < open_) &
            ((high - close) / (high - low + 0.0001) > 0.6) &
            (df['hl_ratio'] > 0.02)
        ).astype(int)

        # ── MACRO / EXTERNAL FEATURES (4) ────────────────
        df['india_vix']      = india_vix
        df['vix_high']       = int(india_vix > 20)
        df['vix_low']        = int(india_vix < 13)
        df['sentiment']      = sentiment_score
        df['fii_net_norm']   = fii_net / 10000  # Normalize to -1..1 range

        # ── F&O SPECIFIC FEATURES (8) ────────────────────
        if option_data:
            df['pcr']              = option_data.get('pcr', 1.0)
            df['pcr_bullish']      = int(option_data.get('pcr', 1.0) > 1.2)
            df['pcr_bearish']      = int(option_data.get('pcr', 1.0) < 0.8)
            df['max_pain']         = option_data.get('max_pain', close.iloc[-1])
            df['dist_to_max_pain'] = (option_data.get('max_pain', close.iloc[-1]) -
                                      close.iloc[-1]) / close.iloc[-1] * 100
            df['oi_resistance']    = option_data.get('resistance', close.iloc[-1] * 1.02)
            df['oi_support']       = option_data.get('support', close.iloc[-1] * 0.98)
            df['dist_oi_resistance'] = (option_data.get('resistance', close.iloc[-1]) -
                                        close.iloc[-1]) / close.iloc[-1] * 100
        else:
            for col in ['pcr', 'pcr_bullish', 'pcr_bearish', 'max_pain',
                        'dist_to_max_pain', 'oi_resistance', 'oi_support',
                        'dist_oi_resistance']:
                df[col] = 0.0

        # ── TIME FEATURES (3) ────────────────────────────
        if 'timestamp' in df.columns:
            ts = pd.to_datetime(df['timestamp'])
            df['hour']       = ts.dt.hour
            df['day_of_week'] = ts.dt.dayofweek
            df['is_expiry']  = 0  # Updated by signal engine on expiry day

        # Fill NaN with 0
        df.fillna(0, inplace=True)
        df.replace([np.inf, -np.inf], 0, inplace=True)

        return df

    def get_feature_columns(self) -> list:
        """Returns the list of feature column names used for model training"""
        return [
            # Price
            'returns_1d', 'returns_3d', 'returns_5d', 'returns_10d', 'returns_20d',
            'log_returns', 'hl_ratio', 'oc_ratio', 'gap',
            'dist_52w_high', 'dist_52w_low',
            # MA
            'price_vs_ma5', 'price_vs_ma10', 'price_vs_ma20',
            'price_vs_ma50', 'price_vs_ma200',
            'ma20_vs_ma50', 'ma50_vs_ma200',
            'golden_cross', 'death_cross',
            # Momentum
            'rsi_14', 'rsi_7', 'rsi_21',
            'rsi_oversold', 'rsi_overbought',
            'macd', 'macd_signal', 'macd_hist',
            'macd_bullish', 'macd_bearish', 'macd_above_signal',
            'stoch_k', 'stoch_d',
            'momentum_10', 'roc_10', 'williams_r', 'cci_20',
            # Volatility
            'bb_width', 'bb_pct', 'bb_squeeze',
            'near_upper_bb', 'near_lower_bb',
            'atr_pct', 'adx_14', 'strong_trend', 'volatility_20d',
            # Volume
            'volume_ratio', 'high_volume',
            'obv_signal', 'price_vs_vwap',
            # Patterns
            'bullish_engulfing', 'bearish_engulfing',
            'doji', 'hammer', 'shooting_star',
            # Support/Resistance
            'dist_to_resistance', 'dist_to_support',
            'near_resistance', 'near_support',
            # Ichimoku
            'ichimoku_above_cloud',
            # Macro
            'india_vix', 'vix_high', 'vix_low',
            'sentiment', 'fii_net_norm',
            # F&O
            'pcr', 'pcr_bullish', 'pcr_bearish',
            'dist_to_max_pain', 'dist_oi_resistance',
            # Time
            'hour', 'day_of_week', 'is_expiry',
        ]

    def create_labels(self, df: pd.DataFrame, forward_periods: int = 1,
                      threshold: float = 0.003) -> pd.Series:
        """
        Create target labels for training:
        1 = BUY (price rises > threshold in next N candles)
        0 = HOLD
        -1 = SELL (price falls > threshold in next N candles)
        """
        future_return = df['close'].shift(-forward_periods) / df['close'] - 1
        labels = pd.Series(0, index=df.index)
        labels[future_return >  threshold] =  1
        labels[future_return < -threshold] = -1
        return labels
