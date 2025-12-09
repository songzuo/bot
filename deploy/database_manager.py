"""
数据库管理器模块
独立创建SQLite数据库，集成Freqtrade优秀的数据模型和算法
保持与现有IntelligentTradingEngine的完全兼容
"""

import logging
import sqlite3
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Any, Generator
from datetime import datetime

from models import TradingPosition, TradingSignal, FundTransaction

logger = logging.getLogger(__name__)


@dataclass
class DBTrade:
    """基于Freqtrade Trade模型的本地版本"""
    id: Optional[int] = None
    symbol: str = ""
    side: str = "long"  # long or short
    size: float = 0.0
    entry_price: float = 0.0
    current_price: float = 0.0
    leverage: int = 1
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0
    entry_time: float = 0.0
    exit_time: float = 0.0
    status: str = "open"  # open, closed
    margin_used: float = 0.0
    liquidation_price: float = 0.0
    stop_loss: float = 0.0
    take_profit: float = 0.0

    # Freqtrade扩展字段
    fee_open: float = 0.001  # 开仓手续费 0.1%
    fee_close: float = 0.001  # 平仓手续费 0.1%
    exchange: str = "intelligent_exchange"
    open_trade_value: float = 0.0  # 开仓交易价值
    max_rate: float = 0.0  # 最高价格
    min_rate: float = 0.0  # 最低价格
    max_stake_amount: float = 0.0  # 最大 stake 金额
    strategy: str = "IntelligentStrategy"
    enter_tag: str = ""
    exit_reason: str = ""  # 平仓原因

    # 时间戳
    created_at: float = 0.0
    updated_at: float = 0.0

    def calculate_profit(self, close_price: float) -> Dict[str, float]:
        """
        集成Freqtrade的盈利计算算法
        基于calc_close_trade_value和calculate_profit方法
        """
        # 计算平仓交易价值（包含手续费）
        close_trade_value = self._calc_close_trade_value(close_price)

        # 计算开仓交易价值（包含手续费）
        if self.open_trade_value <= 0:
            self.open_trade_value = self._calc_open_trade_value()

        # 计算绝对盈亏
        if self.side == "short":
            profit_abs = self.open_trade_value - close_trade_value
            profit_ratio = (1 - (close_trade_value / self.open_trade_value)) * self.leverage
        else:  # long
            profit_abs = close_trade_value - self.open_trade_value
            profit_ratio = ((close_trade_value / self.open_trade_value) - 1) * self.leverage

        # 总盈亏（已实现 + 未实现）
        total_profit_abs = profit_abs + self.realized_pnl

        # 总盈亏比例
        if self.max_stake_amount > 0:
            max_stake = self.max_stake_amount * (
                (1 - self.fee_open) if self.side == "short" else (1 + self.fee_open)
            )
            total_profit_ratio = total_profit_abs / max_stake
        else:
            total_profit_ratio = 0.0

        return {
            "profit_abs": round(profit_abs, 8),
            "profit_ratio": round(profit_ratio, 8),
            "total_profit": round(total_profit_abs, 8),
            "total_profit_ratio": round(total_profit_ratio, 8),
            "close_trade_value": round(close_trade_value, 8),
            "open_trade_value": round(self.open_trade_value, 8)
        }

    def _calc_open_trade_value(self) -> float:
        """计算开仓交易价值（包含手续费）- Freqtrade算法"""
        open_value = self.size * self.entry_price
        fees = open_value * self.fee_open
        if self.side == "short":
            return open_value - fees
        else:
            return open_value + fees

    def _calc_close_trade_value(self, rate: float) -> float:
        """计算平仓交易价值（包含手续费）- Freqtrade算法"""
        close_value = self.size * rate
        fees = close_value * self.fee_close
        if self.side == "short":
            return close_value + fees
        else:
            return close_value - fees


