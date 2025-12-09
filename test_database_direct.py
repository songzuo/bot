#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
直接测试数据库查询
"""

import sqlite3

def test_database_direct():
    """直接测试数据库查询"""
    print("=" * 70)
    print("直接测试数据库查询")
    print("=" * 70)

    conn = sqlite3.connect('intelligent_trading_system.db')
    cursor = conn.cursor()

    print("\n[1] 基础统计:")
    cursor.execute("SELECT COUNT(*) FROM trades")
    total = cursor.fetchone()[0]
    print("  总记录数: {}".format(total))

    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
    open_count = cursor.fetchone()[0]
    print("  开仓 ('open'): {} 条".format(open_count))

    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'closed'")
    closed_count = cursor.fetchone()[0]
    print("  平仓 ('closed'): {} 条".format(closed_count))

    print("\n[2] 验证开仓+平仓+其他:")
    other_count = total - open_count - closed_count
    print("  其他状态: {} 条".format(other_count))
    print("  总计验证: {} + {} + {} = {} 条".format(open_count, closed_count, other_count, total))

    print("\n[3] 查询最新10条记录:")
    cursor.execute("""
        SELECT id, symbol, side, status, entry_time, exit_time, created_at
        FROM trades
        ORDER BY created_at DESC
        LIMIT 10
    """)
    rows = cursor.fetchall()
    for i, row in enumerate(rows, 1):
        action = '平仓' if row[5] else '开仓'
        print("  [{}] ID:{} {} {} {} 时间:{}".format(
            i, row[0], row[1], row[2], action, row[6]))

    print("\n[4] 按时间分组统计:")
    cursor.execute("""
        SELECT DATE(created_at, 'unixepoch') as date, COUNT(*) as count
        FROM trades
        GROUP BY date
        ORDER BY date DESC
        LIMIT 5
    """)
    rows = cursor.fetchall()
    for row in rows:
        print("  {}: {} 条".format(row[0], row[1]))

    conn.close()

    print("\n" + "=" * 70)
    print("数据库查询完成")
    print("=" * 70)

    return total, open_count, closed_count, other_count

if __name__ == "__main__":
    total, open_count, closed_count, other_count = test_database_direct()

    if total > 0:
        print("\n" + "=" * 70)
        print("数据库包含交易记录: {} 条".format(total))
        print("开仓: {} 条".format(open_count))
        print("平仓: {} 条".format(closed_count))
        print("其他: {} 条".format(other_count))
        print("=" * 70)
