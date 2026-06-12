# -*- coding: utf-8 -*-
"""Debug script: compare yfinance real-time prices with what the backend API is serving."""
import sys, codecs
if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'replace')
if sys.stderr.encoding.lower() != 'utf-8':
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'replace')

import yfinance as yf
import pandas as pd
import requests
import json
from datetime import datetime

print("=" * 70)
print(f"DEBUG PRICE CHECK - {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
print("=" * 70)

# 1. Fetch REAL prices from yfinance (1-min candle)
tickers = ['RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS', 'INFY.NS', 'ITC.NS', '^NSEI', '^NSEBANK']
name_map = {
    'RELIANCE.NS': 'RELIANCE', 'TCS.NS': 'TCS', 'HDFCBANK.NS': 'HDFCBANK',
    'INFY.NS': 'INFY', 'ITC.NS': 'ITC', '^NSEI': 'NIFTY', '^NSEBANK': 'BANKNIFTY'
}

print("\n--- YFINANCE REAL-TIME (1-min candle) ---")
df = yf.download(' '.join(tickers), period='1d', interval='1m', progress=False, auto_adjust=True)
yf_prices = {}
if df is not None and not df.empty:
    last = df.iloc[-1]
    ts = df.index[-1]
    print(f"Last candle timestamp: {ts}")
    for t in tickers:
        try:
            close_col = ('Close', t)
            if close_col in df.columns:
                price = float(last[close_col])
                yf_prices[name_map[t]] = price
                print(f"  {name_map[t]:12s}: {price:,.2f}")
        except Exception as e:
            print(f"  {name_map[t]:12s}: ERROR - {e}")
else:
    print("  No data returned from yfinance!")

# 2. Fetch prices from the backend API watchlist
print("\n--- BACKEND API /market/watchlist ---")
api_prices = {}
try:
    resp = requests.get("http://localhost:8000/market/watchlist", timeout=10)
    if resp.status_code == 200:
        watchlist = resp.json()
        for item in watchlist:
            sym = item.get('symbol', '')
            price = item.get('price', 0)
            api_prices[sym] = price
            print(f"  {sym:12s}: {price:,.2f}")
    else:
        print(f"  HTTP {resp.status_code}")
except Exception as e:
    print(f"  Connection error: {e}")

# 3. Fetch prices from the backend API indices
print("\n--- BACKEND API /market/indices ---")
try:
    resp = requests.get("http://localhost:8000/market/indices", timeout=10)
    if resp.status_code == 200:
        indices = resp.json()
        for name, data in indices.items():
            price = data.get('price', 0)
            api_prices[name] = price
            print(f"  {name:12s}: {price:,.2f}")
    else:
        print(f"  HTTP {resp.status_code}")
except Exception as e:
    print(f"  Connection error: {e}")

# 4. Compare
print("\n--- COMPARISON: yfinance vs API ---")
print(f"  {'Symbol':12s} {'yfinance':>12s} {'API':>12s} {'Diff':>10s} {'Diff%':>8s}")
print(f"  {'-'*12} {'-'*12} {'-'*12} {'-'*10} {'-'*8}")
for sym in yf_prices:
    yf_p = yf_prices[sym]
    api_p = api_prices.get(sym, 0)
    diff = api_p - yf_p
    diff_pct = (diff / yf_p * 100) if yf_p else 0
    flag = "WRONG" if abs(diff_pct) > 2 else "OK"
    print(f"  {sym:12s} {yf_p:12,.2f} {api_p:12,.2f} {diff:10,.2f} {diff_pct:7.2f}%  {flag}")

# 5. Check OHLCV chart data
print("\n--- BACKEND API /market/ohlcv/RELIANCE/1day (last 5 candles) ---")
try:
    resp = requests.get("http://localhost:8000/market/ohlcv/RELIANCE/1day?limit=5", timeout=10)
    if resp.status_code == 200:
        data = resp.json()
        for candle in data.get('data', []):
            ts = candle.get('timestamp', candle.get('date', ''))
            c = candle.get('close', 0)
            print(f"  {ts}  Close: {c:,.2f}")
    else:
        print(f"  HTTP {resp.status_code}")
except Exception as e:
    print(f"  Connection error: {e}")

# 6. Check OHLCV vs yfinance daily
print("\n--- YFINANCE DAILY (last 5 candles for RELIANCE) ---")
df_daily = yf.download('RELIANCE.NS', period='10d', interval='1d', progress=False, auto_adjust=True)
if df_daily is not None and not df_daily.empty:
    if isinstance(df_daily.columns, pd.MultiIndex):
        df_daily.columns = [c[0] for c in df_daily.columns]
    for idx, row in df_daily.iterrows():
        print(f"  {idx}  Close: {float(row['Close']):,.2f}")

# 7. Check what source the backend watchlist is using
print("\n--- BACKEND /market/price/RELIANCE ---")
try:
    resp = requests.get("http://localhost:8000/market/price/RELIANCE", timeout=10)
    if resp.status_code == 200:
        print(f"  {json.dumps(resp.json(), indent=2)}")
    else:
        print(f"  HTTP {resp.status_code}")
except Exception as e:
    print(f"  Endpoint not found or error: {e}")
