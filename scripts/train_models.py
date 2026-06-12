# ============================================================
# TRADEQUANT — MODEL TRAINING SCRIPT
# ============================================================
import os, sys, logging, warnings
import numpy as np
import pandas as pd
from datetime import datetime
from sklearn.model_selection import TimeSeriesSplit
warnings.filterwarnings('ignore')

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import *
from core.data.data_engine import DataDownloader
from core.features.feature_engineer import FeatureEngineer
from core.models.ensemble import GradientBoostingEnsemble, BiLSTMModel

logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s',
    handlers=[logging.FileHandler(os.path.join(LOGS_DIR,'training.log')), logging.StreamHandler()])
logger = logging.getLogger(__name__)

class TrainingDataBuilder:
    def __init__(self):
        self.downloader  = DataDownloader()
        self.feature_eng = FeatureEngineer()

    def build_dataset(self, symbols, timeframe='15min', forward_periods=1, threshold=0.003):
        all_dfs = []
        for symbol in symbols:
            logger.info(f"Building features: {symbol}/{timeframe}")
            try:
                df = self.downloader.get_ohlcv(symbol, timeframe, limit=2000)
                if df is None or len(df) < 100:
                    continue
                df_feat = self.feature_eng.build_features(df)
                df_feat['label'] = self.feature_eng.create_labels(df_feat, forward_periods, threshold)
                df_feat['symbol'] = symbol
                df_feat.dropna(inplace=True)
                all_dfs.append(df_feat)
                logger.info(f"  {symbol}: {len(df_feat)} rows | BUY:{(df_feat['label']==1).sum()} SELL:{(df_feat['label']==-1).sum()}")
            except Exception as e:
                logger.error(f"Error {symbol}: {e}")
        if not all_dfs:
            raise ValueError("No training data")
        full = pd.concat(all_dfs, ignore_index=True)
        full['timestamp'] = pd.to_datetime(full['timestamp'])
        full.sort_values('timestamp', inplace=True)
        full.reset_index(drop=True, inplace=True)
        logger.info(f"Total: {len(full)} samples")
        return full

def train_gradient_boosting(df, feature_cols):
    logger.info("Training Gradient Boosting Ensemble...")
    X = df[feature_cols]
    y = df['label']
    tscv = TimeSeriesSplit(n_splits=3)
    accs = []
    for fold,(ti,vi) in enumerate(tscv.split(X)):
        gb = GradientBoostingEnsemble()
        acc = gb.train(X.iloc[ti], y.iloc[ti], X.iloc[vi], y.iloc[vi])
        accs.append(acc)
        logger.info(f"  Fold {fold+1}: {acc:.3f}")
    logger.info(f"Walk-forward mean: {np.mean(accs):.3f}")
    split = int(len(X)*0.8)
    final = GradientBoostingEnsemble()
    final_acc = final.train(X.iloc[:split], y.iloc[:split], X.iloc[split:], y.iloc[split:])
    final.save(MODELS_DIR)
    logger.info(f"Final accuracy: {final_acc:.3f}")
    return {'model': final, 'accuracy': final_acc, 'walk_forward': np.mean(accs)}

def train_lstm(df, feature_cols):
    logger.info("Training Bi-LSTM Model...")
    split = int(len(df)*0.8)
    lstm = BiLSTMModel(sequence_length=60, n_features=len(feature_cols))
    lstm.build_model()
    if lstm.model is None:
        logger.warning("TensorFlow unavailable — skipping LSTM")
        return {'accuracy': 0, 'skipped': True}
    acc = lstm.train(df.iloc[:split].copy(), df.iloc[split:].copy(), feature_cols, epochs=100, batch_size=64)
    lstm.save(MODELS_DIR)
    logger.info(f"LSTM accuracy: {acc:.3f}")
    return {'model': lstm, 'accuracy': acc}

def run_training():
    logger.info("="*60)
    logger.info("TRADEQUANT — FULL MODEL TRAINING PIPELINE")
    logger.info("="*60)
    os.makedirs(MODELS_DIR, exist_ok=True)
    builder      = TrainingDataBuilder()
    feature_eng  = FeatureEngineer()
    feature_cols = feature_eng.get_feature_columns()
    
    # Train on all F&O indices and equity stocks configured in settings
    symbols = list(FO_INDICES) + list(EQUITY_STOCKS.keys())
    results = {}

    for timeframe in ['15min', '1hr', '1day']:
        logger.info(f"\nTimeframe: {timeframe}")
        try:
            df = builder.build_dataset(symbols, timeframe=timeframe)
            if len(df) < 200:
                continue
            gb = train_gradient_boosting(df, feature_cols)
            tf_dir = os.path.join(MODELS_DIR, timeframe)
            os.makedirs(tf_dir, exist_ok=True)
            gb['model'].save(tf_dir)
            results[timeframe] = {'gb_accuracy': gb['accuracy'], 'samples': len(df)}
        except Exception as e:
            logger.error(f"Failed {timeframe}: {e}", exc_info=True)

    logger.info("\nTraining LSTM on 15min data...")
    try:
        df15 = builder.build_dataset(symbols, timeframe='15min')
        lstm = train_lstm(df15, feature_cols)
        results['lstm'] = {'accuracy': lstm.get('accuracy', 0)}
    except Exception as e:
        logger.error(f"LSTM error: {e}")

    import json
    with open(os.path.join(MODELS_DIR,'training_summary.json'),'w') as f:
        json.dump({'trained_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                   'symbols': symbols, 'results': results}, f, indent=2)

    logger.info("\n=== TRAINING COMPLETE ===")
    for tf, res in results.items():
        logger.info(f"  {tf}: accuracy={res.get('gb_accuracy',res.get('accuracy',0)):.3f}")
    logger.info(f"Models saved: {MODELS_DIR}")
    return results

if __name__ == "__main__":
    run_training()
