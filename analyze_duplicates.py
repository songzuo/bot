#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析重复持仓问题
"""

import sqlite3
from collections import defaultdict

DB_FILE = 'intelligent_trading_system.db'

def analyze_duplicates():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # 检查重复持仓
    print("=== 重复持仓分析 ===")
    cursor.execute("SELECT symbol, COUNT(*) as count FROM trades WHERE status='open' GROUP BY symbol")
    symbol_counts = cursor.fetchall()
    
    duplicates = []
    for symbol, count in symbol_counts:
        if count > 1:
            duplicates.append((symbol, count))
            print(f"⚠️  {symbol}: {count} 个重复持仓")
    
    if not duplicates:
        print("✅ 没有发现重复持仓")
    else:
        print(f"\n🚨 发现 {len(duplicates)} 个币种存在重复持仓")
        
        # 详细分析每个重复币种
        for symbol, count in duplicates:
            print(f"\n--- {symbol} 详细分析 ---")
            cursor.execute("""
                SELECT id, entry_price, size, entry_time, current_price, unrealized_pnl, margin_used 
                FROM trades 
                WHERE symbol=? AND status='open' 
                ORDER BY entry_time
            """, (symbol,))
            positions = cursor.fetchall()
            
            for i, row in enumerate(positions):
                print(f"  持仓{i+1}: ID={row[0]} 入场价={row[1]} 数量={row[2]} "
                      f"入场时间={row[3]} 当前价={row[4]} 未实现盈亏={row[5]} 保证金={row[6]}")
    
    # 检查已平仓位的重复情况
    print("\n=== 已平仓位分析 ===")
    cursor.execute("SELECT symbol, COUNT(*) as count FROM trades WHERE status='closed' GROUP BY symbol")
    closed_counts = cursor.fetchall()
    
    closed_duplicates = []
    for symbol, count in closed_counts:
        if count > 1:
            closed_duplicates.append((symbol, count))
    
    if closed_duplicates:
        print(f"发现 {len(closed_duplicates)} 个币种存在重复已平仓位")
        for symbol, count in closed_duplicates[:3]:  # 只显示前3个
            print(f"  {symbol}: {count} 个已平仓位")
    
    # 检查资金流水
    print("\n=== 资金流水统计 ===")
    cursor.execute("SELECT COUNT(*) FROM fund_transactions")
    ft_count = cursor.fetchone()[0]
    print(f"总资金流水记录数: {ft_count}")
    
    cursor.execute("SELECT type, COUNT(*) as count, SUM(amount) as total FROM fund_transactions GROUP BY type")
    ft_stats = cursor.fetchall()
    for ft_type, count, total in ft_stats:
        print(f"  {ft_type}: {count} 笔, 总计 {total:.2f}")

    conn.close()

if __name__ == "__main__":
    analyze_duplicates()