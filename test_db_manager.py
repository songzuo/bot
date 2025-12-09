#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试数据库管理器初始化
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database_manager import get_database_manager

def test_db_manager():
    """测试数据库管理器"""
    print("\n" + "=" * 80)
    print("[测试] 数据库管理器初始化")
    print("=" * 80)

    try:
        print("\n[1] 调用 get_database_manager()")
        db_manager = get_database_manager()
        print(f"  数据库管理器: {db_manager}")
        print(f"  类型: {type(db_manager)}")
        print(f"  数据库路径: {db_manager.db_path}")

        if db_manager:
            print("\n[2] 检查数据库连接")
            with db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = cursor.fetchall()
                print(f"  数据库表: {[t[0] for t in tables]}")

                print("\n[3] 检查 fund_transactions 表")
                cursor.execute("SELECT COUNT(*) FROM fund_transactions")
                count = cursor.fetchone()[0]
                print(f"  记录数: {count}")

            print("\n[4] 测试保存交易记录")
            from models import FundTransaction
            transaction = FundTransaction(
                id=f"test_{int(123456)}",
                type='deposit',
                amount=100.0,
                balance_before=0.0,
                balance_after=100.0,
                timestamp=123456,
                note="测试交易",
                status='completed'
            )
            success = db_manager.save_fund_transaction(transaction)
            print(f"  保存结果: {'成功' if success else '失败'}")

            print("\n[5] 测试查询交易记录")
            transactions = db_manager.get_fund_transactions(limit=5)
            print(f"  查询结果: {len(transactions)} 条记录")
            for tx in transactions:
                print(f"    {tx.get('id')} - {tx.get('type')} - ${tx.get('amount')} - {tx.get('note')}")

        print("\n" + "=" * 80)
        print("[测试完成] 数据库管理器正常工作")
        print("=" * 80)

    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_db_manager()
