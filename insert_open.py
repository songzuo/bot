import sqlite3,time
t=time.time()
conn=sqlite3.connect('intelligent_trading_system.db')
conn.execute("INSERT INTO trades (symbol,side,size,entry_price,current_price,unrealized_pnl,status,entry_time,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
             ('SOL/USDT','long',0.5,180,185,0,'open',t,t,t))
conn.execute("INSERT INTO trades (symbol,side,size,entry_price,current_price,unrealized_pnl,status,entry_time,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
             ('AVAX/USDT','long',1.2,35,38,0,'open',t,t,t))
conn.commit()
print('插入行数:',conn.total_changes)
conn.close()