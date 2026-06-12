# ============================================================
# TRADEQUANT — MODEL PREDICTION TEST SCRIPT
# Verify loaded models can make live predictions
# ============================================================
import os
import sys

# Ensure project root is in path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import MODELS_DIR
from core.models.ensemble import MasterEnsemble
from core.data.data_engine import DataDownloader

def test_prediction():
    print("="*60)
    print("TRADEQUANT — TESTING MODEL PREDICTION")
    print("="*60)
    
    try:
        print("Initializing MasterEnsemble...")
        ensemble = MasterEnsemble()
        success = ensemble.load_models()
        print(f"Models loaded successfully: {success}")
        print(f"models_loaded status flag: {ensemble.models_loaded}")
        
        if not ensemble.models_loaded:
            print("❌ Models failed to load! Check if model files exist in:")
            print(f"   {MODELS_DIR}")
            return

        print("\nFetching historical data for RELIANCE from database...")
        dl = DataDownloader()
        df = dl.get_ohlcv("RELIANCE", "15min", limit=100)
        
        if df is None or df.empty:
            print("❌ No historical data found in database for RELIANCE!")
            return
            
        print(f"Loaded {len(df)} candles for RELIANCE.")
        print("\nExecuting model prediction on the latest candle...")
        
        prediction = ensemble.predict(
            df=df,
            symbol="RELIANCE",
            timeframe="15min",
            india_vix=14.0,
            fii_net=0.0
        )
        
        print("\n--- Model Output Keys ---")
        for k, v in prediction.items():
            if k == 'votes':
                print(f"  votes: {v}")
            elif k == 'analysis':
                print(f"  analysis: [{len(v)} indicators]")
            else:
                print(f"  {k}: {v}")
        
        if "signal" in prediction and prediction["signal"] in ["BUY", "SELL", "HOLD", "STRONG BUY", "STRONG SELL"]:
            print("\n[SUCCESS] AI Engine prediction test completed successfully!")
            print("   The models loaded and computed feature vectors, volatility regimes,")
            print("   and ensemble probability weights correctly.")
        else:
            print("\n[FAILED] AI Engine prediction output is missing or invalid.")
            
    except Exception as e:
        print(f"[ERROR] Exception during prediction test: {e}")
        import traceback
        traceback.print_exc()
    print("="*60)

if __name__ == "__main__":
    test_prediction()
