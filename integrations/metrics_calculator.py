"""
Freqtrade数据指标计算集成模块
集成Freqtrade优秀的指标计算算法
"""

import logging
import time
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any

logger = logging.getLogger(__name__)


class MetricsCalculator:
    """
    指标计算器
    基于Freqtrade的数据指标计算模块
    """

    @staticmethod
    def calculate_max_drawdown(profit_data: List[float]) -> Dict[str, Any]:
        """
        计算最大回撤（MaxDrawdown）
        基于Freqtrade的calculate_max_drawdown算法

        Args:
            profit_data: 累计盈亏数据列表

        Returns:
            包含最大回撤相关指标的字典
        """
        try:
            if len(profit_data) < 2:
                return {
                    "max_drawdown": 0.0,
                    "max_drawdown_pct": 0.0,
                    "drawdown_start": 0,
                    "drawdown_end": 0,
                    "drawdown_duration": 0,
                    "peak_value": 0.0,
                    "trough_value": 0.0
                }

            # 转换为pandas Series
            profits = pd.Series(profit_data)

            # 计算累计最大值（峰值）
            rolling_max = profits.expanding().max()

            # 计算回撤（从峰值到当前值的下降）
            drawdown = profits - rolling_max

            # 找到最大回撤
            max_drawdown_abs = drawdown.min()
            max_drawdown_idx = drawdown.idxmin()

            # 找到对应的峰值
            peak_value = rolling_max.iloc[max_drawdown_idx]
            trough_value = profits.iloc[max_drawdown_idx]

            # 计算回撤百分比
            if peak_value != 0:
                max_drawdown_pct = (max_drawdown_abs / peak_value) * 100
            else:
                max_drawdown_pct = 0.0

            # 找到回撤开始和结束点
            drawdown_start = None
            drawdown_end = None

            # 回撤开始：达到峰值的位置
            for i in range(max_drawdown_idx + 1):
                if rolling_max.iloc[i] == peak_value:
                    drawdown_start = i
                    break

            # 回撤结束：恢复到峰值的位置
            for i in range(max_drawdown_idx, len(profits)):
                if profits.iloc[i] >= peak_value:
                    drawdown_end = i
                    break

            # 如果没有恢复，结束点为最后一个点
            if drawdown_end is None:
                drawdown_end = len(profits) - 1

            # 计算回撤持续时间
            if drawdown_start is not None:
                drawdown_duration = drawdown_end - drawdown_start
            else:
                drawdown_duration = 0

            return {
                "max_drawdown": round(max_drawdown_abs, 8),
                "max_drawdown_pct": round(max_drawdown_pct, 4),
                "drawdown_start": drawdown_start,
                "drawdown_end": drawdown_end,
                "drawdown_duration": drawdown_duration,
                "peak_value": round(peak_value, 8),
                "trough_value": round(trough_value, 8),
                "drawdown_series": drawdown.tolist()  # 完整的回撤序列
            }

        except Exception as e:
            logger.error(f"计算最大回撤错误: {e}")
            return {
                "max_drawdown": 0.0,
                "max_drawdown_pct": 0.0,
                "drawdown_start": 0,
                "drawdown_end": 0,
                "drawdown_duration": 0,
                "peak_value": 0.0,
                "trough_value": 0.0
            }

    @staticmethod
    def calculate_underwater(profit_data: List[float]) -> Dict[str, Any]:
        """
        计算水下曲线（Underwater）
        显示账户资金在水下的时间

        Args:
            profit_data: 累计盈亏数据列表

        Returns:
            包含水下曲线相关指标的字典
        """
        try:
            if len(profit_data) < 2:
                return {
                    "underwater_days": 0,
                    "underwater_pct": 0.0,
                    "longest_underwater": 0,
                    "current_underwater": False,
                    "underwater_periods": []
                }

            profits = pd.Series(profit_data)

            # 计算累计最大值
            rolling_max = profits.expanding().max()

            # 计算水下状态（当前资金在水下）
            underwater_mask = profits < rolling_max

            # 计算在水下的时间
            underwater_days = underwater_mask.sum()

            # 计算水下百分比
            underwater_pct = (underwater_days / len(profits)) * 100 if len(profits) > 0 else 0

            # 计算当前是否在水下
            current_underwater = underwater_mask.iloc[-1]

            # 找到最长的水下期
            underwater_periods = []
            current_period = 0

            for is_underwater in underwater_mask:
                if is_underwater:
                    current_period += 1
                else:
                    if current_period > 0:
                        underwater_periods.append(current_period)
                    current_period = 0

            # 添加最后一个周期（如果在水下结束）
            if current_period > 0:
                underwater_periods.append(current_period)

            # 最长水下期
            longest_underwater = max(underwater_periods) if underwater_periods else 0

            return {
                "underwater_days": underwater_days,
                "underwater_pct": round(underwater_pct, 4),
                "longest_underwater": longest_underwater,
                "current_underwater": current_underwater,
                "underwater_periods": underwater_periods,
                "total_underwater_periods": len(underwater_periods),
                "avg_underwater": round(sum(underwater_periods) / len(underwater_periods), 2) if underwater_periods else 0
            }

        except Exception as e:
            logger.error(f"计算水下曲线错误: {e}")
            return {
                "underwater_days": 0,
                "underwater_pct": 0.0,
                "longest_underwater": 0,
                "current_underwater": False,
                "underwater_periods": []
            }

    @staticmethod
    def calculate_market_change(prices: List[float], timeframe: str = "1d") -> Dict[str, Any]:
        """
        计算市场变化（Market Change）
        分析价格变化趋势和波动性

        Args:
            prices: 价格数据列表
            timeframe: 时间框架（1m, 5m, 1h, 1d等）

        Returns:
            包含市场变化指标的字典
        """
        try:
            if len(prices) < 2:
                return {
                    "price_change": 0.0,
                    "price_change_pct": 0.0,
                    "volatility": 0.0,
                    "trend": "neutral"
                }

            prices_series = pd.Series(prices)

            # 计算价格变化
            price_change = prices_series.iloc[-1] - prices_series.iloc[0]

            # 计算价格变化百分比
            if prices_series.iloc[0] != 0:
                price_change_pct = (price_change / prices_series.iloc[0]) * 100
            else:
                price_change_pct = 0.0

            # 计算波动性（标准差）
            if len(prices_series) > 1:
                returns = prices_series.pct_change().dropna()
                volatility = returns.std() * 100  # 转换为百分比
            else:
                volatility = 0.0

            # 判断趋势
            trend = "neutral"
            if price_change_pct > 2:
                trend = "strong_bullish"
            elif price_change_pct > 0.5:
                trend = "bullish"
            elif price_change_pct < -2:
                trend = "strong_bearish"
            elif price_change_pct < -0.5:
                trend = "bearish"

            return {
                "price_change": round(price_change, 8),
                "price_change_pct": round(price_change_pct, 4),
                "volatility": round(volatility, 4),
                "trend": trend,
                "highest_price": round(prices_series.max(), 8),
                "lowest_price": round(prices_series.min(), 8),
                "current_price": round(prices_series.iloc[-1], 8),
                "timeframe": timeframe
            }

        except Exception as e:
            logger.error(f"计算市场变化错误: {e}")
            return {
                "price_change": 0.0,
                "price_change_pct": 0.0,
                "volatility": 0.0,
                "trend": "neutral"
            }

    @staticmethod
    def calculate_performance_metrics(trades: List[Dict]) -> Dict[str, Any]:
        """
        计算交易表现指标
        基于Freqtrade的性能分析算法

        Args:
            trades: 交易记录列表

        Returns:
            包含性能指标的字典
        """
        try:
            if not trades:
                return {
                    "total_trades": 0,
                    "winrate": 0.0,
                    "profit_factor": 0.0,
                    "avg_win": 0.0,
                    "avg_loss": 0.0,
                    "sharpe_ratio": 0.0,
                    "sortino_ratio": 0.0
                }

            # 提取盈亏数据
            profits = []
            winning_trades = []
            losing_trades = []

            for trade in trades:
                pnl = trade.get('pnl', 0.0)
                profits.append(pnl)

                if pnl > 0:
                    winning_trades.append(pnl)
                elif pnl < 0:
                    losing_trades.append(abs(pnl))

            # 计算胜率
            win_count = len(winning_trades)
            total_trades = len(trades)
            winrate = (win_count / total_trades * 100) if total_trades > 0 else 0.0

            # 计算平均盈利和亏损
            avg_win = sum(winning_trades) / win_count if win_count > 0 else 0.0
            avg_loss = sum(losing_trades) / len(losing_trades) if losing_trades > 0 else 0.0

            # 计算盈利因子
            total_profits = sum(winning_trades)
            total_losses = sum(losing_trades)
            profit_factor = total_profits / total_losses if total_losses > 0 else float('inf')

            # 计算夏普比率
            if len(profits) > 1:
                profits_series = pd.Series(profits)
                returns = profits_series.pct_change().dropna()
                if returns.std() != 0:
                    sharpe_ratio = returns.mean() / returns.std() * np.sqrt(252)  # 年化
                else:
                    sharpe_ratio = 0.0
            else:
                sharpe_ratio = 0.0

            # 计算索提诺比率
            if len(profits) > 1:
                if len(losing_trades) > 0:
                    downside_std = np.std(losing_trades)
                    if downside_std != 0:
                        total_return = sum(profits)
                        sortino_ratio = total_return / downside_std
                    else:
                        sortino_ratio = 0.0
                else:
                    sortino_ratio = float('inf')
            else:
                sortino_ratio = 0.0

            return {
                "total_trades": total_trades,
                "winning_trades": win_count,
                "losing_trades": len(losing_trades),
                "winrate": round(winrate, 4),
                "profit_factor": round(profit_factor, 4),
                "avg_win": round(avg_win, 8),
                "avg_loss": round(avg_loss, 8),
                "sharpe_ratio": round(sharpe_ratio, 4),
                "sortino_ratio": round(sortino_ratio, 4),
                "total_profits": round(total_profits, 8),
                "total_losses": round(total_losses, 8),
                "net_profit": round(sum(profits), 8)
            }

        except Exception as e:
            logger.error(f"计算性能指标错误: {e}")
            return {
                "total_trades": 0,
                "winrate": 0.0,
                "profit_factor": 0.0,
                "avg_win": 0.0,
                "avg_loss": 0.0,
                "sharpe_ratio": 0.0,
                "sortino_ratio": 0.0
            }

    @staticmethod
    def calculate_trade_analysis(trade: Dict) -> Dict[str, Any]:
        """
        分析单笔交易
        基于Freqtrade的进出场分析算法

        Args:
            trade: 单笔交易记录

        Returns:
            包含交易分析指标的字典
        """
        try:
            pnl = trade.get('pnl', 0.0)
            enter_reason = trade.get('enter_reason', '')
            exit_reason = trade.get('exit_reason', '')
            enter_tag = trade.get('enter_tag', '')
            exit_tag = trade.get('exit_tag', '')

            # 分析交易类型
            trade_type = "unknown"
            if 'long' in enter_reason.lower():
                trade_type = "long"
            elif 'short' in enter_reason.lower():
                trade_type = "short"

            # 分析退出原因
            exit_type = "unknown"
            if 'stop' in exit_reason.lower():
                exit_type = "stop_loss"
            elif 'take' in exit_reason.lower() or 'profit' in exit_reason.lower():
                exit_type = "take_profit"
            elif 'manual' in exit_reason.lower():
                exit_type = "manual"

            # 判断盈亏
            is_win = pnl > 0

            # 分析标签
            has_tags = bool(enter_tag or exit_tag)

            return {
                "trade_type": trade_type,
                "exit_type": exit_type,
                "is_win": is_win,
                "pnl": pnl,
                "enter_reason": enter_reason,
                "exit_reason": exit_reason,
                "enter_tag": enter_tag,
                "exit_tag": exit_tag,
                "has_tags": has_tags,
                "risk_reward": calculate_risk_reward(trade) if 'risk' in trade else None
            }

        except Exception as e:
            logger.error(f"分析交易错误: {e}")
            return {
                "trade_type": "unknown",
                "exit_type": "unknown",
                "is_win": False,
                "pnl": 0.0
            }


