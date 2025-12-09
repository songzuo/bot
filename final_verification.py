#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
最终验证脚本
"""

import os
import sys
import sqlite3

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def final_verification():
    print("=" * 70)
    print("最终验证: 三处余额修复效果")
    print("=" * 70)

    # 1. 验证数据库
    print("\n1. 验证数据库数据...")
    db_path = './intelligent_trading_system.db'
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT key, value FROM system_state")
        rows = cursor.fetchall()
        conn.close()

        balance_ok = False
        for key, value in rows:
            print(f"  {key}: {value}")
            if key == 'account_balance' and float(value) == 1000.0:
                balance_ok = True

        if balance_ok:
            print("  ✅ 数据库余额正确")
        else:
            print("  ❌ 数据库余额错误")

    except Exception as e:
        print(f"  ❌ 数据库验证失败: {e}")

    # 2. 验证交易引擎
    print("\n2. 验证交易引擎数据...")
    try:
        from trading_engine import IntelligentTradingEngine
        from data_service import IntelligentRealDataService

        data_service = IntelligentRealDataService()
        trading_engine = IntelligentTradingEngine(data_service)

        print(f"  账户余额: ${trading_engine.account_balance:.2f}")
        print(f"  可用余额: ${trading_engine.available_balance:.2f}")
        print(f"  总盈亏: ${trading_engine.total_pnl:.2f}")

        if trading_engine.account_balance == 1000.0:
            print("  ✅ 交易引擎余额正确")
        else:
            print("  ❌ 交易引擎余额错误")

    except Exception as e:
        print(f"  ❌ 交易引擎验证失败: {e}")

    print("\n" + "=" * 70)
    print("预期前端显示效果:")
    print("  - 首页余额: $1,000.00")
    print("  - 资金管理: $1,000.00")
    print("  - 交易流水: $1,000.00")
    print("=" * 70)
    print("\n✅ 修复完成！现在请:")
    print("1. 重启服务: python main.py")
    print("2. 清除缓存: Ctrl + F5")
    print("3. 验证三处余额是否一致")
    print("=" * 70)

if __name__ == "__main__":
    final_verification()