@dataclass
class DBOrder:
    """基于Freqtrade Order模型的本地版本"""
    id: Optional[int] = None
    trade_id: Optional[int] = None
    symbol: str = ""
    side: str = ""  # buy/sell for long, sell/buy for short
    order_type: str = "market"
    status: str = "open"
    amount: float = 0.0
    price: float = 0.0
    filled: float = 0.0
    remaining: float = 0.0
    cost: float = 0.0
    fee: float = 0.0
    order_date: float = 0.0
    filled_date: Optional[float] = None
    exchange_order_id: str = ""

    def safe_amount(self) -> float:
        """安全的数量访问 - Freqtrade模式"""
        return self.filled if self.filled > 0 else self.amount

    def safe_price(self) -> float:
        """安全的价格访问 - Freqtrade模式"""
        return self.price if self.price > 0 else 0.0

    def safe_cost(self) -> float:
        """安全的成本访问 - Freqtrade模式"""
        return self.cost if self.cost > 0 else (self.safe_amount() * self.safe_price())


class IntelligentDatabaseManager:
    """
    智能数据库管理器
    独立SQLite数据库，集成Freqtrade优秀算法
    """

    def __init__(self, db_path: str = "intelligent_trading_system.db"):
        self.db_path = db_path
        self.lock = threading.Lock()
        self._init_database()

    def _init_database(self):
        """初始化数据库和表结构"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # 创建交易表（基于Freqtrade优化）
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

            # 创建订单表（基于Freqtrade优化）
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trade_id INTEGER,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    order_type TEXT DEFAULT 'market',
                    status TEXT DEFAULT 'open',
                    amount REAL NOT NULL,
                    price REAL,
                    filled REAL DEFAULT 0.0,
                    remaining REAL,
                    cost REAL DEFAULT 0.0,
                    fee REAL DEFAULT 0.0,
                    order_date REAL NOT NULL,
                    filled_date REAL,
                    exchange_order_id TEXT,
                    FOREIGN KEY (trade_id) REFERENCES trades (id)
                )
            """)

            # 创建资金变动表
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

            # 创建系统状态表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS system_state (
                    key TEXT PRIMARY KEY,
                    value TEXT,
                    updated_at REAL NOT NULL
                )
            """)

            # 创建索引优化查询性能
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades (symbol)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_trades_status ON trades (status)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_trades_entry_time ON trades (entry_time)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_orders_trade_id ON orders (trade_id)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_orders_symbol ON orders (symbol)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_fund_transactions_timestamp ON fund_transactions (timestamp)
            """)

            conn.commit()
            logger.info(f"数据库初始化完成: {self.db_path}")

    @contextmanager
    def get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """获取数据库连接（线程安全）"""
        conn = sqlite3.connect(
            self.db_path,
            check_same_thread=False,
            timeout=30.0
        )
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def save_trade(self, trade: DBTrade) -> int:
        """保存交易记录"""
        with self.lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                now = time.time()

                # 如果已有记录，更新
                if trade.id:
                    cursor.execute("""
                        UPDATE trades SET
                            symbol=?, side=?, size=?, entry_price=?, current_price=?,
                            leverage=?, unrealized_pnl=?, realized_pnl=?, entry_time=?,
                            exit_time=?, status=?, margin_used=?, liquidation_price=?,
                            stop_loss=?, take_profit=?, fee_open=?, fee_close=?,
                            exchange=?, open_trade_value=?, max_rate=?, min_rate=?,
                            max_stake_amount=?, strategy=?, enter_tag=?, exit_reason=?,
                            updated_at=?
                        WHERE id=?
                    """, (
                        trade.symbol, trade.side, trade.size, trade.entry_price,
                        trade.current_price, trade.leverage, trade.unrealized_pnl,
                        trade.realized_pnl, trade.entry_time, trade.exit_time,
                        trade.status, trade.margin_used, trade.liquidation_price,
                        trade.stop_loss, trade.take_profit, trade.fee_open,
                        trade.fee_close, trade.exchange, trade.open_trade_value,
                        trade.max_rate, trade.min_rate, trade.max_stake_amount,
                        trade.strategy, trade.enter_tag, trade.exit_reason,
                        now, trade.id
                    ))
                    conn.commit()
                    logger.debug(f"更新交易记录: {trade.symbol} (ID: {trade.id})")
                    return trade.id

                # 否则插入新记录
                cursor.execute("""
                    INSERT INTO trades (
                        symbol, side, size, entry_price, current_price, leverage,
                        unrealized_pnl, realized_pnl, entry_time, exit_time, status,
                        margin_used, liquidation_price, stop_loss, take_profit,
                        fee_open, fee_close, exchange, open_trade_value, max_rate,
                        min_rate, max_stake_amount, strategy, enter_tag, exit_reason,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    trade.symbol, trade.side, trade.size, trade.entry_price,
                    trade.current_price, trade.leverage, trade.unrealized_pnl,
                    trade.realized_pnl, trade.entry_time, trade.exit_time,
                    trade.status, trade.margin_used, trade.liquidation_price,
                    trade.stop_loss, trade.take_profit, trade.fee_open,
                    trade.fee_close, trade.exchange, trade.open_trade_value,
                    trade.max_rate, trade.min_rate, trade.max_stake_amount,
                    trade.strategy, trade.enter_tag, trade.exit_reason,
                    now, now
                ))

                trade_id = cursor.lastrowid
                trade.id = trade_id
                trade.created_at = now
                trade.updated_at = now

                conn.commit()
                logger.info(f"新交易记录已保存: {trade.symbol} (ID: {trade_id})")
                return trade_id

    def get_trade(self, trade_id: int) -> Optional[DBTrade]:
        """获取交易记录"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM trades WHERE id = ?", (trade_id,))
            row = cursor.fetchone()

            if row:
                return DBTrade(**dict(row))
            return None

    def get_trades(self, symbol: Optional[str] = None, status: Optional[str] = None,
                   limit: int = 1000) -> List[DBTrade]:
        """获取交易记录列表"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            query = "SELECT * FROM trades"
            params = []

            if symbol or status:
                conditions = []
                if symbol:
                    conditions.append("symbol = ?")
                    params.append(symbol)
                if status:
                    conditions.append("status = ?")
                    params.append(status)

                query += " WHERE " + " AND ".join(conditions)

            query += " ORDER BY entry_time DESC LIMIT ?"
            params.append(limit)

            cursor.execute(query, params)
            rows = cursor.fetchall()

            return [DBTrade(**dict(row)) for row in rows]

    def get_open_trades(self) -> List[DBTrade]:
        """获取所有开仓交易"""
        return self.get_trades(status="open")

    def get_open_trade_by_symbol(self, symbol: str) -> Optional[DBTrade]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM trades WHERE symbol=? AND status='open' ORDER BY entry_time DESC LIMIT 1", (symbol,))
            row = cursor.fetchone()
            return DBTrade(**dict(row)) if row else None

    def reconcile_inconsistent_open_trades(self) -> Dict[str, Any]:
        fixed = []
        created_tx = 0
        now = time.time()
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT * FROM trades
                WHERE status='open' AND (
                    COALESCE(margin_used,0)<=0 OR COALESCE(size,0)<=0 OR COALESCE(entry_price,0)<=0 OR COALESCE(exit_time,0)>0
                )
            """
            )
            rows = cur.fetchall()
            for r in rows:
                t = DBTrade(**dict(r))
                exit_price = t.current_price if t.current_price and t.current_price>0 else t.entry_price
                if t.side == 'long':
                    realized = (exit_price - t.entry_price) * t.size * t.leverage
                else:
                    realized = (t.entry_price - exit_price) * t.size * t.leverage
                cur.execute(
                    """
                    UPDATE trades SET status='closed', exit_time=?, current_price=?, unrealized_pnl=0.0, realized_pnl=?, updated_at=?
                    WHERE id=?
                    """,
                    (now, exit_price, realized, now, t.id)
                )
                if t.margin_used and t.margin_used>0:
                    tx_id_margin = f"ft_{int(time.time()*1000000)}"
                    cur.execute(
                        """
                        INSERT OR REPLACE INTO fund_transactions (id, type, amount, balance_before, balance_after, timestamp, note, status, created_at)
                        VALUES (?, 'deposit', ?, 0.0, 0.0, ?, ?, 'completed', ?)
                        """,
                        (tx_id_margin, float(t.margin_used), now, f"{t.symbol} 平仓返还保证金(修复)", time.time())
                    )
                    created_tx += 1
                tx_id_pnl = f"ft_{int(time.time()*1000000)+1}"
                cur.execute(
                    """
                    INSERT OR REPLACE INTO fund_transactions (id, type, amount, balance_before, balance_after, timestamp, note, status, created_at)
                    VALUES (?, 'deposit', ?, 0.0, 0.0, ?, ?, 'completed', ?)
                    """,
                    (tx_id_pnl, float(realized), now, f"{t.symbol} 平仓盈亏(修复)", time.time())
                )
                created_tx += 1
                fixed.append(t.symbol)
            conn.commit()
        return {'fixed_count': len(fixed), 'fixed_symbols': fixed, 'created_transactions': created_tx}

    def get_last_balance(self) -> Optional[float]:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT balance_after FROM fund_transactions ORDER BY timestamp DESC LIMIT 1")
            row = cur.fetchone()
            return float(row[0]) if row and row[0] is not None else None

    def recalc_margins_for_open_trades(self) -> None:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                UPDATE trades
                SET margin_used = size * entry_price / CASE WHEN leverage IS NULL OR leverage=0 THEN 1 ELSE leverage END,
                    updated_at = ?
                WHERE status='open' AND (margin_used IS NULL OR margin_used<=0)
                """,
                (time.time(),)
            )
            conn.commit()

    def sum_open_margins(self) -> float:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT SUM(margin_used) FROM trades WHERE status='open'")
            v = cur.fetchone()[0]
            return float(v or 0.0)

    def save_order(self, order: DBOrder) -> int:
        """保存订单记录"""
        with self.lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                if order.id:
                    cursor.execute("""
                        UPDATE orders SET
                            trade_id=?, symbol=?, side=?, order_type=?, status=?,
                            amount=?, price=?, filled=?, remaining=?, cost=?,
                            fee=?, order_date=?, filled_date=?, exchange_order_id=?
                        WHERE id=?
                    """, (
                        order.trade_id, order.symbol, order.side, order.order_type,
                        order.status, order.amount, order.price, order.filled,
                        order.remaining, order.cost, order.fee, order.order_date,
                        order.filled_date, order.exchange_order_id, order.id
                    ))
                    conn.commit()
                    return order.id

                cursor.execute("""
                    INSERT INTO orders (
                        trade_id, symbol, side, order_type, status, amount, price,
                        filled, remaining, cost, fee, order_date, filled_date,
                        exchange_order_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    order.trade_id, order.symbol, order.side, order.order_type,
                    order.status, order.amount, order.price, order.filled,
                    order.remaining, order.cost, order.fee, order.order_date,
                    order.filled_date, order.exchange_order_id
                ))

                order_id = cursor.lastrowid
                conn.commit()
                logger.debug(f"订单记录已保存: {order.symbol} (ID: {order_id})")
                return order_id

    def save_fund_transaction(self, transaction: FundTransaction) -> bool:
        """保存资金变动记录"""
        with self.lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute("""
                    INSERT OR REPLACE INTO fund_transactions (
                        id, type, amount, balance_before, balance_after, timestamp,
                        note, status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    transaction.id, transaction.type, transaction.amount,
                    transaction.balance_before, transaction.balance_after,
                    transaction.timestamp, transaction.note, transaction.status,
                    time.time()
                ))

                conn.commit()
                logger.debug(f"资金变动记录已保存: {transaction.type} ${transaction.amount}")
                return True

    def get_fund_transactions(self, limit: int = 100) -> List[Dict]:
        """
        获取交易流水记录 - 直接从fund_transactions表查询

        说明：
        1. 所有操作（开仓、平仓、入金、出金）都写入fund_transactions表
        2. 按时间倒序排列（最新的在前）
        3. 计算累积余额：最后一行为系统最终余额
        4. 每行余额 = 初始余额 - 之前所有记录的盈亏/变动

        数据来源：
        - fund_transactions表：所有资金变动记录
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # ✅ 直接查询fund_transactions表
            cursor.execute("""
                SELECT * FROM fund_transactions
                ORDER BY timestamp ASC
            """)
            rows = cursor.fetchall()

            if not rows:
                return []

            # 转换为字典列表
            all_records = [dict(row) for row in rows]

            # 计算累积余额（从最后一条记录开始向前计算）
            current_balance = all_records[-1]['balance_after']

            # 累积余额计算：从最后一条记录开始向前计算
            cumulative_balance = current_balance
            for i in range(len(all_records) - 1, -1, -1):
                record = all_records[i]
                record['balance_after'] = cumulative_balance
                record['balance_before'] = cumulative_balance - record['amount']
                cumulative_balance = record['balance_before']

            # 反转为倒序（最新的在前）
            all_records.reverse()

            # 限制返回数量并格式化
            limited_records = all_records[:limit]

            # 格式化输出，添加type_text描述
            for record in limited_records:
                # 统一资金流水符号显示规范：
                # - 开仓保证金：withdraw 正数 => "开仓占用"
                # - 平仓盈利：deposit 正数 => "平仓盈利"（或入金）
                # - 平仓亏损：deposit 负数 => "平仓亏损"（兼容旧数据）
                # - 提现/费用：withdraw 正数 => "提现"（非开仓场景）
                # - 旧负数withdraw：显示为 "提现(旧)"
                amount = float(record['amount'])
                rtype = record.get('type', '')
                note = (record.get('note') or '').strip()

                if rtype == 'deposit':
                    if amount > 0:
                        # 区分入金与平仓盈利
                        record['type_text'] = '平仓盈利' if ('平仓' in note or '盈利' in note) else '入金'
                    else:
                        record['type_text'] = '平仓亏损'  # deposit负数按亏损显示
                elif rtype == 'withdraw':
                    if amount > 0:
                        # 区分开仓占用与提现
                        record['type_text'] = '开仓占用' if ('开仓' in note or '保证金' in note) else '提现'
                    else:
                        record['type_text'] = '提现(旧)'
                else:
                    record['type_text'] = rtype or '未知类型'

            return limited_records

    def save_system_state(self, key: str, value: Any) -> bool:
        """保存系统状态"""
        with self.lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute("""
                    INSERT OR REPLACE INTO system_state (key, value, updated_at)
                    VALUES (?, ?, ?)
                """, (key, str(value), time.time()))

                conn.commit()
                return True

    def get_system_state(self, key: str, default: Any = None) -> Any:
        """获取系统状态"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM system_state WHERE key = ?", (key,))
            row = cursor.fetchone()

            if row:
                return row[0]
            return default

    def sync_from_trading_engine(self, trading_engine) -> None:
        """
        从交易引擎同步数据到数据库 - 统一原子性保存机制

        使用事务确保所有数据同步成功，避免数据不一致
        """
        logger.info("开始同步交易引擎数据到数据库（统一事务）...")

        # 使用统一事务，确保所有操作要么全部成功，要么全部失败
        with self.get_connection() as conn:
            try:
                conn.execute('BEGIN TRANSACTION')  # 开始事务

                # ========== 1. 同步开仓交易 ==========
                logger.debug(f"同步开仓交易: {len(trading_engine.positions)} 个")
                for symbol, position in trading_engine.positions.items():
                    db_trade = DBTrade(
                        symbol=symbol,
                        side=position.side,
                        size=position.size,
                        entry_price=position.entry_price,
                        current_price=position.current_price,
                        leverage=position.leverage,
                        unrealized_pnl=position.unrealized_pnl,
                        realized_pnl=getattr(position, 'realized_pnl', 0.0),
                        entry_time=position.entry_time,
                        exit_time=getattr(position, 'exit_time', 0.0),
                        status=position.status,
                        margin_used=position.margin_used,
                        liquidation_price=getattr(position, 'liquidation_price', 0.0),
                        stop_loss=getattr(position, 'stop_loss', 0.0),
                        take_profit=getattr(position, 'take_profit', 0.0),
                        updated_at=time.time()
                    )

                    # 计算开仓交易价值
                    db_trade.open_trade_value = db_trade._calc_open_trade_value()
                    db_trade.max_stake_amount = position.size * position.entry_price

                    self._save_trade_with_conn(conn, db_trade)

                # ========== 2. 同步历史交易 ==========
                logger.debug(f"同步历史交易: {len(trading_engine.trading_history)} 条")
                for trade_data in trading_engine.trading_history:
                    cursor = conn.cursor()
                    cursor.execute("""
                        SELECT id FROM trades
                        WHERE symbol=? AND entry_time=? AND status=?
                    """, (
                        trade_data.get('symbol'),
                        trade_data.get('timestamp'),
                        trade_data.get('action', '').replace('open_position', 'open').replace('close_position', 'closed')
                    ))

                    if not cursor.fetchone():
                        db_trade = DBTrade(
                            symbol=trade_data.get('symbol', ''),
                            side=trade_data.get('side', 'long'),
                            size=trade_data.get('size', 0.0),
                            entry_price=trade_data.get('price', 0.0),
                            current_price=trade_data.get('price', 0.0),
                            leverage=trade_data.get('leverage', 1),
                            realized_pnl=trade_data.get('pnl', 0.0),
                            entry_time=trade_data.get('timestamp', time.time()),
                            exit_time=trade_data.get('timestamp', time.time()) if trade_data.get('action') == 'close_position' else 0.0,
                            status='closed' if trade_data.get('action') == 'close_position' else 'open',
                            fee_open=trade_data.get('fee', 0.001),
                            fee_close=trade_data.get('fee', 0.001),
                            exit_reason=trade_data.get('reason', ''),
                            updated_at=time.time()
                        )

                        self._save_trade_with_conn(conn, db_trade)

                # ========== 3. 同步资金变动记录 ==========
                logger.info(f"[SYNC] 同步资金变动记录: {len(trading_engine.fund_transactions)} 条")
                for i, ft in enumerate(trading_engine.fund_transactions):
                    try:
                        logger.info(f"[SYNC-DEBUG] 第{i+1}条记录，调用save前: {ft.id} - {ft.type} - ${ft.amount}")
                        # 先尝试调用_save_fund_transaction_with_conn
                        logger.info(f"[SYNC-DEBUG] 准备调用_save_fund_transaction_with_conn，conn={conn}")
                        self._save_fund_transaction_with_conn(conn, ft)
                        logger.info(f"[SYNC-DEBUG] _save_fund_transaction_with_conn调用完成: {ft.id}")
                        logger.info(f"[SYNC] 已保存: {ft.id}")
                    except Exception as save_e:
                        logger.error(f"[SYNC-ERROR] 保存第{i+1}条记录失败: {ft.id}, 错误: {save_e}")
                        import traceback
                        traceback.print_exc()
                        raise

                conn.execute('COMMIT')  # 提交事务
                logger.info("✅ 交易引擎数据同步完成（统一事务）")

            except Exception as e:
                conn.execute('ROLLBACK')  # 回滚事务
                logger.error(f"❌ 同步交易引擎数据失败，已回滚: {e}")
                import traceback
                traceback.print_exc()
                raise

    def _save_trade_with_conn(self, conn, db_trade):
        """在指定连接上保存交易记录"""
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO trades (
                id, symbol, side, size, entry_price, current_price, leverage,
                unrealized_pnl, realized_pnl, entry_time, exit_time, status,
                margin_used, liquidation_price, stop_loss, take_profit,
                fee_open, fee_close, exchange, open_trade_value, max_rate,
                min_rate, max_stake_amount, strategy, enter_tag, exit_reason,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            db_trade.id, db_trade.symbol, db_trade.side, db_trade.size,
            db_trade.entry_price, db_trade.current_price, db_trade.leverage,
            db_trade.unrealized_pnl, db_trade.realized_pnl, db_trade.entry_time,
            db_trade.exit_time, db_trade.status, db_trade.margin_used,
            db_trade.liquidation_price, db_trade.stop_loss, db_trade.take_profit,
            db_trade.fee_open, db_trade.fee_close, db_trade.exchange,
            db_trade.open_trade_value, db_trade.max_rate, db_trade.min_rate,
            db_trade.max_stake_amount, db_trade.strategy, db_trade.enter_tag,
            db_trade.exit_reason, db_trade.created_at, db_trade.updated_at
        ))

    def _save_fund_transaction_with_conn(self, conn, transaction):
        """在指定连接上保存资金变动记录"""
        try:
            cursor = conn.cursor()
            logger.info(f"[SAVE_FUND] 开始保存: {transaction.id}")
            cursor.execute("""
                INSERT OR REPLACE INTO fund_transactions (
                    id, type, amount, balance_before, balance_after, timestamp,
                    note, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                transaction.id, transaction.type, transaction.amount,
                transaction.balance_before, transaction.balance_after,
                transaction.timestamp, transaction.note, transaction.status,
                transaction.created_at if hasattr(transaction, 'created_at') else time.time()
            ))
            logger.info(f"[SAVE_FUND] 保存成功: {transaction.id}, 影响行数: {cursor.rowcount}")
        except Exception as e:
            logger.error(f"[SAVE_FUND] 保存失败: {transaction.id}, 错误: {e}")
            import traceback
            traceback.print_exc()
            raise

    def load_to_trading_engine(self, trading_engine) -> None:
        """从数据库加载数据到交易引擎"""
        logger.info("开始从数据库加载数据到交易引擎...")

        # 加载开仓交易
        open_trades = self.get_open_trades()
        for db_trade in open_trades:
            # 转换为TradingPosition
            position = TradingPosition(
                symbol=db_trade.symbol,
                side=db_trade.side,
                size=db_trade.size,
                entry_price=db_trade.entry_price,
                current_price=db_trade.current_price,
                leverage=db_trade.leverage,
                unrealized_pnl=db_trade.unrealized_pnl,
                realized_pnl=db_trade.realized_pnl,
                entry_time=db_trade.entry_time,
                exit_time=db_trade.exit_time,
                status=db_trade.status,
                margin_used=db_trade.margin_used,
                liquidation_price=db_trade.liquidation_price,
                stop_loss=db_trade.stop_loss,
                take_profit=db_trade.take_profit
            )

            trading_engine.positions[db_trade.symbol] = position

        # 加载历史交易（仅保留最近1000条）
        all_trades = self.get_trades(limit=1000)
        trading_engine.trading_history.clear()

        for db_trade in all_trades:
            if db_trade.status == 'closed':
                # 转换为历史记录格式
                trade_record = {
                    'action': 'close_position',
                    'symbol': db_trade.symbol,
                    'side': db_trade.side,
                    'size': db_trade.size,
                    'price': db_trade.exit_time if db_trade.exit_time > 0 else db_trade.entry_price,
                    'leverage': db_trade.leverage,
                    'pnl': db_trade.realized_pnl,
                    'fee': db_trade.fee_close,
                    'timestamp': db_trade.exit_time if db_trade.exit_time > 0 else db_trade.entry_time,
                    'reason': db_trade.exit_reason
                }
                trading_engine.trading_history.append(trade_record)
            else:
                # 开仓记录
                trade_record = {
                    'action': 'open_position',
                    'symbol': db_trade.symbol,
                    'side': db_trade.side,
                    'size': db_trade.size,
                    'price': db_trade.entry_price,
                    'leverage': db_trade.leverage,
                    'fee': db_trade.fee_open,
                    'timestamp': db_trade.entry_time,
                    'reason': db_trade.enter_tag or '数据库加载'
                }
                trading_engine.trading_history.append(trade_record)

        # 加载资金变动记录
        fund_transactions = self.get_fund_transactions(limit=1000)
        trading_engine.fund_transactions.clear()

        for ft_data in fund_transactions:
            ft = FundTransaction(
                id=ft_data['id'],
                type=ft_data['type'],
                amount=ft_data['amount'],
                balance_before=ft_data['balance_before'],
                balance_after=ft_data['balance_after'],
                timestamp=ft_data['timestamp'],
                note=ft_data.get('note', ''),
                status=ft_data.get('status', 'completed')
            )
            trading_engine.fund_transactions.append(ft)

        logger.info(f"数据库加载完成: {len(trading_engine.positions)}个开仓交易, {len(trading_engine.trading_history)}条历史记录")

    def update_unrealized_for_open_trades(self, price_provider) -> None:
        try:
            with self.get_connection() as conn:
                cur = conn.cursor()
                cur.execute("SELECT id, symbol, side, size, entry_price, leverage FROM trades WHERE status='open'")
                rows = cur.fetchall()
                now = time.time()
                for r in rows:
                    tid = r[0]
                    symbol = r[1]
                    side = r[2]
                    size = float(r[3] or 0.0)
                    entry_price = float(r[4] or 0.0)
                    leverage = float(r[5] or 1.0)
                    cp = None
                    try:
                        cp = price_provider(symbol)
                    except Exception:
                        cp = None
                    if not cp or cp <= 0:
                        continue
                    if side == 'long':
                        pnl = (cp - entry_price) * size * leverage
                    else:
                        pnl = (entry_price - cp) * size * leverage
                    cur.execute(
                        "UPDATE trades SET current_price=?, unrealized_pnl=?, updated_at=? WHERE id=?",
                        (float(cp), float(pnl), now, tid)
                    )
                conn.commit()
        except Exception:
            pass

    def get_statistics(self) -> Dict[str, Any]:
        """获取数据库统计信息"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # 交易统计
            cursor.execute("SELECT COUNT(*) FROM trades")
            total_trades = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
            open_trades = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'closed'")
            closed_trades = cursor.fetchone()[0]

            # 盈亏统计
            cursor.execute("SELECT SUM(realized_pnl) FROM trades WHERE status = 'closed'")
            total_pnl = cursor.fetchone()[0] or 0.0

            cursor.execute("SELECT SUM(unrealized_pnl) FROM trades WHERE status = 'open'")
            unrealized_pnl = cursor.fetchone()[0] or 0.0

            # 订单统计
            cursor.execute("SELECT COUNT(*) FROM orders")
            total_orders = cursor.fetchone()[0]

            # 资金变动统计
            cursor.execute("SELECT COUNT(*) FROM fund_transactions")
            total_fund_tx = cursor.fetchone()[0]

            cursor.execute("SELECT SUM(CASE WHEN type='deposit' THEN amount ELSE -amount END) FROM fund_transactions")
            net_fund_flow = cursor.fetchone()[0] or 0.0

            return {
                'trades': {
                    'total': total_trades,
                    'open': open_trades,
                    'closed': closed_trades,
                    'total_pnl': round(total_pnl, 2),
                    'unrealized_pnl': round(unrealized_pnl, 2)
                },
                'orders': {
                    'total': total_orders
                },
                'funds': {
                    'transactions': total_fund_tx,
                    'net_flow': round(net_fund_flow, 2)
                },
                'database_file': self.db_path,
                'last_updated': time.time()
            }


# 全局数据库管理器实例
_db_manager: Optional[IntelligentDatabaseManager] = None


def get_database_manager() -> IntelligentDatabaseManager:
    """获取全局数据库管理器实例（单例模式）"""
    global _db_manager
    if _db_manager is None:
        _db_manager = IntelligentDatabaseManager()
    return _db_manager


def init_database(db_path: str = "intelligent_trading_system.db") -> IntelligentDatabaseManager:
    """初始化数据库管理器"""
    global _db_manager
    _db_manager = IntelligentDatabaseManager(db_path)
    return _db_manager
