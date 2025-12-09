"""
保护系统与交易引擎集成模块
将Freqtrade保护机制无缝集成到IntelligentTradingEngine中
"""

import logging
import time
from typing import Dict, List, Optional, Any
from protections import ProtectionManager, ProtectionConfig

logger = logging.getLogger(__name__)


class ProtectionIntegration:
    """
    保护系统集成管理器
    负责将ProtectionManager与交易引擎集成
    """

    def __init__(self, trading_engine, config: Optional[ProtectionConfig] = None):
        self.trading_engine = trading_engine
        self.protection_manager = ProtectionManager(config)
        self.last_protection_check = 0
        self.protection_check_interval = 30  # 每30秒检查一次保护机制
        self.trade_history_buffer = []  # 交易历史缓冲区
        self.auto_backup_enabled = True

    def check_trading_protection(self) -> bool:
        """
        检查交易保护
        返回True表示可以继续交易，False表示需要停止交易
        """
        current_time = time.time()

        # 控制检查频率
        if current_time - self.last_protection_check < self.protection_check_interval:
            return True

        self.last_protection_check = current_time

        # 同步交易历史到保护管理器
        self._sync_trade_history()

        # 检查所有保护机制
        status = self.protection_manager.check_protections()

        # 记录保护状态
        if status.is_trading_stopped:
            logger.warning(f"🚨 交易保护触发: {status.stop_reason}")
            logger.warning(f"🛡️ 交易暂停直到: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(status.stop_until))}")

            # 保存保护日志到数据库
            if self.trading_engine.db_manager:
                try:
                    self._save_protection_log(status)
                except Exception as e:
                    logger.error(f"保存保护日志失败: {e}")

            return False
        else:
            # 如果之前被保护机制暂停，现在可以恢复
            if hasattr(self, '_was_protection_stopped') and self._was_protection_stopped:
                logger.info("✅ 保护机制已解除，交易恢复正常")
                self._was_protection_stopped = False

            return True

    def _sync_trade_history(self):
        """同步交易历史到保护管理器"""
        # 从交易引擎获取最近的交易
        recent_trades = self._get_recent_trades()

        # 添加到保护管理器
        for trade in recent_trades:
            self.protection_manager.add_trade(trade)

    def _get_recent_trades(self) -> List[Dict]:
        """获取最近的交易记录"""
        trades = []

        # 获取已平仓的交易
        for position in self.trading_engine.positions.values():
            if position.status == "closed":
                trades.append({
                    'action': 'close_position',
                    'symbol': position.symbol,
                    'side': position.side,
                    'pnl': position.realized_pnl if hasattr(position, 'realized_pnl') else 0.0,
                    'reason': getattr(position, 'exit_reason', 'manual'),
                    'timestamp': getattr(position, 'exit_time', time.time())
                })

        # 获取资金变动（作为保护机制参考）
        for transaction in self.trading_engine.fund_transactions:
            if transaction.type in ['deposit', 'withdraw']:
                trades.append({
                    'action': 'fund_transaction',
                    'symbol': 'FUND',
                    'amount': transaction.amount,
                    'timestamp': transaction.timestamp
                })

        # 获取当前的未实现盈亏
        total_unrealized_pnl = sum(pos.unrealized_pnl for pos in self.trading_engine.positions.values())
        if abs(total_unrealized_pnl) > 0.01:  # 只有盈亏显著时才记录
            trades.append({
                'action': 'update_unrealized_pnl',
                'symbol': 'PORTFOLIO',
                'pnl': total_unrealized_pnl,
                'timestamp': time.time()
            })

        return trades

    def _save_protection_log(self, status):
        """保存保护机制日志到数据库"""
        try:
            from integrations.database_extensions import ProtectionLogManager
            from database_manager import get_database_manager

            db_manager = get_database_manager()

            with db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # 解析保护类型
                protection_type = self._parse_protection_type(status.stop_reason)

                ProtectionLogManager.save_protection_log(
                    cursor=cursor,
                    protection_type=protection_type,
                    pair=None,  # 全局保护
                    reason=status.stop_reason,
                    trigger_value=1.0,  # 需要从status中提取实际值
                    threshold_value=1.0,  # 需要从status中提取实际值
                    lookback_period=0,  # 需要从status中提取实际值
                    stopped=status.is_trading_stopped,
                    triggered_at=status.last_check_time,
                    released_at=status.stop_until,
                    message=f"交易引擎集成保护日志"
                )

            conn.commit()
            logger.info("✅ 保护机制日志已保存到数据库")

        except Exception as e:
            logger.error(f"保存保护日志错误: {e}")

    def _parse_protection_type(self, reason: str) -> str:
        """从停止原因中解析保护类型"""
        reason_lower = reason.lower()

        if 'max_drawdown' in reason_lower or '回撤' in reason_lower:
            return 'max_drawdown'
        elif 'stoploss' in reason_lower or '止损' in reason_lower:
            return 'stoploss_guard'
        elif 'cooldown' in reason_lower or '冷却' in reason_lower:
            return 'cooldown'
        elif 'low_profit' in reason_lower or '低利润' in reason_lower:
            return 'low_profit'
        else:
            return 'unknown'

    def enable_protection_features(self, protection_config: Optional[ProtectionConfig] = None):
        """启用保护功能"""
        try:
            # 创建默认保护配置
            if not protection_config:
                protection_config = ProtectionConfig(
                    max_drawdown_enabled=True,
                    max_drawdown_threshold=0.15,  # 15%最大回撤
                    max_drawdown_lookback_period=1440,  # 24小时

                    stoploss_guard_enabled=True,
                    stoploss_trade_limit=3,  # 3次连续止损
                    stoploss_profit_limit=0.0,  # 0%利润以下算止损
                    stoploss_lookback_period=60,  # 1小时

                    cooldown_enabled=True,
                    cooldown_period=30,  # 30分钟冷却

                    low_profit_enabled=True,
                    low_profit_threshold=-0.03  # -3%以下算低利润
                )

            # 更新保护管理器配置
            self.protection_manager.config = protection_config

            logger.info("🛡️ 保护功能已启用")
            logger.info(f"   最大回撤保护: {protection_config.max_drawdown_enabled} (阈值: {protection_config.max_drawdown_threshold:.1%})")
            logger.info(f"   止损保护: {protection_config.stoploss_guard_enabled} (连续{protection_config.stoploss_trade_limit}次)")
            logger.info(f"   冷却期: {protection_config.cooldown_enabled} ({protection_config.cooldown_period}分钟)")
            logger.info(f"   低利润保护: {protection_config.low_profit_enabled} (阈值: {protection_config.low_profit_threshold:.1%})")

            return True

        except Exception as e:
            logger.error(f"启用保护功能失败: {e}")
            return False

    def disable_protection_features(self):
        """禁用所有保护功能"""
        self.protection_manager.config.max_drawdown_enabled = False
        self.protection_manager.config.stoploss_guard_enabled = False
        self.protection_manager.config.cooldown_enabled = False
        self.protection_manager.config.low_profit_enabled = False

        logger.info("🛡️ 所有保护功能已禁用")

    def get_protection_status(self) -> Dict:
        """获取保护状态"""
        status = self.protection_manager.get_protection_status()

        # 添加集成状态信息
        status['integration'] = {
            'enabled': True,
            'check_interval': self.protection_check_interval,
            'last_check': self.last_protection_check,
            'auto_backup': self.auto_backup_enabled
        }

        return status

    def get_protection_logs(self, limit: int = 100) -> List[Dict]:
        """获取保护日志"""
        return self.protection_manager.get_protection_logs(limit)

    def reset_protections(self):
        """重置所有保护"""
        self.protection_manager.reset_protections()
        self.last_protection_check = 0
        self._was_protection_stopped = False

        logger.info("🛡️ 所有保护机制已重置")

    def add_trade_record(self, symbol: str, action: str, pnl: float = 0.0, reason: str = ""):
        """手动添加交易记录（用于精确控制）"""
        trade_record = {
            'symbol': symbol,
            'action': action,
            'pnl': pnl,
            'reason': reason,
            'timestamp': time.time()
        }

        self.protection_manager.add_trade(trade_record)

        # 如果交易被保护机制阻止，记录状态
        if action == 'open_position' and not self.check_trading_protection():
            self._was_protection_stopped = True


