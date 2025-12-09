#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
清理重复持仓数据
"""

import sqlite3
import time

DB_FILE = 'intelligent_trading_system.db'

def cleanup_duplicates():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    print("=== 开始清理重复持仓 ===")
    
    # 1. 找出需要清理的重复持仓
    cursor.execute("""
        SELECT symbol, entry_price, size, side, COUNT(*) as count, MIN(id) as keep_id
        FROM trades 
        WHERE status='open' 
        GROUP BY symbol, entry_price, size, side
        HAVING COUNT(*) > 1
    """)
    
    duplicates_to_clean = cursor.fetchall()
    print(f"发现 {len(duplicates_to_clean)} 组重复持仓需要清理")
    
    total_cleaned = 0
    
    for symbol, entry_price, size, side, count, keep_id in duplicates_to_clean:
        print(f"\n清理 {symbol} 重复持仓: 保留ID={keep_id}, 清理数量={count-1}")
        
        # 2. 找出要删除的重复记录（保留最新的一个）
        cursor.execute("""
            SELECT id FROM trades 
            WHERE symbol=? AND entry_price=? AND size=? AND side=? AND status='open' AND id!=?
            ORDER BY id DESC
        """, (symbol, entry_price, size, side, keep_id))
        
        ids_to_delete = [row[0] for row in cursor.fetchall()]
        
        # 3. 删除重复记录
        for delete_id in ids_to_delete:
            cursor.execute("DELETE FROM trades WHERE id=?", (delete_id,))
            total_cleaned += 1
            print(f"  已删除重复持仓 ID: {delete_id}")
    
    # 4. 验证清理结果
    cursor.execute("SELECT COUNT(*) FROM trades WHERE status='open'")
    remaining_open = cursor.fetchone()[0]
    
    cursor.execute("SELECT symbol, COUNT(*) FROM trades WHERE status='open' GROUP BY symbol")
    remaining_by_symbol = cursor.fetchall()
    
    print(f"\n=== 清理完成 ===")
    print(f"总共清理了 {total_cleaned} 个重复持仓")
    print(f"剩余未平仓位: {remaining_open} 个")
    print("剩余持仓分布:")
    for symbol, count in remaining_by_symbol:
        print(f"  {symbol}: {count} 个")
    
    # 5. 提交更改
    conn.commit()
    conn.close()
    
    print("\n✅ 重复持仓清理完成！")

if __name__ == "__main__":
    cleanup_duplicates()