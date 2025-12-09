"""
Freqtrade数据库扩展
为集成Freqtrade功能模块而扩展数据库表结构
"""

import sqlite3
import logging
from typing import List, Dict, Optional, Any

logger = logging.getLogger(__name__)


class DatabaseExtensions:
    """数据库扩展管理器"""

    @staticmethod
    def extend_database_schema(cursor: sqlite3.Cursor):
        """扩展数据库架构支持Freqtrade功能模块"""
        try:
            # 1. 创建保护机制记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS protection_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    type TEXT NOT NULL,
                    pair TEXT,
                    reason TEXT NOT NULL,
                    trigger_value REAL,
                    threshold_value REAL,
                    lookback_period INTEGER,
                    stopped BOOLEAN DEFAULT 0,
                    triggered_at REAL NOT NULL,
                    released_at REAL,
                    duration REAL,
                    message TEXT
                )
            """)
            logger.info("Created protection_logs table")

            # 2. 创建指标计算缓存表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS metrics_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    metric_type TEXT NOT NULL,
                    symbol TEXT,
                    timeframe TEXT,
                    value REAL,
                    timestamp REAL NOT NULL,
                    calculated_at REAL NOT NULL,
                    data JSON
                )
            """)
            logger.info("Created metrics_cache table")

            # 3. 创建交易对筛选记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS pairlist_filters (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filter_name TEXT NOT NULL,
                    pair TEXT NOT NULL,
                    filter_value REAL,
                    filter_data TEXT,
                    passed BOOLEAN NOT NULL,
                    timestamp REAL NOT NULL
                )
            """)
            logger.info("Created pairlist_filters table")

            # 4. 创建回测分析记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS backtest_analysis (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    strategy_name TEXT NOT NULL,
                    pair TEXT NOT NULL,
                    profit_abs REAL,
                    profit_ratio REAL,
                    profit_mean REAL,
                    profit_std REAL,
                    winrate REAL,
                    trades_count INTEGER,
                    time_interval TEXT,
                    timeframe TEXT,
                    start_date REAL,
                    end_date REAL,
                    analysis_data JSON,
                    created_at REAL NOT NULL
                )
            """)
            logger.info("Created backtest_analysis table")

            # 5. 创建交易分析表（进出场分析）
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS trade_analysis (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trade_id INTEGER,
                    symbol TEXT NOT NULL,
                    enter_reason TEXT,
                    exit_reason TEXT,
                    signal_strength REAL,
                    enter_tag TEXT,
                    exit_tag TEXT,
                    win BOOLEAN,
                    profit_abs REAL,
                    analysis_data JSON,
                    created_at REAL NOT NULL,
                    FOREIGN KEY (trade_id) REFERENCES trades (id)
                )
            """)
            logger.info("Created trade_analysis table")

            # 6. 创建风险指标记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS risk_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    metric_name TEXT NOT NULL,
                    symbol TEXT,
                    value REAL NOT NULL,
                    threshold REAL,
                    risk_level TEXT,
                    timestamp REAL NOT NULL,
                    details JSON
                )
            """)
            logger.info("Created risk_metrics table")

            # 7. 创建交易对推荐记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS pair_recommendations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pair TEXT NOT NULL,
                    score REAL NOT NULL,
                    reason TEXT,
                    recommendation_type TEXT,
                    metadata JSON,
                    created_at REAL NOT NULL,
                    expires_at REAL
                )
            """)
            logger.info("Created pair_recommendations table")

            # 8. 创建策略性能指标表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS strategy_performance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    strategy_name TEXT NOT NULL,
                    timeframe TEXT,
                    period_start REAL NOT NULL,
                    period_end REAL NOT NULL,
                    total_trades INTEGER DEFAULT 0,
                    winning_trades INTEGER DEFAULT 0,
                    losing_trades INTEGER DEFAULT 0,
                    profit_abs REAL DEFAULT 0.0,
                    profit_ratio REAL DEFAULT 0.0,
                    winrate REAL DEFAULT 0.0,
                    avg_win REAL DEFAULT 0.0,
                    avg_loss REAL DEFAULT 0.0,
                    profit_factor REAL DEFAULT 0.0,
                    sharpe_ratio REAL DEFAULT 0.0,
                    max_drawdown REAL DEFAULT 0.0,
                    performance_data JSON,
                    created_at REAL NOT NULL
                )
            """)
            logger.info("Created strategy_performance table")

            # 9. 创建通知记录表（RPC通知）
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS notification_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    channel TEXT NOT NULL,
                    message TEXT NOT NULL,
                    notification_type TEXT,
                    status TEXT DEFAULT 'sent',
                    sent_at REAL NOT NULL,
                    metadata JSON
                )
            """)
            logger.info("Created notification_logs table")

            # 10. 创建数据快照表（定期备份）
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS data_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    snapshot_type TEXT NOT NULL,
                    symbol TEXT,
                    data JSON NOT NULL,
                    created_at REAL NOT NULL
                )
            """)
            logger.info("Created data_snapshots table")

            # 创建索引优化查询性能
            DatabaseExtensions._create_extension_indexes(cursor)

            logger.info("Database schema extension completed successfully")

        except Exception as e:
            logger.error(f"Error extending database schema: {e}")
            raise

    @staticmethod
    def _create_extension_indexes(cursor: sqlite3.Cursor):
        """创建扩展表的索引"""
        indices = [
            "CREATE INDEX IF NOT EXISTS idx_protection_type ON protection_logs (type)",
            "CREATE INDEX IF NOT EXISTS idx_protection_triggered_at ON protection_logs (triggered_at)",
            "CREATE INDEX IF NOT EXISTS idx_metrics_type ON metrics_cache (metric_type)",
            "CREATE INDEX IF NOT EXISTS idx_metrics_symbol ON metrics_cache (symbol)",
            "CREATE INDEX IF NOT EXISTS idx_pairlist_filter_name ON pairlist_filters (filter_name)",
            "CREATE INDEX IF NOT EXISTS idx_pairlist_pair ON pairlist_filters (pair)",
            "CREATE INDEX IF NOT EXISTS idx_backtest_strategy ON backtest_analysis (strategy_name)",
            "CREATE INDEX IF NOT EXISTS idx_backtest_pair ON backtest_analysis (pair)",
            "CREATE INDEX IF NOT EXISTS idx_trade_analysis_symbol ON trade_analysis (symbol)",
            "CREATE INDEX IF NOT EXISTS idx_trade_analysis_trade_id ON trade_analysis (trade_id)",
            "CREATE INDEX IF NOT EXISTS idx_risk_metrics_name ON risk_metrics (metric_name)",
            "CREATE INDEX IF NOT EXISTS idx_risk_metrics_symbol ON risk_metrics (symbol)",
            "CREATE INDEX IF NOT EXISTS idx_pair_recommendations_pair ON pair_recommendations (pair)",
            "CREATE INDEX IF NOT EXISTS idx_strategy_performance_name ON strategy_performance (strategy_name)",
            "CREATE INDEX IF NOT EXISTS idx_notifications_channel ON notification_logs (channel)",
            "CREATE INDEX IF NOT EXISTS idx_snapshots_type ON data_snapshots (snapshot_type)"
        ]

        for index_sql in indices:
            try:
                cursor.execute(index_sql)
            except sqlite3.Error as e:
                logger.warning(f"Index creation warning: {e}")


