import sqlite3

# 检查system_state表结构和内容
try:
    conn = sqlite3.connect('intelligent_trading_system.db')
    cursor = conn.cursor()
    
    print("=== system_state表结构 ===")
    cursor.execute("PRAGMA table_info(system_state)")
    columns = cursor.fetchall()
    for col in columns:
        print(f"{col[1]}: {col[2]}")
    
    print("\n=== system_state表内容 ===")
    cursor.execute("SELECT * FROM system_state")
    rows = cursor.fetchall()
    for row in rows:
        print(row)
    
    print("\n=== account_info表结构 ===")
    cursor.execute("PRAGMA table_info(account_info)")
    columns = cursor.fetchall()
    for col in columns:
        print(f"{col[1]}: {col[2]}")
    
    conn.close()
except Exception as e:
    print(f"查询失败: {e}")