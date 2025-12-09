#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
分析trades表中的5711笔数据
理解数据结构和分布
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database_manager import IntelligentDatabaseManager

def analyze_trades_data():
    """分析trades表数据"""
    print("\n" + "=" * 80)
    print("分析trades表数据结构")
    print("=" * 80)

    # 查找数据库
    db_files = [f for f in os.listdir('.') if f.endswith('.db')]
    if not db_files:
        print("未找到数据库文件")
        return

    db = IntelligentDatabaseManager(db_files[0])

    with db.get_connection() as conn:
        cursor = conn.cursor()

        # 1. 总记录数
        cursor.execute("SELECT COUNT(*) FROM trades")
        total = cursor.fetchone()[0]
        print(f"\n[总计] trades表总记录数: {total}")

        # 2. 按状态统计
        cursor.execute("SELECT status, COUNT(*) FROM trades GROUP BY status")
        statuses = cursor.fetchall()
        print(f"\n[状态分布]")
        for status, count in statuses:
            print(f"  {status}: {count} 笔")

        # 3. 有退出时间的记录
        cursor.execute("SELECT COUNT(*) FROM trades WHERE exit_time > 0")
        with_exit = cursor.fetchone()[0]
        print(f"\n[平仓记录] 有exit_time的记录: {with_exit} 笔")

        # 4. 无退出时间的记录
        cursor.execute("SELECT COUNT(*) FROM trades WHERE exit_time = 0")
        without_exit = cursor.fetchone()[0]
        print(f"  [开仓记录] 无exit_time的记录: {without_exit} 笔")

        # 5. 实际有效的开仓（margin_used > 0）
        cursor.execute("SELECT COUNT(*) FROM trades WHERE margin_used > 0")
        valid_open = cursor.fetchone()[0]
        print(f"  [有效开仓] margin_used > 0的记录: {valid_open} 笔")

        # 6. 实际有效的平仓（realized_pnl != 0）
        cursor.execute("SELECT COUNT(*) FROM trades WHERE realized_pnl != 0")
        valid_close = cursor.fetchone()[0]
        print(f"  [有效平仓] realized_pnl != 0的记录: {valid_close} 笔")

        # 7. realized_pnl分布
        cursor.execute("SELECT realized_pnl, COUNT(*) FROM trades GROUP BY realized_pnl ORDER BY realized_pnl DESC LIMIT 10")
        pnl_distribution = cursor.fetchall()
        print(f"\n[盈亏分布] realized_pnl前10个值:")
        for pnl, count in pnl_distribution:
            print(f"  pnl={pnl}: {count} 笔")

        # 8. 检查是否有大量重复或无效数据
        cursor.execute("""
            SELECT symbol, COUNT(*) as count
            FROM trades
            GROUP BY symbol
            ORDER BY count DESC
            LIMIT 10
        """)
        symbol_counts = cursor.fetchall()
        print(f"\n[交易对分布] 交易次数最多的前10个:")
        for symbol, count in symbol_counts:
            print(f"  {symbol}: {count} 笔")

        # 9. 时间范围
        cursor.execute("SELECT MIN(entry_time), MAX(entry_time) FROM trades")
        min_time, max_time = cursor.fetchone()
        print(f"\n[时间范围]")
        print(f"  最早: {min_time}")
        print(f"  最晚: {max_time}")

        # 10. 检查最近100条记录
        cursor.execute("""
            SELECT id, symbol, status, entry_time, exit_time, realized_pnl, margin_used
            FROM trades
            ORDER BY id DESC
            LIMIT 10
        """)
        recent = cursor.fetchall()
        print(f"\n[最近10条记录]")
        for row in recent:
            print(f"  ID:{row[0]} {row[1]} status:{row[2]} entry:{row[3]} exit:{row[4]} pnl:{row[5]} margin:{row[6]}")

    print("\n" + "=" * 80)
    print("分析完成")
    print("=" * 80)

if __name__ == "__main__":
    analyze_trades_data()
