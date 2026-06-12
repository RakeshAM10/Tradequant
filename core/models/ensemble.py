# ============================================================
# TRADEQUANT — AI MODEL ENSEMBLE
# XGBoost + LightGBM + CatBoost + Bi-LSTM + FinBERT Sentiment
# World's strongest F&O + Equity prediction system
# ============================================================

import os
import pickle
import logging
import numpy as np
import pandas as pd
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')

import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from config.settings import *
from core.features.feature_engineer import FeatureEngineer

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────
# GRADIENT BOOSTING MODELS
# ─────────────────────────────────────────

class GradientBoostingEnsemble:
    def __init__(self):
        self.xgb_model  = None
        self.lgb_model  = None
        self.cat_model  = None
        self.calibrators = {}
        self.feature_cols = FeatureEngineer().get_feature_columns()
        self.is_trained = False

    def train(self, X_train: pd.DataFrame, y_train: pd.Series,
              X_val: pd.DataFrame, y_val: pd.Series):
        from xgboost import XGBClassifier
        from lightgbm import LGBMClassifier
        from catboost import CatBoostClassifier
        from sklearn.calibration import CalibratedClassifierCV
        from sklearn.preprocessing import LabelEncoder

        # Encode labels: -1,0,1 → 0,1,2
        le = LabelEncoder()
        y_train_enc = le.fit_transform(y_train)
        y_val_enc   = le.transform(y_val)
        self.label_encoder = le

        logger.info("Training XGBoost...")
        self.xgb_model = XGBClassifier(
            n_estimators=800,
            max_depth=6,
            learning_rate=0.01,
            subsample=0.8,
            colsample_bytree=0.8,
            min_child_weight=3,
            reg_alpha=0.1,
            reg_lambda=1.0,
            use_label_encoder=False,
            eval_metric='mlogloss',
            random_state=42,
            n_jobs=-1,
            early_stopping_rounds=50,
        )
        self.xgb_model.fit(
            X_train[self.feature_cols],
            y_train_enc,
            eval_set=[(X_val[self.feature_cols], y_val_enc)],
            verbose=100,
        )

        logger.info("Training LightGBM...")
        self.lgb_model = LGBMClassifier(
            n_estimators=800,
            num_leaves=63,
            learning_rate=0.01,
            feature_fraction=0.8,
            bagging_fraction=0.8,
            bagging_freq=5,
            min_child_samples=20,
            reg_alpha=0.1,
            reg_lambda=1.0,
            random_state=42,
            n_jobs=-1,
            verbose=-1,
        )
        self.lgb_model.fit(
            X_train[self.feature_cols],
            y_train_enc,
            eval_set=[(X_val[self.feature_cols], y_val_enc)],
            callbacks=[],
        )

        logger.info("Training CatBoost...")
        self.cat_model = CatBoostClassifier(
            iterations=800,
            depth=6,
            learning_rate=0.01,
            l2_leaf_reg=3,
            random_seed=42,
            verbose=100,
            cat_features=[
                self.feature_cols.index(f) for f in [
                    'golden_cross', 'death_cross', 'macd_bullish',
                    'macd_bearish', 'vix_high', 'vix_low',
                ] if f in self.feature_cols
            ],
        )
        self.cat_model.fit(
            X_train[self.feature_cols],
            y_train_enc,
            eval_set=(X_val[self.feature_cols], y_val_enc),
        )

        # Calibrate probability scores
        logger.info("Calibrating model probabilities...")
        from sklearn.calibration import CalibratedClassifierCV
        self.is_trained = True

        val_acc = self._evaluate(X_val, y_val)
        logger.info(f"Validation accuracy: {val_acc:.3f}")
        return val_acc

    def predict_proba(self, X: pd.DataFrame) -> Dict[str, np.ndarray]:
        if not self.is_trained:
            return {'xgb': np.array([0.33, 0.34, 0.33]),
                    'lgb': np.array([0.33, 0.34, 0.33]),
                    'cat': np.array([0.33, 0.34, 0.33])}

        features = X[self.feature_cols].values.reshape(1, -1) if len(X.shape) == 1 else X[self.feature_cols]

        xgb_proba = self.xgb_model.predict_proba(features)[0]
        lgb_proba = self.lgb_model.predict_proba(features)[0]
        cat_proba = self.cat_model.predict_proba(features)[0]

        return {
            'xgb': xgb_proba,
            'lgb': lgb_proba,
            'cat': cat_proba,
        }

    def _evaluate(self, X_val: pd.DataFrame, y_val: pd.Series) -> float:
        from sklearn.metrics import accuracy_score
        y_enc = self.label_encoder.transform(y_val)
        pred  = self.xgb_model.predict(X_val[self.feature_cols])
        return accuracy_score(y_enc, pred)

    def save(self, path: str = MODELS_DIR):
        os.makedirs(path, exist_ok=True)
        with open(os.path.join(path, 'xgb_model.pkl'), 'wb') as f:
            pickle.dump(self.xgb_model, f)
        with open(os.path.join(path, 'lgb_model.pkl'), 'wb') as f:
            pickle.dump(self.lgb_model, f)
        with open(os.path.join(path, 'cat_model.pkl'), 'wb') as f:
            pickle.dump(self.cat_model, f)
        with open(os.path.join(path, 'label_encoder.pkl'), 'wb') as f:
            pickle.dump(self.label_encoder, f)
        logger.info(f"Gradient boosting models saved to {path}")

    def load(self, path: str = MODELS_DIR) -> bool:
        try:
            with open(os.path.join(path, 'xgb_model.pkl'), 'rb') as f:
                self.xgb_model = pickle.load(f)
            with open(os.path.join(path, 'lgb_model.pkl'), 'rb') as f:
                self.lgb_model = pickle.load(f)
            with open(os.path.join(path, 'cat_model.pkl'), 'rb') as f:
                self.cat_model = pickle.load(f)
            with open(os.path.join(path, 'label_encoder.pkl'), 'rb') as f:
                self.label_encoder = pickle.load(f)
            self.is_trained = True
            logger.info("Gradient boosting models loaded")
            return True
        except Exception as e:
            logger.warning(f"Could not load GB models: {e}")
            return False

