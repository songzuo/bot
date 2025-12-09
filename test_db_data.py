#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试数据库中的交易流水数据
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database_manager import IntelligentDatabaseManager

def test_db_data():
    """测试数据库中的交易流水数据"""
    print("\n" + "=" * 80)
    print("[测试] 检查数据库中的交易流水数据")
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

        # 1. 检查fund_transactions表
        print("\n[fund_transactions表] 检查资金变动记录")
        cursor.execute("SELECT COUNT(*) FROM fund_transactions")
        total_count = cursor.fetchone()[0]
        print(f"  总记录数: {total_count}")

        if total_count > 0:
            print("\n  [所有记录]")
            cursor.execute("""
                SELECT id, type, amount, balance_before, balance_after, timestamp, note, status
                FROM fund_transactions
                ORDER BY timestamp ASC
            """)
            rows = cursor.fetchall()
            for i, row in enumerate(rows):
                print(f"    [{i+1}] ID:{row[0]} type:{row[1]} amount:{row[2]} before:{row[3]} after:{row[4]} note:{row[6]}")

            print(f"\n  [最近10条记录]")
            cursor.execute("""
                SELECT id, type, amount, balance_before, balance_after, timestamp, note, status
                FROM fund_transactions
                ORDER BY timestamp DESC
                LIMIT 10
            """)
            recent = cursor.fetchall()
            for i, row in enumerate(recent):
                print(f"    [{i+1}] ID:{row[0]} type:{row[1]} amount:{row[2]} before:{row[3]} after:{row[4]} note:{row[6]}")
        else:
            print("  ⚠️ 没有记录")

        # 2. 测试API方法
        print("\n[API测试] 调用get_fund_transactions方法")
        try:
            transactions = db.get_fund_transactions(limit=10)
            print(f"  ✅ 返回记录数: {len(transactions)}")

            if transactions:
                print("\n  [API返回数据]")
                for i, tx in enumerate(transactions):
                    print(f"    [{i+1}] id:{tx.get('id')} type:{tx.get('type')} type_text:{tx.get('type_text')} amount:{tx.get('amount')} balance_before:{tx.get('balance_before')} balance_after:{tx.get('balance_after')} note:{tx.get('note')}")
            else:
                print("  ⚠️ API返回空记录")

        except Exception as e:
            print(f"  ❌ 调用失败: {e}")
            import traceback
            traceback.print_exc()

    print("\n" + "=" * 80)
    print("[测试完成]")
    print("=" * 80)

if __name__ == "__main__":
    test_db_data()
