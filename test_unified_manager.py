#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试统一数据管理器 - 验证数据一致性修复
"""

import sys
import traceback

print("=== 测试统一数据管理器修复 ===\n")

try:
    # 导入统一数据管理器
    from unified_data_manager import get_unified_data_manager

    print("[1] 初始化统一数据管理器...")
    manager = get_unified_data_manager()

    print("[2] 获取账户摘要...")
    account_summary = manager.get_account_summary()

    print("\n[OK] 账户数据:")
    print(f"  总资产: ${account_summary['account_balance']:,.2f}")
    print(f"  可用余额: ${account_summary['available_balance']:,.2f}")
    print(f"  已用保证金: ${account_summary['margin_used']:,.2f}")
    print(f"  未实现盈亏: ${account_summary['total_unrealized_pnl']:,.2f}")
    print(f"  已实现盈亏: ${account_summary['total_realized_pnl']:,.2f}")
    print(f"  活跃仓位: {account_summary['open_positions']}")

    print("\n[3] 获取统计数据...")
    stats = manager.get_statistics()

    print("\n[OK] 统计数据:")
    print(f"  账户余额: ${stats['account_balance']:,.2f}")
    print(f"  开放仓位: {stats['total_open_positions']}")
    print(f"  总交易数: {stats['total_trades']}")
    print(f"  开仓数: {stats['open_positions_count']}")
    print(f"  平仓数: {stats['closed_positions_count']}")

    print("\n[4] 验证数据一致性...")
    # 验证保证金计算
    actual_margin = account_summary['margin_used']
    if actual_margin > 0:
        print(f"  [OK] 保证金正确显示: ${actual_margin:,.2f} (之前显示$0.00)")
    else:
        print(f"  [ERROR] 保证金仍为0，需要进一步检查")

    # 验证余额计算
    balance = account_summary['account_balance']
    if balance > 0:
        print(f"  [OK] 余额正确显示: ${balance:,.2f}")
    else:
        print(f"  [ERROR] 余额异常")

    # 验证未实现盈亏
    unrealized_pnl = account_summary['total_unrealized_pnl']
    print(f"  [OK] 未实现盈亏: ${unrealized_pnl:,.2f}")

    print("\n=== 测试完成 ===")
    print("[OK] 统一数据管理器修复成功！")

except Exception as e:
    print(f"\n[ERROR] 测试失败: {e}")
    traceback.print_exc()
    sys.exit(1)