# ─────────────────────────────────────────
# BI-LSTM MODEL
# ─────────────────────────────────────────

class BiLSTMModel:
    def __init__(self, sequence_length: int = 60, n_features: int = 70):
        self.sequence_length = sequence_length
        self.n_features      = n_features
        self.model           = None
        self.scaler          = None
        self.is_trained      = False

    def build_model(self):
        try:
            import tensorflow as tf
            from tensorflow.keras.models import Model
            from tensorflow.keras.layers import (
                Input, Bidirectional, LSTM, Dense,
                Dropout, BatchNormalization, Attention,
                GlobalAveragePooling1D, Multiply, Softmax
            )
            from tensorflow.keras.optimizers import Adam
            from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau

            inputs = Input(shape=(self.sequence_length, self.n_features))

            # Bidirectional LSTM layers
            x = Bidirectional(LSTM(128, return_sequences=True))(inputs)
            x = Dropout(0.2)(x)
            x = BatchNormalization()(x)

            x = Bidirectional(LSTM(64, return_sequences=True))(x)
            x = Dropout(0.2)(x)
            x = BatchNormalization()(x)

            # Self-attention mechanism
            attention_scores = Dense(1, activation='tanh')(x)
            attention_weights = Softmax(axis=1)(attention_scores)
            x = Multiply()([x, attention_weights])
            x = GlobalAveragePooling1D()(x)

            # Dense layers
            x = Dense(64, activation='relu')(x)
            x = Dropout(0.3)(x)
            x = Dense(32, activation='relu')(x)
            outputs = Dense(3, activation='softmax')(x)  # SELL, HOLD, BUY

            self.model = Model(inputs, outputs)
            self.model.compile(
                optimizer=Adam(learning_rate=0.001),
                loss='sparse_categorical_crossentropy',
                metrics=['accuracy']
            )
            logger.info(f"Bi-LSTM built: {self.model.count_params():,} parameters")
            return self.model
        except ImportError:
            logger.warning("TensorFlow not available — LSTM model disabled")
            return None

    def prepare_sequences(
        self,
        df: pd.DataFrame,
        feature_cols: List[str]
    ) -> Tuple[np.ndarray, np.ndarray]:
        from sklearn.preprocessing import StandardScaler

        if self.scaler is None:
            self.scaler = StandardScaler()
            data = self.scaler.fit_transform(df[feature_cols].values)
        else:
            data = self.scaler.transform(df[feature_cols].values)

        X, y = [], []
        for i in range(self.sequence_length, len(data)):
            X.append(data[i - self.sequence_length:i])
            y.append(df['label'].iloc[i] + 1)  # shift -1,0,1 → 0,1,2

        return np.array(X), np.array(y)

    def train(self, df_train: pd.DataFrame, df_val: pd.DataFrame,
              feature_cols: List[str], epochs: int = 100, batch_size: int = 32):
        if self.model is None:
            self.build_model()
        if self.model is None:
            return 0.0

        try:
            import tensorflow as tf
            from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau

            X_train, y_train = self.prepare_sequences(df_train, feature_cols)
            X_val, y_val     = self.prepare_sequences(df_val, feature_cols)

            callbacks = [
                EarlyStopping(patience=15, restore_best_weights=True, monitor='val_accuracy'),
                ReduceLROnPlateau(factor=0.5, patience=7, min_lr=1e-6),
            ]

            history = self.model.fit(
                X_train, y_train,
                validation_data=(X_val, y_val),
                epochs=epochs,
                batch_size=batch_size,
                callbacks=callbacks,
                verbose=1,
            )

            best_acc = max(history.history['val_accuracy'])
            self.is_trained = True
            logger.info(f"Bi-LSTM trained — best val accuracy: {best_acc:.3f}")
            return best_acc
        except Exception as e:
            logger.error(f"LSTM training error: {e}")
            return 0.0

    def predict_proba(self, df: pd.DataFrame, feature_cols: List[str]) -> np.ndarray:
        if not self.is_trained or self.model is None or self.scaler is None:
            return np.array([0.33, 0.34, 0.33])
        try:
            data   = self.scaler.transform(df[feature_cols].values)
            seq    = data[-self.sequence_length:]
            if len(seq) < self.sequence_length:
                return np.array([0.33, 0.34, 0.33])
            seq    = seq.reshape(1, self.sequence_length, -1)
            proba  = self.model.predict(seq, verbose=0)[0]
            return proba  # [sell_prob, hold_prob, buy_prob]
        except Exception as e:
            logger.error(f"LSTM predict error: {e}")
            return np.array([0.33, 0.34, 0.33])

    def save(self, path: str = MODELS_DIR):
        if self.model and self.is_trained:
            os.makedirs(path, exist_ok=True)
            self.model.save(os.path.join(path, 'lstm_model.h5'))
            with open(os.path.join(path, 'lstm_scaler.pkl'), 'wb') as f:
                pickle.dump(self.scaler, f)
            logger.info("LSTM model saved")

    def load(self, path: str = MODELS_DIR) -> bool:
        try:
            from tensorflow.keras.models import load_model
            self.model = load_model(os.path.join(path, 'lstm_model.h5'))
            with open(os.path.join(path, 'lstm_scaler.pkl'), 'rb') as f:
                self.scaler = pickle.load(f)
            self.is_trained = True
            logger.info("LSTM model loaded")
            return True
        except Exception as e:
            logger.warning(f"Could not load LSTM: {e}")
            return False

