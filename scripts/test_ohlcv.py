import yfinance as yf
import pandas as pd

def check_symbol(symbol, interval, period):
    print(f"\nChecking yfinance download for {symbol} with interval={interval}, period={period}...")
    df = yf.download(symbol, period=period, interval=interval, progress=False)
    if df.empty:
        print("Dataframe is empty!")
        return
    df.reset_index(inplace=True)
    df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
    
    col_map = {
        'Datetime': 'timestamp', 'Date': 'timestamp',
        'Open': 'open', 'High': 'high', 'Low': 'low',
        'Close': 'close', 'Volume': 'volume',
    }
    df.rename(columns=col_map, inplace=True)
    
    # Check duplicate timestamps
    dup_count = df.duplicated(subset=['timestamp']).sum()
    print(f"Total rows: {len(df)}, Duplicate timestamps: {dup_count}")
    if dup_count > 0:
        print("Duplicate rows:")
        print(df[df.duplicated(subset=['timestamp'], keep=False)].head(10))

def main():
    check_symbol("RELIANCE.NS", "1d", "6mo")
    check_symbol("RELIANCE.NS", "15m", "30d")

if __name__ == '__main__':
    main()
