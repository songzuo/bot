import sqlite3,os
db_path=os.path.join('E:\\iflow\\bot2\\freqtrade-2025.10','database.db')
conn=sqlite3.connect(db_path)
c=conn.cursor()
c.execute("SELECT name FROM sqlite_master WHERE type='table'")
print('表名:',[r[0] for r in c.fetchall()])
conn.close()