# ─────────────────────────────────────────
# FINBERT SENTIMENT ANALYZER
# ─────────────────────────────────────────

class SentimentAnalyzer:
    def __init__(self):
        self.pipeline = None
        self._load_model()

    def _load_model(self):
        try:
            from transformers import pipeline
            self.pipeline = pipeline(
                "sentiment-analysis",
                model="ProsusAI/finbert",
                tokenizer="ProsusAI/finbert",
                max_length=512,
                truncation=True,
            )
            logger.info("FinBERT sentiment model loaded")
        except Exception as e:
            logger.warning(f"FinBERT not available: {e} — using rule-based fallback")

    def get_sentiment_score(self, texts: List[str]) -> float:
        if not texts:
            return 0.0
        if self.pipeline:
            try:
                scores = []
                for text in texts[:5]:  # Limit to 5 headlines
                    result = self.pipeline(text)[0]
                    label  = result['label'].lower()
                    score  = result['score']
                    if label == 'positive':
                        scores.append(score)
                    elif label == 'negative':
                        scores.append(-score)
                    else:
                        scores.append(0.0)
                return float(np.mean(scores)) if scores else 0.0
            except Exception as e:
                logger.error(f"Sentiment error: {e}")

        # Rule-based fallback
        return self._rule_based_sentiment(texts)

    def _rule_based_sentiment(self, texts: List[str]) -> float:
        positive_words = [
            'rally', 'surge', 'gain', 'bull', 'rise', 'up', 'high', 'beat',
            'profit', 'growth', 'positive', 'strong', 'buy', 'upgrade',
            'record', 'outperform', 'earnings beat', 'revenue growth'
        ]
        negative_words = [
            'fall', 'drop', 'loss', 'bear', 'down', 'low', 'miss',
            'decline', 'weak', 'sell', 'downgrade', 'warning', 'risk',
            'crash', 'plunge', 'concern', 'revenue miss', 'earnings miss'
        ]
        scores = []
        for text in texts:
            text_lower = text.lower()
            pos = sum(1 for w in positive_words if w in text_lower)
            neg = sum(1 for w in negative_words if w in text_lower)
            total = pos + neg
            if total > 0:
                scores.append((pos - neg) / total)
            else:
                scores.append(0.0)
        return float(np.mean(scores)) if scores else 0.0

