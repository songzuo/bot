#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
完全重置系统 - 清空所有数据，从头开始
"""

import os
import sys
import sqlite3
import time

def complete_system_reset():
    """完全重置系统"""
    print("=" * 80)
    print("完全重置系统 - 清空所有数据，从头开始")
    print("=" * 80)

    DB_FILE = 'intelligent_trading_system.db'

    if not os.path.exists(DB_FILE):
        print("ERROR: 数据库文件不存在: {}".format(DB_FILE))
        return False

    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        print("\n[1] 检查当前数据库状态:")

        # 检查各表数据
        cursor.execute("SELECT COUNT(*) FROM trades")
        trades_count = cursor.fetchone()[0]
        print("  trades表: {} 条".format(trades_count))

        cursor.execute("SELECT COUNT(*) FROM fund_transactions")
        fund_count = cursor.fetchone()[0]
        print("  fund_transactions表: {} 条".format(fund_count))

        cursor.execute("SELECT COUNT(*) FROM system_state")
        state_count = cursor.fetchone()[0]
        print("  system_state表: {} 条".format(state_count))

        print("\n[2] 清空所有交易记录...")
        cursor.execute("DELETE FROM trades")
        print("  已清空 trades表: {} 条记录".format(trades_count))

        print("\n[3] 清空所有资金变动记录...")
        cursor.execute("DELETE FROM fund_transactions")
        print("  已清空 fund_transactions表: {} 条记录".format(fund_count))

        print("\n[4] 清空所有系统状态...")
        cursor.execute("DELETE FROM system_state")
        print("  已清空 system_state表: {} 条记录".format(state_count))

        print("\n[5] 重置系统状态为初始值...")
        current_time = int(time.time())

        # 插入正确的初始状态
        cursor.execute("INSERT INTO system_state (key, value, updated_at) VALUES (?, ?, ?)",
                      ('account_balance', '1000.0', current_time))
        cursor.execute("INSERT INTO system_state (key, value, updated_at) VALUES (?, ?, ?)",
                      ('available_balance', '1000.0', current_time))
        cursor.execute("INSERT INTO system_state (key, value, updated_at) VALUES (?, ?, ?)",
                      ('total_pnl', '0.0', current_time))
        cursor.execute("INSERT INTO system_state (key, value, updated_at) VALUES (?, ?, ?)",
                      ('total_margin', '0.0', current_time))
        cursor.execute("INSERT INTO system_state (key, value, updated_at) VALUES (?, ?, ?)",
                      ('initial_balance', '1000.0', current_time))
        cursor.execute("INSERT INTO system_state (key, value, updated_at) VALUES (?, ?, ?)",
                      ('reset_time', str(current_time), current_time))

        print("  已重置系统状态:")
        print("    - account_balance: $1,000.00")
        print("    - available_balance: $1,000.00")
        print("    - total_pnl: $0.00")
        print("    - total_margin: $0.00")
        print("    - initial_balance: $1,000.00")
        print("    - reset_time: {}".format(time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(current_time))))

        # 提交更改
        conn.commit()

        print("\n[6] 验证清理结果:")
        cursor.execute("SELECT COUNT(*) FROM trades")
        trades_after = cursor.fetchone()[0]
        print("  trades表: {} 条".format(trades_after))

        cursor.execute("SELECT COUNT(*) FROM fund_transactions")
        fund_after = cursor.fetchone()[0]
        print("  fund_transactions表: {} 条".format(fund_after))

        cursor.execute("SELECT COUNT(*) FROM system_state")
        state_after = cursor.fetchone()[0]
        print("  system_state表: {} 条".format(state_after))

        cursor.execute("SELECT key, value FROM system_state WHERE key IN ('account_balance', 'available_balance', 'total_pnl')")
        for key, value in cursor.fetchall():
            print("  {}: {}".format(key, value))

        conn.close()

        # 验证交易引擎内存状态
        print("\n[7] 验证交易引擎内存状态...")
        try:
            from trading_engine import IntelligentTradingEngine
            from data_service import IntelligentRealDataService

            data_service = IntelligentRealDataService()
            trading_engine = IntelligentTradingEngine(data_service)

            print("  trading_history: {} 条".format(len(trading_engine.trading_history)))
            print("  fund_transactions: {} 条".format(len(trading_engine.fund_transactions)))
            print("  positions: {} 个".format(len(trading_engine.positions)))
            print("  account_balance: ${:.2f}".format(trading_engine.account_balance))
            print("  available_balance: ${:.2f}".format(trading_engine.available_balance))
            print("  total_pnl: ${:.2f}".format(trading_engine.total_pnl))

            # 测试API返回
            summary = trading_engine.get_account_summary()
            print("\n  API测试结果:")
            print("    account_balance: ${:.2f}".format(summary['account_balance']))
            print("    available_balance: ${:.2f}".format(summary['available_balance']))
            print("    total_pnl: ${:.2f}".format(summary['total_pnl']))

        except Exception as e:
            print("  验证交易引擎失败: {}".format(e))

        print("\n" + "=" * 80)
        print("系统重置完成！")
        print("=" * 80)
        print("\n清理摘要:")
        print("  数据库:")
        print("    - trades: {} 条 → 0 条".format(trades_count))
        print("    - fund_transactions: {} 条 → 0 条".format(fund_count))
        print("    - system_state: {} 条 → 6 条 (仅保留必要状态)")
        print("  账户余额: $1,000.00 (重置)")
        print("\n下一步操作:")
        print("  1. 重启服务: python main.py")
        print("  2. 清除浏览器缓存: Ctrl + F5")
        print("  3. 验证三处余额一致: $1,000")
        print("  4. 测试交易功能")

        return True

    except Exception as e:
        print("\nERROR: 重置过程中发生错误: {}".format(e))
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = complete_system_reset()

    if success:
        print("\n" + "=" * 80)
        print("系统已完全重置！现在所有数据都是干净的！")
        print("=" * 80)
        sys.exit(0)
    else:
        print("\n" + "=" * 80)
        print("系统重置失败！请检查错误信息！")
        print("=" * 80)
        sys.exit(1)
