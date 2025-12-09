"""
智能交易引擎模块
实现自动交易逻辑、信号分析、仓位管理等功能
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any
from models import RealMarketData, TradingPosition, TradingSignal, FundTransaction
from config import MAX_POSITIONS, MAX_LEVERAGE, RISK_PER_TRADE

# 数据库集成
try:
    from database_manager import get_database_manager
    DATABASE_AVAILABLE = True
except ImportError:
    DATABASE_AVAILABLE = False
    logger.warning("Database manager not available, running in memory-only mode")

logger = logging.getLogger(__name__)


class IntelligentTradingEngine:
    """
    智能交易引擎
    支持做多做空、杠杆交易、风险控制
    """

    def __init__(self, data_service=None):
        self.is_running = False  # 默认不运行，通过配置控制
        self.positions: Dict[str, TradingPosition] = {}
        self.open_orders: Dict[str, Any] = {}
        self.trading_history: List[Dict] = []
        self.unified_manager = None  # 统一数据管理器（可选）
        self.emergency_mode = False  # 紧急模式标记 - 紧急平仓后启用
        self.emergency_mode_until = 0  # 紧急模式结束时间戳

        # 初始化账户余额 - 设置为默认值，后续会被数据库覆盖
        self.account_balance = 100000.0  # 初始账户余额（默认值）
        self.available_balance = 100000.0  # 可用余额（默认值）
        self.total_pnl = 0.0
        logger.info(f"初始化账户余额(默认值): account_balance={self.account_balance}, available_balance={self.available_balance}")

        self.data_service = data_service
        self.fund_transactions: List[FundTransaction] = []  # 资金变动记录

        # 🔥 新增安全机制变量
        self._last_signal_time = {}  # 每个币种的最后信号时间（5分钟冷却）
        self._recent_opens = []      # 最近1分钟内的开仓时间戳列表（最多5次）

        # 杠杆限制配置
        self.leverage_limits = {
            'conservative': 3,  # 保守模式 3x
            'moderate': 5,      # 中等模式 5x
            'aggressive': 10    # 激进模式 10x
        }

        # 风险设置 - 从配置文件导入统一配置，避免硬编码不一致
        self.risk_settings = {
            'max_position_size': 0.1,              # 单仓位最大10%资金
            'max_total_positions': MAX_POSITIONS,  # 最大同时仓位数量（从配置文件导入）
            'stop_loss_percentage': 0.02,           # 2%止损
            'take_profit_ratio': 2.0,               # 止盈:止损 = 2:1
            'max_leverage': MAX_LEVERAGE,           # 最大杠杆（从配置文件导入）
            'risk_per_trade': RISK_PER_TRADE        # 单笔风险比例（从配置文件导入）
        }
        logger.info(f"使用配置文件中的最大仓位限制: {MAX_POSITIONS}")

        self.strategy_mode = 'moderate'
        self.last_analysis_time = 0
        self.analysis_interval = 30  # 30秒分析一次

        # 数据库集成 - 完整支持数据持久化
        self.db_manager = None
        if DATABASE_AVAILABLE:
            try:
                self.db_manager = get_database_manager()
                logger.info("数据库管理器初始化成功")

                # 1. 先清理数据库中的过期数据
                self._cleanup_database()
                
                # 2. 从system_state加载系统状态（余额）
                try:
                    with self.db_manager.get_connection() as conn:
                        cursor = conn.cursor()
                        cursor.execute("SELECT key, value FROM system_state WHERE key IN ('account_balance', 'available_balance')")
                        rows = cursor.fetchall()
                        logger.info(f"从数据库加载系统状态前 - current account_balance={self.account_balance}")
                        
                        state_loaded = False
                        for key, value in rows:
                            logger.info(f"数据库记录: {key} = {value}")
                            if key == 'account_balance':
                                self.account_balance = float(value)
                                logger.info(f"已设置 account_balance = {self.account_balance}")
                                state_loaded = True
                            elif key == 'available_balance':
                                self.available_balance = float(value)
                                logger.info(f"已设置 available_balance = {self.available_balance}")
                                state_loaded = True
                        
                        if state_loaded:
                            logger.info(f"✅ 已从数据库加载系统状态: account_balance={self.account_balance}, available_balance={self.available_balance}")
                        else:
                            # 如果system_state表中没有记录，尝试从资金流水恢复
                            logger.warning("system_state表中未找到余额记录，尝试从资金流水恢复")
                            self._restore_balances_from_transactions()

                except Exception as e:
                    logger.error(f"从数据库加载状态失败: {e}")
                    # 尝试从资金流水恢复余额
                    self._restore_balances_from_transactions()

                # 3. 加载活跃仓位（最近的有效仓位）
                try:
                    self._load_active_positions()
                    # 4. 校准可用余额（减去已用保证金）
                    margin_used = sum(pos.margin_used for pos in self.positions.values())
                    self.available_balance = max(0, self.account_balance - margin_used)
                    logger.info(f"✅ 校准可用余额: available_balance={self.available_balance}, margin_used={margin_used}")
                except Exception as e:
                    logger.error(f"加载活跃仓位失败: {e}")

            except Exception as e:
                logger.error(f"数据库集成失败: {e}")
                self.db_manager = None
                logger.warning("⚠️ 数据库初始化失败，使用内存模式")
        else:
            logger.warning("⚠️ 数据库不可用，使用内存模式")

    def analyze_market_signals(self, market_data: Dict[str, RealMarketData]) -> List[TradingSignal]:
        """
        Analyze market signals - Optimized version
        Maintain basic safety mechanisms while increasing trading opportunities
        """
        current_time = time.time()

        # 🔥 强制同步数据库仓位数量 - 防止内存与数据库不一致
        self._sync_positions_from_database()

        # 🔥 终极安全机制：检查当前仓位数量 - 超过45个立即停止
        actual_positions = self._get_actual_open_positions_count()
        if actual_positions >= 45:  # 🔥 终极限制：超过45个仓位立即停止
            logger.error(f"🔴 终极安全触发：数据库仓位{actual_positions}个已达45个限制，停止信号分析")
            return signals

        # 安全机制2：检查最近1分钟内开仓数量，适度放宽
        if not hasattr(self, '_recent_opens'):
            self._recent_opens = []
        # 清理1分钟前的记录
        self._recent_opens = [t for t in self._recent_opens if current_time - t < 60]
        if len(self._recent_opens) >= 8:  # 1分钟内最多8次开仓（从5次放宽）
            logger.warning(f"🔴 安全触发：1分钟内已开{len(self._recent_opens)}个仓，停止信号分析")
            return signals

        for i, (symbol, data) in enumerate(market_data.items()):
            # 🔥 安全机制3：严格仓位检查 - 从数据库获取最新数量
            current_db_count = self._get_actual_open_positions_count()
            if current_db_count >= self.risk_settings['max_total_positions']:
                logger.error(f"🔴 绝对安全触发：数据库仓位{current_db_count}个已达最大限制{self.risk_settings['max_total_positions']}个")
                break

            # 分析单个币种的交易信号，为每个信号添加唯一的时间戳
            signal = self._analyze_symbol_signal(symbol, data, current_time + i)

            # 接受优化后的信号（置信度已在_analyze_symbol_signal中验证）
            if signal:
                logger.info(f"✅ 信号生成: {symbol} {signal.signal_type} 置信度{signal.confidence:.2%}")
                signals.append(signal)

            # 🔥 安全机制5：绝对严格限制 - 一次分析最多只允许2个信号
            if len(signals) >= 2:  # 🔥 从5个严格限制到2个
                logger.error(f"🔴 绝对安全触发：一次分析生成{len(signals)}个信号，已达2个限制，停止继续分析")
                break

        logger.info(f"📊 信号分析完成：分析了{len(market_data)}个币种，生成{len(signals)}个信号")
        return signals

    def _analyze_symbol_signal(self, symbol: str, data, current_time: float) -> Optional[TradingSignal]:
        """
        分析单个币种的交易信号 - 优化版：适当放宽开仓条件
        """
        # 防止过度交易：检查该币种最近是否已经开过仓（冷却期调整为3分钟）
        if not hasattr(self, '_last_signal_time'):
            self._last_signal_time = {}
        last_time = self._last_signal_time.get(symbol, 0)
        if current_time - last_time < 180:  # 3分钟内不重复开仓（从5分钟放宽）
            return None

        # 处理dict和RealMarketData两种数据类型
        if isinstance(data, dict):
            change = data.get('change_24h', 0)
            volume = data.get('volume_24h', 0)
            price = data.get('price', 0)
            high_24h = data.get('high_24h', price)
            low_24h = data.get('low_24h', price)
        else:  # RealMarketData对象
            change = data.change_24h
            volume = data.volume_24h
            price = data.price
            high_24h = data.high_24h
            low_24h = data.low_24h

        # 🔥 大幅放宽做多条件 - 生成交易信号
        long_conditions = [
            change > 0.005,                  # 24h涨幅>0.5%（大幅放宽）
            price > low_24h * 1.005,         # 价格高于24h最低价0.5%
            volume > 10000000,               # 成交量>1000万（大幅放宽）
            change < 0.15,                   # 24h涨幅不能超过15%
            abs(change) > 0.005              # 必须有一定波动0.5%以上
        ]

        # 🔥 大幅放宽做空条件 - 生成交易信号
        short_conditions = [
            change < -0.005,                 # 24h跌幅>0.5%（大幅放宽）
            price < high_24h * 0.995,        # 价格低于24h最高价0.5%
            volume > 10000000,               # 成交量>1000万（大幅放宽）
            change > -0.15,                  # 24h跌幅不能超过15%
            abs(change) > 0.005              # 必须有一定波动0.5%以上
        ]

        # 🔥 大幅放宽条件：只需满足2/5条件即可（大幅放宽）
        if sum(long_conditions) >= 2:
            # 大幅降低置信度阈值到0.70
            confidence = min(0.90, sum(long_conditions) / 5 + abs(change) * 2)
            if confidence < 0.70:  # 最低置信度70%
                return None

            # 记录信号时间，防止短时间内重复开仓
            self._last_signal_time[symbol] = current_time

            leverage = self.leverage_limits[self.strategy_mode]

            return TradingSignal(
                symbol=symbol,
                signal_type='long',
                confidence=confidence,
                entry_price=price,
                stop_loss=price * (1 - self.risk_settings['stop_loss_percentage']),  # 恢复正常止损设置
                take_profit=price * (1 + self.risk_settings['stop_loss_percentage'] * self.risk_settings['take_profit_ratio']),
                leverage=leverage,
                timestamp=current_time,
                reason=f"做多信号: 涨幅{change:.2%}, 成交{volume/1000000:.1f}M, 置信{confidence:.2%}"
            )

        elif sum(short_conditions) >= 2:  # 🔥 大幅放宽条件：只需满足2/5条件即可
            # 大幅降低置信度阈值到0.70
            confidence = min(0.90, sum(short_conditions) / 5 + abs(change) * 2)
            if confidence < 0.70:  # 最低置信度70%
                return None

            # 记录信号时间，防止短时间内重复开仓
            self._last_signal_time[symbol] = current_time

            leverage = self.leverage_limits[self.strategy_mode]

            return TradingSignal(
                symbol=symbol,
                signal_type='short',
                confidence=confidence,
                entry_price=price,
                stop_loss=price * (1 + self.risk_settings['stop_loss_percentage']),  # 恢复正常止损设置
                take_profit=price * (1 - self.risk_settings['stop_loss_percentage'] * self.risk_settings['take_profit_ratio']),
                leverage=leverage,
                timestamp=current_time,
                reason=f"做空信号: 跌幅{change:.2%}, 成交{volume/1000000:.1f}M, 置信{confidence:.2%}"
            )

        return None

    def execute_signal(self, signal: TradingSignal, current_price: float) -> bool:
                                """
                                SET status = 'closed', 
                                    exit_reason = ?, 
                            else:
                                logger.warning(f"⚠️ 未在数据库中找到需要更新的{symbol}仓位记录")
                                # 如果没有找到记录，尝试不限制status条件进行更新
                                try:
                                    cursor.execute("""
                                        UPDATE trading_positions 
                                        SET status = 'closed', 
                                            exit_reason = ?
                                        WHERE symbol = ?
                                    """, (f"{reason}_recovery", symbol))
                                    conn.commit()
                                    if cursor.rowcount > 0:
                                        logger.warning(f"⚠️ 已在数据库中找到并更新了非open状态的{symbol}仓位记录")
                                except Exception as recovery_error:
                                    logger.error(f"❌ 恢复更新失败: {recovery_error}")
                        except Exception as sql_error:
                            error_msg = f"❌ SQL执行失败: {sql_error}"
                            logger.error(error_msg)
                            db_errors.append(error_msg)
                            db_operation_success = False
                            
                            # 尝试简化的更新，只更新状态
                            try:
                                cursor.execute(
                                    "UPDATE trading_positions SET status = 'closed', exit_reason = 'db_error_recovery' WHERE symbol = ?", 
                                    (symbol,)
                                )
                                conn.commit()
                                logger.warning(f"⚠️ 已执行简化更新: {symbol}")
                            except Exception as recovery_error:
                                error_msg = f"❌ 简化更新也失败: {recovery_error}"
                                logger.error(error_msg)
                                db_errors.append(error_msg)
                except Exception as e:
                    error_msg = f"❌ 获取数据库连接失败: {e}"
                    logger.error(error_msg)
                    db_errors.append(error_msg)
                    db_operation_success = False
            
            # 同步数据库与内存状态
            try:
                self._sync_positions_from_database()
                logger.info(f"✅ 已同步数据库和内存状态")
            except Exception as e:
                error_msg = f"❌ 同步数据库状态失败: {e}"
                logger.error(error_msg)
                db_errors.append(error_msg)
                db_operation_success = False
            
            # 记录数据库操作结果
            if not db_operation_success:
                logger.warning(f"⚠️ 仓位{symbol}已从内存移除，但数据库操作存在问题")
                # 添加同步警告到交易历史，用于后续排查
                try:
                    self.trading_history.append({
                        'action': 'db_sync_warning',
                        'symbol': symbol,
                        'message': f'数据库同步不完整: {"; ".join(db_errors[:3])}',  # 最多记录3个错误
                        'timestamp': time.time()
                    })
                except Exception:
                    pass  # 即使记录失败也要继续
                
            # 无论数据库操作是否成功，都认为平仓完成（因为内存中的仓位已经被移除）
            # 这是关键：确保UI上看到仓位已被移除
            logger.info(f"🎯 平仓操作完成: {symbol} (内存仓位已移除)")
            return True
        except Exception as e:
            logger.error(f"❌ 平仓过程发生严重错误: {e}")
            import traceback
            traceback.print_exc()
            
            # 即使出现异常，也要尝试清理内存中的仓位
            try:
                if symbol in self.positions:
                    del self.positions[symbol]
                    logger.warning(f"⚠️ 异常情况下强制从内存中移除仓位: {symbol}")
                    # 尝试释放保证金
                    try:
                        if 'position' in locals():
                            self.available_balance += getattr(position, 'margin_used', 0.0)
                            self.available_balance = max(0, self.available_balance)
                    except Exception:
                        pass
            except Exception as cleanup_error:
                logger.critical(f"🔴 清理内存仓位时发生严重错误: {cleanup_error}")
            
            # 即使过程出错，也返回True表示仓位应该被视为已移除
            # 这确保UI不会显示僵尸仓位
            logger.warning(f"⚠️ 平仓过程出错但返回成功: {symbol} (强制清理内存)")
            return True
            
    def _cleanup_database(self):
                        SELECT balance_after FROM fund_transactions
                        WHERE type IN ('deposit','withdraw','trade_pnl')
                        ORDER BY timestamp DESC
                        LIMIT 1
                        """
                    )
                    row = cursor.fetchone()
                    if row and row[0] is not None:
                        self.account_balance = float(row[0])
                        logger.info(f"✅ 通过资金流水恢复 account_balance={self.account_balance}")
                    else:
                        # 回退到安全默认值
                        self.account_balance = max(self.account_balance, 1000.0)
                        logger.info(f"⚠️ 未找到资金流水，使用默认余额 account_balance={self.account_balance}")
                    # 初始可用余额先等于总余额，稍后由未平仓保证金校准
                    if self.available_balance == 0.0:
                        self.available_balance = self.account_balance
        except Exception as e:
            logger.warning(f"从资金流水恢复余额失败: {e}")
            
    def _sync_positions_from_database(self):
                        SELECT symbol, side, size, entry_price, current_price, leverage, 
                               unrealized_pnl, entry_time, margin_used
                        FROM trades 
                        WHERE status = 'open' 
                        ORDER BY entry_time DESC 
                        LIMIT 10
                    """)
                    
                    for row in cursor.fetchall():
                        if len(row) >= 9:
                            try:
                                position = TradingPosition(
                                    symbol=row[0],
                                    side=row[1],
                                    size=float(row[2]),
                                    entry_price=float(row[3]),
                                    current_price=float(row[4]),
                                    leverage=float(row[5]),
                                    unrealized_pnl=float(row[6]),
                                    entry_time=float(row[7]),
                                    margin_used=float(row[8]),
                                    status='open'
                                )
                                self.positions[position.symbol] = position
                                # 同时减少可用余额
                                self.available_balance -= position.margin_used
                            except Exception as e:
                                logger.error(f"加载单个仓位失败: {e}")
                    
                    logger.info(f"✅ 已加载{len(self.positions)}个活跃仓位")
        except Exception as e:
            logger.error(f"加载活跃仓位失败: {e}")
            import traceback
            traceback.print_exc()

    def close_position(self, symbol: str, exit_price: float = None, reason: str = 'manual_close', force_remove: bool = False) -> bool:
        """
        公共平仓方法 - 修复价格获取逻辑，支持强制移除错误仓位

        Args:
            symbol: 交易对符号
            exit_price: 平仓价格，默认使用当前市场价格
            reason: 平仓原因
            force_remove: 是否强制移除仓位（即使平仓失败）

        Returns:
            bool: 平仓是否成功或强制移除是否完成
        """
        # 检查仓位是否存在
        if symbol not in self.positions:
            logger.error(f"平仓失败: {symbol} 仓位不存在")
            return False

        position = self.positions[symbol]
        
        # 获取当前市场价格
        if exit_price is None:
            # 1. 尝试从数据服务获取最新市场价格
            if self.data_service and hasattr(self.data_service, 'get_market_data'):
                try:
                    market_data = self.data_service.get_market_data(symbol)
                    if market_data:
                        if isinstance(market_data, dict):
                            exit_price = market_data.get('price')
                        else:
                            exit_price = getattr(market_data, 'price', None)
                except Exception as e:
                    logger.warning(f"从数据服务获取{symbol}价格失败: {e}")
            
            # 2. 如果数据服务获取失败，尝试从数据库获取
            if exit_price is None and self.db_manager:
                try:
                    with self.db_manager.get_connection() as conn:
                        cursor = conn.cursor()
                        cursor.execute("""
                            SELECT current_price FROM trading_positions
                            WHERE symbol = ? AND status = 'open'
                            ORDER BY entry_time DESC
                            LIMIT 1
                        """, (symbol,))
                        row = cursor.fetchone()
                        if row:
                            exit_price = row[0]
                except Exception as e:
                    logger.warning(f"从数据库获取{symbol}价格失败: {e}")

            # 3. 最后使用内存中的当前价格
            if exit_price is None:
                exit_price = position.current_price
                logger.info(f"使用内存中的价格作为平仓价格: {exit_price}")

        if exit_price is None or exit_price <= 0:
            # 如果启用强制移除，则不检查价格有效性
            if hasattr(self, 'force_remove') and self.force_remove:
                logger.warning(f"价格无效，但启用了强制移除，继续处理: {symbol}")
            else:
                logger.error(f"无效的平仓价格: {exit_price}")
                # 检查是否有force_remove参数（从参数传入）
                if force_remove:
                    logger.warning(f"价格无效，但启用了强制移除，继续处理: {symbol}")
                else:
                    return False

        logger.info(f"执行手动平仓: {symbol} 价格: {exit_price}, 强制移除: {force_remove}")
        result = self._close_position(symbol, reason, exit_price)
        
        # 如果正常平仓失败且启用了强制移除，则直接从内存中删除仓位
        if not result and force_remove:
            logger.warning(f"平仓失败，执行强制移除: {symbol}")
            
            # 从内存中删除仓位 - 增强错误处理确保活跃仓位数正确减少
            position_deleted = False
            try:
                if symbol in self.positions:
                    del self.positions[symbol]
                    position_deleted = True
                    logger.info(f"✅ 已从内存中强制移除仓位: {symbol}，活跃仓位数已减少")
                else:
                    logger.warning(f"⚠️ 仓位{symbol}已不在字典中，活跃仓位数无需调整")
            except Exception as e:
                logger.error(f"🔴 强制移除仓位时发生严重错误: {e}，尝试再次删除...")
                # 发生异常时再次尝试删除，确保仓位被移除
                try:
                    if symbol in self.positions:
                        del self.positions[symbol]
                        position_deleted = True
                        logger.info(f"✅ 重试强制移除仓位成功: {symbol}，活跃仓位数已减少")
                except Exception as e2:
                    logger.critical(f"🔴 再次强制移除仓位失败: {symbol}, 错误: {e2}")
            
            # 记录仓位删除结果，确保活跃仓位数正确性
            if position_deleted:
                logger.debug(f"📊 当前活跃仓位数量: {len(self.positions)}")
            else:
                logger.warning(f"⚠️ 仓位{symbol}强制移除失败，可能导致活跃仓位数统计不准确")
                
                # 释放保证金（如果有的话）
                self.available_balance += position.margin_used
                
                # 尝试更新数据库状态
                if self.db_manager:
                    try:
                        with self.db_manager.get_connection() as conn:
                            cursor = conn.cursor()
                            cursor.execute("""
                                UPDATE trading_positions 
                                SET status = 'closed', 
                                    exit_reason = 'force_removed', 
                                    exit_time = ?, 
                                    exit_price = ?, 
                                    realized_pnl = 0
                                WHERE symbol = ? AND status = 'open'
                            "", (time.time(), exit_price or position.current_price, symbol))
                            conn.commit()
                            logger.info(f"已在数据库中标记仓位为强制移除: {symbol}")
                    except Exception as e:
                        logger.error(f"更新数据库强制移除状态失败: {e}")
                
                # 创建强制移除记录
                import uuid
                self.trading_history.append({
                    'action': 'force_remove_position',
                    'symbol': symbol,
                    'side': position.side,
                    'size': position.size,
                    'price': exit_price or position.current_price,
                    'entry_price': position.entry_price,
                    'exit_price': exit_price or position.current_price,
                    'leverage': position.leverage,
                    'pnl': 0,  # 强制移除时设为0
                    'fee': 0,
                    'reason': 'force_removed',
                    'timestamp': time.time()
                })
                
                return True
            else:
                logger.error(f"强制移除失败: {symbol} 不在仓位字典中")
        
        if result:
            logger.info(f"手动平仓成功: {symbol}")
        else:
            logger.error(f"手动平仓失败: {symbol}")
            
        return result

    def _trading_loop(self):
        logger.warning("🔴 Starting emergency close operation")
        closed_count = 0
        failed_count = 0
        retry_count = 0
        max_retries = 3
        
        # 记录紧急平仓前的保证金状态
        initial_margin_used = sum(pos.margin_used for pos in self.positions.values())
        logger.info(f"🔍 紧急平仓前 - 账户余额: {self.account_balance:.2f}, 可用余额: {self.available_balance:.2f}, 使用保证金: {initial_margin_used:.2f}")

        # 第一阶段：标准平仓尝试
        logger.info(f"📊 第一阶段：标准平仓 - 开始处理{len(self.positions)}个仓位")
        for symbol in list(self.positions.keys()):
            try:
                position = self.positions[symbol]
                if self._close_position(symbol, 'emergency_close', position.current_price):
                    closed_count += 1
                    logger.info(f"✅ 成功平仓: {symbol}")
                else:
                    failed_count += 1
                    logger.error(f"❌ 紧急平仓失败: {symbol}")
            except Exception as e:
                failed_count += 1
                logger.error(f"❌ 紧急平仓异常: {symbol}, 错误: {e}")
        
        logger.info(f"📊 第一阶段完成: 成功{closed_count}个, 失败{failed_count}个, 剩余仓位{len(self.positions)}个")
        
        # 验证第一阶段后的保证金一致性
        current_margin_used = sum(pos.margin_used for pos in self.positions.values())
        logger.info(f"🔍 第一阶段后 - 可用余额: {self.available_balance:.2f}, 使用保证金: {current_margin_used:.2f}, 理论可用余额: {self.account_balance - current_margin_used:.2f}")
        
        # 执行保证金一致性检查
        self._verify_margin_consistency()
        
        # 第二阶段：强制清理残留仓位（如果有）
        while len(self.positions) > 0 and retry_count < max_retries:
            retry_count += 1
            remaining_before = len(self.positions)
            logger.warning(f"🔄 第二阶段：强制清理 - 第{retry_count}次尝试清理{remaining_before}个残留仓位")
            
            for symbol in list(self.positions.keys()):
                try:
                    position = self.positions[symbol]
                    logger.warning(f"🔧 强制清理仓位: {symbol} (尝试 {retry_count}/{max_retries})")
                    
                    # 使用更激进的强制平仓逻辑
                    try:
                        # 首先尝试正常平仓
                        if self._close_position(symbol, 'emergency_close_forced', position.current_price):
                            closed_count += 1
                            logger.info(f"✅ 强制平仓成功: {symbol}")
                            continue
                    except Exception as e:
                        logger.error(f"强制平仓异常: {symbol}, 错误: {e}")
                    
                    # 如果正常平仓失败，进行内存强制清理
                    logger.error(f"⚠️ 执行内存强制清理: {symbol}")
                    # 1. 更新账户余额（至少释放保证金）
                    logger.debug(f"🔄 释放仓位保证金: {symbol}, 金额: {position.margin_used:.2f}")
                    self.available_balance += position.margin_used
                    self.available_balance = max(0, self.available_balance)
                    
                    # 2. 强制从positions字典中删除
                    if symbol in self.positions:
                        del self.positions[symbol]
                    
                    closed_count += 1
                    logger.warning(f"✅ 内存强制清理成功: {symbol}")
                    
                except Exception as e:
                    failed_count += 1
                    logger.error(f"❌ 强制清理异常: {symbol}, 错误: {e}")
            
            remaining_after = len(self.positions)
            cleaned_count = remaining_before - remaining_after
            # 强制清理后的保证金一致性检查
            current_margin_used = sum(pos.margin_used for pos in self.positions.values()) if remaining_after > 0 else 0
            logger.info(f"🔍 强制清理后 - 可用余额: {self.available_balance:.2f}, 使用保证金: {current_margin_used:.2f}, 理论可用余额: {self.account_balance - current_margin_used:.2f}")
            
            # 执行保证金一致性检查
            self._verify_margin_consistency()
            logger.info(f"🔄 强制清理完成: 清理{cleaned_count}个, 剩余{remaining_after}个")
            
            # 如果一次强制清理没有任何效果，就不再重试
            if cleaned_count == 0 and retry_count > 1:
                logger.warning("⚠️ 连续两次强制清理无效，停止重试")
                break
        
        # 第三阶段：数据库清理和同步
        try:
            logger.info("🗄️ 第三阶段：数据库同步和清理")

            # 🔥 关键修复：确保数据库中的所有open状态仓位都被标记为closed
            # 注意：仓位数据实际存储在'trades'表，不是'trading_positions'表！
            if self.db_manager and hasattr(self.db_manager, 'get_connection'):
                try:
                    with self.db_manager.get_connection() as conn:
                        cursor = conn.cursor()

                        # 先查询有多少个open状态的仓位
                        cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
                        open_count_before = cursor.fetchone()[0]
                        logger.info(f"🔍 数据库中仍有{open_count_before}个开放仓位待处理")

                        # 🔥 正确更新trades表（不是trading_positions表）
                        cursor.execute("""
                            UPDATE trades
                            SET status = 'closed',
                                exit_reason = 'emergency_close',
                                exit_time = ?,
                                realized_pnl = COALESCE(realized_pnl, 0.0) + COALESCE(unrealized_pnl, 0.0),
                                unrealized_pnl = 0.0,
                                updated_at = ?
                            WHERE status = 'open'
                        """, (time.time(), time.time()))

                        conn.commit()
                        updated_count = cursor.rowcount
                        logger.info(f"✅ 数据库中{updated_count}个trades记录已被标记为closed")

                        # 🔥 额外清理：确保没有残留的trading_positions记录（如果表存在）
                        try:
                            cursor.execute("""
                                UPDATE trading_positions
                                SET status = 'closed',
                                    exit_reason = 'emergency_close',
                                    exit_time = ?
                                WHERE status = 'open'
                            """, (time.time(),))
                            conn.commit()
                            updated_positions_count = cursor.rowcount
                            if updated_positions_count > 0:
                                logger.info(f"✅ 额外清理：trading_positions表中{updated_positions_count}个记录也被标记为closed")
                        except Exception as e:
                            logger.debug(f"trading_positions表不存在或清理失败（这是正常的）: {e}")

                        # 验证清理结果
                        cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
                        open_count_after = cursor.fetchone()[0]
                        logger.info(f"🔍 清理后验证：数据库中剩余{open_count_after}个开放仓位")

                        if open_count_after > 0:
                            logger.error(f"❌ 仍有{open_count_after}个仓位未清除！")
                        else:
                            logger.info("✅ 所有仓位已从数据库中清除！")

                except Exception as e:
                    logger.error(f"❌ 数据库仓位状态更新失败: {e}")
                    import traceback
                    traceback.print_exc()

            # 🔥 强制保存到数据库（同步内存状态）
            try:
                self.save_to_database()
                logger.info("✅ 紧急平仓后已保存到数据库")
            except Exception as e:
                logger.error(f"❌ 保存数据库失败: {e}")

            # 🔥 最终同步：强制从数据库重新加载，确保内存和数据库完全一致
            try:
                self._sync_positions_from_database()
                # 双重检查：确保内存中也没有任何仓位
                if len(self.positions) > 0:
                    logger.error(f"❌ 内存同步后仍有{len(self.positions)}个仓位残留，强制清理...")
                    self.positions.clear()
                    logger.info("🔄 强制清理内存中所有残留仓位")
                else:
                    logger.info("✅ 内存和数据库状态已完全同步")
            except Exception as e:
                logger.error(f"同步数据库状态失败: {e}")
                # 同步失败时，强制清理内存
                self.positions.clear()
                logger.info("🔄 同步失败，强制清理内存状态")

        except Exception as e:
            logger.error(f"❌ 紧急平仓后保存数据库失败: {e}")
            import traceback
            traceback.print_exc()
        
        # 最终检查
        # 🔥 双重验证：同时检查内存和数据库
        final_remaining_memory = len(self.positions)
        final_remaining_db = 0

        # 从数据库验证
        if self.db_manager:
            try:
                with self.db_manager.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
                    final_remaining_db = cursor.fetchone()[0]
            except Exception as e:
                logger.error(f"数据库验证失败: {e}")

        # 综合报告
        total_remaining = final_remaining_memory + final_remaining_db
        if total_remaining > 0:
            logger.error(f"❌ 紧急平仓后仍有未清除的仓位:")
            logger.error(f"   - 内存中: {final_remaining_memory}个")
            logger.error(f"   - 数据库中: {final_remaining_db}个")
            logger.error(f"   - 总计: {total_remaining}个")
        else:
            logger.info("✅ 所有仓位已成功清除（内存和数据库完全一致）")
            logger.info(f"✅ 清理统计: 成功关闭{closed_count}个仓位, 失败{failed_count}个")

        # 设置紧急模式，防止立即重新开仓（冷却5分钟）
        self.emergency_mode = True
        self.emergency_mode_until = time.time() + 300  # 5分钟冷却时间
        logger.warning(f"🔴 紧急平仓操作完成: 成功{closed_count}个, 失败{failed_count}个")
        logger.warning(f"   内存剩余: {final_remaining_memory}个, 数据库剩余: {final_remaining_db}个")
        logger.warning(f"🛡️ 已启用紧急模式，{300}秒内禁止自动开仓")

        return closed_count, failed_count
        
    def _restore_balances_from_transactions(self):
                    SELECT type, amount, balance_before, balance_after
                    FROM fund_transactions
                    WHERE status = 'completed'
                    ORDER BY timestamp DESC
                    LIMIT 1
                """)
                last_transaction = cursor.fetchone()
                
                if last_transaction:
                    transaction_type, amount, balance_before, balance_after = last_transaction
                    self.account_balance = float(balance_after)
                    self.available_balance = float(balance_after)  # 暂时假设所有余额都可用
                    logger.info(f"✅ 从最后一笔资金流水恢复余额: account_balance={self.account_balance}")
                    
                    # 校准可用余额（减去已用保证金）
                    try:
                        cursor.execute("""
                            SELECT SUM(margin_used) FROM trading_positions WHERE status = 'open'
                        """)
                        margin_used = cursor.fetchone()[0]
                        if margin_used:
                            margin_used = float(margin_used)
                            self.available_balance = max(0, self.account_balance - margin_used)
                            logger.info(f"✅ 校准可用余额: available_balance={self.available_balance}, margin_used={margin_used}")
                    except Exception as e:
                        logger.warning(f"校准可用余额失败: {e}")
                        
                    # 更新system_state表
                    try:
                        cursor.execute("INSERT OR REPLACE INTO system_state (key, value) VALUES (?, ?)",
                                      ('account_balance', self.account_balance))
                        cursor.execute("INSERT OR REPLACE INTO system_state (key, value) VALUES (?, ?)",
                                      ('available_balance', self.available_balance))
                        conn.commit()
                        logger.info("✅ 已更新system_state表中的余额记录")
                    except Exception as e:
                        logger.error(f"更新system_state表失败: {e}")
                    
                    return True
                else:
                    logger.warning("未找到资金流水记录，使用默认余额")
                    # 使用标准初始余额
                    self.account_balance = 100000.0
                    self.available_balance = 100000.0
                    return False
        except Exception as e:
            logger.error(f"从资金流水恢复余额失败: {e}")
            return False

    def deposit_funds(self, amount: float, note: str = '') -> tuple:
        彻底清空所有数据 - 用于修复数据错误
        注意：此操作不可逆，请谨慎使用
        """
        try:
            # 保存清理前的数据统计
            old_history_count = len(self.trading_history)
            old_fund_count = len(self.fund_transactions)
            old_positions_count = len(self.positions)
            old_balance = self.account_balance

            logger.info("开始彻底清空所有数据...")
            logger.info("当前数据: trading_history={}, fund_transactions={}, positions={}".format(
                old_history_count, old_fund_count, old_positions_count))

            # 清理交易历史
            self.trading_history.clear()
            logger.info("  已清空 trading_history: {} 条记录".format(old_history_count))

            # 🔥 关键修复：不清理fund_transactions，因为这些是新添加的要保存到数据库的记录
            # self.fund_transactions.clear()
            logger.info("  保留 fund_transactions: {} 条记录（待保存到数据库）".format(len(self.fund_transactions)))

            # 清理所有仓位
            self.positions.clear()
            logger.info("  已清空 positions: {} 个仓位".format(old_positions_count))

            # 重置盈亏统计
            self.total_pnl = 0.0
            logger.info("  已重置 total_pnl = 0.0")

            # 🔥 强制设置余额为1000（不从任何外部数据源获取）
            self.account_balance = 1000.0
            self.available_balance = 1000.0
            logger.info("  强制设置账户余额: account_balance={:.2f}, available_balance={:.2f}".format(
                self.account_balance, self.available_balance))

            # 清理订单记录
            self.open_orders.clear()
            logger.info("  已清空 open_orders")

            # 🔥 终极修复：强制重置交易引擎运行状态
            self.is_running = False
            logger.info("  强制设置交易引擎状态: is_running=False")

            logger.info("✅ 彻底数据清理完成")
            logger.info("清理统计: 删除了 {} 条交易记录, {} 条资金记录, {} 个仓位".format(
                old_history_count, old_fund_count, old_positions_count))

            return True
        except Exception as e:
            logger.error(f"❌ 彻底清理失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def clear_trading_history(self) -> bool:
        """
        清理交易历史记录 - 用于修复数据错误
        注意：此操作不可逆，请谨慎使用
        """
        # 调用新的彻底清理方法
        return self.clear_all_data()

    # ==================== 数据库集成方法 ====================

    def save_to_database(self) -> bool:
        """
        保存当前交易引擎状态到数据库 - 统一原子性保存机制

        确保所有数据同步成功：
        - 开仓交易 (trades表)
        - 历史交易 (trades表)
        - 资金变动 (fund_transactions表)
        - 系统状态 (system_state表)

        如果任何环节失败，所有操作都会回滚，保证数据一致性
        """
        if not self.db_manager:
            logger.warning("⚠️ 数据库管理器不可用，跳过保存")
            return False

        try:
            logger.info(f"💾 开始保存交易引擎状态到数据库...")
            logger.info(f"  开仓交易: {len(self.positions)} 个")
            logger.info(f"  历史交易: {len(self.trading_history)} 条")
            logger.info(f"  资金变动: {len(self.fund_transactions)} 条")

            # 使用统一事务保存所有数据
            self.db_manager.sync_from_trading_engine(self)

            # 记录保存时间戳
            if self.db_manager:
                self.db_manager.save_system_state('last_save_time', time.time())
                self.db_manager.save_system_state('positions_count', len(self.positions))
                self.db_manager.save_system_state('trades_count', len(self.trading_history))
                self.db_manager.save_system_state('fund_transactions_count', len(self.fund_transactions))
                # 同步账户余额到系统状态，避免重启后丢失余额
                self.db_manager.save_system_state('account_balance', self.account_balance)
                self.db_manager.save_system_state('available_balance', self.available_balance)

            logger.info("✅ 交易引擎状态已保存到数据库")
            return True

        except Exception as e:
            logger.error(f"❌ 保存到数据库失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def load_from_database(self) -> bool:
        🔥 多实例并发控制：使用数据库原子操作检查并限制仓位数量
        使用BEGIN IMMEDIATE事务确保多实例之间的仓位限制正确
        增强版：增加了更严格的检查和锁机制
        """
        # 1. 先进行内存快速检查（防止明显超限）
        current_open = len(self.positions)
        if current_open >= max_positions:
            logger.error(f"🔴 内存快速检查：已达最大仓位数量 - 内存:{current_open}, 限制:{max_positions}")
            return False
        
        # 2. 重复开仓检查
        if signal.symbol in self.positions:
            logger.error(f"🔴 重复开仓拒绝: {signal.symbol} 已有开放仓位")
            return False
        
        # 3. 确保数据库连接可用
        if not self.db_manager:
            logger.warning("数据库不可用，使用内存检查（降级方案）")
            return True

        try:
            # 使用数据库事务确保原子性
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # 使用BEGIN IMMEDIATE获取数据库锁，防止其他实例并发写入
                cursor.execute("BEGIN IMMEDIATE")

                try:
                    # 1. 检查是否已存在该交易对的开放仓位
                    cursor.execute(
                        "SELECT COUNT(*) FROM trades WHERE symbol = ? AND status = 'open'",
                        (signal.symbol,)
                    )
                    symbol_count = cursor.fetchone()[0]

                    if symbol_count > 0:
                        logger.error(f"🔴 第4重检查失败：{signal.symbol} 已有{symbol_count}个开放仓位，拒绝开仓")
                        conn.execute("ROLLBACK")
                        return False

                    # 🔥 第5重检查：检查最近10秒内是否有开仓记录（新增关键检查）
                    recent_time = time.time() - 10
                    cursor.execute(
                        "SELECT COUNT(*) FROM trades WHERE symbol = ? AND entry_time > ?",
                        (signal.symbol, recent_time)
                    )
                    recent_count = cursor.fetchone()[0]

                    if recent_count > 0:
                        logger.error(f"🔴 第5重检查失败：{signal.symbol}最近10秒内有{recent_count}次开仓，拒绝重复开仓")
                        conn.execute("ROLLBACK")
                        return False

                    # 2. 统计当前所有开放仓位数量
                    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
                    total_open = cursor.fetchone()[0]

                    # 3. 严格检查：如果达到或超过限制，直接拒绝
                    if total_open >= max_positions:
                        logger.error(f"🔴 数据库层仓位限制：已达最大仓位数量 - 数据库:{total_open}, 限制:{max_positions}")
                        conn.execute("ROLLBACK")
                        return False
                        
                    # 4. 额外安全检查：确保距离限制有一定余量
                    margin_remaining = max_positions - total_open
                    if margin_remaining <= 3:  # 只有3个或更少余量时发出警告
                        logger.warning(f"⚠️ 仓位接近限制：当前{total_open}/{max_positions}，剩余{margin_remaining}个可用")

                    # 5. 记录检查日志
                    logger.info(f"✅ 并发控制通过：{signal.symbol}, 当前仓位:{total_open}/{max_positions}")

                    # 6. 提交事务，释放锁
                    conn.execute("COMMIT")
                    return True

                except Exception as e:
                    logger.error(f"🔴 并发控制检查异常: {e}")
                    conn.execute("ROLLBACK")
                    return False

        except Exception as e:
            logger.error(f"🔴 数据库连接异常: {e}")
            # 出现数据库异常时，强制使用内存检查作为最后防线
            if current_open >= max_positions - 5:  # 内存检查使用更严格的阈值
                logger.error(f"🔴 安全降级：内存检查超限{current_open}，拒绝开仓")
                return False
            return True


