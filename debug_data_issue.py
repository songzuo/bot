#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
诊断：开仓18笔+平仓1笔+入金1笔，但交易流水无法载入
检查数据库中的实际数据和API查询结果
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database_manager import IntelligentDatabaseManager

def check_database_data():
    """检查数据库中的实际数据"""
    print("\n" + "=" * 80)
    print("[诊断] 检查数据库中的实际数据")
    print("=" * 80)

    # 查找数据库
    db_files = [f for f in os.listdir('.') if f.endswith('.db')]
    if not db_files:
        print("❌ 未找到数据库文件")
        return

    db_file = db_files[0]
    print(f"\n[数据库] {db_file}")

    db = IntelligentDatabaseManager(db_file)

    with db.get_connection() as conn:
        cursor = conn.cursor()

        # 1. 检查trades表
        print("\n[trades表] 检查交易记录")
        cursor.execute("SELECT COUNT(*) FROM trades")
        total_trades = cursor.fetchone()[0]
        print(f"  总记录数: {total_trades}")

        cursor.execute("SELECT COUNT(*) FROM trades WHERE exit_time > 0")
        closed_trades = cursor.fetchone()[0]
        print(f"  平仓记录数: {closed_trades}")

        cursor.execute("SELECT COUNT(*) FROM trades WHERE exit_time = 0")
        open_trades = cursor.fetchone()[0]
        print(f"  开仓记录数: {open_trades}")

        # 检查最近10条trades记录
        print("\n  [最近10条trades记录]")
        cursor.execute("""
            SELECT id, symbol, entry_time, exit_time, realized_pnl, margin_used, status
            FROM trades
            ORDER BY id DESC
            LIMIT 10
        """)
        recent_trades = cursor.fetchall()
        for row in recent_trades:
            print(f"    ID:{row[0]} {row[1]} entry:{row[2]} exit:{row[3]} pnl:{row[4]} margin:{row[5]} status:{row[6]}")

        # 2. 检查fund_transactions表
        print("\n[fund_transactions表] 检查资金变动记录")
        cursor.execute("SELECT COUNT(*) FROM fund_transactions")
        total_fund = cursor.fetchone()[0]
        print(f"  总记录数: {total_fund}")

        # 检查最近10条fund_transactions记录
        if total_fund > 0:
            print("\n  [最近10条fund_transactions记录]")
            cursor.execute("""
                SELECT id, type, amount, timestamp, note, status
                FROM fund_transactions
                ORDER BY timestamp DESC
                LIMIT 10
            """)
            recent_fund = cursor.fetchall()
            for row in recent_fund:
                print(f"    ID:{row[0]} type:{row[1]} amount:{row[2]} time:{row[3]} note:{row[4]} status:{row[5]}")

        # 3. 测试get_fund_transactions方法
        print("\n[API测试] 调用get_fund_transactions方法")
        try:
            transactions = db.get_fund_transactions(limit=50)
            print(f"  ✅ 返回记录数: {len(transactions)}")

            if transactions:
                print("\n  [前5条记录]")
                for i, tx in enumerate(transactions[:5]):
                    print(f"    [{i+1}] id:{tx.get('id', 'N/A')} type:{tx.get('type', 'N/A')} amount:{tx.get('amount', 'N/A')} timestamp:{tx.get('timestamp', 'N/A')}")
            else:
                print("  ⚠️ 返回空记录")

        except Exception as e:
            print(f"  ❌ 调用失败: {e}")
            import traceback
            traceback.print_exc()

        # 4. 检查查询逻辑
        print("\n[查询分析] 检查查询SQL逻辑")
        print("  开仓查询: WHERE entry_time > 0")
        cursor.execute("SELECT COUNT(*) FROM trades WHERE entry_time > 0")
        open_with_entry = cursor.fetchone()[0]
        print(f"    结果: {open_with_entry} 条")

        print("  平仓查询: WHERE exit_time > 0")
        cursor.execute("SELECT COUNT(*) FROM trades WHERE exit_time > 0")
        closed_with_exit = cursor.fetchone()[0]
        print(f"    结果: {closed_with_exit} 条")

        print("  合计预期: {0} 条".format(open_with_entry + closed_with_exit + total_fund))

    print("\n" + "=" * 80)
    print("[诊断完成]")
    print("=" * 80)

if __name__ == "__main__":
    check_database_data()
