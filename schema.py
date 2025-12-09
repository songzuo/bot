import sqlite3
conn=sqlite3.connect('intelligent_trading_system.db')
c=conn.cursor()
c.execute("PRAGMA table_info(trades)")
for col in c.fetchall():
    print(col)
conn.close()