#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试入金修复效果
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService

def test_deposit():
    print("=" * 70)
    print("测试入金修复效果")
    print("=" * 70)

    # 创建交易引擎
    data_service = IntelligentRealDataService()
    trading_engine = IntelligentTradingEngine(data_service)

    print(f"\n📊 入金前:")
    print(f"  账户余额: ${trading_engine.account_balance:.2f}")
    print(f"  可用余额: ${trading_engine.available_balance:.2f}")
    print(f"  总盈亏: ${trading_engine.total_pnl:.2f}")

    # 执行入金10万
    print(f"\n💰 执行入金: $100,000.00")
    success, message = trading_engine.deposit_funds(100000.0, "测试入金10万")

    if success:
        print(f"  ✅ 入金成功: {message}")
    else:
        print(f"  ❌ 入金失败: {message}")
        return

    print(f"\n📊 入金后:")
    print(f"  账户余额: ${trading_engine.account_balance:.2f}")
    print(f"  可用余额: ${trading_engine.available_balance:.2f}")
    print(f"  总盈亏: ${trading_engine.total_pnl:.2f}")
    print(f"  资金变动记录数: {len(trading_engine.fund_transactions)}")

    # 检查资金变动记录
    if trading_engine.fund_transactions:
        print(f"\n📋 最新资金变动记录:")
        latest = trading_engine.fund_transactions[-1]
        print(f"  类型: {latest.type}")
        print(f"  金额: ${latest.amount:.2f}")
        print(f"  入金前: ${latest.balance_before:.2f}")
        print(f"  入金后: ${latest.balance_after:.2f}")
        print(f"  备注: {latest.note}")

    # 验证API返回
    print(f"\n📡 API数据验证:")
    summary = trading_engine.get_account_summary()
    print(f"  account_balance: ${summary['account_balance']:.2f}")
    print(f"  available_balance: ${summary['available_balance']:.2f}")

    print("\n" + "=" * 70)
    if trading_engine.account_balance == 101000.0:
        print("✅ 入金修复成功！账户余额正确显示为 $101,000.00")
    else:
        print(f"❌ 入金修复失败！期望 $101,000.00，实际 ${trading_engine.account_balance:.2f}")
    print("=" * 70)

if __name__ == "__main__":
    test_deposit()
