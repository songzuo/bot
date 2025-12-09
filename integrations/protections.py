"""
Freqtrade保护机制集成模块
集成MaxDrawdown、StoplossGuard等核心保护功能
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import time

logger = logging.getLogger(__name__)


@dataclass
class ProtectionConfig:
    """保护配置"""
    # 最大回撤保护
    max_drawdown_enabled: bool = False
    max_drawdown_threshold: float = 0.20  # 20%
    max_drawdown_lookback_period: int = 1440  # 24小时

    # 止损保护
    stoploss_guard_enabled: bool = False
    stoploss_trade_limit: int = 5  # 5次连续止损
    stoploss_profit_limit: float = 0.0  # 0%
    stoploss_lookback_period: int = 60  # 1小时

    # 冷却期保护
    cooldown_enabled: bool = False
    cooldown_period: int = 30  # 30分钟

    # 低利润保护
    low_profit_enabled: bool = False
    low_profit_threshold: float = -0.05  # -5%


class ProtectionStatus:
    """保护状态"""
    def __init__(self):
        self.is_trading_stopped: bool = False
        self.stop_reason: Optional[str] = None
        self.stop_until: Optional[float] = None
        self.per_pair_stops: Dict[str, Dict] = {}
        self.last_check_time: float = time.time()

    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'is_trading_stopped': self.is_trading_stopped,
            'stop_reason': self.stop_reason,
            'stop_until': self.stop_until,
            'per_pair_stops': self.per_pair_stops,
            'last_check_time': self.last_check_time
        }


class ProtectionManager:
    """
    保护机制管理器
    集成Freqtrade的保护功能
    """

    def __init__(self, config: ProtectionConfig = None):
        self.config = config or ProtectionConfig()
        self.status = ProtectionStatus()
        self.trade_history: List[Dict] = []
        self.protection_logs: List[Dict] = []

    def add_trade(self, trade_data: Dict):
        """添加交易记录"""
        self.trade_history.append({
            **trade_data,
            'timestamp': trade_data.get('timestamp', time.time())
        })

        # 限制历史记录数量
        if len(self.trade_history) > 10000:
            self.trade_history = self.trade_history[-5000:]

    def check_protections(self) -> ProtectionStatus:
        """检查所有保护机制"""
        now = time.time()
        self.status.last_check_time = now

        # 重置停止状态
        if self.status.stop_until and now > self.status.stop_until:
            self.status.is_trading_stopped = False
            self.status.stop_reason = None
            self.status.stop_until = None
            logger.info("保护机制已解除")

        # 1. 检查最大回撤保护
        if self.config.max_drawdown_enabled:
            self._check_max_drawdown(now)

        # 2. 检查止损保护
        if self.config.stoploss_guard_enabled:
            self._check_stoploss_guard(now)

        # 3. 检查冷却期保护
        if self.config.cooldown_enabled:
            self._check_cooldown(now)

        # 4. 检查低利润保护
        if self.config.low_profit_enabled:
            self._check_low_profit(now)

        return self.status

    def _check_max_drawdown(self, now: float):
        """检查最大回撤保护"""
        if len(self.trade_history) < 2:
            return

        # 计算最近期间的交易
        lookback_seconds = self.config.max_drawdown_lookback_period * 60
        recent_trades = [
            t for t in self.trade_history
            if now - t.get('timestamp', 0) <= lookback_seconds
            and t.get('action') == 'close_position'
        ]

        if len(recent_trades) < 1:
            return

        # 计算累计盈亏
        total_profit = sum(t.get('pnl', 0) for t in recent_trades)
        max_profit = 0
        current_sum = 0

        for trade in recent_trades:
            current_sum += trade.get('pnl', 0)
            max_profit = max(max_profit, current_sum)

        # 计算最大回撤
        drawdown = max_profit - min(max_profit, current_sum)

        if max_profit > 0:
            drawdown_ratio = drawdown / max_profit
        else:
            drawdown_ratio = 0

        if drawdown_ratio > self.config.max_drawdown_threshold:
            self.status.is_trading_stopped = True
            self.status.stop_reason = f"最大回撤超过阈值: {drawdown_ratio:.2%} > {self.config.max_drawdown_threshold:.2%}"
            self.status.stop_until = now + 3600  # 停止1小时

            self._log_protection('max_drawdown', drawdown_ratio, self.config.max_drawdown_threshold)
            logger.warning(self.status.stop_reason)

    def _check_stoploss_guard(self, now: float):
        """检查止损保护"""
        lookback_seconds = self.config.stoploss_lookback_period * 60
        recent_trades = [
            t for t in self.trade_history
            if now - t.get('timestamp', 0) <= lookback_seconds
            and t.get('action') == 'close_position'
            and 'stop' in t.get('reason', '').lower()
            and t.get('pnl', 0) < self.config.stoploss_profit_limit
        ]

        if len(recent_trades) >= self.config.stoploss_trade_limit:
            self.status.is_trading_stopped = True
            self.status.stop_reason = f"连续{len(recent_trades)}次止损交易"
            self.status.stop_until = now + 1800  # 停止30分钟

            self._log_protection('stoploss_guard', len(recent_trades), self.config.stoploss_trade_limit)
            logger.warning(self.status.stop_reason)

    def _check_cooldown(self, now: float):
        """检查冷却期保护"""
        # 检查全局冷却
        if self.status.is_trading_stopped and self.status.stop_reason and 'cooldown' in self.status.stop_reason.lower():
            return

        # 检查最近是否有频繁交易
        lookback_seconds = 300  # 5分钟
        recent_trades = [
            t for t in self.trade_history
            if now - t.get('timestamp', 0) <= lookback_seconds
            and t.get('action') == 'open_position'
        ]

        if len(recent_trades) >= 5:  # 5分钟内超过5笔交易
            self.status.is_trading_stopped = True
            self.status.stop_reason = f"5分钟内执行{len(recent_trades)}笔交易，触发冷却期"
            self.status.stop_until = now + (self.config.cooldown_period * 60)

            self._log_protection('cooldown', len(recent_trades), 5)
            logger.warning(self.status.stop_reason)

    def _check_low_profit(self, now: float):
        """检查低利润保护"""
        lookback_seconds = 1800  # 30分钟
        recent_trades = [
            t for t in self.trade_history
            if now - t.get('timestamp', 0) <= lookback_seconds
            and t.get('action') == 'close_position'
            and 0 > t.get('pnl', 0) > self.config.low_profit_threshold
        ]

        if len(recent_trades) >= 3:  # 30分钟内3笔低利润交易
            self.status.is_trading_stopped = True
            self.status.stop_reason = f"30分钟内{len(recent_trades)}笔低利润交易"
            self.status.stop_until = now + 900  # 停止15分钟

            self._log_protection('low_profit', len(recent_trades), 3)
            logger.warning(self.status.stop_reason)

    def _log_protection(self, protection_type: str, value: float, threshold: float):
        """记录保护触发日志"""
        log_entry = {
            'type': protection_type,
            'value': value,
            'threshold': threshold,
            'triggered_at': time.time(),
            'stopped': self.status.is_trading_stopped
        }
        self.protection_logs.append(log_entry)

        # 限制日志数量
        if len(self.protection_logs) > 1000:
            self.protection_logs = self.protection_logs[-500:]

    def get_protection_status(self) -> Dict:
        """获取保护状态"""
        return {
            'config': {
                'max_drawdown': {
                    'enabled': self.config.max_drawdown_enabled,
                    'threshold': self.config.max_drawdown_threshold,
                    'lookback': self.config.max_drawdown_lookback_period
                },
                'stoploss_guard': {
                    'enabled': self.config.stoploss_guard_enabled,
                    'trade_limit': self.config.stoploss_trade_limit,
                    'profit_limit': self.config.stoploss_profit_limit,
                    'lookback': self.config.stoploss_lookback_period
                },
                'cooldown': {
                    'enabled': self.config.cooldown_enabled,
                    'period': self.config.cooldown_period
                }
            },
            'status': self.status.to_dict(),
            'stats': {
                'total_trades': len(self.trade_history),
                'protection_triggered': len(self.protection_logs),
                'active_protections': sum(1 for log in self.protection_logs if log.get('stopped'))
            }
        }

    def get_protection_logs(self, limit: int = 100) -> List[Dict]:
        """获取保护日志"""
        return self.protection_logs[-limit:]

    def reset_protections(self):
        """重置所有保护"""
        self.status = ProtectionStatus()
        logger.info("所有保护机制已重置")
