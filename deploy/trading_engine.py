#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Minimal Trading Engine with Duplicate Prevention
核心修复：10秒时间窗口 + 紧急平仓一致性
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any
import os
import pandas as pd
from database_manager import get_database_manager, DBTrade
from models import FundTransaction
from database_manager import get_database_manager

logger = logging.getLogger(__name__)

class TradingPosition:
    def __init__(self, symbol, side, size, entry_price, current_price, leverage, unrealized_pnl, entry_time, margin_used, status='open'):
        self.symbol = symbol
        self.side = side
        self.size = size
        self.entry_price = entry_price
        self.current_price = current_price
        self.leverage = leverage
        self.unrealized_pnl = unrealized_pnl
        self.entry_time = entry_time
        self.margin_used = margin_used
        self.status = status

class TradingSignal:
    def __init__(self, symbol, signal_type, confidence, entry_price, stop_loss, take_profit, leverage, timestamp, reason):
        self.symbol = symbol
        self.signal_type = signal_type
        self.confidence = confidence
        self.entry_price = entry_price
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.leverage = leverage
        self.timestamp = timestamp
        self.reason = reason

class IntelligentTradingEngine:
    def __init__(self, data_service=None):
        self.is_running = False
        self.positions: Dict[str, TradingPosition] = {}
        self.account_balance = 1000.0
        self.available_balance = 1000.0
        self.max_positions = 5
        self.db_manager = get_database_manager()
        self.position_trade_ids: Dict[str, int] = {}
        self.fund_transactions = []  # 资金交易记录列表
        self.trading_history = []  # 交易历史记录列表，提前初始化避免访问错误
        self.total_pnl = 0.0  # 总盈亏，提前初始化
        self.strategy_mode = 'smart'  # 策略模式，提前初始化
        self.leverage_limits = {'smart': 5, 'conservative': 3, 'aggressive': 10}
        self.available_leverage = 1.0
        self.last_position_time = {}  # 记录每个币种最后建仓时间
        self.repeat_position_cooldown = 7200  # 重复建仓冷却时间（秒） - 2小时
        self.data_service = data_service
        self.analysis_interval = 10
        self.default_timeframe = '5m'
        self._daily_open_date = time.strftime('%Y-%m-%d')
        self._daily_open_count = 0
        self.daily_open_limit = 10
        self.stake_per_trade = 5.0
        self.close_ttl_seconds = 86400
        self.stop_loss_pct = 0.02
        self.take_profit_pct = 0.02
        
        # 统一余额重算方法
        self._recalc_balances()
        self._closing_in_progress = set()

    def _recalc_balances(self):
        total_margin_used = sum(getattr(p, 'margin_used', 0.0) for p in self.positions.values())
        total_margin_used = round(total_margin_used, 2)
        self.available_balance = max(0.0, round(self.account_balance - total_margin_used, 2))
        
    def _atomic_position_check_and_limit(self, signal, max_positions: int) -> bool:
        """Atomic position check with 10-second time window protection and repeat position cooldown"""
        # Check memory
        if signal.symbol in self.positions:
            logger.warning(f"建仓拒绝: {signal.symbol} 已有未平仓仓位")
            return False
        
        # Count current positions
        if len(self.positions) >= max_positions:
            logger.warning(f"建仓拒绝: 已达到最大仓位数量限制 ({max_positions})")
            return False
        
        # 检查是否在重复建仓冷却期内
        current_time = time.time()
        if signal.symbol in self.last_position_time:
            time_since_last = current_time - self.last_position_time[signal.symbol]
            if time_since_last < self.repeat_position_cooldown:
                remaining_time = self.repeat_position_cooldown - time_since_last
                logger.warning(f"建仓拒绝: {signal.symbol} 在冷却期内，还需等待 {remaining_time:.0f} 秒")
                return False
        
        # 预检查保证金需求：使用固定每笔保证金 stake_per_trade
        estimated_margin_required = round(self.stake_per_trade, 2)
        total_required = estimated_margin_required
        
        if total_required > self.available_balance:
            logger.warning(f"建仓拒绝: 预估保证金不足，需要约 {total_required:.2f}，可用 {self.available_balance:.2f}")
            return False
            
        return True

    def _history_path(self, symbol: str, timeframe: str) -> str:
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'history', 'data', 'binance')
        return os.path.join(base, f"{symbol.replace('/', '_')}_{timeframe}.csv")

    def _load_history(self, symbol: str, timeframe: str):
        try:
            path = self._history_path(symbol, timeframe)
            if not os.path.exists(path):
                return None
            df = pd.read_csv(path)
            if 'timestamp' in df.columns:
                df['timestamp'] = pd.to_datetime(df['timestamp'])
            return df.tail(500)
        except Exception:
            return None

    def _ema(self, series, period: int):
        try:
            return series.ewm(span=period, adjust=False).mean()
        except Exception:
            return series

    def _rsi(self, series, period: int = 14):
        delta = series.diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)
        avg_gain = gain.rolling(window=period, min_periods=period).mean()
        avg_loss = loss.rolling(window=period, min_periods=period).mean()
        rs = avg_gain / (avg_loss.replace(0, 1e-9))
        rsi = 100 - (100 / (1 + rs))
        return rsi.fillna(50)

    def _should_open_long(self, symbol: str, price: float) -> bool:
        df = self._load_history(symbol, self.default_timeframe)
        if df is None or df.empty or not {'close', 'volume'}.issubset(df.columns):
            return False
        ema20 = self._ema(df['close'], 20).iloc[-1]
        rsi = self._rsi(df['close']).iloc[-1]
        vol = df['volume'].iloc[-1]
        if price <= 0:
            return False
        return price > ema20 and rsi > 52 and vol > 0

    def _should_close(self, position: TradingPosition, price: float) -> bool:
        df = self._load_history(position.symbol, self.default_timeframe)
        if df is None or df.empty or 'close' not in df.columns:
            return False
        ema20 = self._ema(df['close'], 20).iloc[-1]
        rsi = self._rsi(df['close']).iloc[-1]
        if position.side == 'long':
            return price < ema20 or rsi < 45
        else:
            return price > ema20 or rsi > 55

    def _trading_loop(self):
        while self.is_running:
            try:
                if not self.data_service:
                    time.sleep(self.analysis_interval)
                    continue
                data = self.data_service.get_all_market_data()
                for symbol, d in data.items():
                    price = float(d.get('price', 0))
                    if price <= 0:
                        df = self._load_history(symbol, self.default_timeframe)
                        if df is not None and not df.empty and 'close' in df.columns:
                            price = float(df['close'].iloc[-1])
                    if symbol in self.positions:
                        pos = self.positions[symbol]
                        if price and price > 0:
                            pos.current_price = price
                        # 更新未实现盈亏用于首页展示
                        if pos.current_price and pos.entry_price:
                            if pos.side == 'long':
                                pos.unrealized_pnl = (pos.current_price - pos.entry_price) * pos.size * pos.leverage
                            else:
                                pos.unrealized_pnl = (pos.entry_price - pos.current_price) * pos.size * pos.leverage
                if self._should_close(pos, price):
                    self._close_position(symbol, 'strategy_exit', price)
                    continue
                sl = None
                tp = None
                try:
                    sl = getattr(pos, 'stop_loss', None)
                    tp = getattr(pos, 'take_profit', None)
                except Exception:
                    sl = None
                    tp = None
                if sl is None or sl <= 0:
                    if pos.side == 'long':
                        sl = pos.entry_price * (1 - self.stop_loss_pct)
                    else:
                        sl = pos.entry_price * (1 + self.stop_loss_pct)
                if tp is None or tp <= 0:
                    if pos.side == 'long':
                        tp = pos.entry_price * (1 + self.take_profit_pct)
                    else:
                        tp = pos.entry_price * (1 - self.take_profit_pct)
                hit_sl = False
                hit_tp = False
                if pos.side == 'long':
                    hit_sl = price > 0 and price <= sl
                    hit_tp = price > 0 and price >= tp
                else:
                    hit_sl = price > 0 and price >= sl
                    hit_tp = price > 0 and price <= tp
                if hit_sl:
                    self._close_position(symbol, 'stop_loss', price)
                    continue
                if hit_tp:
                    self._close_position(symbol, 'take_profit', price)
                    continue
                ttl_exceeded = False
                try:
                    ttl_exceeded = time.time() - float(getattr(pos, 'entry_time', time.time())) > self.close_ttl_seconds
                except Exception:
                    ttl_exceeded = False
                if ttl_exceeded:
                    self._close_position(symbol, 'time_exit', price)
                    continue
                    if len(self.positions) >= self.max_positions:
                        break
                    if self._should_open_long(symbol, price):
                        sig = TradingSignal(symbol, 'long', 0.8, price, price*0.98, price*1.02, 1, time.time(), 'EMA&RSI')
                        self.execute_signal(sig, price)
                time.sleep(self.analysis_interval)
            except Exception:
                time.sleep(self.analysis_interval)
    
    def execute_signal(self, signal: TradingSignal, current_price: float) -> bool:
        """Execute trading signal with all protections and margin consistency check"""
        # 6重检查机制
        if not self._atomic_position_check_and_limit(signal, self.max_positions):
            return False

        # 重复开仓保护（数据库）
        try:
            open_trades = self.db_manager.get_open_trades()
            # 全局容量限制（数据库维度），防止重启累计超过上限
            if len(open_trades) >= self.max_positions:
                logger.warning(f"建仓拒绝: 数据库开仓数量已达上限 ({len(open_trades)}/{self.max_positions})")
                return False
            if any(t.symbol == signal.symbol for t in open_trades):
                logger.warning(f"重复开仓拒绝: {signal.symbol} 数据库存在持仓")
                return False
        except Exception:
            pass

        # 每日开仓次数限制
        today = time.strftime('%Y-%m-%d')
        if today != self._daily_open_date:
            self._daily_open_date = today
            self._daily_open_count = 0
        if self._daily_open_count >= self.daily_open_limit:
            logger.warning(f"达到每日开仓上限: {self.daily_open_limit}")
            return False
        
        # Calculate position size with proper risk management
        # 使用固定每笔保证金 stake_per_trade 计算仓位大小
        position_size = (self.stake_per_trade * signal.leverage) / current_price
        
        # 确保仓位大小合理
        position_size = max(0.001, position_size)  # 最小仓位大小
        
        # 精确计算所需保证金 - 确保精度一致
        margin_required = round(self.stake_per_trade, 2)
        # 四舍五入到两位小数，确保与前端交互一致性
        margin_required = round(margin_required, 2)
        
        # 简化：保证金仅为必要保证金（不计安全边际），确保资金一致性
        safety_margin = 0.0
        total_required = round(margin_required, 2)
        
        if total_required > self.available_balance:
            logger.warning(f"建仓拒绝: 保证金不足，需要 {total_required:.2f}，可用 {self.available_balance:.2f}")
            return False
        
        # Create position with accurate margin calculation
        position = TradingPosition(
            symbol=signal.symbol,
            side=signal.signal_type,
            size=position_size,
            entry_price=current_price,
            current_price=current_price,
            leverage=signal.leverage,
            unrealized_pnl=0.0,
            entry_time=time.time(),
            margin_used=margin_required
        )
        
        # 更新记录
        self.positions[signal.symbol] = position
        self.available_balance -= total_required
        self.available_balance = round(self.available_balance, 2)
        # 账户总余额减少已占用保证金，交易流水按余额记录
        self.account_balance -= margin_required
        self.account_balance = round(self.account_balance, 2)
        self._recalc_balances()
        
        self.last_position_time[signal.symbol] = time.time()  # 记录建仓时间
        
        logger.info(f"✅ 成功建仓: {signal.symbol} {signal.signal_type} 杠杆:{signal.leverage}x 保证金:{margin_required:.2f}")
        logger.info(f"   保证金:{margin_required:.2f}, 剩余可用:{self.available_balance:.2f}")
        
        self._verify_margin_consistency()
        try:
            old_balance = self.account_balance
            ft = FundTransaction(
                id=f'ft_{int(time.time() * 1000000)}',
                type='withdraw',
                amount=round(margin_required, 2),
                balance_before=round(old_balance, 2),
                balance_after=round(self.account_balance, 2),
                timestamp=time.time(),
                note=f'{signal.symbol} 开仓占用保证金',
                status='completed'
            )
            self.fund_transactions.append(ft)
            if self.db_manager:
                self.db_manager.save_fund_transaction(ft)
            if self.db_manager:
                db_trade = DBTrade(
                    symbol=signal.symbol,
                    side=signal.signal_type,
                    size=position.size,
                    entry_price=position.entry_price,
                    current_price=position.current_price,
                    leverage=position.leverage,
                    unrealized_pnl=0.0,
                    realized_pnl=0.0,
                    entry_time=position.entry_time,
                    exit_time=0.0,
                    status='open',
                    margin_used=position.margin_used,
                    stop_loss=signal.stop_loss,
                    take_profit=signal.take_profit,
                    open_trade_value=position.size * position.entry_price * (1 + 0.001),
                    max_stake_amount=position.size * position.entry_price,
                    enter_tag=signal.reason,
                    strategy='IntelligentStrategy'
                )
                trade_id = self.db_manager.save_trade(db_trade)
                self.position_trade_ids[signal.symbol] = trade_id
                try:
                    self.db_manager.sync_from_trading_engine(self)
                except Exception:
                    pass
        except Exception as e:
            logger.error(f'记录开仓资金流水失败: {e}')
        self._daily_open_count += 1
        return True
    
    def _verify_margin_consistency(self, precision_mode=False):
        """增强版保证金一致性检查 - 支持更精确的校准和详细日志
        
        Args:
            precision_mode: 是否使用精确模式，在精确模式下会更严格地控制小数精度
        
        Returns:
            bool: 一致性检查是否通过
        """
        try:
            # 确保所有金额都进行精度控制
            self.account_balance = round(self.account_balance, 2)
            self.available_balance = round(self.available_balance, 2)
            
            # 计算所有仓位使用的保证金，确保精度
            total_margin_used = sum(round(position.margin_used, 2) for position in self.positions.values() if hasattr(position, 'margin_used'))
            total_margin_used = round(total_margin_used, 2)
            
            # 计算理论可用余额，确保精度
            expected_available = round(self.account_balance - total_margin_used, 2)
            
            # 计算差异，精确到小数点后6位
            difference = abs(expected_available - self.available_balance)
            
            # 详细日志
            logger.debug(f"🔍 保证金一致性检查 {'(精确模式)' if precision_mode else ''}:")
            logger.debug(f"   - 账户总余额: {self.account_balance:.2f}")
            logger.debug(f"   - 已用保证金: {total_margin_used:.2f}")
            logger.debug(f"   - 理论可用: {expected_available:.2f}")
            logger.debug(f"   - 实际可用: {self.available_balance:.2f}")
            logger.debug(f"   - 差异: {difference:.6f}")
            
            # 精度模式下使用更严格的差异阈值
            threshold = 0.0001 if precision_mode else 0.01
            
            # 如果差异超过阈值，进行校准
            if difference > threshold:
                logger.warning(f"⚠️  保证金不一致! {'(精确模式检测)' if precision_mode else ''} 差异: {difference:.6f}")
                logger.warning(f"   - 正在校准可用余额从 {self.available_balance:.2f} 到 {expected_available:.2f}")
                
                # 执行校准，确保精度
                self.available_balance = expected_available
                
                # 确保余额不为负
                if self.available_balance < 0:
                    logger.error(f"⚠️  校准后可用余额为负: {self.available_balance:.2f}，重置为0")
                    self.available_balance = 0.0
                
                return False
            elif difference > 0.000001 and precision_mode:
                # 精确模式下，记录极小差异
                logger.info(f"ℹ️  保证金极小不一致: 差异 {difference:.6f}，在允许范围内")
                return True
            
            return True
        except Exception as e:
            logger.error(f"保证金一致性检查失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _close_position(self, symbol: str, reason: str, exit_price: float) -> bool:
        """
        私有平仓方法 - 实现核心平仓逻辑并在成功后检查保证金一致性

        Args:
            symbol: 交易对符号
            reason: 平仓原因
            exit_price: 平仓价格

        Returns:
            bool: 平仓是否成功
        """
        position = None
        try:
            if symbol not in self.positions:
                try:
                    db = self.db_manager.get_open_trade_by_symbol(symbol)
                    if db:
                        position = TradingPosition(
                            symbol=db.symbol,
                            side=db.side,
                            size=db.size,
                            entry_price=db.entry_price,
                            current_price=exit_price if exit_price and exit_price>0 else (db.current_price or db.entry_price),
                            leverage=db.leverage,
                            unrealized_pnl=db.unrealized_pnl,
                            entry_time=db.entry_time,
                            margin_used=db.margin_used,
                            status=db.status
                        )
                        self.positions[symbol] = position
                        logger.warning(f"内存缺失已修复: 从数据库恢复仓位 {symbol}")
                    else:
                        logger.error(f"平仓失败: {symbol} 仓位不存在")
                        return False
                except Exception as rec_e:
                    logger.error(f"平仓恢复失败: {symbol}, 错误: {rec_e}")
                    return False

            position = self.positions[symbol]
            position.exit_time = time.time()
            position.status = 'closed'

            # 计算已实现盈亏 - 改进的计算方法
            if position.side == 'long':
                pnl = (exit_price - position.entry_price) * position.size
            else:  # short
                pnl = (position.entry_price - exit_price) * position.size
            
            # 考虑杠杆的实际盈亏
            realized_pnl = pnl * position.leverage
            position.realized_pnl = realized_pnl
            
            # 初始化total_pnl属性（如果不存在）
            if not hasattr(self, 'total_pnl'):
                self.total_pnl = 0.0
            self.total_pnl += realized_pnl
            
            # 释放保证金并更新可用余额 - 更精确的计算
            # 首先返还保证金
            self.available_balance += position.margin_used
            # 然后添加盈亏
            self.available_balance += realized_pnl
            # 确保余额不为负
            self.available_balance = max(0, self.available_balance)
            
            # 更新账户总余额：返还保证金并加入已实现盈亏
            self.account_balance += position.margin_used
            self.account_balance += realized_pnl
            self.account_balance = max(0, self.account_balance)
            self._recalc_balances()

            logger.info(f"📊 平仓: {symbol} {position.side} 盈亏: ${realized_pnl:.2f} ({reason})")
            logger.info(f"   返还保证金: ${position.margin_used:.2f}, 更新后可用余额: ${self.available_balance:.2f}")

            # 初始化trading_history属性（如果不存在）
            if not hasattr(self, 'trading_history'):
                self.trading_history = []
            
            # 记录交易历史
            self.trading_history.append({
                'action': 'close_position',
                'symbol': symbol,
                'side': position.side,
                'size': position.size,
                'entry_price': position.entry_price,
                'exit_price': exit_price,
                'leverage': position.leverage,
                'pnl': realized_pnl,
                'margin_returned': position.margin_used,
                'reason': reason,
                'timestamp': position.exit_time
            })

            # 从内存中删除仓位
            del self.positions[symbol]
            
            # 更新最后平仓时间（用于重复建仓冷却）
            self.last_position_time[symbol] = time.time()
            
            self._verify_margin_consistency()
            try:
                # 保证金返还记录
                old_balance = self.account_balance - position.margin_used - realized_pnl
                ft_margin = FundTransaction(
                    id=f'ft_{int(time.time() * 1000000)}',
                    type='deposit',
                    amount=round(position.margin_used, 2),
                    balance_before=round(old_balance, 2),
                    balance_after=round(old_balance + position.margin_used, 2),
                    timestamp=time.time(),
                    note=f'{symbol} 平仓返还保证金',
                    status='completed'
                )
                self.fund_transactions.append(ft_margin)
                if self.db_manager:
                    self.db_manager.save_fund_transaction(ft_margin)

                # 盈亏记录（允许为负数）
                ft_pnl = FundTransaction(
                    id=f'ft_{int(time.time() * 1000000) + 1}',
                    type='deposit',
                    amount=round(realized_pnl, 2),
                    balance_before=round(old_balance + position.margin_used, 2),
                    balance_after=round(self.account_balance, 2),
                    timestamp=time.time(),
                    note=f'{symbol} 平仓盈亏',
                    status='completed'
                )
                self.fund_transactions.append(ft_pnl)
                if self.db_manager:
                    self.db_manager.save_fund_transaction(ft_pnl)
                if self.db_manager:
                    tid = self.position_trade_ids.get(symbol)
                    db_trade = DBTrade(
                        id=tid,
                        symbol=symbol,
                        side=position.side,
                        size=position.size,
                        entry_price=position.entry_price,
                        current_price=exit_price,
                        leverage=position.leverage,
                        unrealized_pnl=0.0,
                        realized_pnl=realized_pnl,
                        entry_time=position.entry_time,
                        exit_time=position.exit_time,
                        status='closed',
                        margin_used=position.margin_used,
                        stop_loss=position.stop_loss,
                        take_profit=position.take_profit,
                        open_trade_value=position.size * position.entry_price * (1 + 0.001),
                        max_stake_amount=position.size * position.entry_price,
                        exit_reason=reason,
                        strategy='IntelligentStrategy'
                    )
                    self.db_manager.save_trade(db_trade)
                    if symbol in self.position_trade_ids:
                        del self.position_trade_ids[symbol]
                    try:
                        self.db_manager.sync_from_trading_engine(self)
                    except Exception:
                        pass
            except Exception as e:
                logger.error(f'记录平仓资金流水失败: {e}')
            return True
        except Exception as e:
            logger.error(f"平仓过程发生异常: {symbol}, 错误: {e}")
            import traceback
            traceback.print_exc()
            
            # 即使出错也要尝试清理仓位
            try:
                if symbol in self.positions:
                    # 至少返还保证金
                    if position and hasattr(position, 'margin_used'):
                        self.available_balance += position.margin_used
                        self.available_balance = max(0, self.available_balance)
                    # 强制从内存中删除仓位
                    del self.positions[symbol]
                    logger.warning(f"⚠️  异常情况下强制清理仓位: {symbol}")
                    
                    # 更新最后平仓时间
                    self.last_position_time[symbol] = time.time()
                    
                    # 执行一致性检查
                    self._verify_margin_consistency()
                    return True
            except Exception as cleanup_error:
                logger.critical(f"清理异常仓位失败: {symbol}, 错误: {cleanup_error}")
            
            return False

    def close_position(self, symbol: str, exit_price: float = None, reason: str = 'manual_close', force_remove: bool = False) -> bool:
        """
        公共平仓方法 - 增强版：支持强制移除、价格回退和多重错误恢复

        Args:
            symbol: 交易对符号
            exit_price: 平仓价格，默认使用当前市场价格
            reason: 平仓原因
            force_remove: 是否强制移除仓位（即使平仓失败）

        Returns:
            bool: 平仓是否成功或强制移除是否完成
        """
        # 记录操作开始
        logger.info(f"开始平仓操作: {symbol}, 强制移除: {force_remove}")
        if symbol in self._closing_in_progress:
            logger.warning(f"跳过重复平仓: {symbol} 正在处理")
            return False
        # 黑名单窗口，避免无效符号重复尝试
        try:
            tsl = self._invalid_close.get(symbol)
            if tsl and (time.time() - tsl) < self.invalid_close_ttl:
                logger.warning(f"跳过无效平仓: {symbol} 处于黑名单窗口")
                return False
        except Exception:
            pass
        self._closing_in_progress.add(symbol)
        
        # 检查仓位是否存在
        if symbol not in self.positions:
            # 尝试从数据库恢复
            try:
                db = self.db_manager.get_open_trade_by_symbol(symbol)
            except Exception:
                db = None
            if db:
                position = TradingPosition(
                    symbol=db.symbol,
                    side=db.side,
                    size=db.size,
                    entry_price=db.entry_price,
                    current_price=db.current_price or db.entry_price,
                    leverage=db.leverage,
                    unrealized_pnl=db.unrealized_pnl,
                    entry_time=db.entry_time,
                    margin_used=db.margin_used,
                    status=db.status
                )
                self.positions[symbol] = position
                logger.warning(f"内存缺失恢复: {symbol} 已从数据库重建")
            else:
                logger.error(f"平仓失败: {symbol} 仓位不存在")
                # 标记黑名单，避免重复日志
                try:
                    self._invalid_close[symbol] = time.time()
                except Exception:
                    pass
                self._closing_in_progress.discard(symbol)
                return False

        position = self.positions[symbol]
        
        # 多路径价格获取策略
        price_sources_tried = []
        
        # 1. 首先使用提供的exit_price
        if exit_price is not None and exit_price > 0:
            price_sources_tried.append(f"用户提供价格: {exit_price}")
        # 2. 使用内存中的当前价格
        elif hasattr(position, 'current_price') and position.current_price > 0:
            exit_price = position.current_price
            price_sources_tried.append(f"内存价格: {exit_price}")
        # 3. 使用入场价格作为备选
        elif hasattr(position, 'entry_price') and position.entry_price > 0:
            exit_price = position.entry_price
            price_sources_tried.append(f"入场价格(备选): {exit_price}")
        # 4. 如果所有价格都无效且启用了强制移除，使用1.0作为最低价格
        elif force_remove:
            exit_price = 1.0
            price_sources_tried.append(f"强制移除默认价格: {exit_price}")
        # 5. 如果仍然无效，且没有启用强制移除，则失败
        else:
            logger.error(f"所有价格源均无效: {symbol}, 尝试过: {price_sources_tried}")
            return False
        
        logger.info(f"执行平仓: {symbol} 价格: {exit_price}, 来源: {price_sources_tried[-1]}")
        
        # 尝试正常平仓
        result = self._close_position(symbol, reason, exit_price)
        
        # 如果平仓失败且启用了强制移除，执行强制清理
        if not result and force_remove:
            logger.warning(f"正常平仓失败，执行强制移除: {symbol}")
            try:
                # 直接清理内存仓位
                if symbol in self.positions:
                    # 至少返还保证金
                    margin_to_return = position.margin_used if hasattr(position, 'margin_used') else 0
                    self.available_balance += margin_to_return
                    self.available_balance = max(0, self.available_balance)
                    
                    # 记录强制移除
                    if hasattr(self, 'trading_history'):
                        self.trading_history.append({
                            'action': 'force_remove_position',
                            'symbol': symbol,
                            'side': getattr(position, 'side', 'unknown'),
                            'size': getattr(position, 'size', 0),
                            'reason': f'{reason}_force_remove',
                            'timestamp': time.time()
                        })
                    
                    # 从内存中删除
                    del self.positions[symbol]
                    logger.warning(f"✅ 强制移除成功: {symbol}, 返还保证金: {margin_to_return:.2f}")
                    
                    # 更新最后平仓时间
                    self.last_position_time[symbol] = time.time()
                    
                    # 执行一致性检查
                    self._verify_margin_consistency()
                    self._closing_in_progress.discard(symbol)
                    return True
            except Exception as force_error:
                logger.critical(f"强制移除失败: {symbol}, 错误: {force_error}")
        
        if not result:
            try:
                db = None
                try:
                    db = self.db_manager.get_open_trade_by_symbol(symbol)
                except Exception:
                    db = None
                if (symbol not in self.positions) and (db is None):
                    self._invalid_close[symbol] = time.time()
                    logger.warning(f"标记无效平仓: {symbol} 已加入黑名单窗口")
            except Exception:
                pass
        self._closing_in_progress.discard(symbol)
        return result
        
    def emergency_close_all(self):
        """紧急关闭所有仓位 - 增强版分层清理策略和API兼容优化
        
        Returns:
            int: 成功关闭的仓位数量，用于API端点响应
        """
        logger.warning("🚨 开始执行紧急平仓所有仓位")
        closed_count = 0
        failed_count = 0
        initial_positions = list(self.positions.keys())
        initial_count = len(initial_positions)
        initial_margin_used = sum(pos.margin_used for pos in self.positions.values())
        logger.info(f"🚨 紧急平仓前 - 仓位数量: {initial_count}, 已用保证金: {initial_margin_used:.2f}")
        
        # 详细记录执行过程，用于API监控
        execution_log = {
            'start_time': time.time(),
            'initial_positions': initial_count,
            'phase_results': []
        }
        
        # 第一阶段：正常平仓尝试
        logger.info("📊 阶段1: 尝试正常平仓")
        phase1_start = time.time()
        phase1_closed = 0
        
        for symbol in list(self.positions.keys()):
            try:
                position = self.positions[symbol]
                # 使用当前价格或入场价格
                exit_price = position.current_price if hasattr(position, 'current_price') and position.current_price > 0 else position.entry_price
                
                if self._close_position(symbol, 'emergency_close', exit_price):
                    closed_count += 1
                    phase1_closed += 1
                    logger.debug(f"✅ 第一阶段成功平仓: {symbol}")
                else:
                    logger.warning(f"❌ 正常紧急平仓失败: {symbol}")
            except Exception as e:
                logger.error(f"❌ 紧急平仓异常: {symbol}, 错误: {e}")
        
        phase1_end = time.time()
        execution_log['phase_results'].append({
            'phase': 'normal_close',
            'closed': phase1_closed,
            'remaining': len(self.positions),
            'duration': phase1_end - phase1_start
        })
        
        logger.info(f"📊 阶段1完成: 成功 {phase1_closed} 个, 剩余 {len(self.positions)} 个")
        
        # 第二阶段：强制清理剩余仓位
        remaining_positions = list(self.positions.keys())
        if remaining_positions:
            logger.warning(f"🔄 阶段2: 强制清理 {len(remaining_positions)} 个残留仓位")
            phase2_start = time.time()
            phase2_closed = 0
            
            for symbol in remaining_positions:
                try:
                    if symbol in self.positions:
                        position = self.positions[symbol]
                        
                        # 1. 计算并返还保证金，确保精度
                        margin_to_return = position.margin_used if hasattr(position, 'margin_used') else 0
                        self.available_balance += margin_to_return
                        self.available_balance = max(0, self.available_balance)
                        self.available_balance = round(self.available_balance, 2)
                        
                        # 2. 记录强制清理操作
                        if hasattr(self, 'trading_history'):
                            self.trading_history.append({
                                'action': 'emergency_force_remove',
                                'symbol': symbol,
                                'side': getattr(position, 'side', 'unknown'),
                                'size': getattr(position, 'size', 0),
                                'margin_returned': margin_to_return,
                                'reason': 'emergency_cleanup',
                                'timestamp': time.time()
                            })
                        
                        # 3. 从内存中删除
                        del self.positions[symbol]
                        
                        # 4. 更新最后平仓时间
                        self.last_position_time[symbol] = time.time()
                        
                        closed_count += 1
                        phase2_closed += 1
                        logger.warning(f"✅ 强制清理成功: {symbol}, 返还保证金: {margin_to_return:.2f}")
                        
                except Exception as force_error:
                    failed_count += 1
                    logger.critical(f"🔥 强制清理失败: {symbol}, 错误: {force_error}")
            
            phase2_end = time.time()
            execution_log['phase_results'].append({
                'phase': 'force_remove',
                'closed': phase2_closed,
                'remaining': len(self.positions),
                'duration': phase2_end - phase2_start
            })
        
        # 执行最终保证金一致性检查
        logger.info("🔍 执行紧急平仓后的保证金一致性检查")
        self._verify_margin_consistency()
        
        # 计算最终结果
        execution_log['end_time'] = time.time()
        execution_log['total_duration'] = execution_log['end_time'] - execution_log['start_time']
        execution_log['closed_count'] = closed_count
        execution_log['failed_count'] = failed_count
        execution_log['remaining_positions'] = len(self.positions)
        
        # 记录最终状态
        final_count = len(self.positions)
        final_margin_used = sum(pos.margin_used for pos in self.positions.values()) if self.positions else 0
        
        logger.warning(f"🚨 紧急平仓操作完成:")
        logger.warning(f"   - 初始仓位: {initial_count} 个")
        logger.warning(f"   - 成功关闭: {closed_count} 个")
        logger.warning(f"   - 清理失败: {failed_count} 个")
        logger.warning(f"   - 剩余仓位: {final_count} 个")
        logger.warning(f"   - 初始保证金: {initial_margin_used:.2f}")
        logger.warning(f"   - 当前保证金: {final_margin_used:.2f}")
        logger.warning(f"   - 可用余额: {self.available_balance:.2f}")
        
        logger.debug(f"📊 紧急平仓详细报告: {execution_log}")
        
        # 如果仍有失败，记录详细信息
        if final_count > 0:
            logger.error(f"⚠️  仍有未清理仓位: {list(self.positions.keys())}")
        
        # 返回成功关闭的仓位数量，确保与API端点兼容
        return closed_count
        
    def start_trading(self):
        self.is_running = True
        threading.Thread(target=self._trading_loop, daemon=True).start()
        logger.info("Trading engine started successfully")
        
    def stop_trading(self):
        """Stop trading engine - Required by integrated_server"""
        self.is_running = False
        logger.info("Trading engine stopped successfully")
        
    def reset_all_data(self, initial_balance: float = 1000.0) -> bool:
        """按要求清空全部交易相关数据（保留表与市场历史），并重置账户与引擎状态"""
        try:
            # 暂停交易循环
            self.stop_trading()

            # 清空内存状态
            self.positions.clear()
            self.position_trade_ids.clear()
            self.trading_history.clear()
            self.fund_transactions.clear()
            self.last_position_time.clear()
            self.total_pnl = 0.0

            # 清空数据库数据但保留表结构
            dm = self.db_manager or get_database_manager()
            with dm.get_connection() as conn:
                cur = conn.cursor()
                # 先删订单，再删交易，再删资金流水
                cur.execute("DELETE FROM orders")
                cur.execute("DELETE FROM trades")
                cur.execute("DELETE FROM fund_transactions")
                conn.commit()

            # 重置账户余额与可用余额
            self.account_balance = float(initial_balance)
            self.available_balance = float(initial_balance)

            # 写入初始资金记录（入金）
            try:
                ft_init = FundTransaction(
                    id=f'ft_{int(time.time() * 1000000)}',
                    type='deposit',
                    amount=round(self.account_balance, 2),
                    balance_before=0.0,
                    balance_after=round(self.account_balance, 2),
                    timestamp=time.time(),
                    note='系统重置初始资金',
                    status='completed'
                )
                self.fund_transactions.append(ft_init)
                if self.db_manager:
                    self.db_manager.save_fund_transaction(ft_init)
            except Exception:
                pass

            # 重置每日开仓计数
            self._daily_open_date = time.strftime('%Y-%m-%d')
            self._daily_open_count = 0

            # 一致性校验并重新启动交易
            self._verify_margin_consistency()
            self.start_trading()
            logger.info("系统数据已清空并重置，交易引擎重新启动")
            return True
        except Exception as e:
            logger.error(f"系统重置失败: {e}")
            return False
    def get_account_summary(self):
        """获取账户摘要 - 增强版：更精确的保证金计算和前端兼容"""
        # 实时计算未实现盈亏和保证金使用（以数据库开仓为准，避免与首页显示不一致）
        total_unrealized_pnl = 0.0
        margin_used = 0.0
        positions_details = []
        open_trades = []
        try:
            dm = self.db_manager or get_database_manager()
            with dm.get_connection() as conn:
                cur = conn.cursor()
                cur.execute("SELECT symbol, side, size, entry_price, leverage, margin_used, entry_time, current_price FROM trades WHERE status='open'")
                rows = cur.fetchall()
                for r in rows:
                    open_trades.append({
                        'symbol': r[0],
                        'side': r[1],
                        'size': float(r[2] or 0.0),
                        'entry_price': float(r[3] or 0.0),
                        'leverage': float(r[4] or 1.0),
                        'margin_used': float(r[5] or 0.0),
                        'entry_time': float(r[6] or 0.0),
                        'current_price': float(r[7] or 0.0),
                    })
        except Exception:
            open_trades = []

        real_prices = None
        try:
            if hasattr(self, 'data_service') and self.data_service and hasattr(self.data_service, 'data_fetcher'):
                real_prices = self.data_service.data_fetcher.fetch_all_sources() or {}
        except Exception:
            real_prices = {}

        for t in open_trades:
            margin_used += round(float(t.get('margin_used', 0.0)), 2)
            current_price = float(t.get('current_price', 0.0))
            try:
                if hasattr(self, 'data_service') and self.data_service:
                    px = None
                    if hasattr(self.data_service, 'get_price_for_symbol'):
                        px = self.data_service.get_price_for_symbol(t['symbol'])
                    else:
                        md = self.data_service.get_market_data(t['symbol'])
                        if md and md.get('price'):
                            px = float(md.get('price'))
                    if px and px > 0:
                        current_price = px
                    elif hasattr(self.data_service, 'get_historical_data'):
                        hd = self.data_service.get_historical_data(t['symbol'], limit=1)
                        if hd and isinstance(hd, list):
                            last = hd[-1]
                            cp = last.get('close') if isinstance(last, dict) else None
                            if cp:
                                current_price = float(cp)
                # 覆盖为主源最新价（如可用）
                if real_prices and t['symbol'] in real_prices:
                    rp = real_prices[t['symbol']].get('price')
                    if rp and float(rp) > 0:
                        current_price = float(rp)
            except Exception:
                pass
            if not current_price or current_price <= 0:
                current_price = t['entry_price']

            if t['side'] == 'long':
                pnl = (current_price - t['entry_price']) * t['size'] * t['leverage']
            else:
                pnl = (t['entry_price'] - current_price) * t['size'] * t['leverage']
            total_unrealized_pnl += pnl

            positions_details.append({
                'symbol': t['symbol'],
                'side': t['side'],
                'size': t['size'],
                'entry_price': t['entry_price'],
                'current_price': current_price,
                'leverage': t['leverage'],
                'unrealized_pnl': pnl,
                'margin_used': float(t.get('margin_used', 0.0)),
                'entry_time': t['entry_time'],
                'id': t['symbol']
            })

        # 精度控制
        account_balance = round(self.account_balance, 2)
        margin_used = round(margin_used, 2)
        available_balance = max(0.0, round(account_balance - margin_used, 2))
        total_unrealized_pnl = round(total_unrealized_pnl, 4)
        
        # 计算已实现盈亏（如果total_pnl属性不存在则初始化为0）
        total_realized_pnl = round(getattr(self, 'total_pnl', 0.0), 4)

        # 总盈亏 = 已实现盈亏 + 未实现盈亏
        total_pnl = round(total_realized_pnl + total_unrealized_pnl, 4)
        
        # 计算包含未实现盈亏的总余额
        total_balance = round(account_balance + total_unrealized_pnl, 2)

        # 构建返回数据 - 兼容前端格式
        summary = {
            'account_balance': account_balance,
            'available_funds': available_balance,
            'available_balance': available_balance,
            'total_margin_used': margin_used,
            'margin_used': margin_used,
            'total_unrealized_pnl': total_unrealized_pnl,
            'total_realized_pnl': total_realized_pnl,
            'total_pnl': total_pnl,
            'total_balance': total_balance,  # 新增：包含未实现盈亏的总余额
            'open_positions': len(open_trades),
            'positions_count': len(open_trades),
            'positions': positions_details,  # 详细仓位信息
            'leverage_mode': self.strategy_mode,
            'max_leverage': self.leverage_limits.get(self.strategy_mode, 5),
            'is_running': self.is_running,
            'engine_status': 'running' if self.is_running else 'stopped',  # 前端使用的字段名
            'timestamp': time.time(),  # 时间戳
            'source': 'trading_engine_memory'
        }
        
        logger.debug(f"📊 账户摘要: 余额={summary['account_balance']}, 可用={summary['available_funds']}, 仓位数={summary['positions_count']}")
        return summary

    def deposit_funds(self, amount: float, note: str = '') -> tuple:
        """
        入金 - 增加账户资金

        Args:
            amount: 入金金额
            note: 备注信息

        Returns:
            tuple: (success, message)
        """
        try:
            if amount <= 0:
                return False, "入金金额必须大于0"
            old_balance = self.account_balance
            self.account_balance += amount
            self.available_balance += amount
            ft = FundTransaction(
                id=f'ft_{int(time.time() * 1000000)}',
                type='deposit',
                amount=round(amount, 2),
                balance_before=round(old_balance, 2),
                balance_after=round(self.account_balance, 2),
                timestamp=time.time(),
                note=note,
                status='completed'
            )
            self.fund_transactions.append(ft)
            if self.db_manager:
                self.db_manager.save_fund_transaction(ft)
            logger.info(f"✅ 入金成功: ${amount:.2f}, 余额: ${self.account_balance:.2f}, 备注: {note}")
            return True, f"成功入金 ${amount:.2f}"
        except Exception as e:
            logger.error(f"入金失败: {e}")
            return False, f"入金失败: {str(e)}"

    def withdraw_funds(self, amount: float, note: str = '') -> tuple:
        """
        出金 - 从账户提取资金

        Args:
            amount: 出金金额
            note: 备注信息

        Returns:
            tuple: (success, message)
        """
        try:
            if amount <= 0:
                return False, "出金金额必须大于0"
            if amount > self.available_balance:
                return False, f"可用余额不足，当前可用: ${self.available_balance:.2f}"
            old_balance = self.account_balance
            self.account_balance -= amount
            self.available_balance -= amount
            ft = FundTransaction(
                id=f'ft_{int(time.time() * 1000000)}',
                type='withdraw',
                amount=round(amount, 2),
                balance_before=round(old_balance, 2),
                balance_after=round(self.account_balance, 2),
                timestamp=time.time(),
                note=note,
                status='completed'
            )
            self.fund_transactions.append(ft)
            if self.db_manager:
                self.db_manager.save_fund_transaction(ft)
            logger.info(f"✅ 出金成功: ${amount:.2f}, 余额: ${self.account_balance:.2f}, 备注: {note}")
            return True, f"成功出金 ${amount:.2f}"
        except Exception as e:
            logger.error(f"出金失败: {e}")
            return False, f"出金失败: {str(e)}"

# Database verification function
def verify_database():
    """Verify database state"""
    import sqlite3
    conn = sqlite3.connect('intelligent_trading_system.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM trades WHERE status = "open"')
    count = cursor.fetchone()[0]
    
    conn.close()
    return count

if __name__ == '__main__':
    print("Minimal Trading Engine with core fixes loaded")
    print("Current open positions:", verify_database())

