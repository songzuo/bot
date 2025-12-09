#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
重置交易历史数据 - 修复余额显示错误
"""

import sqlite3
import sys

print("="*80)
print("重置交易历史数据 - 修复余额显示问题")
print("="*80)
print()

# 数据库路径
DB_PATH = 'intelligent_trading_system.db'

try:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. 检查当前数据
    print("[1] 检查当前交易历史数据...")
    cursor.execute("SELECT COUNT(*) FROM trades")
    count = cursor.fetchone()[0]
    print(f"  当前交易记录数: {count}")

    if count > 0:
        cursor.execute("SELECT symbol, side, size, entry_price, exit_price, realized_pnl, timestamp FROM trades ORDER BY timestamp DESC LIMIT 5")
        recent = cursor.fetchall()
        print("  最近5条交易记录:")
        for trade in recent:
            print(f"    {trade[0]} {trade[1]} {trade[2]} @ {trade[3]} -> {trade[4]} PnL:{trade[5]}")

        # 2. 检查异常大额数据
        print("\n[2] 检查异常大额数据...")
        cursor.execute("SELECT SUM(realized_pnl), MIN(realized_pnl), MAX(realized_pnl) FROM trades")
        pnl_stats = cursor.fetchone()
        print(f"  总盈亏: ${pnl_stats[0]:,.2f}")
        print(f"  最小盈亏: ${pnl_stats[1]:,.2f}")
        print(f"  最大盈亏: ${pnl_stats[2]:,.2f}")

        if abs(pnl_stats[2]) > 100000 or abs(pnl_stats[1]) > 100000:
            print("  ⚠️ 发现异常大额盈亏数据！")
        else:
            print("  ✅ 盈亏数据正常")

    # 3. 确认是否重置
    print("\n" + "="*80)
    response = input("是否要清空所有交易历史数据？(输入 'YES' 确认): ")
    if response != 'YES':
        print("操作已取消")
        sys.exit(0)

    # 4. 清空交易历史
    print("\n[3] 清空交易历史数据...")
    cursor.execute("DELETE FROM trades")
    deleted = cursor.rowcount
    print(f"  已删除 {deleted} 条交易记录")

    # 5. 清空资金变动记录
    print("\n[4] 清空资金变动记录...")
    cursor.execute("DELETE FROM account_transactions")
    deleted = cursor.rowcount
    print(f"  已删除 {deleted} 条资金变动记录")

    # 6. 重置账户状态
    print("\n[5] 重置账户状态...")
    # 保持账户余额为 1000，不修改
    cursor.execute("UPDATE system_state SET value = '0' WHERE key = 'total_margin'")
    print("  已重置保证金为 0")

    conn.commit()
    print("\n" + "="*80)
    print("✅ 重置完成！")
    print("="*80)
    print()
    print("注意事项:")
    print("  1. 所有交易历史已清空")
    print("  2. 账户余额保持不变 (1000)")
    print("  3. 需要重启服务生效")
    print("  4. 重新访问页面验证余额一致性")
    print()

except Exception as e:
    print(f"\n❌ 错误: {e}")
    conn.rollback()
    sys.exit(1)
finally:
    conn.close()
