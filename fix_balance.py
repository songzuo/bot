import sqlite3
import time

print("=== 数据修复开始 ===")

conn = sqlite3.connect('intelligent_trading_system.db')
cursor = conn.cursor()

# 1. 分析当前问题
print("\n[1] 分析当前数据...")
cursor.execute("SELECT SUM(amount) FROM fund_transactions WHERE type = 'deposit'")
deposits = cursor.fetchone()[0] or 0

cursor.execute("SELECT SUM(amount) FROM fund_transactions WHERE type = 'withdraw'")
withdraws = cursor.fetchone()[0] or 0

cursor.execute("SELECT SUM(realized_pnl) FROM trades WHERE status = 'closed'")
realized_pnl = cursor.fetchone()[0] or 0

print(f"总入金: ${deposits:,.2f}")
print(f"总出金: ${withdraws:,.2f}")
print(f"已实现盈亏: ${realized_pnl:,.2f}")

# 2. 检查异常记录
cursor.execute("SELECT COUNT(*) FROM trades WHERE ABS(realized_pnl) > 1000000")
abnormal_count = cursor.fetchone()[0]
print(f"异常记录数: {abnormal_count} 条")

if abnormal_count > 0:
    print("\n[2] 修复异常记录...")
    cursor.execute("UPDATE trades SET realized_pnl = 0.0 WHERE ABS(realized_pnl) > 1000000")
    print(f"已修复 {cursor.rowcount} 条异常记录")

# 3. 重新计算系统余额
print("\n[3] 重新计算系统余额...")
correct_balance = deposits - withdraws + realized_pnl
print(f"正确余额: ${correct_balance:,.2f}")

# 4. 更新system_state
current_time = time.time()

cursor.execute("""
    INSERT OR REPLACE INTO system_state (key, value, updated_at)
    VALUES ('account_balance', ?, ?)
""", (str(correct_balance), current_time))

# 计算可用余额
cursor.execute("SELECT SUM(margin_used) FROM trades WHERE status = 'open'")
total_margin = cursor.fetchone()[0] or 0
available = correct_balance - total_margin

cursor.execute("""
    INSERT OR REPLACE INTO system_state (key, value, updated_at)
    VALUES ('available_balance', ?, ?)
""", (str(available), current_time))

cursor.execute("""
    INSERT OR REPLACE INTO system_state (key, value, updated_at)
    VALUES ('total_margin', ?, ?)
""", (str(total_margin), current_time))

# 5. 提交修改
conn.commit()

print("\n[4] 修复完成！")
print(f"账户余额: ${correct_balance:,.2f}")
print(f"可用余额: ${available:,.2f}")
print(f"总保证金: ${total_margin:,.2f}")

# 6. 验证
cursor.execute("SELECT key, value FROM system_state")
state = {row[0]: float(row[1]) for row in cursor.fetchall()}
print("\n系统状态:")
for key, value in state.items():
    print(f"  {key}: ${value:,.2f}")

conn.close()
print("\n=== 数据修复完成 ===")
