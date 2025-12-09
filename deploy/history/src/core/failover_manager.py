import logging
import time
from typing import Dict, List, Optional, Any, Callable, Tuple
import threading
from datetime import datetime

from ..utils.exceptions import DataSourceError, FailoverError
from ..core.source_validator import SourceValidator, validate_source
from ..core.config_manager import ConfigManager

logger = logging.getLogger(__name__)


class FailoverManager:
    """
    数据源故障转移管理器
    
    负责管理数据源的优先级、健康状态监控和自动故障转移功能
    """
    
    # 故障转移策略
    FAILOVER_STRATEGIES = {
        'ROUND_ROBIN': 'round_robin',       # 轮询
        'PRIORITY_BASED': 'priority_based', # 基于优先级
        'LOAD_BALANCING': 'load_balancing', # 负载均衡
    }
    
    # 默认配置
    DEFAULT_CONFIG = {
        'failover_strategy': 'priority_based',
        'max_failures': 3,
        'retry_delay': 5,
        'health_check_interval': 60,
        'recovery_timeout': 300,
    }
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化故障转移管理器
        
        Args:
            config: 故障转移配置
        """
        self.config = {**self.DEFAULT_CONFIG, **(config or {})}
        self.failover_strategy = self.config['failover_strategy']
        self.max_failures = self.config['max_failures']
        self.retry_delay = self.config['retry_delay']
        self.health_check_interval = self.config['health_check_interval']
        self.recovery_timeout = self.config['recovery_timeout']
        
        # 数据源状态管理
        self._sources_status: Dict[str, Dict[str, Any]] = {}
        self._sources_queue: List[Tuple[int, str, Dict[str, Any]]] = []  # (priority, source_id, config)
        
        # 失败计数
        self._failure_counts: Dict[str, int] = {}
        self._last_failure_time: Dict[str, float] = {}
        self._recovered_sources: Dict[str, float] = {}
        
        # 线程锁
        self._lock = threading.RLock()
        self._health_check_lock = threading.Lock()
        self._health_check_thread: Optional[threading.Thread] = None
        self._health_check_running = False
        
        # 源验证器
        self._validator = SourceValidator()
        
        logger.info("故障转移管理器初始化完成，策略: %s", self.failover_strategy)
    
    def register_source(self, source_id: str, source_type: str, source_name: str,
                       config: Dict[str, Any], priority: int = 10) -> None:
        """
        注册数据源
        
        Args:
            source_id: 数据源唯一标识
            source_type: 数据源类型 (exchange, aggregator, scraper)
            source_name: 数据源名称
            config: 数据源配置
            priority: 优先级（值越小优先级越高）
        """
        with self._lock:
            # 构造完整的源配置
            source_info = {
                'source_id': source_id,
                'source_type': source_type,
                'source_name': source_name,
                'config': config,
                'priority': priority,
                'status': 'unknown',
                'last_check': None,
                'latency': None,
                'features': {},
            }
            
            # 初始化失败计数
            self._failure_counts[source_id] = 0
            self._last_failure_time[source_id] = 0
            
            # 更新状态
            self._sources_status[source_id] = source_info
            
            # 更新优先级队列
            self._update_priority_queue()
            
            logger.info(f"数据源注册成功: {source_id} (优先级: {priority})")
    
    def _update_priority_queue(self) -> None:
        """
        更新优先级队列
        """
        self._sources_queue = []
        
        for source_id, info in self._sources_status.items():
            # 只添加未被禁用的数据源
            if info.get('status') != 'disabled':
                self._sources_queue.append((
                    info['priority'],
                    source_id,
                    info
                ))
        
        # 按优先级排序（优先级值越小越优先）
        self._sources_queue.sort(key=lambda x: x[0])
        
        logger.debug(f"优先级队列已更新，共有 {len(self._sources_queue)} 个活跃数据源")
    
    def get_next_available_source(self, feature_required: Optional[str] = None)
                                -> Optional[Tuple[str, Dict[str, Any]]]:
        """
        获取下一个可用的数据源
        
        Args:
            feature_required: 需要的功能（如 'fetch_ohlcv'）
            
        Returns:
            (source_id, source_info) 或 None
        """
        with self._lock:
            # 根据策略选择数据源
            if self.failover_strategy == self.FAILOVER_STRATEGIES['PRIORITY_BASED']:
                return self._select_by_priority(feature_required)
            elif self.failover_strategy == self.FAILOVER_STRATEGIES['ROUND_ROBIN']:
                return self._select_by_round_robin(feature_required)
            elif self.failover_strategy == self.FAILOVER_STRATEGIES['LOAD_BALANCING']:
                return self._select_by_load_balancing(feature_required)
            else:
                logger.warning(f"未知的故障转移策略: {self.failover_strategy}, 回退到基于优先级")
                return self._select_by_priority(feature_required)
    
    def _select_by_priority(self, feature_required: Optional[str] = None)
                          -> Optional[Tuple[str, Dict[str, Any]]]:
        """
        基于优先级选择数据源
        
        Args:
            feature_required: 需要的功能
            
        Returns:
            (source_id, source_info) 或 None
        """
        for _, source_id, source_info in self._sources_queue:
            # 检查是否满足功能要求
            if feature_required:
                features = source_info.get('features', {})
                if not features.get(feature_required, False):
                    continue
            
            # 检查是否可用
            status = source_info.get('status', 'unknown')
            if status == 'healthy' or status == 'unknown':
                # 检查是否在恢复冷却期
                if self._is_in_recovery_cooling(source_id):
                    continue
                
                return source_id, source_info
        
        logger.warning(f"没有找到满足条件的数据源，功能要求: {feature_required}")
        return None
    
    def _select_by_round_robin(self, feature_required: Optional[str] = None)
                             -> Optional[Tuple[str, Dict[str, Any]]]:
        """
        轮询选择数据源
        
        Args:
            feature_required: 需要的功能
            
        Returns:
            (source_id, source_info) 或 None
        """
        # 获取所有可用的数据源
        available_sources = []
        
        for _, source_id, source_info in self._sources_queue:
            # 检查功能要求
            if feature_required:
                features = source_info.get('features', {})
                if not features.get(feature_required, False):
                    continue
            
            # 检查状态
            status = source_info.get('status', 'unknown')
            if (status == 'healthy' or status == 'unknown') and not self._is_in_recovery_cooling(source_id):
                available_sources.append((source_id, source_info))
        
        if not available_sources:
            logger.warning(f"没有找到满足条件的数据源，功能要求: {feature_required}")
            return None
        
        # 简单轮询：选择第一个可用的
        # 注意：实际应用中应该有更复杂的轮询逻辑
        return available_sources[0]
    
    def _select_by_load_balancing(self, feature_required: Optional[str] = None)
                                -> Optional[Tuple[str, Dict[str, Any]]]:
        """
        负载均衡选择数据源
        
        Args:
            feature_required: 需要的功能
            
        Returns:
            (source_id, source_info) 或 None
        """
        # 获取所有可用的数据源
        available_sources = []
        
        for _, source_id, source_info in self._sources_queue:
            # 检查功能要求
            if feature_required:
                features = source_info.get('features', {})
                if not features.get(feature_required, False):
                    continue
            
            # 检查状态
            status = source_info.get('status', 'unknown')
            if (status == 'healthy' or status == 'unknown') and not self._is_in_recovery_cooling(source_id):
                # 计算负载分数（基于失败次数和延迟）
                failure_count = self._failure_counts.get(source_id, 0)
                latency = source_info.get('latency', 999)
                
                # 负载分数 = 失败次数 * 10 + 延迟 (分数越低越优先)
                load_score = failure_count * 10 + latency
                
                available_sources.append((load_score, source_id, source_info))
        
        if not available_sources:
            logger.warning(f"没有找到满足条件的数据源，功能要求: {feature_required}")
            return None
        
        # 按负载分数排序
        available_sources.sort(key=lambda x: x[0])
        
        return available_sources[0][1], available_sources[0][2]
    
    def report_success(self, source_id: str) -> None:
        """
        报告数据源操作成功
        
        Args:
            source_id: 数据源ID
        """
        with self._lock:
            if source_id in self._failure_counts:
                # 重置失败计数
                self._failure_counts[source_id] = 0
                
                # 如果之前是故障状态，更新为恢复
                if source_id in self._sources_status:
                    status = self._sources_status[source_id].get('status')
                    if status == 'unhealthy':
                        self._sources_status[source_id]['status'] = 'healthy'
                        self._recovered_sources[source_id] = time.time()
                        logger.info(f"数据源恢复健康: {source_id}")
                
                # 移除最后失败时间
                if source_id in self._last_failure_time:
                    del self._last_failure_time[source_id]
    
    def report_failure(self, source_id: str, error: Exception) -> bool:
        """
        报告数据源操作失败
        
        Args:
            source_id: 数据源ID
            error: 错误信息
            
        Returns:
            是否需要进行故障转移
        """
        with self._lock:
            # 更新失败计数
            if source_id not in self._failure_counts:
                self._failure_counts[source_id] = 0
            
            self._failure_counts[source_id] += 1
            self._last_failure_time[source_id] = time.time()
            
            failure_count = self._failure_counts[source_id]
            
            logger.warning(f"数据源 {source_id} 操作失败 ({failure_count}/{self.max_failures}): {str(error)}")
            
            # 如果达到最大失败次数，标记为不健康
            if failure_count >= self.max_failures:
                if source_id in self._sources_status:
                    self._sources_status[source_id]['status'] = 'unhealthy'
                    logger.error(f"数据源 {source_id} 已标记为不健康，将进行故障转移")
                
                # 更新优先级队列
                self._update_priority_queue()
                
                return True
            
            return False
    
    def _is_in_recovery_cooling(self, source_id: str) -> bool:
        """
        检查数据源是否在恢复冷却期
        
        Args:
            source_id: 数据源ID
            
        Returns:
            是否在冷却期
        """
        if source_id in self._recovered_sources:
            recovery_time = self._recovered_sources[source_id]
            cooling_period = min(self.health_check_interval, 30)  # 冷却期为健康检查间隔或30秒，取较小值
            
            if time.time() - recovery_time < cooling_period:
                return True
            
            # 冷却期结束，移除记录
            del self._recovered_sources[source_id]
        
        return False
    
    def update_source_health(self, source_id: str, health_check_result: Dict[str, Any]) -> None:
        """
        更新数据源健康状态
        
        Args:
            source_id: 数据源ID
            health_check_result: 健康检查结果
        """
        with self._lock:
            if source_id not in self._sources_status:
                logger.warning(f"尝试更新未知数据源的健康状态: {source_id}")
                return
            
            # 更新健康状态
            self._sources_status[source_id]['status'] = health_check_result.get('status', 'unknown')
            self._sources_status[source_id]['last_check'] = datetime.now().isoformat()
            
            # 更新延迟
            if 'latency' in health_check_result:
                self._sources_status[source_id]['latency'] = health_check_result['latency']
            
            # 更新功能列表
            if 'features' in health_check_result:
                self._sources_status[source_id]['features'] = health_check_result['features']
            
            # 如果恢复健康，重置失败计数
            if health_check_result.get('status') == 'healthy':
                self._failure_counts[source_id] = 0
                
                if source_id in self._last_failure_time:
                    del self._last_failure_time[source_id]
            
            logger.debug(f"数据源 {source_id} 健康状态更新: {health_check_result.get('status')}")
    
    def start_health_monitoring(self) -> None:
        """
        启动健康监控
        """
        with self._health_check_lock:
            if self._health_check_running:
                logger.warning("健康监控已经在运行")
                return
            
            self._health_check_running = True
            
            # 创建并启动健康检查线程
            self._health_check_thread = threading.Thread(
                target=self._health_check_loop,
                daemon=True
            )
            self._health_check_thread.start()
            
            logger.info(f"健康监控已启动，检查间隔: {self.health_check_interval}秒")
    
    def stop_health_monitoring(self) -> None:
        """
        停止健康监控
        """
        with self._health_check_lock:
            if not self._health_check_running:
                logger.warning("健康监控未运行")
                return
            
            self._health_check_running = False
            
            # 等待线程结束
            if self._health_check_thread and self._health_check_thread.is_alive():
                self._health_check_thread.join(timeout=5)
            
            logger.info("健康监控已停止")
    
    def _health_check_loop(self) -> None:
        """
        健康检查循环
        """
        while self._health_check_running:
            try:
                # 执行健康检查
                self._perform_health_checks()
                
                # 等待下一次检查
                for _ in range(self.health_check_interval):
                    if not self._health_check_running:
                        break
                    time.sleep(1)
                    
            except Exception as e:
                logger.error(f"健康检查循环发生异常: {str(e)}")
                time.sleep(5)
    
    def _perform_health_checks(self) -> None:
        """
        执行所有数据源的健康检查
        """
        with self._lock:
            # 获取所有需要检查的数据源
            sources_to_check = list(self._sources_status.items())
        
        for source_id, source_info in sources_to_check:
            try:
                # 执行健康检查
                health_result = self._check_source_health(source_id, source_info)
                
                # 更新健康状态
                self.update_source_health(source_id, health_result)
                
                # 如果状态发生变化，更新优先级队列
                if health_result.get('status') in ['healthy', 'unhealthy']:
                    with self._lock:
                        self._update_priority_queue()
                        
            except Exception as e:
                logger.error(f"数据源 {source_id} 健康检查失败: {str(e)}")
                
                # 标记为不健康
                with self._lock:
                    if source_id in self._sources_status:
                        self._sources_status[source_id]['status'] = 'unhealthy'
                        self._update_priority_queue()
    
    def _check_source_health(self, source_id: str, source_info: Dict[str, Any])
                           -> Dict[str, Any]:
        """
        检查单个数据源的健康状态
        
        Args:
            source_id: 数据源ID
            source_info: 数据源信息
            
        Returns:
            健康检查结果
        """
        start_time = time.time()
        
        try:
            # 使用验证器进行验证
            validation_result = validate_source(
                source_info['source_type'],
                source_info['source_name'],
                source_info['config'],
                test_data_fetch=False  # 快速检查，不测试数据获取
            )
            
            latency = time.time() - start_time
            
            result = {
                'status': 'healthy' if validation_result['valid'] else 'unhealthy',
                'latency': latency,
                'timestamp': time.time(),
            }
            
            # 如果验证成功，包含功能信息
            if validation_result['valid']:
                result['features'] = validation_result.get('features', {})
            else:
                result['error'] = validation_result.get('error', '未知错误')
            
            return result
            
        except Exception as e:
            latency = time.time() - start_time
            return {
                'status': 'unhealthy',
                'latency': latency,
                'timestamp': time.time(),
                'error': str(e),
            }
    
    def get_source_status(self, source_id: Optional[str] = None)
                         -> Dict[str, Any]:
        """
        获取数据源状态
        
        Args:
            source_id: 数据源ID，如果为None则返回所有数据源状态
            
        Returns:
            数据源状态信息
        """
        with self._lock:
            if source_id is not None:
                # 返回单个数据源状态
                if source_id not in self._sources_status:
                    raise FailoverError(f"数据源不存在: {source_id}")
                
                status = {
                    **self._sources_status[source_id],
                    'failure_count': self._failure_counts.get(source_id, 0),
                    'last_failure_time': self._last_failure_time.get(source_id),
                }
                
                return status
            
            # 返回所有数据源状态
            all_status = {}
            for src_id, info in self._sources_status.items():
                all_status[src_id] = {
                    **info,
                    'failure_count': self._failure_counts.get(src_id, 0),
                    'last_failure_time': self._last_failure_time.get(src_id),
                }
            
            return all_status
    
    def reset_source(self, source_id: str) -> None:
        """
        重置数据源状态
        
        Args:
            source_id: 数据源ID
        """
        with self._lock:
            if source_id not in self._sources_status:
                raise FailoverError(f"数据源不存在: {source_id}")
            
            # 重置失败计数和状态
            self._failure_counts[source_id] = 0
            
            if source_id in self._last_failure_time:
                del self._last_failure_time[source_id]
            
            if source_id in self._recovered_sources:
                del self._recovered_sources[source_id]
            
            # 重置为未知状态，等待健康检查
            self._sources_status[source_id]['status'] = 'unknown'
            
            # 更新优先级队列
            self._update_priority_queue()
            
            logger.info(f"数据源 {source_id} 已重置")
    
    def disable_source(self, source_id: str) -> None:
        """
        禁用数据源
        
        Args:
            source_id: 数据源ID
        """
        with self._lock:
            if source_id not in self._sources_status:
                raise FailoverError(f"数据源不存在: {source_id}")
            
            self._sources_status[source_id]['status'] = 'disabled'
            
            # 更新优先级队列
            self._update_priority_queue()
            
            logger.info(f"数据源 {source_id} 已禁用")
    
    def enable_source(self, source_id: str) -> None:
        """
        启用数据源
        
        Args:
            source_id: 数据源ID
        """
        with self._lock:
            if source_id not in self._sources_status:
                raise FailoverError(f"数据源不存在: {source_id}")
            
            self._sources_status[source_id]['status'] = 'unknown'
            
            # 更新优先级队列
            self._update_priority_queue()
            
            logger.info(f"数据源 {source_id} 已启用")
    
    def execute_with_failover(self, func: Callable, *args, **kwargs)
                            -> Any:
        """
        执行函数并在失败时进行故障转移
        
        Args:
            func: 要执行的函数
            *args: 位置参数
            **kwargs: 关键字参数
            
        Returns:
            函数执行结果
            
        Raises:
            FailoverError: 所有数据源都失败
        """
        # 获取需要的功能（如果提供）
        feature_required = kwargs.pop('feature_required', None)
        
        # 尝试执行的数据源数量限制
        max_attempts = min(len(self._sources_status), 5)
        attempts = 0
        
        while attempts < max_attempts:
            # 获取下一个可用数据源
            source_info = self.get_next_available_source(feature_required)
            if not source_info:
                raise FailoverError(f"没有可用的数据源，功能要求: {feature_required}")
            
            source_id, source_data = source_info
            
            try:
                logger.debug(f"尝试使用数据源 {source_id} 执行操作")
                
                # 执行函数，可以传入数据源信息
                result = func(source_id=source_id, source_data=source_data, *args, **kwargs)
                
                # 报告成功
                self.report_success(source_id)
                
                logger.debug(f"数据源 {source_id} 操作成功")
                return result
                
            except Exception as e:
                attempts += 1
                
                # 报告失败
                should_failover = self.report_failure(source_id, e)
                
                if not should_failover:
                    # 失败次数未达到阈值，可以继续使用同一数据源
                    logger.debug(f"数据源 {source_id} 轻微失败，继续使用")
                    time.sleep(self.retry_delay)
                    continue
                
                logger.warning(f"数据源 {source_id} 故障转移，尝试下一个数据源 ({attempts}/{max_attempts})")
                
                # 短暂等待后重试
                time.sleep(self.retry_delay)
        
        raise FailoverError(f"达到最大尝试次数 ({max_attempts})，所有数据源都失败")
    
    def shutdown(self) -> None:
        """
        关闭故障转移管理器
        """
        # 停止健康监控
        self.stop_health_monitoring()
        
        logger.info("故障转移管理器已关闭")


# 全局故障转移管理器实例
_failover_manager_instance = None


def get_failover_manager(config: Dict[str, Any] = None) -> FailoverManager:
    """
    获取全局故障转移管理器实例
    
    Args:
        config: 故障转移配置
        
    Returns:
        FailoverManager实例
    """
    global _failover_manager_instance
    
    if _failover_manager_instance is None:
        _failover_manager_instance = FailoverManager(config)
    
    return _failover_manager_instance


def register_data_source(source_id: str, source_type: str, source_name: str,
                         config: Dict[str, Any], priority: int = 10) -> None:
    """
    便捷函数：注册数据源
    
    Args:
        source_id: 数据源ID
        source_type: 数据源类型
        source_name: 数据源名称
        config: 配置
        priority: 优先级
    """
    manager = get_failover_manager()
    manager.register_source(source_id, source_type, source_name, config, priority)


def execute_with_failover(func: Callable, *args, **kwargs) -> Any:
    """
    便捷函数：执行函数并在失败时进行故障转移
    
    Args:
        func: 要执行的函数
        *args: 位置参数
        **kwargs: 关键字参数
        
    Returns:
        函数执行结果
    """
    manager = get_failover_manager()
    return manager.execute_with_failover(func, *args, **kwargs)