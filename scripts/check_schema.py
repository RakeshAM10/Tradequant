import sqlite3

def main():
    conn = sqlite3.connect('tradequant.db')
    cursor = conn.cursor()
    
    # Print table schema
    cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='ohlcv'")
    row = cursor.fetchone()
    print("Table Schema:")
    print(row[0] if row else "Table 'ohlcv' not found")
    
    # Print indexes
    cursor.execute("PRAGMA index_list('ohlcv')")
    indexes = cursor.fetchall()
    print("\nIndexes:")
    for idx in indexes:
        print(idx)
        # Get index columns
        cursor.execute(f"PRAGMA index_info('{idx[1]}')")
        print("Columns:", cursor.fetchall())
        
    conn.close()

if __name__ == '__main__':
    main()
