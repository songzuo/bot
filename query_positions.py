#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查询仓位表数据
"""

import sqlite3
import os
from datetime import datetime

def query_positions_data():
    """查询所有表数据"""
    DB_FILE = 'intelligent_trading_system.db'
    
    if not os.path.exists(DB_FILE):
        print(f"错误: 数据库文件不存在: {DB_FILE}")
        return
    
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        print("=" * 80)
        print(f"查询数据库表数据 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
        # 获取所有表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        print("\n[1] 数据库表列表:")
        for table in tables:
            print(f"  - {table[0]}")
        
        print("\n[2] 所有表详细数据:")
        # 对每个表执行查询
        for table in tables:
            table_name = table[0]
            print(f"\n=== 表: {table_name} ===")
            
            # 获取表结构
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = cursor.fetchall()
            column_names = [col[1] for col in columns]
            
            print(f"表结构: {', '.join(column_names)}")
            
            # 查询记录数
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            print(f"记录数量: {count}")
            
            # 查询数据
            if count > 0:
                cursor.execute(f"SELECT * FROM {table_name} LIMIT 5")
                rows = cursor.fetchall()
                
                print(f"\n数据 (前5条):")
                for i, row in enumerate(rows):
                    print(f"\n  记录 {i+1}:")
                    for j, value in enumerate(row):
                        print(f"    {column_names[j]}: {value}")
                
                if count > 5:
                    print(f"\n  ... 还有 {count - 5} 条记录")
            else:
                print("  (无数据)")
        
        print("\n" + "=" * 80)
        print("查询完成")
        
    except Exception as e:
        print(f"\n查询错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    query_positions_data()