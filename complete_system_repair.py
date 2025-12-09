#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
完整系统修复脚本 - 确保所有数据一致性问题得到解决
"""

import sqlite3
import time
import sys

print("=== 完整系统修复脚本 ===\n")

# 数据库路径
DB_PATH = 'intelligent_trading_system.db'

try:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    print("[1] 检查当前系统状态...")
    cursor.execute("SELECT key, value FROM system_state WHERE key IN ('account_balance', 'available_balance', 'total_margin')")
    state_data = {row[0]: float(row[1]) for row in cursor.fetchall()}

    print(f"  当前账户余额: ${state_data.get('account_balance', 0):,.2f}")
    print(f"  当前可用余额: ${state_data.get('available_balance', 0):,.2f}")
    print(f"  当前保证金: ${state_data.get('total_margin', 0):,.2f}")

    print("\n[2] 从实际交易数据重新计算...")
    # 计算实际保证金
    cursor.execute("SELECT SUM(margin_used) FROM trades WHERE status = 'open'")
    actual_margin = cursor.fetchone()[0] or 0.0
    print(f"  实际保证金使用量: ${actual_margin:,.2f}")

    # 计算已实现盈亏
    cursor.execute("SELECT SUM(realized_pnl) FROM trades WHERE status = 'closed'")
    realized_pnl = cursor.fetchone()[0] or 0.0
    print(f"  已实现盈亏: ${realized_pnl:,.2f}")

    # 计算总入金
    cursor.execute("SELECT SUM(amount) FROM fund_transactions WHERE type = 'deposit'")
    total_deposits = cursor.fetchone()[0] or 0.0
    print(f"  总入金: ${total_deposits:,.2f}")

    # 计算总出金
    cursor.execute("SELECT SUM(amount) FROM fund_transactions WHERE type = 'withdraw'")
    total_withdraws = cursor.fetchone()[0] or 0.0
    print(f"  总出金: ${total_withdraws:,.2f}")

    # 计算正确余额
    correct_balance = total_deposits - total_withdraws + realized_pnl
    correct_available = correct_balance - actual_margin

    print("\n[3] 更新system_state表...")
    current_time = time.time()

    cursor.execute("""
        INSERT OR REPLACE INTO system_state (key, value, updated_at)
        VALUES ('account_balance', ?, ?)
    """, (str(correct_balance), current_time))

    cursor.execute("""
        INSERT OR REPLACE INTO system_state (key, value, updated_at)
        VALUES ('available_balance', ?, ?)
    """, (str(correct_available), current_time))

    cursor.execute("""
        INSERT OR REPLACE INTO system_state (key, value, updated_at)
        VALUES ('total_margin', ?, ?)
    """, (str(actual_margin), current_time))

    conn.commit()

    print("\n[4] 验证修复结果...")
    cursor.execute("SELECT key, value FROM system_state WHERE key IN ('account_balance', 'available_balance', 'total_margin')")
    new_state = {row[0]: float(row[1]) for row in cursor.fetchall()}

    print(f"  新账户余额: ${new_state.get('account_balance', 0):,.2f}")
    print(f"  新可用余额: ${new_state.get('available_balance', 0):,.2f}")
    print(f"  新保证金: ${new_state.get('total_margin', 0):,.2f}")

    # 统计交易数据
    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
    open_positions = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'closed'")
    closed_positions = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM trades")
    total_trades = cursor.fetchone()[0]

    print(f"\n[5] 交易统计...")
    print(f"  开放仓位: {open_positions}")
    print(f"  平仓记录: {closed_positions}")
    print(f"  总交易数: {total_trades}")

    print("\n=== 修复完成 ===")
    print("[OK] system_state表已更新为正确数据")
    print("[OK] 统一数据管理器将使用这些正确数据")
    print("\n注意事项:")
    print("  1. 重启web服务以加载最新数据")
    print("  2. 清除浏览器缓存")
    print("  3. 访问 http://127.0.0.1:8081 查看修复效果")

    conn.close()

except Exception as e:
    print(f"\n[ERROR] 修复失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
