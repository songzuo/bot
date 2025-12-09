#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
强制设置账户余额为1000
"""

import os
import sys
import sqlite3

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def force_set_balance():
    """强制设置账户余额"""
    db_path = './intelligent_trading_system.db'

    print("强制设置账户余额为 $1,000.00")

    try:
        # 创建数据库连接
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # 删除旧数据
        cursor.execute("DROP TABLE IF EXISTS system_state")
        print("删除旧的system_state表")

        # 创建新表
        cursor.execute("""
            CREATE TABLE system_state (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        print("创建新的system_state表")

        # 插入正确的余额数据
        balance_data = [
            ('account_balance', '1000.0'),
            ('available_balance', '1000.0'),
            ('total_pnl', '0.0'),
            ('unrealized_pnl', '0.0'),
            ('margin_used', '0.0'),
            ('total_margin', '0.0'),
            ('active_positions', '0'),
            ('total_trades', '0')
        ]

        for key, value in balance_data:
            cursor.execute(
                "INSERT INTO system_state (key, value) VALUES (?, ?)",
                (key, value)
            )
            print(f"设置 {key} = {value}")

        conn.commit()
        conn.close()

        print("账户余额设置成功！")
        return True

    except Exception as e:
        print(f"设置余额失败: {e}")
        return False

def verify_and_fix_trading_engine():
    """验证并修复交易引擎"""
    print("\n修复交易引擎余额...")

    try:
        from trading_engine import IntelligentTradingEngine
        from data_service import IntelligentRealDataService

        # 创建服务
        data_service = IntelligentRealDataService()
        trading_engine = IntelligentTradingEngine(data_service)

        # 强制设置余额
        trading_engine.account_balance = 1000.0
        trading_engine.available_balance = 1000.0
        trading_engine.total_pnl = 0.0

        print(f"强制设置账户余额: ${trading_engine.account_balance:.2f}")
        print(f"强制设置可用余额: ${trading_engine.available_balance:.2f}")
        print(f"强制设置总盈亏: ${trading_engine.total_pnl:.2f}")

        # 保存到数据库
        if trading_engine.db_manager:
            try:
                trading_engine.save_to_database()
                print("已保存到数据库")
            except Exception as e:
                print(f"保存到数据库失败: {e}")

        return True

    except Exception as e:
        print(f"修复交易引擎失败: {e}")
        return False

def main():
    print("=" * 60)
    print("强制设置账户余额")
    print("=" * 60)

    # 设置数据库余额
    if force_set_balance():
        print("数据库余额设置成功")
    else:
        print("数据库余额设置失败")

    # 修复交易引擎余额
    if verify_and_fix_trading_engine():
        print("交易引擎余额修复成功")
    else:
        print("交易引擎余额修复失败")

    print("=" * 60)
    print("完成！请重启服务验证效果")
    print("预期显示: 三处余额都应该是 $1,000.00")
    print("=" * 60)

if __name__ == "__main__":
    main()
