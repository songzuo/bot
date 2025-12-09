#!/usr/bin/env python3
"""
检查仓位数据情况
功能：查询数据库中交易记录和相关表的数据统计
"""

import sqlite3
import os
from pathlib import Path

def check_database_tables(db_path="intelligent_trading_system.db"):
    """
    检查数据库中各表的数据情况
    """
    if not Path(db_path).exists():
        print(f"错误：数据库文件不存在: {db_path}")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print(f"\n=== 数据库检查: {db_path} ===")
        
        # 检查所有表的存在性和数据量
        tables_to_check = [
            'trades',
            'orders',
            'fund_transactions',
            'system_state'
        ]
        
        for table in tables_to_check:
            try:
                # 检查表是否存在
                cursor.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table}';")
                if cursor.fetchone():
                    # 查询表的数据量
                    cursor.execute(f"SELECT COUNT(*) FROM {table};")
                    count = cursor.fetchone()[0]
                    print(f"📊 表 '{table}': {count} 条记录")
                    
                    # 如果是trades表，显示一些详情
                    if table == 'trades' and count > 0:
                        print("\n最近5条交易记录:")
                        cursor.execute("""
                            SELECT id, symbol, side, size, entry_price, exit_price, 
                                   CASE WHEN exit_price IS NOT NULL THEN (exit_price - entry_price) * size ELSE NULL END as profit
                            FROM trades 
                            ORDER BY id DESC 
                            LIMIT 5
                        """)
                        trades = cursor.fetchall()
                        for trade in trades:
                            print(f"  ID: {trade[0]}, 交易对: {trade[1]}, 方向: {trade[2]}, 数量: {trade[3]}, 入场价: {trade[4]}, 出场价: {trade[5]}, 盈利: {trade[6]}")
            except sqlite3.Error as e:
                print(f"❌ 检查表 '{table}' 时出错: {e}")
        
        # 检查系统状态
        print("\n📋 系统状态信息:")
        try:
            cursor.execute("SELECT key, value FROM system_state ORDER BY key;")
            system_state = cursor.fetchall()
            if system_state:
                for key, value in system_state:
                    print(f"  {key}: {value}")
            else:
                print("  系统状态表为空")
        except sqlite3.Error as e:
            print(f"❌ 检查系统状态时出错: {e}")
        
        # 检查数据库表结构
        print("\n🏗️  数据库表结构:")
        for table in tables_to_check:
            try:
                cursor.execute(f"PRAGMA table_info({table});")
                columns = cursor.fetchall()
                if columns:
                    print(f"  表 '{table}' 的列:")
                    for col in columns:
                        print(f"    - {col[1]} ({col[2]})")
            except sqlite3.Error as e:
                print(f"❌ 获取表 '{table}' 结构时出错: {e}")
                
        print("\n✅ 数据库检查完成")
        
    except sqlite3.Error as e:
        print(f"❌ 数据库连接失败: {e}")
    finally:
        if 'conn' in locals():
            conn.close()

def main():
    """
    主函数
    """
    print("🔍 开始检查仓位数据...")
    check_database_tables()
    print("\n💡 注意: 如果数据为空，说明之前的清空操作已成功完成")

if __name__ == "__main__":
    main()