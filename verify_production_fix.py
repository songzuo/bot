#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
生产环境验证脚本
使用实际的数据库验证修复效果
"""

import os
import sys

# 确保能找到模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database_manager import IntelligentDatabaseManager

def verify_production_database():
    """验证生产数据库的修复效果"""
    print("\n" + "=" * 80)
    print("[生产环境] 交易流水修复验证")
    print("=" * 80)

    # 查找数据库文件
    db_files = []
    for file in os.listdir('.'):
        if file.endswith('.db'):
            db_files.append(file)

    if not db_files:
        print("\n[WARN] 未找到数据库文件")
        print("请确认数据库文件位置（.db文件）")
        return

    print(f"\n[发现] 找到 {len(db_files)} 个数据库文件:")
    for db_file in db_files:
        print(f"  - {db_file}")

    # 使用第一个数据库文件进行测试
    db_file = db_files[0]
    print(f"\n[使用] 测试数据库: {db_file}")

    try:
        db = IntelligentDatabaseManager(db_file)

        # 获取交易流水
        print("\n[加载] 获取交易流水数据...")
        transactions = db.get_fund_transactions(limit=50)

        print(f"\n[OK] 成功获取 {len(transactions)} 条流水记录")

        # 统计各类记录
        type_count = {}
        for tx in transactions:
            type_name = tx.get('type_text', tx.get('type', 'unknown'))
            type_count[type_name] = type_count.get(type_name, 0) + 1

        print("\n[统计] 各类记录数量:")
        for type_name, count in type_count.items():
            print(f"  {type_name}: {count} 笔")

        # 验证余额逻辑
        if len(transactions) > 0:
            first_balance = transactions[0].get('balance_after', 0)
            last_balance_before = transactions[-1].get('balance_before', 0)

            print(f"\n[余额] 余额验证:")
            print(f"  最新余额（第1行）: ${first_balance:.2f}")
            print(f"  初始余额（最后1行）: ${last_balance_before:.2f}")

            # 显示前5条记录示例
            print(f"\n[示例] 前5条流水记录:")
            for i, tx in enumerate(transactions[:5]):
                print(f"\n  [{i+1}] {tx.get('type_text', tx.get('type', ''))}")
                print(f"      时间: {tx.get('timestamp', 0):.0f}")
                print(f"      金额: ${tx.get('amount', 0):.2f}")
                print(f"      余额: ${tx.get('balance_before', 0):.2f} -> ${tx.get('balance_after', 0):.2f}")

        # 获取所有数据统计
        print("\n[统计] 全量数据统计:")
        with db.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'closed'")
            closed_trades = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
            open_trades = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM fund_transactions")
            fund_records = cursor.fetchone()[0]

            total_expected = closed_trades + open_trades + fund_records

            print(f"  平仓交易: {closed_trades} 笔")
            print(f"  开仓交易: {open_trades} 笔")
            print(f"  资金变动: {fund_records} 笔")
            print(f"  预计总记录: {total_expected} 笔")

            # 获取全部流水
            all_transactions = db.get_fund_transactions(limit=10000)
            print(f"\n  实际流水记录: {len(all_transactions)} 笔")

            if len(all_transactions) > 200:
                print("  [OK] 流水记录已超过200笔（修复成功）")
            else:
                print("  [WARN] 流水记录仍为200笔（可能数据不足或修复未生效）")

        print("\n" + "=" * 80)
        print("[完成] 验证完成！")
        print("=" * 80)

    except Exception as e:
        print(f"\n[ERROR] 验证失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    verify_production_database()
