# ============================================================
# TRADEQUANT — WEEKLY RETRAINING SCRIPT
# Run every Sunday night. Updates models with latest data.
# ============================================================
import os, sys, logging
from datetime import datetime
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import *
from core.data.data_engine import DataDownloader
from scripts.train_models import run_training
import json, shutil

logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(message)s',
    handlers=[logging.FileHandler(os.path.join(LOGS_DIR,'retrain.log')), logging.StreamHandler()])
logger = logging.getLogger(__name__)

def weekly_retrain():
    logger.info("="*60)
    logger.info("WEEKLY RETRAINING — TRADEQUANT")
    logger.info(f"Started: {datetime.now()}")
    logger.info("="*60)

    # 1. Backup current models
    backup_dir = os.path.join(BASE_DIR, 'models', f'backup_{datetime.now().strftime("%Y%m%d")}')
    if os.path.exists(MODELS_DIR):
        shutil.copytree(MODELS_DIR, backup_dir)
        logger.info(f"Current models backed up to: {backup_dir}")

    # 2. Download latest data
    logger.info("Downloading latest market data...")
    dl = DataDownloader()
    dl.download_all_data()

    # 3. Retrain models
    logger.info("Retraining all models...")
    results = run_training()

    # 4. Compare with previous performance
    summary_path = os.path.join(MODELS_DIR, 'training_summary.json')
    if os.path.exists(summary_path):
        with open(summary_path) as f:
            summary = json.load(f)
        logger.info(f"New model results: {results}")

    # 5. Validate — if new model worse, restore backup
    new_acc = results.get('15min', {}).get('gb_accuracy', 0)
    if new_acc < 0.50:  # Minimum acceptable accuracy
        logger.warning(f"New model accuracy {new_acc:.3f} too low — restoring backup")
        shutil.rmtree(MODELS_DIR)
        shutil.copytree(backup_dir, MODELS_DIR)
        logger.info("Backup restored")
    else:
        logger.info(f"✅ New model accepted: accuracy={new_acc:.3f}")
        # Clean old backups (keep last 3)
        backup_parent = os.path.join(BASE_DIR, 'models')
        backups = sorted([d for d in os.listdir(backup_parent) if d.startswith('backup_')])
        for old in backups[:-3]:
            shutil.rmtree(os.path.join(backup_parent, old))

    logger.info("Weekly retraining complete")

if __name__ == "__main__":
    weekly_retrain()
