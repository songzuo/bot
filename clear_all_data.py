#!/usr/bin/env python3
"""
清空系统数据脚本
功能：
1. 清空数据库中的所有表数据（保留表结构）
2. 重置系统状态到初始值
3. 保持数据库索引完整性
"""

import logging
import sqlite3
import time
from pathlib import Path

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("clear_data.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("clear_all_data")

def clear_database_tables(db_path="intelligent_trading_system.db"):
    """
    清空数据库中的所有表数据（保留表结构）
    """
    if not Path(db_path).exists():
        logger.warning(f"数据库文件不存在: {db_path}")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        logger.info(f"开始清空数据库: {db_path}")
        print(f"开始清空数据库: {db_path}")
        
        # 开始事务
        conn.execute('BEGIN TRANSACTION')
        
        # 清空各个表的数据（保留表结构）
        tables_to_clear = [
            'orders',       # 先清空订单表（外键依赖）
            'trades',       # 然后清空交易表
            'trading_positions',  # 清空交易仓位表
            'positions',    # 清空positions表
            'fund_transactions',  # 清空资金变动表
            'system_state'  # 清空系统状态表
        ]
        
        for table in tables_to_clear:
            try:
                cursor.execute(f"DELETE FROM {table}")
                logger.info(f"已清空表: {table}")
                print(f"已清空表: {table}")
            except sqlite3.Error as e:
                logger.warning(f"表 {table} 可能不存在或已被清空: {e}")
                print(f"表 {table} 可能不存在或已被清空: {e}")
        
        # 重置自增ID
        for table in ['orders', 'trades']:
            try:
                cursor.execute(f"DELETE FROM sqlite_sequence WHERE name='{table}'")
            except sqlite3.Error as e:
                logger.warning(f"重置 {table} 自增ID失败: {e}")
        
        # 提交事务
        conn.commit()
        logger.info("数据库表数据清空成功")
        print("数据库表数据清空成功")
        
        # 恢复默认系统状态
        restore_default_system_state(cursor)
        conn.commit()
        
        return True
        
    except sqlite3.Error as e:
        logger.error(f"数据库操作失败: {e}")
        print(f"数据库操作失败: {e}")
        if 'conn' in locals():
            conn.rollback()
        return False
    finally:
        if 'conn' in locals():
            conn.close()

def restore_default_system_state(cursor):
    """
    恢复默认系统状态
    """
    default_state = [
        ('account_balance', '100000.0'),
        ('available_balance', '100000.0'),
        ('last_sync_time', str(time.time())),
        ('positions_count', '0'),
        ('trades_count', '0'),
        ('fund_transactions_count', '0')
    ]
    
    for key, value in default_state:
        cursor.execute(
            "INSERT INTO system_state (key, value, updated_at) VALUES (?, ?, ?)",
            (key, value, time.time())
        )
        logger.info(f"恢复系统状态: {key} = {value}")
        print(f"恢复系统状态: {key} = {value}")

def create_empty_memory_clear_script():
    """
    创建一个内存清空脚本，用于重启服务时清空内存数据
    """
    memory_clear_script = '''
# 内存数据清空脚本
# 在系统重启时自动执行以确保内存数据与数据库同步

import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from trading_engine import IntelligentTradingEngine

def clear_memory_data():
    """清空交易引擎内存数据"""
    print("清空内存数据...")
    # 重置内存中的持仓数据
    if hasattr(IntelligentTradingEngine, '_instance') and IntelligentTradingEngine._instance:
        engine = IntelligentTradingEngine._instance
        engine.positions.clear()
        engine.trading_history.clear()
        engine.fund_transactions.clear()
        engine.open_orders.clear()
        print("内存数据已清空")
    else:
        print("交易引擎未初始化，内存数据无需清空")

if __name__ == "__main__":
    clear_memory_data()
'''
    
    with open('clear_memory_data.py', 'w', encoding='utf-8') as f:
            f.write(memory_clear_script)
    logger.info("创建内存数据清空脚本: clear_memory_data.py")
    print("创建内存数据清空脚本: clear_memory_data.py")

def main():
    """
    主函数
    """
    logger.info("开始执行数据清空操作...")
    print("开始执行数据清空操作...")
    
    # 清空数据库
    success = clear_database_tables()
    
    # 创建内存清空脚本
    create_empty_memory_clear_script()
    
    if success:
        logger.info("所有数据清空操作完成！")
        logger.info("系统已重置为初始状态，账户余额: 100000.0")
        logger.info("提示：重启应用后将使用空数据状态")
        
        print("\n所有数据清空操作完成！")
        print("系统已重置为初始状态，账户余额: 100000.0")
        print("提示：重启应用后将使用空数据状态")
        print("提示：运行 clear_memory_data.py 可清空内存数据")
    else:
        logger.error("数据清空操作失败！")
        print("数据清空操作失败！")

if __name__ == "__main__":
    main()
