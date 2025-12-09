#!/usr/bin/env python3
"""
统一数据管理器
实现单一数据源，内存和数据库实时同步
确保系统任何地方的数据都是一致的和统一的
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class UnifiedAccountData:
    """统一的账户数据模型"""
    account_balance: float = 1000.0  # 总账户余额
    available_balance: float = 1000.0  # 可用余额
    margin_used: float = 0.0  # 已用保证金
    total_pnl: float = 0.0  # 总盈亏
    unrealized_pnl: float = 0.0  # 未实现盈亏
    realized_pnl: float = 0.0  # 已实现盈亏
    currency: str = 'USDT'
    last_update: float = field(default_factory=time.time)


@dataclass
class UnifiedPositionData:
    """统一的仓位数据模型"""
    symbol: str
    side: str  # 'long' or 'short'
    size: float
    entry_price: float
    current_price: float
    leverage: float
    unrealized_pnl: float
    realized_pnl: float
    margin_used: float
    liquidation_price: float
    stop_loss: float
    take_profit: float
    entry_time: float
    exit_time: Optional[float] = None
    status: str = 'open'  # 'open' or 'closed'
    trade_id: Optional[int] = None


@dataclass
class UnifiedTradeRecord:
    """统一的交易记录模型"""
    trade_id: Optional[int]
    symbol: str
    side: str
    action: str  # 'open_position' or 'close_position'
    size: float
    entry_price: Optional[float]
    exit_price: Optional[float]
    leverage: float
    pnl: Optional[float] = None
    fee: float = 0.0
    timestamp: float = field(default_factory=time.time)
    status: str = 'pending'
    margin_used: float = 0.0


class UnifiedDataManager:
    """
    统一数据管理器
    作为系统的单一数据源，确保数据一致性
    """

    def __init__(self, db_path='intelligent_trading_system.db'):
        self.db_path = db_path
        self.lock = threading.RLock()
        self.db_conn = None

        # 统一数据存储
        self.account_data = UnifiedAccountData()
        self.positions: Dict[str, UnifiedPositionData] = {}
        self.trade_history: List[UnifiedTradeRecord] = []

        # 数据同步标志
        self.is_sync_with_db = False
        self.last_sync_time = 0
        self.sync_interval = 5  # 5秒同步一次

        # 启动同步线程
        self.sync_thread = None
        self.is_running = False

    def connect_database(self) -> bool:
        """连接数据库"""
        try:
            import sqlite3
            self.db_conn = sqlite3.connect(self.db_path)
            self.db_conn.row_factory = sqlite3.Row
            logger.info("✅ 统一数据管理器已连接数据库")
            return True
        except Exception as e:
            logger.error(f"❌ 数据库连接失败: {e}")
            return False

    def initialize_from_database(self) -> bool:
        """从数据库初始化数据"""
        if not self.db_conn:
            logger.error("❌ 数据库未连接")
            return False

        try:
            with self.lock:
                cursor = self.db_conn.cursor()

                # ✅ 重新从实际数据计算账户余额，不再依赖可能过时的system_state表
                # 1. 计算实际保证金使用量（从trades表）
                cursor.execute("SELECT SUM(margin_used) FROM trades WHERE status = 'open'")
                actual_margin = cursor.fetchone()[0] or 0.0
                logger.info(f"从数据库读取的实际保证金: ${actual_margin:,.2f}")

                # 2. 计算已实现盈亏
                cursor.execute("SELECT SUM(realized_pnl) FROM trades WHERE status = 'closed'")
                realized_pnl = cursor.fetchone()[0] or 0.0

                # 3. 计算总入金和出金
                cursor.execute("SELECT SUM(amount) FROM fund_transactions WHERE type = 'deposit'")
                total_deposits = cursor.fetchone()[0] or 0.0
                cursor.execute("SELECT SUM(amount) FROM fund_transactions WHERE type = 'withdraw'")
                total_withdraws = cursor.fetchone()[0] or 0.0

                # 4. 重新计算正确的账户余额
                # 公式: 余额 = 入金 - 出金 + 已实现盈亏
                correct_balance = total_deposits - total_withdraws + realized_pnl
                logger.info(f"重新计算的账户余额: ${correct_balance:,.2f}")

                # 5. 设置账户数据
                self.account_data.account_balance = correct_balance
                self.account_data.margin_used = actual_margin  # 使用实际保证金
                self.account_data.available_balance = correct_balance - actual_margin  # 可用余额 = 总余额 - 已用保证金
                self.account_data.realized_pnl = realized_pnl

                # 2. 加载开放仓位
                cursor.execute("""
                    SELECT * FROM trades WHERE status = 'open'
                """)
                for row in cursor.fetchall():
                    # 将Row对象转换为字典以避免跨线程问题
                    row_dict = dict(row) if not isinstance(row, dict) else row

                    position = UnifiedPositionData(
                        symbol=row_dict['symbol'],
                        side=row_dict['side'],
                        size=row_dict['size'],
                        entry_price=row_dict['entry_price'],
                        current_price=row_dict['current_price'],
                        leverage=row_dict['leverage'],
                        unrealized_pnl=row_dict['unrealized_pnl'],
                        realized_pnl=row_dict['realized_pnl'],
                        margin_used=row_dict['margin_used'],
                        liquidation_price=row_dict.get('liquidation_price', 0.0),
                        stop_loss=row_dict.get('stop_loss', 0.0),
                        take_profit=row_dict.get('take_profit', 0.0),
                        entry_time=row_dict['entry_time'],
                        status=row_dict['status'],
                        trade_id=row_dict['id']
                    )
                    self.positions[position.symbol] = position

                # 3. 加载交易历史
                cursor.execute("""
                    SELECT * FROM trades ORDER BY created_at DESC
                """)
                for row in cursor.fetchall():
                    # 将Row对象转换为字典以避免跨线程问题
                    row_dict = dict(row) if not isinstance(row, dict) else row

                    trade = UnifiedTradeRecord(
                        trade_id=row_dict['id'],
                        symbol=row_dict['symbol'],
                        side=row_dict['side'],
                        action='open_position' if row_dict['status'] == 'open' else 'close_position',
                        size=row_dict['size'],
                        entry_price=row_dict['entry_price'],
                        exit_price=row_dict.get('exit_price', None),
                        leverage=row_dict['leverage'],
                        pnl=row_dict['realized_pnl'] if row_dict['status'] == 'closed' else None,
                        fee=row_dict.get('fee_open', 0.0) + row_dict.get('fee_close', 0.0),
                        timestamp=row_dict['created_at'],
                        status=row_dict['status'],
                        margin_used=row_dict['margin_used']
                    )
                    self.trade_history.append(trade)

                # 4. 计算未实现盈亏
                self._calculate_unrealized_pnl()

                self.is_sync_with_db = True
                self.last_sync_time = time.time()

                logger.info(f"✅ 从数据库加载完成")
                logger.info(f"   账户余额: ${self.account_data.account_balance:,.2f}")
                logger.info(f"   可用余额: ${self.account_data.available_balance:,.2f}")
                logger.info(f"   开放仓位: {len(self.positions)}")
                logger.info(f"   交易历史: {len(self.trade_history)}")

                return True

        except Exception as e:
            logger.error(f"❌ 从数据库加载失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _calculate_unrealized_pnl(self):
        """计算未实现盈亏"""
        total_unrealized = 0.0
        for position in self.positions.values():
            if position.side == 'long':
                price_diff = position.current_price - position.entry_price
            else:
                price_diff = position.entry_price - position.current_price

            position.unrealized_pnl = position.size * price_diff / position.leverage
            total_unrealized += position.unrealized_pnl

        self.account_data.unrealized_pnl = total_unrealized

    def start_sync_service(self):
        """启动数据同步服务"""
        if self.is_running:
            logger.warning("⚠️ 同步服务已在运行")
            return

        self.is_running = True
        self.sync_thread = threading.Thread(target=self._sync_loop, daemon=True, name="UnifiedDataSync")
        self.sync_thread.start()
        logger.info("✅ 统一数据同步服务已启动")

    def stop_sync_service(self):
        """停止数据同步服务"""
        self.is_running = False
        if self.sync_thread:
            self.sync_thread.join(timeout=5)
        logger.info("⏹️ 统一数据同步服务已停止")

    def _sync_loop(self):
        """数据同步循环"""
        while self.is_running:
            try:
                if time.time() - self.last_sync_time >= self.sync_interval:
                    self.sync_with_database()
                time.sleep(1)
            except Exception as e:
                logger.error(f"数据同步循环错误: {e}")
                time.sleep(5)

    def sync_with_database(self) -> bool:
        """与数据库同步数据"""
        if not self.db_conn:
            return False

        try:
            with self.lock:
                cursor = self.db_conn.cursor()

                # 同步账户余额到数据库
                cursor.execute("""
                    INSERT OR REPLACE INTO system_state (key, value, updated_at)
                    VALUES ('account_balance', ?, ?), ('available_balance', ?, ?), ('total_margin', ?, ?)
                """, (
                    str(self.account_data.account_balance), time.time(),
                    str(self.account_data.available_balance), time.time(),
                    str(self.account_data.margin_used), time.time()
                ))

                self.db_conn.commit()
                self.last_sync_time = time.time()
                self.is_sync_with_db = True

                return True

        except Exception as e:
            logger.error(f"❌ 数据库同步失败: {e}")
            return False

    def get_account_summary(self) -> Dict[str, Any]:
        """获取账户摘要 - 统一接口"""
        with self.lock:
            return {
                'account_balance': self.account_data.account_balance,
                'available_balance': self.account_data.available_balance,
                'margin_used': self.account_data.margin_used,
                'total_unrealized_pnl': self.account_data.unrealized_pnl,
                'total_realized_pnl': self.account_data.realized_pnl,
                'total_pnl': self.account_data.total_pnl,
                'open_positions': len(self.positions),
                'currency': self.account_data.currency,
                'last_update': self.account_data.last_update,
                'is_synced': self.is_sync_with_db,
                'last_sync': self.last_sync_time
            }

    def get_all_positions(self) -> Dict[str, UnifiedPositionData]:
        """获取所有仓位 - 统一接口"""
        with self.lock:
            return self.positions.copy()

    def get_trading_history(self, page=1, limit=20) -> Dict[str, Any]:
        """获取交易历史 - 统一接口，支持分页"""
        with self.lock:
            total_trades = len(self.trade_history)
            total_pages = (total_trades + limit - 1) // limit if limit > 0 else 1
            offset = (page - 1) * limit
            end_idx = min(offset + limit, total_trades)

            # 按时间倒序（最新的在前）
            sorted_history = sorted(self.trade_history, key=lambda x: x.timestamp, reverse=True)
            history_page = sorted_history[offset:end_idx]

            # 转换为字典格式
            history_dict = []
            for trade in history_page:
                history_dict.append({
                    'trade_id': trade.trade_id,
                    'symbol': trade.symbol,
                    'side': trade.side,
                    'action': trade.action,
                    'size': trade.size,
                    'entry_price': trade.entry_price,
                    'exit_price': trade.exit_price,
                    'leverage': trade.leverage,
                    'pnl': trade.pnl,
                    'fee': trade.fee,
                    'timestamp': trade.timestamp,
                    'status': trade.status,
                    'margin_used': trade.margin_used
                })

            return {
                'history': history_dict,
                'pagination': {
                    'page': page,
                    'limit': limit,
                    'total_trades': total_trades,
                    'total_pages': total_pages,
                    'has_next': page < total_pages,
                    'has_prev': page > 1
                },
                'current_positions': len(self.positions),
                'total_pnl': self.account_data.total_pnl
            }

    def update_position_prices(self, market_data: Dict[str, Any]):
        """更新仓位当前价格"""
        with self.lock:
            for symbol, position in self.positions.items():
                if symbol in market_data:
                    if isinstance(market_data[symbol], dict):
                        position.current_price = market_data[symbol].get('price', position.current_price)
                    else:
                        position.current_price = market_data[symbol].price

            # 重新计算未实现盈亏
            self._calculate_unrealized_pnl()

    def get_statistics(self) -> Dict[str, Any]:
        """获取数据统计信息"""
        with self.lock:
            # 统计开仓和平仓数量
            open_count = sum(1 for t in self.trade_history if t.action == 'open_position')
            close_count = sum(1 for t in self.trade_history if t.action == 'close_position')

            return {
                'account_balance': self.account_data.account_balance,
                'available_balance': self.account_data.available_balance,
                'total_open_positions': len(self.positions),
                'total_trades': len(self.trade_history),
                'open_positions_count': open_count,
                'closed_positions_count': close_count,
                'unrealized_pnl': self.account_data.unrealized_pnl,
                'realized_pnl': self.account_data.realized_pnl,
                'is_synced': self.is_sync_with_db,
                'last_sync': self.last_sync_time
            }

    def close(self):
        """关闭管理器"""
        self.stop_sync_service()
        if self.db_conn:
            self.db_conn.close()
        logger.info("🔒 统一数据管理器已关闭")


# 全局统一数据管理器实例
_unified_manager = None


def get_unified_data_manager(db_path='intelligent_trading_system.db') -> UnifiedDataManager:
    """获取全局统一数据管理器实例"""
    global _unified_manager
    if _unified_manager is None:
        _unified_manager = UnifiedDataManager(db_path)
        _unified_manager.connect_database()
        _unified_manager.initialize_from_database()
        _unified_manager.start_sync_service()
    return _unified_manager


def reset_unified_data_manager():
    """重置统一数据管理器（用于测试）"""
    global _unified_manager
    if _unified_manager:
        _unified_manager.close()
        _unified_manager = None
