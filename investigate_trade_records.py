#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
调查交易记录统计问题
"""

import sqlite3

def investigate_trade_records():
    """调查交易记录统计问题"""
    print("=" * 70)
    print("调查交易记录统计问题")
    print("=" * 70)

    conn = sqlite3.connect('intelligent_trading_system.db')
    cursor = conn.cursor()

    # 检查trades表的所有字段和记录
    print("\n[1] 检查trades表结构:")
    cursor.execute("PRAGMA table_info(trades)")
    for row in cursor.fetchall():
        print("  {}".format(row))

    # 检查status字段的所有可能值
    print("\n[2] 检查trades表中status字段的所有值:")
    cursor.execute("SELECT DISTINCT status, COUNT(*) FROM trades GROUP BY status")
    for row in cursor.fetchall():
        print("  status='{}': {} 条".format(row[0], row[1]))

    # 检查是否有open_trade_value字段
    print("\n[3] 检查open_trade_value字段:")
    cursor.execute("SELECT COUNT(*) FROM trades WHERE open_trade_value > 0")
    has_value = cursor.fetchone()[0]
    print("  有open_trade_value记录的: {} 条".format(has_value))

    # 统计不同状态的交易
    print("\n[4] 详细统计:")
    cursor.execute("SELECT status, COUNT(*) FROM trades GROUP BY status ORDER BY COUNT(*) DESC")
    for row in cursor.fetchall():
        print("  {}: {} 条".format(row[0], row[1]))

    # 检查最新的10条记录
    print("\n[5] 最新的10条记录:")
    cursor.execute("SELECT id, symbol, side, status, entry_price, open_trade_value, created_at FROM trades ORDER BY created_at DESC LIMIT 10")
    for row in cursor.fetchall():
        print("  ID:{}, {} {} {} 价值:{:.2f} 时间:{}".format(
            row[0], row[1], row[2], row[3], row[6] if row[6] else 0, row[7]))

    # 检查是否有重复的symbol但状态不同
    print("\n[6] 检查开仓和平仓数量:")
    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
    open_count = cursor.fetchone()[0]
    print("  开仓 ('open'): {} 条".format(open_count))

    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'closed'")
    closed_count = cursor.fetchone()[0]
    print("  平仓 ('closed'): {} 条".format(closed_count))

    cursor.execute("SELECT COUNT(*) FROM trades WHERE status NOT IN ('open', 'closed')")
    other_count = cursor.fetchone()[0]
    print("  其他状态: {} 条".format(other_count))

    print("\n总计验证:")
    total = open_count + closed_count + other_count
    print("  开仓 + 平仓 + 其他 = {} + {} + {} = {} 条".format(open_count, closed_count, other_count, total))

    # 检查fund_transactions
    print("\n[7] 检查fund_transactions表:")
    cursor.execute("SELECT type, COUNT(*) FROM fund_transactions GROUP BY type")
    for row in cursor.fetchall():
        print("  {}: {} 条".format(row[0], row[1]))

    conn.close()

    print("\n" + "=" * 70)
    print("调查完成")
    print("=" * 70)

if __name__ == "__main__":
    investigate_trade_records()