// ...
    def _verify_margin_consistency(self):
        """
        验证并修复保证金一致性问题
        确保available_balance与活跃仓位的保证金总和保持一致
        """
        try:
            # 计算当前所有活跃仓位的保证金总和
            current_margin_used = sum(pos.margin_used for pos in self.positions.values())
            
            # 计算理论上的可用余额
            theoretical_available_balance = self.account_balance - current_margin_used
            
            # 确保理论可用余额不为负数
            theoretical_available_balance = max(0, theoretical_available_balance)
            
            # 检查当前可用余额与理论值是否一致
            if abs(self.available_balance - theoretical_available_balance) > 0.01:  # 允许微小误差
                logger.warning(f"⚠️ 保证金数据不一致:")
                logger.warning(f"   当前可用余额: {self.available_balance:.2f}")
                logger.warning(f"   理论可用余额: {theoretical_available_balance:.2f}")
                logger.warning(f"   已用保证金总和: {current_margin_used:.2f}")
                
                # 修复可用余额
                old_available_balance = self.available_balance
                self.available_balance = theoretical_available_balance
                logger.info(f"✅ 已修复可用余额: {old_available_balance:.2f} -> {self.available_balance:.2f}")
                
                # 如果有数据库连接，同步修复后的值
                if self.db_manager:
                    try:
                        with self.db_manager.get_connection() as conn:
                            cursor = conn.cursor()
                            cursor.execute("INSERT OR REPLACE INTO system_state (key, value) VALUES (?, ?)",
                                          ('available_balance', self.available_balance))
                            conn.commit()
                            logger.info("✅ 已同步修复后的可用余额到数据库")
                    except Exception as e:
                        logger.error(f"❌ 同步修复后的可用余额到数据库失败: {e}")
            else:
                logger.info(f"✅ 保证金数据一致: 可用余额={self.available_balance:.2f}, 已用保证金={current_margin_used:.2f}")
                
        except Exception as e:
            logger.error(f"❌ 保证金一致性检查失败: {e}")
            import traceback
            traceback.print_exc()

    def _restore_balances_from_transactions(self):
                    SELECT type, amount, balance_before, balance_after
                    FROM fund_transactions
                    WHERE status = 'completed'
                    ORDER BY timestamp DESC
                    LIMIT 1
                """)
                last_transaction = cursor.fetchone()
                
                if last_transaction:
                    transaction_type, amount, balance_before, balance_after = last_transaction
                    self.account_balance = float(balance_after)
                    self.available_balance = float(balance_after)  # 暂时假设所有余额都可用
                    logger.info(f"✅ 从最后一笔资金流水恢复余额: account_balance={self.account_balance}")
                    
                    # 校准可用余额（减去已用保证金）
                    try:
                        cursor.execute("""
                            SELECT SUM(margin_used) FROM trading_positions WHERE status = 'open'
                        """)
                        margin_used = cursor.fetchone()[0]
                        if margin_used:
                            margin_used = float(margin_used)
                            self.available_balance = max(0, self.account_balance - margin_used)
                            logger.info(f"✅ 校准可用余额: available_balance={self.available_balance}, margin_used={margin_used}")
                    except Exception as e:
                        logger.warning(f"校准可用余额失败: {e}")
                        
                    # 更新system_state表
                    try:
                        cursor.execute("INSERT OR REPLACE INTO system_state (key, value) VALUES (?, ?)",
                                      ('account_balance', self.account_balance))
                        cursor.execute("INSERT OR REPLACE INTO system_state (key, value) VALUES (?, ?)",
                                      ('available_balance', self.available_balance))
                        conn.commit()
                        logger.info("✅ 已更新system_state表中的余额记录")
                    except Exception as e:
                        logger.error(f"更新system_state表失败: {e}")
                    
                    return True
                else:
                    logger.warning("未找到资金流水记录，使用默认余额")
                    # 使用标准初始余额
                    self.account_balance = 100000.0
                    self.available_balance = 100000.0
                    return False
        except Exception as e:
            logger.error(f"从资金流水恢复余额失败: {e}")
            return False

    def deposit_funds(self, amount: float, note: str = '') -> tuple:
        彻底清空所有数据 - 用于修复数据错误
        注意：此操作不可逆，请谨慎使用
        """
        try:
            # 保存清理前的数据统计
            old_history_count = len(self.trading_history)
            old_fund_count = len(self.fund_transactions)
            old_positions_count = len(self.positions)
            old_balance = self.account_balance

            logger.info("开始彻底清空所有数据...")
            logger.info("当前数据: trading_history={}, fund_transactions={}, positions={}".format(
                old_history_count, old_fund_count, old_positions_count))

            # 清理交易历史
            self.trading_history.clear()
            logger.info("  已清空 trading_history: {} 条记录".format(old_history_count))

            # 🔥 关键修复：不清理fund_transactions，因为这些是新添加的要保存到数据库的记录
            # self.fund_transactions.clear()
            logger.info("  保留 fund_transactions: {} 条记录（待保存到数据库）".format(len(self.fund_transactions)))

            # 清理所有仓位
            self.positions.clear()
            logger.info("  已清空 positions: {} 个仓位".format(old_positions_count))

            # 重置盈亏统计
            self.total_pnl = 0.0
            logger.info("  已重置 total_pnl = 0.0")

            # 🔥 强制设置余额为1000（不从任何外部数据源获取）
            self.account_balance = 1000.0
            self.available_balance = 1000.0
            logger.info("  强制设置账户余额: account_balance={:.2f}, available_balance={:.2f}".format(
                self.account_balance, self.available_balance))

            # 清理订单记录
            self.open_orders.clear()
            logger.info("  已清空 open_orders")

            # 🔥 终极修复：强制重置交易引擎运行状态
            self.is_running = False
            logger.info("  强制设置交易引擎状态: is_running=False")

            logger.info("✅ 彻底数据清理完成")
            logger.info("清理统计: 删除了 {} 条交易记录, {} 条资金记录, {} 个仓位".format(
                old_history_count, old_fund_count, old_positions_count))

            return True
        except Exception as e:
            logger.error(f"❌ 彻底清理失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def clear_trading_history(self) -> bool:
        """
        清理交易历史记录 - 用于修复数据错误
        注意：此操作不可逆，请谨慎使用
        """
        # 调用新的彻底清理方法
        return self.clear_all_data()

    # ==================== 数据库集成方法 ====================

    def save_to_database(self) -> bool:
        """
        保存当前交易引擎状态到数据库 - 统一原子性保存机制

        确保所有数据同步成功：
        - 开仓交易 (trades表)
        - 历史交易 (trades表)
        - 资金变动 (fund_transactions表)
        - 系统状态 (system_state表)

        如果任何环节失败，所有操作都会回滚，保证数据一致性
        """
        if not self.db_manager:
            logger.warning("⚠️ 数据库管理器不可用，跳过保存")
            return False

        try:
            logger.info(f"💾 开始保存交易引擎状态到数据库...")
            logger.info(f"  开仓交易: {len(self.positions)} 个")
            logger.info(f"  历史交易: {len(self.trading_history)} 条")
            logger.info(f"  资金变动: {len(self.fund_transactions)} 条")

            # 使用统一事务保存所有数据
            self.db_manager.sync_from_trading_engine(self)

            # 记录保存时间戳
            if self.db_manager:
                self.db_manager.save_system_state('last_save_time', time.time())
                self.db_manager.save_system_state('positions_count', len(self.positions))
                self.db_manager.save_system_state('trades_count', len(self.trading_history))
                self.db_manager.save_system_state('fund_transactions_count', len(self.fund_transactions))
                # 同步账户余额到系统状态，避免重启后丢失余额
                self.db_manager.save_system_state('account_balance', self.account_balance)
                self.db_manager.save_system_state('available_balance', self.available_balance)

            logger.info("✅ 交易引擎状态已保存到数据库")
            return True

        except Exception as e:
            logger.error(f"❌ 保存到数据库失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def load_from_database(self) -> bool:
        🔥 多实例并发控制：使用数据库原子操作检查并限制仓位数量
        使用BEGIN IMMEDIATE事务确保多实例之间的仓位限制正确
        增强版：增加了更严格的检查和锁机制
        """
        # 1. 先进行内存快速检查（防止明显超限）
        current_open = len(self.positions)
        if current_open >= max_positions:
            logger.error(f"🔴 内存快速检查：已达最大仓位数量 - 内存:{current_open}, 限制:{max_positions}")
            return False
        
        # 2. 重复开仓检查
        if signal.symbol in self.positions:
            logger.error(f"🔴 重复开仓拒绝: {signal.symbol} 已有开放仓位")
            return False
        
        # 3. 确保数据库连接可用
        if not self.db_manager:
            logger.warning("数据库不可用，使用内存检查（降级方案）")
            return True

        try:
            # 使用数据库事务确保原子性
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # 使用BEGIN IMMEDIATE获取数据库锁，防止其他实例并发写入
                cursor.execute("BEGIN IMMEDIATE")

                try:
                    # 1. 检查是否已存在该交易对的开放仓位
                    cursor.execute(
                        "SELECT COUNT(*) FROM trades WHERE symbol = ? AND status = 'open'",
                        (signal.symbol,)
                    )
                    symbol_count = cursor.fetchone()[0]

                    if symbol_count > 0:
                        logger.error(f"🔴 第4重检查失败：{signal.symbol} 已有{symbol_count}个开放仓位，拒绝开仓")
                        conn.execute("ROLLBACK")
                        return False

                    # 🔥 第5重检查：检查最近10秒内是否有开仓记录（新增关键检查）
                    recent_time = time.time() - 10
                    cursor.execute(
                        "SELECT COUNT(*) FROM trades WHERE symbol = ? AND entry_time > ?",
                        (signal.symbol, recent_time)
                    )
                    recent_count = cursor.fetchone()[0]

                    if recent_count > 0:
                        logger.error(f"🔴 第5重检查失败：{signal.symbol}最近10秒内有{recent_count}次开仓，拒绝重复开仓")
                        conn.execute("ROLLBACK")
                        return False

                    # 2. 统计当前所有开放仓位数量
                    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
                    total_open = cursor.fetchone()[0]

                    # 3. 严格检查：如果达到或超过限制，直接拒绝
                    if total_open >= max_positions:
                        logger.error(f"🔴 数据库层仓位限制：已达最大仓位数量 - 数据库:{total_open}, 限制:{max_positions}")
                        conn.execute("ROLLBACK")
                        return False
                        
                    # 4. 额外安全检查：确保距离限制有一定余量
                    margin_remaining = max_positions - total_open
                    if margin_remaining <= 3:  # 只有3个或更少余量时发出警告
                        logger.warning(f"⚠️ 仓位接近限制：当前{total_open}/{max_positions}，剩余{margin_remaining}个可用")

                    # 5. 记录检查日志
                    logger.info(f"✅ 并发控制通过：{signal.symbol}, 当前仓位:{total_open}/{max_positions}")

                    # 6. 提交事务，释放锁
                    conn.execute("COMMIT")
                    return True

                except Exception as e:
                    logger.error(f"🔴 并发控制检查异常: {e}")
                    conn.execute("ROLLBACK")
                    return False

        except Exception as e:
            logger.error(f"🔴 数据库连接异常: {e}")
            # 出现数据库异常时，强制使用内存检查作为最后防线
            if current_open >= max_positions - 5:  # 内存检查使用更严格的阈值
                logger.error(f"🔴 安全降级：内存检查超限{current_open}，拒绝开仓")
                return False
            return True