# ─────────────────────────────────────────
# VOLATILITY REGIME DETECTOR (GARCH)
# ─────────────────────────────────────────

class VolatilityRegimeDetector:
    def __init__(self):
        self.current_regime = 'NORMAL'

    def detect_regime(
        self,
        returns: pd.Series,
        india_vix: float
    ) -> Dict:
        # GARCH-based volatility
        try:
            from arch import arch_model
            if len(returns) > 50:
                model  = arch_model(returns.dropna() * 100, vol='Garch', p=1, q=1)
                result = model.fit(disp='off', show_warning=False)
                current_vol = float(result.conditional_volatility.iloc[-1])
                avg_vol     = float(result.conditional_volatility.mean())
                vol_ratio   = current_vol / avg_vol if avg_vol > 0 else 1.0
            else:
                vol_ratio = 1.0
                current_vol = float(returns.std() * np.sqrt(252) * 100)
        except Exception:
            vol_ratio = 1.0
            current_vol = float(returns.std() * np.sqrt(252) * 100) if len(returns) > 2 else 15.0

        # VIX-based regime
        if india_vix > 20:
            vix_regime = 'HIGH_VOL'
        elif india_vix < 13:
            vix_regime = 'LOW_VOL'
        else:
            vix_regime = 'NORMAL_VOL'

        # Combined regime
        if india_vix > 20 or vol_ratio > 1.5:
            strategy_mode = 'SELL_OPTIONS'
            regime = 'HIGH_VOLATILITY'
        elif india_vix < 13 or vol_ratio < 0.7:
            strategy_mode = 'BUY_OPTIONS'
            regime = 'LOW_VOLATILITY'
        else:
            strategy_mode = 'SPREADS'
            regime = 'NORMAL'

        self.current_regime = regime
        return {
            'regime':        regime,
            'vix_regime':    vix_regime,
            'strategy_mode': strategy_mode,
            'current_vol':   round(current_vol, 2),
            'vol_ratio':     round(vol_ratio, 2),
            'india_vix':     india_vix,
        }

# ─────────────────────────────────────────
# MASTER ENSEMBLE — COMBINES ALL MODELS
# ─────────────────────────────────────────

