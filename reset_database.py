import sqlite3
import os
import logging
from datetime import datetime

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def reset_database():
    """重置数据库，清理交易数据但保留系统配置"""
    db_path = 'intelligent_trading_system.db'
    
    if not os.path.exists(db_path):
        logger.warning(f"数据库文件 {db_path} 不存在")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 创建备份表名
        backup_suffix = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 获取所有表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        # 定义要清理的表
        tables_to_clean = ['trades', 'orders', 'positions', 'fund_transactions', 'audit_log', 'validation_results']
        tables_to_backup = [t[0] for t in tables if t[0] in tables_to_clean and t[0] != 'sqlite_sequence']
        
        # 备份并清理数据
        for table in tables_to_backup:
            # 创建备份表
            backup_table = f"{table}_backup_{backup_suffix}"
            try:
                cursor.execute(f"DROP TABLE IF EXISTS {backup_table}")
                cursor.execute(f"CREATE TABLE {backup_table} AS SELECT * FROM {table}")
                logger.info(f"已备份表 {table} 到 {backup_table}")
                
                # 清空原表
                cursor.execute(f"DELETE FROM {table}")
                logger.info(f"已清空表 {table}")
            except Exception as e:
                logger.error(f"处理表 {table} 时出错: {e}")
        
        # 重置账户信息为初始值
        initial_balance = 100000.0
        
        # 重置account_info表
        if any(t[0] == 'account_info' for t in tables):
            try:
                # 删除现有账户信息
                cursor.execute("DELETE FROM account_info")
                # 插入初始账户信息（使用正确的字段名）
                cursor.execute("INSERT INTO account_info (account_balance, total_pnl, last_updated) VALUES (?, ?, ?)",
                               (initial_balance, 0.0, datetime.now().timestamp()))
                logger.info(f"已重置account_info，初始余额: {initial_balance}")
            except Exception as e:
                logger.error(f"重置account_info时出错: {e}")
        
        # 重置system_state表中的账户余额
        if any(t[0] == 'system_state' for t in tables):
            try:
                current_time = datetime.now().timestamp()
                # 更新或插入账户余额信息
                for key, value in [
                    ('account_balance', str(initial_balance)),
                    ('available_balance', str(initial_balance)),
                    ('margin_used', '0.0'),
                    ('total_pnl', '0.0'),
                    ('unrealized_pnl', '0.0'),
                    ('active_positions', '0'),
                    ('total_trades', '0')
                ]:
                    cursor.execute("""
                        INSERT OR REPLACE INTO system_state (key, value, updated_at)
                        VALUES (?, ?, ?)
                    """, (key, value, current_time))
                logger.info(f"已重置system_state中的账户状态")
            except Exception as e:
                logger.error(f"重置system_state时出错: {e}")
        
        # 添加初始入金记录
        if any(t[0] == 'fund_transactions' for t in tables):
            try:
                import uuid
                tx_id = f"ft_{uuid.uuid4().hex[:16]}"
                cursor.execute("""
                    INSERT INTO fund_transactions 
                    (id, type, amount, balance_before, balance_after, timestamp, note, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    tx_id, 'deposit', initial_balance, 0.0, initial_balance, 
                    datetime.now().timestamp(), '系统初始化', 'completed', datetime.now().timestamp()
                ))
                logger.info(f"已添加初始入金记录: {tx_id}")
            except Exception as e:
                logger.error(f"添加初始入金记录时出错: {e}")
        
        # 提交事务
        conn.commit()
        logger.info("数据库重置完成")
        
    except Exception as e:
        logger.error(f"数据库重置失败: {e}")
        if 'conn' in locals():
            conn.rollback()
    finally:
        if 'conn' in locals():
            conn.close()

def show_database_status():
    """显示数据库当前状态"""
    db_path = 'intelligent_trading_system.db'
    
    if not os.path.exists(db_path):
        logger.warning(f"数据库文件 {db_path} 不存在")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 显示表统计信息
        logger.info("\n=== 数据库当前状态 ===")
        
        # 获取所有表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        for table in tables:
            table_name = table[0]
            if table_name == 'sqlite_sequence':
                continue
            
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                count = cursor.fetchone()[0]
                logger.info(f"表 {table_name}: {count} 条记录")
            except:
                pass
        
        # 显示账户信息
        try:
            cursor.execute("SELECT * FROM account_info ORDER BY last_updated DESC LIMIT 1")
            account = cursor.fetchone()
            if account:
                logger.info(f"\n当前账户信息:")
                logger.info(f"账户余额: {account[1]}")
                logger.info(f"可用余额: {account[2]}")
        except:
            pass
        
    finally:
        conn.close()

if __name__ == "__main__":
    logger.info("开始重置数据库...")
    reset_database()
    show_database_status()
    logger.info("重置完成，请重新启动交易引擎")