def integrate_protections_into_engine(trading_engine, config: Optional[ProtectionConfig] = None) -> ProtectionIntegration:
    """
    将保护系统集成到交易引擎

    Args:
        trading_engine: IntelligentTradingEngine实例
        config: 保护配置

    Returns:
        ProtectionIntegration实例
    """
    integration = ProtectionIntegration(trading_engine, config)
    integration.enable_protection_features(config)

    logger.info("✅ 保护系统集成成功")
    return integration


# 为交易引擎添加保护功能的猴子补丁
def patch_trading_engine_with_protections():
    """为交易引擎添加保护功能"""
    try:
        from trading_engine import IntelligentTradingEngine

        # 备份原始方法
        if not hasattr(IntelligentTradingEngine, '_original_start_trading'):
            IntelligentTradingEngine._original_start_trading = IntelligentTradingEngine.start_trading
            IntelligentTradingEngine._original_stop_trading = IntelligentTradingEngine.stop_trading

            # 添加保护相关属性
            def _init_protections(self, *args, **kwargs):
                # 调用原始__init__
                self._init_protections = None  # 避免递归
                self._init_original(*args, **kwargs)

                # 初始化保护系统
                self.protection_integration = None

            def _start_trading_with_protection(self) -> tuple:
                """启动交易（带保护检查）"""
                # 检查保护机制
                if self.protection_integration:
                    if not self.protection_integration.check_trading_protection():
                        return False, "交易被保护机制阻止"

                # 调用原始启动方法
                return self._original_start_trading()

            def _stop_trading_with_protection(self) -> tuple:
                """停止交易"""
                # 调用原始停止方法
                result = self._original_stop_trading()

                # 重置保护状态
                if self.protection_integration:
                    self.protection_integration._was_protection_stopped = False

                return result

            # 应用补丁
            IntelligentTradingEngine._init_original = IntelligentTradingEngine.__init__
            IntelligentTradingEngine.__init__ = _init_protections
            IntelligentTradingEngine.start_trading = _start_trading_with_protection
            IntelligentTradingEngine.stop_trading = _stop_trading_with_protection

            logger.info("✅ 交易引擎保护功能补丁已应用")

    except Exception as e:
        logger.error(f"应用保护功能补丁失败: {e}")


if __name__ == "__main__":
    # 测试保护系统集成
    from trading_engine import IntelligentTradingEngine
    from protections import ProtectionConfig

    # 创建交易引擎
    engine = IntelligentTradingEngine()

    # 集成保护系统
    protection_integration = integrate_protections_into_engine(
        engine,
        ProtectionConfig(
            max_drawdown_enabled=True,
            max_drawdown_threshold=0.10,
            stoploss_guard_enabled=True,
            stoploss_trade_limit=3
        )
    )

    # 测试保护检查
    can_trade = protection_integration.check_trading_protection()
    print(f"交易状态: {'可以交易' if can_trade else '被保护阻止'}")

    # 获取保护状态
    status = protection_integration.get_protection_status()
    print(f"保护状态: {status['status']['is_trading_stopped']}")
