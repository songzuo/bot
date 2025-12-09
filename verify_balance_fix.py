#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
验证余额修复效果脚本
"""

import os
import sys
import sqlite3
import json
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def verify_database():
    """验证数据库数据"""
    print("🔍 验证数据库数据...")
    db_path = './intelligent_trading_system.db'

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # 检查system_state表
        cursor.execute("SELECT key, value FROM system_state")
        rows = cursor.fetchall()

        print("  📊 system_state表数据:")
        for key, value in rows:
            print(f"    {key}: {value}")

        # 检查trades表
        cursor.execute("SELECT COUNT(*) FROM trades")
        count = cursor.fetchone()[0]
        print(f"  📊 trades表记录数: {count}")

        # 检查fund_transactions表
        cursor.execute("SELECT COUNT(*) FROM fund_transactions")
        count = cursor.fetchone()[0]
        print(f"  📊 fund_transactions表记录数: {count}")

        conn.close()
        return True

    except Exception as e:
        print(f"  ❌ 数据库验证失败: {e}")
        return False

def verify_trading_engine():
    """验证交易引擎数据"""
    print("\n🔍 验证交易引擎数据...")

    try:
        from trading_engine import IntelligentTradingEngine
        from data_service import IntelligentRealDataService

        data_service = IntelligentRealDataService()
        trading_engine = IntelligentTradingEngine(data_service)

        print(f"  📊 账户余额: ${trading_engine.account_balance:.2f}")
        print(f"  📊 可用余额: ${trading_engine.available_balance:.2f}")
        print(f"  📊 总盈亏: ${trading_engine.total_pnl:.2f}")
        print(f"  📊 交易历史记录数: {len(trading_engine.trading_history)}")
        print(f"  📊 资金变动记录数: {len(trading_engine.fund_transactions)}")
        print(f"  📊 当前仓位数: {len(trading_engine.positions)}")

        return True

    except Exception as e:
        print(f"  ❌ 交易引擎验证失败: {e}")
        return False

def test_api_endpoints():
    """测试API端点"""
    print("\n🔍 测试API端点...")

    try:
        import requests

        base_url = "http://127.0.0.1:8081"

        # 测试balance API
        try:
            response = requests.get(f"{base_url}/api/v1/account/balance", timeout=5)
            if response.status_code == 200:
                data = response.json()
                if data['success']:
                    print(f"  ✅ /api/v1/account/balance 返回正确")
                    print(f"    account_balance: {data['data']['account_balance']}")
                    print(f"    available_balance: {data['data']['available_balance']}")
                else:
                    print(f"  ❌ /api/v1/account/balance 返回失败")
            else:
                print(f"  ⚠️ /api/v1/account/balance HTTP {response.status_code} (可能服务未启动)")
        except requests.exceptions.RequestException as e:
            print(f"  ⚠️ 无法连接到API (服务可能未启动): {e}")

        # 测试transactions API
        try:
            response = requests.get(f"{base_url}/api/v1/account/transactions", timeout=5)
            if response.status_code == 200:
                data = response.json()
                if data['success']:
                    print(f"  ✅ /api/v1/account/transactions 返回正确")
                    print(f"    交易记录数: {len(data['data']['transactions'])}")
                    # 验证不返回余额字段
                    if 'total_balance' not in data['data'] and 'available_balance' not in data['data']:
                        print(f"  ✅ 不返回余额字段 (正确)")
                    else:
                        print(f"  ❌ 错误返回了余额字段")
                else:
                    print(f"  ❌ /api/v1/account/transactions 返回失败")
            else:
                print(f"  ⚠️ /api/v1/account/transactions HTTP {response.status_code} (可能服务未启动)")
        except requests.exceptions.RequestException as e:
            print(f"  ⚠️ 无法连接到transactions API (服务可能未启动): {e}")

    except Exception as e:
        print(f"  ❌ API测试失败: {e}")

def main():
    """主函数"""
    print("=" * 60)
    print("🔍 余额修复效果验证")
    print("=" * 60)

    # 验证数据库
    verify_database()

    # 验证交易引擎
    verify_trading_engine()

    # 测试API
    test_api_endpoints()

    print("\n" + "=" * 60)
    print("✅ 验证完成")
    print("=" * 60)
    print("\n📋 验证清单:")
    print("  1. 数据库余额应为 1000.0")
    print("  2. 交易引擎账户余额应为 $1,000.00")
    print("  3. 交易历史记录数应为 0")
    print("  4. 资金变动记录数应为 0")
    print("  5. API应该返回正确余额数据")
    print("\n🎯 预期前端显示效果:")
    print("  - 首页余额: $1,000.00")
    print("  - 资金管理: $1,000.00")
    print("  - 交易流水: $1,000.00 (或显示'暂无交易记录')")
    print("=" * 60)

if __name__ == "__main__":
    main()
