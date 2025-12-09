import sqlite3
import time
import logging

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def rebuild_missing_tables():
    """
    重建缺失的关键表：trades、positions和fund_transactions
    """
    db_path = 'intelligent_trading_system.db'
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 提升数据库性能和安全性
        cursor.execute('PRAGMA journal_mode=WAL')
        cursor.execute('PRAGMA synchronous=FULL')
        
        # 开始事务
        conn.execute('BEGIN IMMEDIATE')
        
        # 1. 重建trades表
        logger.info("开始重建trades表...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                size REAL NOT NULL,
                entry_price REAL NOT NULL,
                current_price REAL,
                leverage INTEGER DEFAULT 1,
                unrealized_pnl REAL DEFAULT 0.0,
                realized_pnl REAL DEFAULT 0.0,
                entry_time REAL NOT NULL,
                exit_time REAL,
                status TEXT DEFAULT 'open',
                margin_used REAL DEFAULT 0.0,
                liquidation_price REAL,
                stop_loss REAL DEFAULT 0.0,
                take_profit REAL DEFAULT 0.0,
                fee_open REAL DEFAULT 0.001,
                fee_close REAL DEFAULT 0.001,
                exchange TEXT DEFAULT 'intelligent_exchange',
                open_trade_value REAL DEFAULT 0.0,
                max_rate REAL DEFAULT 0.0,
                min_rate REAL DEFAULT 0.0,
                max_stake_amount REAL DEFAULT 0.0,
                strategy TEXT DEFAULT 'IntelligentStrategy',
                enter_tag TEXT,
                exit_reason TEXT,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
        """)
        logger.info("trades表重建完成")
        
        # 2. 重建positions表（基于trades表结构，用于开放仓位管理）
        logger.info("开始重建positions表...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                size REAL NOT NULL,
                entry_price REAL NOT NULL,
                current_price REAL,
                leverage INTEGER DEFAULT 1,
                unrealized_pnl REAL DEFAULT 0.0,
                realized_pnl REAL DEFAULT 0.0,
                entry_time REAL NOT NULL,
                exit_time REAL,
                status TEXT DEFAULT 'open',
                margin_used REAL DEFAULT 0.0,
                liquidation_price REAL,
                stop_loss REAL DEFAULT 0.0,
                take_profit REAL DEFAULT 0.0,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
        """)
        logger.info("positions表重建完成")
        
        # 3. 重建fund_transactions表
        logger.info("开始重建fund_transactions表...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fund_transactions (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                amount REAL NOT NULL,
                balance_before REAL NOT NULL,
                balance_after REAL NOT NULL,
                timestamp REAL NOT NULL,
                note TEXT,
                status TEXT DEFAULT 'completed',
                created_at REAL NOT NULL
            )
        """)
        logger.info("fund_transactions表重建完成")
        
        # 4. 创建索引优化查询性能
        logger.info("创建索引优化查询性能...")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades (symbol)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_trades_status ON trades (status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_trades_entry_time ON trades (entry_time)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_positions_status ON positions (status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_fund_transactions_timestamp ON fund_transactions (timestamp)")
        
        # 添加初始入金记录到fund_transactions表
        try:
            # 检查是否已有记录
            cursor.execute("SELECT COUNT(*) FROM fund_transactions")
            count = cursor.fetchone()[0]
            
            if count == 0:
                import uuid
                tx_id = f"ft_{uuid.uuid4().hex[:16]}"
                now = time.time()
                initial_balance = 100000.0
                
                cursor.execute("INSERT INTO fund_transactions (id, type, amount, balance_before, balance_after, timestamp, note, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (
                    tx_id, 'deposit', initial_balance, 0.0, initial_balance, 
                    now, '系统初始化', 'completed', now
                ))
                logger.info(f"已添加初始入金记录: {tx_id}, 金额: {initial_balance}")
        except Exception as e:
            logger.warning(f"添加初始入金记录失败: {e}")
        
        # 提交事务
        conn.commit()
        logger.info("✅ 所有缺失表重建完成！")
        
    except Exception as e:
        logger.error(f"重建表过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
        # 回滚事务
        conn.rollback()
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    print("开始重建缺失的数据库表...")
    rebuild_missing_tables()
    print("\n请运行 python check_db.py 验证表是否已成功重建")