class ProtectionLogManager:
    """保护机制日志管理器"""

    @staticmethod
    def save_protection_log(
        cursor: sqlite3.Cursor,
        protection_type: str,
        pair: Optional[str],
        reason: str,
        trigger_value: float,
        threshold_value: float,
        lookback_period: int,
        stopped: bool,
        triggered_at: float,
        released_at: Optional[float] = None,
        message: Optional[str] = None
    ) -> int:
        """保存保护机制触发记录"""
        duration = None
        if released_at:
            duration = released_at - triggered_at

        cursor.execute("""
            INSERT INTO protection_logs
            (type, pair, reason, trigger_value, threshold_value, lookback_period,
             stopped, triggered_at, released_at, duration, message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            protection_type, pair, reason, trigger_value, threshold_value,
            lookback_period, stopped, triggered_at, released_at, duration, message
        ))

        return cursor.lastrowid

    @staticmethod
    def get_protection_logs(
        cursor: sqlite3.Cursor,
        protection_type: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict]:
        """获取保护机制日志"""
        query = "SELECT * FROM protection_logs"
        params = []

        if protection_type:
            query += " WHERE type = ?"
            params.append(protection_type)

        query += " ORDER BY triggered_at DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        return [dict(row) for row in rows]


class MetricsCacheManager:
    """指标缓存管理器"""

    @staticmethod
    def save_metric(
        cursor: sqlite3.Cursor,
        metric_type: str,
        symbol: Optional[str],
        timeframe: Optional[str],
        value: float,
        timestamp: float,
        data: Optional[Dict] = None
    ) -> int:
        """保存指标计算结果"""
        cursor.execute("""
            INSERT INTO metrics_cache
            (metric_type, symbol, timeframe, value, timestamp, calculated_at, data)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            metric_type, symbol, timeframe, value, timestamp,
            timestamp, data
        ))

        return cursor.lastrowid

    @staticmethod
    def get_latest_metrics(
        cursor: sqlite3.Cursor,
        metric_type: str,
        symbol: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict]:
        """获取最新指标数据"""
        query = "SELECT * FROM metrics_cache WHERE metric_type = ?"
        params = [metric_type]

        if symbol:
            query += " AND symbol = ?"
            params.append(symbol)

        query += " ORDER BY calculated_at DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        return [dict(row) for row in rows]


