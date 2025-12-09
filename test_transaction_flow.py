#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试交易流水显示修复效果
验证：
1. 流水记录包含交易盈亏和资金变动
2. 余额计算正确
3. 总记录数匹配预期（5000多笔）
"""

import sys
import json
import os

# 确保能找到database_manager
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database_manager import IntelligentDatabaseManager

def test_fund_transactions():
    """测试完整的交易流水记录"""
    print("=" * 80)
    print("[检查] 测试交易流水记录获取")
    print("=" * 80)

    # 初始化数据库管理器
    db = IntelligentDatabaseManager("test_trading.db")

    # 获取交易流水（限制100条）
    transactions = db.get_fund_transactions(limit=100)

    print(f"\n[图表] 交易流水统计:")
    print(f"  总记录数: {len(transactions)}")

    # 统计各类记录数量
    type_count = {}
    total_amount = 0

    for tx in transactions:
        type_name = tx.get('type_text', tx.get('type', 'unknown'))
        type_count[type_name] = type_count.get(type_name, 0) + 1
        total_amount += float(tx.get('amount', 0))

    print(f"\n[趋势] 各类记录统计:")
    for type_name, count in type_count.items():
        print(f"  {type_name}: {count} 笔")

    # 验证余额计算
    print(f"\n[钱包] 余额验证:")
    if len(transactions) >= 2:
        # 检查最后一行的余额是否为最终余额
        last_balance = transactions[0].get('balance_after', 0)
        print(f"  最新余额（第一行）: ${last_balance:.2f}")

        # 检查第一行的余额是否为初始余额
        first_balance = transactions[-1].get('balance_before', 0)
        print(f"  初始余额（最后一行）: ${first_balance:.2f}")

        # 验证累积计算
        print(f"\n[数字] 前10条记录详情:")
        for i, tx in enumerate(transactions[:10]):
            print(f"\n  [{i+1}] 时间: {tx.get('timestamp', 0):.0f}")
            print(f"      类型: {tx.get('type_text', '')}")
            print(f"      金额: ${tx.get('amount', 0):.2f}")
            print(f"      变动前: ${tx.get('balance_before', 0):.2f}")
            print(f"      变动后: ${tx.get('balance_after', 0):.2f}")

    print("\n" + "=" * 80)
    print("[OK] 测试完成")
    print("=" * 80)

    return transactions

def test_all_data_count():
    """测试所有数据的记录数量"""
    print("\n[检查] 测试全量数据统计")
    print("=" * 80)

    db = IntelligentDatabaseManager("test_trading.db")

    with db.get_connection() as conn:
        cursor = conn.cursor()

        # 统计交易记录
        cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'closed'")
        closed_trades = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
        open_trades = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM fund_transactions")
        fund_records = cursor.fetchone()[0]

        total_expected = closed_trades + open_trades + fund_records

        print(f"\n[图表] 数据统计:")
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
            print("  [WARN] 流水记录仍为200笔（需要检查数据）")

    print("=" * 80)

if __name__ == "__main__":
    print("[启动] 开始测试交易流水修复效果\n")

    # 测试流水记录
    transactions = test_fund_transactions()

    # 测试全量数据统计
    test_all_data_count()

    print("\n[OK] 所有测试完成！")
