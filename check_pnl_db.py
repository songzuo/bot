import sqlite3
conn=sqlite3.connect('intelligent_trading_system.db')
rows=conn.execute('SELECT symbol,current_price,unrealized_pnl FROM trades WHERE status="open"').fetchall()
print('---')
for r in rows:
    print(r)
conn.close()