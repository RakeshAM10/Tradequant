# ============================================================
# TRADEQUANT — NEWS FETCHER
# Fetches headlines from MoneyControl, ET Markets RSS
# ============================================================
import logging, time
from typing import List, Dict
from datetime import datetime

logger = logging.getLogger(__name__)

NSE_NEWS_FEEDS = [
    "https://www.moneycontrol.com/rss/marketreports.xml",
    "https://economictimes.indiatimes.com/markets/rss.cms",
    "https://www.business-standard.com/rss/markets-106.rss",
]

def fetch_news_headlines(limit: int = 10) -> List[str]:
    headlines = []
    try:
        import feedparser
        for url in NSE_NEWS_FEEDS:
            try:
                feed = feedparser.parse(url)
                for entry in feed.entries[:4]:
                    headlines.append(entry.title)
            except Exception as e:
                logger.warning(f"Feed error {url}: {e}")
    except ImportError:
        logger.warning("feedparser not installed — no news data")
    return headlines[:limit]

def fetch_news_with_metadata(limit: int = 15) -> List[Dict]:
    items = []
    try:
        import feedparser
        for url in NSE_NEWS_FEEDS:
            try:
                feed = feedparser.parse(url)
                for entry in feed.entries[:5]:
                    items.append({
                        'title':     entry.title,
                        'link':      entry.get('link', ''),
                        'published': entry.get('published', datetime.now().strftime('%Y-%m-%d %H:%M')),
                        'source':    feed.feed.get('title', 'Unknown'),
                    })
            except Exception:
                pass
    except ImportError:
        pass
    return items[:limit]

def get_rbi_events() -> List[Dict]:
    """Returns upcoming RBI events (hardcoded calendar — update quarterly)"""
    return [
        {'date': '2025-08-06', 'event': 'RBI MPC Meeting', 'impact': 'HIGH'},
        {'date': '2025-10-08', 'event': 'RBI MPC Meeting', 'impact': 'HIGH'},
        {'date': '2025-12-06', 'event': 'RBI MPC Meeting', 'impact': 'HIGH'},
        {'date': '2026-02-06', 'event': 'RBI MPC Meeting', 'impact': 'HIGH'},
        {'date': '2026-04-09', 'event': 'RBI MPC Meeting', 'impact': 'HIGH'},
    ]
