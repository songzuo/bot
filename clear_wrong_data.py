#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
清理数据库中的错误资金变动记录
"""

import sqlite3
import os

# 找到最新使用的数据库文件
DB_FILE = 'intelligent_trading_system.db'

def clear_wrong_data():
    """清空错误的交易和资金变动记录"""
    print("=" * 70)
    print("清理数据库中的错误记录")
    print("=" * 70)

    if not os.path.exists(DB_FILE):
        print("ERROR: 数据库文件不存在: {}".format(DB_FILE))
        return

    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        # 检查现有数据
        print("\n当前数据库状态:")

        cursor.execute("SELECT COUNT(*) FROM fund_transactions")
        fund_count = cursor.fetchone()[0]
        print("  资金变动记录: {} 条".format(fund_count))

        cursor.execute("SELECT COUNT(*) FROM trades")
        trades_count = cursor.fetchone()[0]
        print("  交易记录: {} 条".format(trades_count))

        cursor.execute("SELECT key, value FROM system_state WHERE key IN ('account_balance', 'available_balance')")
        for key, value in cursor.fetchall():
            print("  {}: {}".format(key, value))

        # 清空所有记录
        print("\n清空以下表的数据...")

        cursor.execute("DELETE FROM fund_transactions")
        print("  已清空 fund_transactions 表 ({} 条记录)".format(fund_count))

        cursor.execute("DELETE FROM trades")
        print("  已清空 trades 表 ({} 条记录)".format(trades_count))

        # 重置账户余额为正确值
        print("\n重置账户余额为正确值...")
        cursor.execute("DELETE FROM system_state WHERE key IN ('account_balance', 'available_balance', 'total_pnl', 'total_margin')")
        cursor.execute("INSERT INTO system_state (key, value) VALUES (?, ?)",
                      ('account_balance', '1000.0'))
        cursor.execute("INSERT INTO system_state (key, value) VALUES (?, ?)",
                      ('available_balance', '1000.0'))
        cursor.execute("INSERT INTO system_state (key, value) VALUES (?, ?)",
                      ('total_pnl', '0.0'))
        cursor.execute("INSERT INTO system_state (key, value) VALUES (?, ?)",
                      ('total_margin', '0.0'))
        print("  已重置账户余额为 $1,000.00")

        # 提交更改
        conn.commit()

        # 验证清空结果
        print("\n清理完成后的状态:")
        cursor.execute("SELECT COUNT(*) FROM fund_transactions")
        fund_count_after = cursor.fetchone()[0]
        print("  资金变动记录: {} 条".format(fund_count_after))

        cursor.execute("SELECT COUNT(*) FROM trades")
        trades_count_after = cursor.fetchone()[0]
        print("  交易记录: {} 条".format(trades_count_after))

        cursor.execute("SELECT key, value FROM system_state WHERE key IN ('account_balance', 'available_balance')")
        for key, value in cursor.fetchall():
            print("  {}: {}".format(key, value))

        conn.close()

        print("\n" + "=" * 70)
        print("数据清理成功！数据库已重置为干净状态")
        print("=" * 70)

    except Exception as e:
        print("\n清理失败: {}".format(e))
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    clear_wrong_data()
