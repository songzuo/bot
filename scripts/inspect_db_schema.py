import sqlite3
import json

def inspect_db(path='intelligent_trading_system.db'):
    conn = sqlite3.connect(path)
    cur = conn.cursor()
    result = {}
    for table in ['trades', 'fund_transactions', 'positions', 'account_info']:
        try:
            cur.execute(f"PRAGMA table_info({table})")
            cols = [r[1] for r in cur.fetchall()]
            result[table] = cols
        except Exception as e:
            result[table] = f"error: {e}"
    # sample trades rows
    try:
        cur.execute("SELECT * FROM trades LIMIT 5")
        rows = cur.fetchall()
        desc = [d[0] for d in cur.description]
        result['trades_sample'] = {
            'columns': desc,
            'rows': rows
        }
    except Exception as e:
        result['trades_sample'] = f"error: {e}"
    conn.close()
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    inspect_db()