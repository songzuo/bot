import sqlite3
import time

print("=== 系统硬重置 - 彻底修复 ===")

conn = sqlite3.connect('intelligent_trading_system.db')
cursor = conn.cursor()

# 1. 重置所有盈亏数据为0
print("\n[1] 重置所有盈亏数据...")
cursor.execute("UPDATE trades SET realized_pnl = 0.0, unrealized_pnl = 0.0")
print(f"已重置 {cursor.rowcount} 条交易的盈亏数据")

# 2. 重新计算所有未实现盈亏
print("\n[2] 重新计算未实现盈亏...")
cursor.execute("SELECT id, symbol, side, size, entry_price, current_price, leverage FROM trades WHERE status = 'open'")
open_trades = cursor.fetchall()

total_unrealized = 0
for trade in open_trades:
    trade_id = trade[0]
    size = trade[3]
    entry_price = trade[4]
    current_price = trade[5]
    leverage = trade[6]
    side = trade[2]

    # 计算未实现盈亏
    if side == 'long':
        price_diff = current_price - entry_price
    else:
        price_diff = entry_price - current_price

    unrealized_pnl = size * price_diff / leverage
    total_unrealized += unrealized_pnl

    # 更新记录
    cursor.execute("UPDATE trades SET unrealized_pnl = ? WHERE id = ?", (unrealized_pnl, trade_id))

print(f"已更新 {len(open_trades)} 条开放交易的未实现盈亏")
print(f"总未实现盈亏: ${total_unrealized:,.2f}")

# 3. 设置合理的初始状态
print("\n[3] 设置合理的初始状态...")
initial_balance = 1000.0  # 初始1000美元

cursor.execute("""
    INSERT OR REPLACE INTO system_state (key, value, updated_at)
    VALUES ('account_balance', ?, ?)
""", (str(initial_balance), time.time()))

cursor.execute("""
    INSERT OR REPLACE INTO system_state (key, value, updated_at)
    VALUES ('available_balance', ?, ?)
""", (str(initial_balance), time.time()))

cursor.execute("""
    INSERT OR REPLACE INTO system_state (key, value, updated_at)
    VALUES ('total_margin', ?, ?)
""", (str(0.0), time.time()))

# 4. 记录重置日志
cursor.execute("""
    CREATE TABLE IF NOT EXISTS system_reset_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reset_time REAL NOT NULL,
        reason TEXT NOT NULL,
        old_balance REAL,
        new_balance REAL,
        trades_reset INTEGER
    )
""")

cursor.execute("""
    INSERT INTO system_reset_log
    (reset_time, reason, old_balance, new_balance, trades_reset)
    VALUES (?, ?, ?, ?, ?)
""", (
    time.time(),
    'Hard reset - Fix abnormal PnL data',
    51774842.37,
    initial_balance,
    cursor.rowcount
))

# 5. 提交所有修改
conn.commit()

print(f"\n[4] 重置完成！")
print(f"新账户余额: ${initial_balance:,.2f}")
print(f"新可用余额: ${initial_balance:,.2f}")
print(f"总保证金: $0.00")
print(f"已重置交易数: {cursor.rowcount}")

# 6. 验证
cursor.execute("SELECT key, value FROM system_state")
state = {row[0]: float(row[1]) for row in cursor.fetchall()}
print("\n系统状态:")
for key, value in state.items():
    print(f"  {key}: ${value:,.2f}")

conn.close()
print("\n=== 系统硬重置完成 ===")