def calculate_risk_reward(trade: Dict) -> Optional[float]:
    """计算风险回报比"""
    try:
        risk = trade.get('risk', 0.0)
        reward = trade.get('reward', 0.0)

        if risk > 0:
            return round(reward / risk, 4)
        else:
            return None
    except:
        return None


class MetricsIntegration:
    """
    指标计算集成器
    与交易引擎和数据库集成
    """

    def __init__(self, trading_engine, db_manager=None):
        self.trading_engine = trading_engine
        self.db_manager = db_manager
        self.calculator = MetricsCalculator()

    def calculate_portfolio_metrics(self) -> Dict[str, Any]:
        """计算投资组合指标"""
        try:
            # 获取交易历史
            trades = []
            for position in self.trading_engine.positions.values():
                if hasattr(position, 'realized_pnl'):
                    trades.append({
                        'pnl': position.realized_pnl,
                        'enter_reason': getattr(position, 'enter_reason', ''),
                        'exit_reason': getattr(position, 'exit_reason', ''),
                        'enter_tag': getattr(position, 'enter_tag', ''),
                        'exit_tag': getattr(position, 'exit_tag', '')
                    })

            # 计算性能指标
            performance = self.calculator.calculate_performance_metrics(trades)

            # 计算最大回撤（模拟数据）
            profit_data = [t['pnl'] for t in trades]
            if profit_data:
                cumulative_profit = []
                running_sum = 0
                for profit in profit_data:
                    running_sum += profit
                    cumulative_profit.append(running_sum)

                max_drawdown = self.calculator.calculate_max_drawdown(cumulative_profit)
                underwater = self.calculator.calculate_underwater(cumulative_profit)
            else:
                max_drawdown = {}
                underwater = {}

            return {
                "performance": performance,
                "max_drawdown": max_drawdown,
                "underwater": underwater,
                "timestamp": time.time()
            }

        except Exception as e:
            logger.error(f"计算投资组合指标错误: {e}")
            return {"error": str(e)}

    def save_metrics_to_cache(self, metric_type: str, symbol: str, value: float, data: Dict):
        """保存指标到缓存"""
        try:
            if not self.db_manager:
                return

            from integrations.database_extensions import MetricsCacheManager

            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                MetricsCacheManager.save_metric(
                    cursor=cursor,
                    metric_type=metric_type,
                    symbol=symbol,
                    timeframe=None,
                    value=value,
                    timestamp=time.time(),
                    data=data
                )

            conn.commit()
            logger.debug(f"指标已保存到缓存: {metric_type} = {value}")

        except Exception as e:
            logger.error(f"保存指标缓存错误: {e}")

    def get_cached_metrics(self, metric_type: str, symbol: Optional[str] = None, limit: int = 100) -> List[Dict]:
        """获取缓存的指标"""
        try:
            if not self.db_manager:
                return []

            from integrations.database_extensions import MetricsCacheManager

            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                return MetricsCacheManager.get_latest_metrics(
                    cursor=cursor,
                    metric_type=metric_type,
                    symbol=symbol,
                    limit=limit
                )

        except Exception as e:
            logger.error(f"获取指标缓存错误: {e}")
            return []


if __name__ == "__main__":
    # 测试指标计算
    profit_data = [1000, 1200, 1100, 900, 800, 1300, 1400, 1600]
    dd = MetricsCalculator.calculate_max_drawdown(profit_data)
    print(f"最大回撤: {dd['max_drawdown']:.2f} ({dd['max_drawdown_pct']:.2f}%)")

    uw = MetricsCalculator.calculate_underwater(profit_data)
    print(f"水下期: {uw['underwater_days']}天 ({uw['underwater_pct']:.1f}%)")
