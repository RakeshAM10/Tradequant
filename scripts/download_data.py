# ============================================================
# TRADEQUANT — DATA DOWNLOAD SCRIPT
# Run this once before training
# ============================================================
import os, sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.data.data_engine import DataDownloader
import logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(message)s')

if __name__ == "__main__":
    print("="*60)
    print("TRADEQUANT — DOWNLOADING ALL NSE DATA")
    print("This will take 15-30 minutes. Do not interrupt.")
    print("="*60)
    dl = DataDownloader()
    dl.download_all_data()
    print("\n✅ Download complete. Run train_models.py next.")