class TradeAnalysisManager:
    """交易分析管理器"""

    @staticmethod
    def save_trade_analysis(
        cursor: sqlite3.Cursor,
        trade_id: Optional[int],
        symbol: str,
        enter_reason: Optional[str],
        exit_reason: Optional[str],
        signal_strength: Optional[float],
        enter_tag: Optional[str],
        exit_tag: Optional[str],
        win: Optional[bool],
        profit_abs: Optional[float],
        analysis_data: Optional[Dict] = None
    ) -> int:
        """保存交易分析结果"""
        cursor.execute("""
            INSERT INTO trade_analysis
            (trade_id, symbol, enter_reason, exit_reason, signal_strength,
             enter_tag, exit_tag, win, profit_abs, analysis_data, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            trade_id, symbol, enter_reason, exit_reason, signal_strength,
            enter_tag, exit_tag, win, profit_abs, analysis_data, timestamp
        ))

        return cursor.lastrowid


class PairRecommendationManager:
    """交易对推荐管理器"""

    @staticmethod
    def save_recommendation(
        cursor: sqlite3.Cursor,
        pair: str,
        score: float,
        reason: Optional[str],
        recommendation_type: str,
        metadata: Optional[Dict] = None,
        expires_at: Optional[float] = None
    ) -> int:
        """保存交易对推荐"""
        cursor.execute("""
            INSERT INTO pair_recommendations
            (pair, score, reason, recommendation_type, metadata, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            pair, score, reason, recommendation_type, metadata,
            timestamp, expires_at
        ))

        return cursor.lastrowid

    @staticmethod
    def get_recommendations(
        cursor: sqlite3.Cursor,
        recommendation_type: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict]:
        """获取交易对推荐"""
        query = "SELECT * FROM pair_recommendations"
        params = []

        if recommendation_type:
            query += " WHERE recommendation_type = ?"
            params.append(recommendation_type)

        query += " ORDER BY score DESC, created_at DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        return [dict(row) for row in rows]


def apply_database_extensions(db_path: str = "intelligent_trading_system.db"):
    """应用数据库扩展"""
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        DatabaseExtensions.extend_database_schema(cursor)

        conn.commit()
        conn.close()

        logger.info(f"Database extensions applied successfully to {db_path}")
        return True

    except Exception as e:
        logger.error(f"Error applying database extensions: {e}")
        return False


if __name__ == "__main__":
    # 应用数据库扩展
    apply_database_extensions()
    print("Database extensions applied successfully!")
