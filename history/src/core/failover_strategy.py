#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
容错和故障转移策略模块
实现数据源的健康监控、故障检测、自动恢复和智能切换
"""

import logging
import time
import threading
from typing import Dict, List, Optional, Any, Set, Callable
from datetime import datetime, timedelta
import statistics

from ..utils.exceptions import DataFetchError, RateLimitError, AllSourcesFailedError
from .advanced_price_fetcher import AdvancedPriceFetcher
from .price_validator import PriceValidator

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DataSourceHealth:
    """
    数据源健康状态管理类
    """
    
    def __init__(self, source_id: str):
        """
        初始化数据源健康状态
        
        Args:
            source_id: 数据源ID
        """
        self.source_id = source_id
        self.health_score = 100.0  # 初始健康分数
        self.is_healthy = True
        self.is_active = True
        self.failures = 0
        self.successes = 0
        self.last_check_time = None
        self.last_success_time = None
        self.last_failure_time = None
        self.failure_history = []  # 最近的失败记录
        self.success_history = []  # 最近的成功记录
        self.response_times = []  # 响应时间记录
        self.rate_limit_hits = 0
        self.current_status = 'healthy'  # healthy, degraded, critical, offline
        self.retry_count = 0
        self.recovery_time = None
        self._lock = threading.RLock()  # 线程安全锁
    
    def record_success(self, response_time: float = None):
        """
        记录成功请求
        
        Args:
            response_time: 响应时间（秒）
        """
        with self._lock:
            current_time = datetime.now()
            self.successes += 1
            self.last_success_time = current_time
            self.last_check_time = current_time
            
            # 记录响应时间
            if response_time:
                self.response_times.append(response_time)
                # 只保留最近100条记录
                if len(self.response_times) > 100:
                    self.response_times.pop(0)
            
            # 添加到成功历史
            self.success_history.append({
                'time': current_time,
                'response_time': response_time
            })
            # 只保留最近50条记录
            if len(self.success_history) > 50:
                self.success_history.pop(0)
            
            # 重置失败计数和重试计数
            self.failures = 0
            self.retry_count = 0
            
            # 恢复健康分数
            self._update_health_score(+5.0)
            
            # 检查是否从故障中恢复
            if self.current_status in ['critical', 'offline']:
                self.recovery_time = current_time
                logger.info(f"数据源 {self.source_id} 已从故障中恢复")
            
            # 更新状态
            self._update_status()
    
    def record_failure(self, error: Exception = None, retry: bool = False):
        """
        记录失败请求
        
        Args:
            error: 错误异常
            retry: 是否是重试请求
        """
        with self._lock:
            current_time = datetime.now()
            self.failures += 1
            self.last_failure_time = current_time
            self.last_check_time = current_time
            
            # 如果是重试，增加重试计数
            if retry:
                self.retry_count += 1
            
            # 记录速率限制命中
            if isinstance(error, RateLimitError):
                self.rate_limit_hits += 1
            
            # 添加到失败历史
            failure_record = {
                'time': current_time,
                'error_type': type(error).__name__ if error else 'Unknown',
                'error_message': str(error) if error else '',
                'is_retry': retry
            }
            self.failure_history.append(failure_record)
            # 只保留最近50条记录
            if len(self.failure_history) > 50:
                self.failure_history.pop(0)
            
            # 降低健康分数
            penalty = 10.0 if retry else 15.0
            self._update_health_score(-penalty)
            
            # 更新状态
            self._update_status()
    
    def _update_health_score(self, delta: float):
        """
        更新健康分数
        
        Args:
            delta: 分数变化值
        """
        self.health_score = max(0.0, min(100.0, self.health_score + delta))
        logger.debug(f"数据源 {self.source_id} 健康分数更新: {delta:+} → {self.health_score:.1f}")
    
    def _update_status(self):
        """
        更新数据源状态
        """
        # 基于健康分数和失败计数更新状态
        if self.health_score <= 0 or self.failures >= 10:
            new_status = 'offline'
            self.is_healthy = False
            self.is_active = False
        elif self.health_score < 30 or self.failures >= 5:
            new_status = 'critical'
            self.is_healthy = False
            self.is_active = False
        elif self.health_score < 70 or self.failures >= 2:
            new_status = 'degraded'
            self.is_healthy = False
            self.is_active = True  # 降级状态下仍然可用，但会被较少使用
        else:
            new_status = 'healthy'
            self.is_healthy = True
            self.is_active = True
        
        # 如果状态变化，记录日志
        if new_status != self.current_status:
            logger.warning(f"数据源 {self.source_id} 状态变化: {self.current_status} → {new_status}, "
                          f"健康分数: {self.health_score:.1f}, 失败次数: {self.failures}")
        
        self.current_status = new_status
    
    def get_health_summary(self) -> Dict[str, Any]:
        """
        获取健康状态摘要
        
        Returns:
            健康状态摘要字典
        """
        with self._lock:
            # 计算平均响应时间
            avg_response_time = None
            if self.response_times:
                avg_response_time = statistics.mean(self.response_times)
            
            # 计算成功率
            total_requests = self.successes + self.failures
            success_rate = (self.successes / total_requests * 100) if total_requests > 0 else 100
            
            return {
                'source_id': self.source_id,
                'health_score': self.health_score,
                'status': self.current_status,
                'is_healthy': self.is_healthy,
                'is_active': self.is_active,
                'success_rate': success_rate,
                'failures': self.failures,
                'successes': self.successes,
                'total_requests': total_requests,
                'avg_response_time': avg_response_time,
                'rate_limit_hits': self.rate_limit_hits,
                'last_check_time': self.last_check_time.isoformat() if self.last_check_time else None,
                'last_success_time': self.last_success_time.isoformat() if self.last_success_time else None,
                'last_failure_time': self.last_failure_time.isoformat() if self.last_failure_time else None,
                'recovery_time': self.recovery_time.isoformat() if self.recovery_time else None
            }
    
    def can_be_used(self) -> bool:
        """
        检查数据源是否可以使用
        
        Returns:
            是否可以使用
        """
        with self._lock:
            # 只有活跃状态的数据源可以使用
            return self.is_active
    
    def reset(self):
        """
        重置健康状态
        """
        with self._lock:
            self.health_score = 100.0
            self.is_healthy = True
            self.is_active = True
            self.failures = 0
            self.successes = 0
            self.rate_limit_hits = 0
            self.retry_count = 0
            self.current_status = 'healthy'
            logger.info(f"数据源 {self.source_id} 健康状态已重置")

class FailoverStrategy:
    """
    故障转移策略类
    管理数据源的健康状态，实现智能故障检测和转移
    """
    
    def __init__(self, config: Optional[Dict] = None):
        """
        初始化故障转移策略
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        self.data_source_health = {}
        self.health_check_interval = self._get_health_check_interval()
        self.failure_threshold = self._get_failure_threshold()
        self.retry_settings = self._get_retry_settings()
        self.circuit_breaker_settings = self._get_circuit_breaker_settings()
        self.health_check_running = False
        self.health_check_thread = None
        self._lock = threading.RLock()
        
        # 初始化价格获取器和验证器
        self.price_fetcher = AdvancedPriceFetcher(config)
        self.price_validator = PriceValidator(config)
    
    def _get_health_check_interval(self) -> int:
        """
        获取健康检查间隔
        
        Returns:
            健康检查间隔（秒）
        """
        return self.config.get('health_check_interval', 60)
    
    def _get_failure_threshold(self) -> int:
        """
        获取故障阈值
        
        Returns:
            故障阈值
        """
        return self.config.get('failure_threshold', 3)
    
    def _get_retry_settings(self) -> Dict[str, Any]:
        """
        获取重试设置
        
        Returns:
            重试设置字典
        """
        return {
            'max_retries': self.config.get('max_retries', 3),
            'base_delay': self.config.get('base_retry_delay', 1),
            'max_delay': self.config.get('max_retry_delay', 30),
            'backoff_factor': self.config.get('backoff_factor', 2.0)
        }
    
    def _get_circuit_breaker_settings(self) -> Dict[str, Any]:
        """
        获取断路器设置
        
        Returns:
            断路器设置字典
        """
        return {
            'failure_threshold': self.config.get('circuit_breaker_failure_threshold', 5),
            'reset_timeout': self.config.get('circuit_breaker_reset_timeout', 60),
            'half_open_max_calls': self.config.get('circuit_breaker_half_open_max_calls', 3)
        }
    
    def initialize_health_monitoring(self, source_ids: List[str]):
        """
        初始化数据源健康监控
        
        Args:
            source_ids: 数据源ID列表
        """
        with self._lock:
            for source_id in source_ids:
                if source_id not in self.data_source_health:
                    self.data_source_health[source_id] = DataSourceHealth(source_id)
                    logger.info(f"初始化数据源 {source_id} 的健康监控")
    
    def get_best_available_source(self, exclude_sources: Set[str] = None) -> Optional[str]:
        """
        获取最佳可用数据源
        
        Args:
            exclude_sources: 排除的数据源集合
            
        Returns:
            最佳数据源ID，如果没有可用数据源则返回None
        """
        with self._lock:
            exclude_sources = exclude_sources or set()
            
            # 获取所有可用且未被排除的数据源
            available_sources = []
            for source_id, health in self.data_source_health.items():
                if source_id not in exclude_sources and health.can_be_used():
                    available_sources.append((source_id, health))
            
            # 如果没有可用数据源，尝试返回降级但活跃的数据源
            if not available_sources:
                for source_id, health in self.data_source_health.items():
                    if source_id not in exclude_sources and health.is_active:
                        available_sources.append((source_id, health))
            
            # 按健康分数和优先级排序
            available_sources.sort(key=lambda x: (-x[1].health_score, x[0]))
            
            if available_sources:
                best_source = available_sources[0][0]
                logger.debug(f"选择最佳数据源: {best_source}")
                return best_source
            
            logger.warning("没有可用的数据源")
            return None
    
    def execute_with_failover(self, 
                             operation: Callable, 
                             operation_name: str,
                             symbol: str,
                             *args, **kwargs) -> Any:
        """
        执行带故障转移的操作
        
        Args:
            operation: 要执行的操作函数
            operation_name: 操作名称
            symbol: 交易对符号
            *args: 位置参数
            **kwargs: 关键字参数
            
        Returns:
            操作结果
            
        Raises:
            FailoverError: 当所有数据源都失败时抛出
        """
        exclude_sources = set()
        all_errors = {}
        
        # 初始化数据源健康监控（如果需要）
        data_sources = self.price_fetcher.data_sources
        source_ids = [source['id'] for source in data_sources]
        self.initialize_health_monitoring(source_ids)
        
        # 尝试所有可用数据源
        for attempt in range(len(data_sources)):
            # 获取最佳可用数据源
            source_id = self.get_best_available_source(exclude_sources)
            if not source_id:
                break
            
            logger.info(f"尝试使用数据源 {source_id} 执行 {operation_name} (尝试 {attempt + 1}/{len(data_sources)})")
            
            # 执行带重试的操作
            try:
                result = self._execute_with_retry(
                    operation,
                    source_id,
                    symbol,
                    *args,
                    **kwargs
                )
                
                # 记录成功
                health = self.data_source_health.get(source_id)
                if health:
                    health.record_success()
                
                logger.info(f"数据源 {source_id} 执行 {operation_name} 成功")
                return result
                
            except Exception as e:
                error_msg = str(e)
                all_errors[source_id] = error_msg
                
                # 记录失败
                health = self.data_source_health.get(source_id)
                if health:
                    health.record_failure(e)
                
                logger.error(f"数据源 {source_id} 执行 {operation_name} 失败: {error_msg}")
                
                # 将失败的数据源添加到排除列表
                exclude_sources.add(source_id)
        
        # 所有数据源都失败
        error_msg = f"所有数据源执行 {operation_name} 失败"
        logger.error(error_msg)
        logger.error(f"失败详情: {all_errors}")
        
        # 使用AllSourcesFailedError更适合表示所有数据源失败的情况
        raise AllSourcesFailedError(
            error_msg,
            symbol=symbol,
            source_errors=all_errors
        )
    
    def _execute_with_retry(self, 
                           operation: Callable,
                           source_id: str,
                           symbol: str,
                           *args,
                           **kwargs) -> Any:
        """
        执行带重试的操作
        
        Args:
            operation: 要执行的操作函数
            source_id: 数据源ID
            symbol: 交易对符号
            *args: 位置参数
            **kwargs: 关键字参数
            
        Returns:
            操作结果
        """
        max_retries = self.retry_settings['max_retries']
        base_delay = self.retry_settings['base_delay']
        max_delay = self.retry_settings['max_delay']
        backoff_factor = self.retry_settings['backoff_factor']
        
        last_error = None
        
        for retry in range(max_retries + 1):
            start_time = time.time()
            
            try:
                # 添加source_id到关键字参数
                kwargs['source_id'] = source_id
                
                # 执行操作
                result = operation(*args, **kwargs)
                
                # 计算响应时间
                response_time = time.time() - start_time
                
                # 如果是重试且成功，记录重试成功
                if retry > 0:
                    logger.info(f"数据源 {source_id} 重试成功 (尝试 {retry}/{max_retries})")
                
                return result
                
            except Exception as e:
                last_error = e
                
                # 记录响应时间（失败的请求）
                response_time = time.time() - start_time
                
                # 对于某些错误类型，直接放弃重试
                if isinstance(e, (RateLimitError, DataFetchError)) and e.status_code in [401, 403]:
                    logger.warning(f"数据源 {source_id} 返回不可重试的错误: {str(e)}")
                    raise
                
                # 如果还有重试次数，等待后重试
                if retry < max_retries:
                    # 指数退避
                    delay = min(base_delay * (backoff_factor ** retry), max_delay)
                    logger.info(f"数据源 {source_id} 执行失败，将在 {delay:.2f}秒后重试 (尝试 {retry + 1}/{max_retries})")
                    
                    # 随机抖动，避免多个请求同时重试
                    jitter = delay * 0.1  # 10% 的抖动
                    actual_delay = delay + (jitter * (2 * (hash(source_id + str(time.time())) % 2) - 1))
                    
                    time.sleep(actual_delay)
                else:
                    logger.error(f"数据源 {source_id} 所有重试都失败: {str(e)}")
                    raise
        
        # 不应该到达这里，但为了安全起见
        if last_error:
            raise last_error
        
        raise RuntimeError("未知错误")
    
    def start_health_monitoring(self):
        """
        启动定期健康检查
        """
        if self.health_check_running:
            logger.warning("健康监控已经在运行")
            return
        
        self.health_check_running = True
        self.health_check_thread = threading.Thread(
            target=self._health_check_loop,
            daemon=True
        )
        self.health_check_thread.start()
        logger.info(f"启动数据源健康监控，检查间隔: {self.health_check_interval}秒")
    
    def stop_health_monitoring(self):
        """
        停止定期健康检查
        """
        self.health_check_running = False
        if self.health_check_thread:
            self.health_check_thread.join(timeout=5)
            logger.info("已停止数据源健康监控")
    
    def _health_check_loop(self):
        """
        健康检查循环
        """
        while self.health_check_running:
            try:
                self.perform_health_check()
            except Exception as e:
                logger.error(f"健康检查执行失败: {str(e)}")
            
            # 等待下一次检查
            for _ in range(self.health_check_interval):
                if not self.health_check_running:
                    break
                time.sleep(1)
    
    def perform_health_check(self):
        """
        执行健康检查
        """
        logger.info("开始执行数据源健康检查")
        
        # 对每个数据源执行简单的ping操作
        for source_id, health in self.data_source_health.items():
            # 跳过已经离线的数据源，避免不必要的请求
            if health.current_status == 'offline' and health.last_failure_time:
                # 检查是否可以尝试恢复
                time_since_failure = (datetime.now() - health.last_failure_time).total_seconds()
                if time_since_failure < self.circuit_breaker_settings['reset_timeout']:
                    continue
            
            try:
                # 简单的价格查询作为健康检查
                start_time = time.time()
                
                # 尝试获取BTC的当前价格（作为健康检查）
                self.price_fetcher.get_historical_lowest_price('BTC/USDT', days=1)
                
                response_time = time.time() - start_time
                health.record_success(response_time)
                
            except Exception as e:
                health.record_failure(e)
        
        # 记录健康检查结果
        self.log_health_summary()
    
    def log_health_summary(self):
        """
        记录健康状态摘要
        """
        summary = self.get_health_summary()
        logger.info("数据源健康状态摘要:")
        
        for source_id, health_data in summary['sources'].items():
            logger.info(f"  {source_id}: 状态={health_data['status']}, "
                      f"健康分数={health_data['health_score']:.1f}, "
                      f"成功率={health_data['success_rate']:.1f}%, "
                      f"最近检查={health_data['last_check_time']}")
        
        logger.info(f"总体状态: 健康={summary['healthy_sources']}, "
                   f"降级={summary['degraded_sources']}, "
                   f"离线={summary['offline_sources']}")
    
    def get_health_summary(self) -> Dict[str, Any]:
        """
        获取所有数据源的健康状态摘要
        
        Returns:
            健康状态摘要字典
        """
        with self._lock:
            sources_summary = {}
            healthy_count = 0
            degraded_count = 0
            critical_count = 0
            offline_count = 0
            
            for source_id, health in self.data_source_health.items():
                summary = health.get_health_summary()
                sources_summary[source_id] = summary
                
                # 统计各状态的数据源数量
                if summary['status'] == 'healthy':
                    healthy_count += 1
                elif summary['status'] == 'degraded':
                    degraded_count += 1
                elif summary['status'] == 'critical':
                    critical_count += 1
                elif summary['status'] == 'offline':
                    offline_count += 1
            
            return {
                'timestamp': datetime.now().isoformat(),
                'total_sources': len(self.data_source_health),
                'healthy_sources': healthy_count,
                'degraded_sources': degraded_count,
                'critical_sources': critical_count,
                'offline_sources': offline_count,
                'sources': sources_summary
            }
    
    def reset_source_health(self, source_id: str):
        """
        重置特定数据源的健康状态
        
        Args:
            source_id: 数据源ID
        """
        with self._lock:
            if source_id in self.data_source_health:
                self.data_source_health[source_id].reset()
            else:
                logger.warning(f"数据源 {source_id} 不存在")
    
    def reset_all_sources(self):
        """
        重置所有数据源的健康状态
        """
        with self._lock:
            for health in self.data_source_health.values():
                health.reset()
            logger.info("已重置所有数据源的健康状态")

# 全局实例
_failover_strategy = None

def get_failover_strategy(config: Optional[Dict] = None) -> FailoverStrategy:
    """
    获取故障转移策略的单例实例
    
    Args:
        config: 配置字典
        
    Returns:
        FailoverStrategy实例
    """
    global _failover_strategy
    
    if _failover_strategy is None:
        _failover_strategy = FailoverStrategy(config)
        # 自动启动健康监控
        _failover_strategy.start_health_monitoring()
    elif config:
        # 更新配置
        _failover_strategy.config.update(config)
    
    return _failover_strategy