#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查智能交易系统数据库内容
"""

import sqlite3

DB_FILE = 'intelligent_trading_system.db'

def check_data():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # 检查trades表数据
    print("=== trades表数据 ===")
    cursor.execute("SELECT COUNT(*) FROM trades")
    count = cursor.fetchone()[0]
    print(f"总记录数: {count}")
    
    if count > 0:
        cursor.execute("SELECT id, symbol, side, size, entry_price, current_price, status, realized_pnl, entry_time, exit_time FROM trades LIMIT 10")
        for row in cursor.fetchall():
            print(f"ID:{row[0]} 交易对:{row[1]} 方向:{row[2]} 数量:{row[3]} 入场价:{row[4]} 当前价:{row[5]} 状态:{row[6]} 已实现盈亏:{row[7]} 入场时间:{row[8]} 出场时间:{row[9]}")
    
    # 检查未平仓位
    print("\n=== 未平仓位 ===")
    cursor.execute("SELECT id, symbol, side, size, entry_price, current_price, unrealized_pnl, margin_used FROM trades WHERE status='open'")
    open_positions = cursor.fetchall()
    print(f"未平仓位数量: {len(open_positions)}")
    for row in open_positions:
        print(f"ID:{row[0]} 交易对:{row[1]} 方向:{row[2]} 数量:{row[3]} 入场价:{row[4]} 当前价:{row[5]} 未实现盈亏:{row[6]} 保证金:{row[7]}")
    
    # 检查已平仓位
    print("\n=== 已平仓位 ===")
    cursor.execute("SELECT id, symbol, side, size, entry_price, current_price, realized_pnl, exit_time, exit_reason FROM trades WHERE status='closed'")
    closed_positions = cursor.fetchall()
    print(f"已平仓位数量: {len(closed_positions)}")
    for row in closed_positions:
        print(f"ID:{row[0]} 交易对:{row[1]} 方向:{row[2]} 数量:{row[3]} 入场价:{row[4]} 出场价:{row[5]} 已实现盈亏:{row[6]} 出场时间:{row[7]} 出场原因:{row[8]}")

    # 检查fund_transactions表
    print("\n=== 资金流水 ===")
    cursor.execute("SELECT COUNT(*) FROM fund_transactions")
    ft_count = cursor.fetchone()[0]
    print(f"资金流水记录数: {ft_count}")
    
    if ft_count > 0:
        cursor.execute("SELECT type, amount, balance_before, balance_after, note, timestamp FROM fund_transactions ORDER BY timestamp DESC LIMIT 5")
        for row in cursor.fetchall():
            print(f"类型:{row[0]} 金额:{row[1]} 变更前余额:{row[2]} 变更后余额:{row[3]} 备注:{row[4]} 时间:{row[5]}")

    conn.close()

if __name__ == "__main__":
    check_data()