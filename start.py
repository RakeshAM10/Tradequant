# ============================================================
# TRADEQUANT — MAIN STARTUP SCRIPT
# Run this every morning at 9:00 AM
# Usage: python start.py
# ============================================================
import os, sys, threading, time, logging, subprocess
import codecs
if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
if sys.stderr.encoding.lower() != 'utf-8':
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

from datetime import datetime

sys.path.append(os.path.abspath(os.path.dirname(__file__)))
from config.settings import *

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOGS_DIR, 'startup.log'), encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def ensure_dirs():
    dirs = [DATA_DIR, MODELS_DIR, LOGS_DIR,
            os.path.join(DATA_DIR,'equity'),
            os.path.join(DATA_DIR,'fo'),
            os.path.join(DATA_DIR,'live')]
    for d in dirs:
        os.makedirs(d, exist_ok=True)

def start_api_server():
    logger.info("Starting FastAPI server on port 8000...")
    import uvicorn
    from api.main import app
    uvicorn.run(app, host=API_HOST, port=API_PORT, log_level="info")

def start_signal_engine():
    # Signal Engine loops are managed directly inside api_lite.py's startup events
    while True:
        time.sleep(3600)

def print_banner():
    banner = """
╔══════════════════════════════════════════════════════════╗
║          TRADEQUANT — AI TRADING SYSTEM v1.0             ║
║     World's No.1 F&O + Equity Prediction Platform        ║
╠══════════════════════════════════════════════════════════╣
║  Mode:     {:<48}║
║  Capital:  ₹{:<47}║
║  Symbols:  {:<48}║
║  Started:  {:<48}║
╚══════════════════════════════════════════════════════════╝
    """.format(
        TRADING_MODE,
        f"{RISK['capital']:,.0f}",
        f"{len(FO_INDICES)} indices + {len(EQUITY_STOCKS)} stocks",
        datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')
    )
    print(banner)

def check_requirements():
    required = ['yfinance','pandas','numpy','fastapi','uvicorn']
    missing = []
    for pkg in required:
        try:
            __import__(pkg)
        except ImportError:
            missing.append(pkg)
    if missing:
        logger.error(f"Missing packages: {missing}")
        logger.error(f"Run: pip install {' '.join(missing)}")
        return False
    return True

def main():
    ensure_dirs()
    print_banner()

    if not check_requirements():
        sys.exit(1)

    # Check if models exist
    models_exist = os.path.exists(os.path.join(MODELS_DIR, 'xgb_model.pkl'))
    if not models_exist:
        logger.warning("⚠️  No trained models found!")
        logger.warning("   Run: python scripts/download_data.py")
        logger.warning("   Then: python scripts/train_models.py")
        logger.warning("   Continuing with technical signal fallback...")

    logger.info(f"Trading mode: {TRADING_MODE}")
    if TRADING_MODE == 'LIVE':
        logger.info("⚠️  LIVE MODE — Real money will be used!")
        confirm = input("Type 'YES' to confirm live trading: ")
        if confirm != 'YES':
            logger.info("Live trading cancelled")
            sys.exit(0)

    # Start API server in background thread
    api_thread = threading.Thread(target=start_api_server, daemon=True)
    api_thread.start()
    time.sleep(3)  # Wait for API to start

    logger.info("✅ API server running at http://localhost:8000")
    logger.info("✅ API docs at http://localhost:8000/docs")
    logger.info("✅ Frontend: start React app in /frontend folder")

    # Start signal engine in main thread
    start_signal_engine()

if __name__ == "__main__":
    main()