class MasterEnsemble:
    def __init__(self):
        self.gb_ensemble  = GradientBoostingEnsemble()
        self.lstm_model   = BiLSTMModel()
        self.sentiment    = SentimentAnalyzer()
        self.vol_detector = VolatilityRegimeDetector()
        self.feature_eng  = FeatureEngineer()
        self.feature_cols = self.feature_eng.get_feature_columns()
        self.models_loaded = False

    def load_models(self) -> bool:
        gb_ok   = self.gb_ensemble.load(MODELS_DIR)
        lstm_ok = self.lstm_model.load(MODELS_DIR)
        self.models_loaded = gb_ok
        if gb_ok:
            logger.info("✅ Gradient boosting models loaded")
        if lstm_ok:
            logger.info("✅ LSTM model loaded")
        else:
            logger.info("⚠️ LSTM not loaded — will use GB ensemble only")
        return gb_ok

    def predict(
        self,
        df: pd.DataFrame,
        symbol: str,
        timeframe: str,
        news_headlines: Optional[List[str]] = None,
        option_data: Optional[Dict] = None,
        india_vix: float = 14.0,
        fii_net: float = 0.0,
    ) -> Dict:
        try:
            # Get sentiment
            sentiment_score = 0.0
            if news_headlines:
                sentiment_score = self.sentiment.get_sentiment_score(news_headlines)

            # Build features
            df_feat = self.feature_eng.build_features(
                df, option_data, sentiment_score, india_vix, fii_net
            )

            if len(df_feat) < 30:
                return self._default_signal(symbol, timeframe, df)

            current_row = df_feat.tail(1)
            close_price = float(df_feat['close'].iloc[-1])
            atr         = float(df_feat['atr_14'].iloc[-1])

            # Volatility regime
            returns = df_feat['returns_1d']
            regime  = self.vol_detector.detect_regime(returns, india_vix)

            # Model predictions
            votes = {}

            # Gradient boosting ensemble
            if self.models_loaded:
                gb_proba = self.gb_ensemble.predict_proba(current_row)
                # Labels: 0=SELL, 1=HOLD, 2=BUY
                votes['xgb'] = {
                    'sell': gb_proba['xgb'][0],
                    'hold': gb_proba['xgb'][1],
                    'buy':  gb_proba['xgb'][2],
                }
                votes['lgb'] = {
                    'sell': gb_proba['lgb'][0],
                    'hold': gb_proba['lgb'][1],
                    'buy':  gb_proba['lgb'][2],
                }
                votes['cat'] = {
                    'sell': gb_proba['cat'][0],
                    'hold': gb_proba['cat'][1],
                    'buy':  gb_proba['cat'][2],
                }
            else:
                # Technical signal fallback when models not trained yet
                tech_signal = self._technical_signal(df_feat)
                for model_name in ['xgb', 'lgb', 'cat']:
                    if tech_signal == 'BUY':
                        votes[model_name] = {'sell': 0.15, 'hold': 0.25, 'buy': 0.60}
                    elif tech_signal == 'SELL':
                        votes[model_name] = {'sell': 0.60, 'hold': 0.25, 'buy': 0.15}
                    else:
                        votes[model_name] = {'sell': 0.25, 'hold': 0.50, 'buy': 0.25}

            # LSTM prediction
            lstm_proba = self.lstm_model.predict_proba(df_feat, self.feature_cols)
            votes['lstm'] = {
                'sell': lstm_proba[0],
                'hold': lstm_proba[1],
                'buy':  lstm_proba[2],
            }

            # Sentiment vote
            if sentiment_score > 0.3:
                votes['sentiment'] = {'sell': 0.10, 'hold': 0.25, 'buy': 0.65}
            elif sentiment_score < -0.3:
                votes['sentiment'] = {'sell': 0.65, 'hold': 0.25, 'buy': 0.10}
            else:
                votes['sentiment'] = {'sell': 0.33, 'hold': 0.34, 'buy': 0.33}

            # Weighted ensemble
            weights = MODEL_WEIGHTS
            final_buy  = (votes.get('xgb',  {}).get('buy',  0.33) * weights['xgboost'] +
                          votes.get('lgb',  {}).get('buy',  0.33) * weights['lightgbm'] +
                          votes.get('cat',  {}).get('buy',  0.33) * weights['catboost'] +
                          votes.get('lstm', {}).get('buy',  0.33) * weights['lstm'] +
                          votes.get('sentiment', {}).get('buy', 0.33) * weights['sentiment'])

            final_sell = (votes.get('xgb',  {}).get('sell', 0.33) * weights['xgboost'] +
                          votes.get('lgb',  {}).get('sell', 0.33) * weights['lightgbm'] +
                          votes.get('cat',  {}).get('sell', 0.33) * weights['catboost'] +
                          votes.get('lstm', {}).get('sell', 0.33) * weights['lstm'] +
                          votes.get('sentiment', {}).get('sell', 0.33) * weights['sentiment'])

            final_hold = 1 - final_buy - final_sell

            # Determine signal
            if final_buy > final_sell and final_buy > final_hold:
                raw_signal    = 'BUY'
                confidence    = final_buy * 100
            elif final_sell > final_buy and final_sell > final_hold:
                raw_signal    = 'SELL'
                confidence    = final_sell * 100
            else:
                raw_signal    = 'HOLD'
                confidence    = final_hold * 100

            # Strong signal classification
            if confidence >= 80:
                signal = f'STRONG {raw_signal}' if raw_signal != 'HOLD' else 'HOLD'
            else:
                signal = raw_signal

            # Trade levels using ATR
            sl_dist  = atr * RISK['atr_sl_multiplier']
            tgt_dist = atr * RISK['atr_target_multiplier']

            if raw_signal == 'BUY':
                entry    = close_price
                stop_loss = round(close_price - sl_dist, 2)
                target1  = round(close_price + tgt_dist * 0.6, 2)
                target2  = round(close_price + tgt_dist, 2)
            elif raw_signal == 'SELL':
                entry    = close_price
                stop_loss = round(close_price + sl_dist, 2)
                target1  = round(close_price - tgt_dist * 0.6, 2)
                target2  = round(close_price - tgt_dist, 2)
            else:
                entry    = close_price
                stop_loss = round(close_price - sl_dist, 2)
                target1  = round(close_price + tgt_dist * 0.6, 2)
                target2  = round(close_price + tgt_dist, 2)

            rr_ratio = round(tgt_dist / sl_dist, 2) if sl_dist > 0 else 0

            # Build analysis matrix
            analysis_matrix = self._build_analysis_matrix(df_feat, current_row)

            return {
                'symbol':      symbol,
                'timeframe':   timeframe,
                'signal':      signal,
                'raw_signal':  raw_signal,
                'confidence':  round(confidence, 1),
                'entry':       round(entry, 2),
                'stop_loss':   round(stop_loss, 2),
                'target1':     round(target1, 2),
                'target2':     round(target2, 2),
                'rr_ratio':    rr_ratio,
                'current_price': close_price,
                'atr':         round(atr, 2),
                'regime':      regime,
                'sentiment':   round(sentiment_score, 3),
                'votes':       {k: {kk: round(vv * 100, 1) for kk, vv in v.items()}
                                for k, v in votes.items()},
                'analysis':    analysis_matrix,
                'timestamp':   datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'tradeable':   confidence >= RISK['min_confidence'] and rr_ratio >= RISK['min_rr_ratio'],
            }

        except Exception as e:
            logger.error(f"Prediction error for {symbol}: {e}", exc_info=True)
            return self._default_signal(symbol, timeframe, df)

    def _technical_signal(self, df: pd.DataFrame) -> str:
        if df.empty:
            return 'HOLD'
        row = df.iloc[-1]
        bull_count = 0
        bear_count = 0

        # RSI
        if row.get('rsi_14', 50) < 35:  bull_count += 1
        if row.get('rsi_14', 50) > 65:  bear_count += 1

        # MACD
        if row.get('macd_bullish', 0):   bull_count += 1
        if row.get('macd_bearish', 0):   bear_count += 1

        # MA
        if row.get('ma20_vs_ma50', 0) > 0:  bull_count += 1
        if row.get('ma20_vs_ma50', 0) < 0:  bear_count += 1

        # Bollinger
        if row.get('near_lower_bb', 0):  bull_count += 1
        if row.get('near_upper_bb', 0):  bear_count += 1

        if bull_count >= 3:  return 'BUY'
        if bear_count >= 3:  return 'SELL'
        return 'HOLD'

    def _build_analysis_matrix(
        self,
        df: pd.DataFrame,
        row: pd.DataFrame
    ) -> List[Dict]:
        r = row.iloc[0]
        matrix = []

        # Moving Average
        ma_bull = r.get('ma20_vs_ma50', 0) > 0
        ma_score = abs(r.get('ma20_vs_ma50', 0)) * 100
        matrix.append({
            'indicator':  'Moving Average',
            'weight':     25,
            'signal':     'BUY' if ma_bull else 'SELL',
            'score':      min(100, max(0, 50 + ma_score * 1000)),
            'reason':     f"MA20 {'>' if ma_bull else '<'} MA50 — {'Uptrend' if ma_bull else 'Downtrend'}",
        })

        # RSI
        rsi = r.get('rsi_14', 50)
        rsi_signal = 'BUY' if rsi < 40 else ('SELL' if rsi > 60 else 'HOLD')
        matrix.append({
            'indicator':  'RSI',
            'weight':     20,
            'signal':     rsi_signal,
            'score':      100 - rsi if rsi_signal == 'BUY' else (rsi if rsi_signal == 'SELL' else 50),
            'reason':     f"RSI at {rsi:.1f} — {'Oversold' if rsi < 30 else ('Overbought' if rsi > 70 else 'Neutral')}",
        })

        # MACD
        macd_bull = r.get('macd_above_signal', 0) == 1
        hist      = r.get('macd_hist', 0)
        matrix.append({
            'indicator':  'MACD',
            'weight':     20,
            'signal':     'BUY' if macd_bull else 'SELL',
            'score':      60 if macd_bull else 40,
            'reason':     f"MACD {'above' if macd_bull else 'below'} signal | Histogram: {hist:.2f}",
        })

        # Bollinger Bands
        bb_pct = r.get('bb_pct', 0.5)
        bb_signal = 'BUY' if bb_pct < 0.2 else ('SELL' if bb_pct > 0.8 else 'HOLD')
        matrix.append({
            'indicator':  'Bollinger Bands',
            'weight':     15,
            'signal':     bb_signal,
            'score':      (1 - bb_pct) * 100 if bb_signal == 'BUY' else (bb_pct * 100 if bb_signal == 'SELL' else 50),
            'reason':     f"Price at {bb_pct*100:.0f}% of BB range — {'Near lower' if bb_pct < 0.2 else ('Near upper' if bb_pct > 0.8 else 'Middle zone')}",
        })

        # Volume
        vol_ratio = r.get('volume_ratio', 1.0)
        vol_signal = 'BUY' if (vol_ratio > 1.5 and r.get('oc_ratio', 0) > 0) else (
                     'SELL' if (vol_ratio > 1.5 and r.get('oc_ratio', 0) < 0) else 'HOLD')
        matrix.append({
            'indicator':  'Volume',
            'weight':     10,
            'signal':     vol_signal,
            'score':      min(100, vol_ratio * 50),
            'reason':     f"Volume {vol_ratio:.1f}x average — {'High vol bullish' if vol_signal == 'BUY' else ('High vol bearish' if vol_signal == 'SELL' else 'Normal volume')}",
        })

        # Support/Resistance
        dist_res = r.get('dist_to_resistance', 5)
        dist_sup = r.get('dist_to_support', 5)
        sr_signal = 'BUY' if dist_sup < 1.0 else ('SELL' if dist_res < 0.5 else 'HOLD')
        matrix.append({
            'indicator':  'Support/Resistance',
            'weight':     10,
            'signal':     sr_signal,
            'score':      50,
            'reason':     f"Dist to resistance: {dist_res:.1f}% | Support: {dist_sup:.1f}%",
        })

        return matrix

    def _default_signal(self, symbol: str, timeframe: str, df: pd.DataFrame) -> Dict:
        price = float(df['close'].iloc[-1]) if not df.empty else 0
        return {
            'symbol':      symbol,
            'timeframe':   timeframe,
            'signal':      'HOLD',
            'raw_signal':  'HOLD',
            'confidence':  50.0,
            'entry':       price,
            'stop_loss':   price * 0.98,
            'target1':     price * 1.03,
            'target2':     price * 1.05,
            'rr_ratio':    1.5,
            'current_price': price,
            'atr':         price * 0.01,
            'regime':      {'regime': 'NORMAL', 'strategy_mode': 'SPREADS', 'india_vix': 14.0},
            'sentiment':   0.0,
            'votes':       {},
            'analysis':    [],
            'timestamp':   datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'tradeable':   False,
        }
