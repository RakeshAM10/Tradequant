# ============================================================
# TRADEQUANT — SETUP VERIFICATION SCRIPT
# Run this first to verify everything is installed correctly
# ============================================================
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test(name, fn):
    try:
        fn()
        print(f"  ✅ {name}")
        return True
    except Exception as e:
        print(f"  ❌ {name}: {e}")
        return False

print("\n" + "="*50)
print("TRADEQUANT — SETUP VERIFICATION")
print("="*50)

passes = 0
total  = 0

print("\n[1] Core Libraries:")
libs = ['pandas','numpy','yfinance','xgboost','lightgbm',
        'catboost','sklearn','fastapi','uvicorn','pydantic']
for lib in libs:
    total += 1
    if test(lib, lambda l=lib: __import__(l)): passes += 1

print("\n[2] Optional Libraries:")
opt = ['tensorflow','torch','transformers','kiteconnect',
       'nsepython','py_vollib','shap','arch','feedparser']
for lib in opt:
    try:
        __import__(lib)
        print(f"  ✅ {lib}")
    except ImportError:
        print(f"  ⚠️  {lib} (optional — install when needed)")

print("\n[3] Data Download Test:")
total += 1
def test_yfinance():
    import yfinance as yf
    df = yf.download("^NSEI", period="5d", interval="1d", progress=False)
    assert len(df) > 0, "No data returned"
if test("yfinance NIFTY download", test_yfinance): passes += 1

print("\n[4] Feature Engineering Test:")
total += 1
def test_features():
    import pandas as pd, numpy as np
    from core.features.feature_engineer import FeatureEngineer
    dates = pd.date_range('2024-01-01', periods=200, freq='15min')
    price = 24000 + np.cumsum(np.random.randn(200) * 50)
    df = pd.DataFrame({'timestamp': dates,'open': price,'high': price*1.001,
                       'low': price*0.999,'close': price,'volume': np.random.randint(1e5,1e6,200)})
    fe = FeatureEngineer()
    result = fe.build_features(df)
    assert len(result.columns) > 50, f"Only {len(result.columns)} features"
if test("Feature engineering (70+ features)", test_features): passes += 1

print("\n[5] Database Test:")
total += 1
def test_db():
    from core.data.data_engine import DatabaseManager
    db = DatabaseManager()
    conn = db.get_connection()
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in cursor.fetchall()]
    conn.close()
    assert 'ohlcv' in tables, "ohlcv table missing"
    assert 'signals' in tables, "signals table missing"
if test("Database initialization", test_db): passes += 1

print("\n[6] Config Test:")
total += 1
def test_config():
    from config.settings import FO_INDICES, EQUITY_STOCKS, TIMEFRAMES, RISK
    assert len(FO_INDICES) >= 4
    assert len(EQUITY_STOCKS) >= 10
    assert len(TIMEFRAMES) >= 8
    assert 'max_risk_per_trade' in RISK
if test("Configuration loaded", test_config): passes += 1

print(f"\n{'='*50}")
print(f"RESULT: {passes}/{total} checks passed")
if passes == total:
    print("✅ Setup complete! Ready to run TradeQuant.")
    print("\nNext steps:")
    print("  1. python scripts/download_data.py    (30 min)")
    print("  2. python scripts/train_models.py     (3-5 hrs on Colab)")
    print("  3. python scripts/zerodha_login.py    (2 min)")
    print("  4. python start.py                    (runs the app)")
else:
    print(f"⚠️  {total-passes} checks failed. Fix issues above.")
    print("Run: pip install -r requirements.txt")
print("="*50 + "\n")
