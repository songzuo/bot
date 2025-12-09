import logging
from typing import Dict, List, Optional, Any, Tuple, Callable
import importlib
import inspect
import time
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
from ..utils.exceptions import DataSourceError, DataFetchError
from ..core.config_manager import ConfigManager
from ..core.storage_manager import StorageManager


class SourceManager:
    """
    统一数据源管理器
    
    管理所有类型的数据源（交易所API、聚合平台、网页抓取等），提供统一的接口
    支持数据源优先级、自动切换和健康检查功能
    """
    
    def __init__(self, config: Optional[Dict] = None):
        """
        初始化数据源管理器
        
        Args:
            config: 数据源配置字典
        """
        self.config_manager = ConfigManager()
        self.config = config or self.config_manager.get('sources', {})
        
        # 初始化存储管理器，用于持久化数据源配置
        self.storage_manager = StorageManager()
        
        # 数据源类型映射
        self.source_types = {
            'exchange': {'base_dir': 'exchanges', 'module_prefix': 'exchange_'},
            'aggregator': {'base_dir': 'aggregators', 'module_prefix': 'aggregator_'},
            'web': {'base_dir': 'exchanges', 'module_prefix': ''}  # Web抓取在exchanges目录下
        }
        
        # 已加载的数据源实例
        self.sources: Dict[str, Any] = {}
        # 数据源健康状态
        self.source_health: Dict[str, Dict[str, Any]] = {}
        # 数据源优先级
        self.source_priorities: Dict[str, List[str]] = {}
        
        # 数据源统计信息
        self.source_stats: Dict[str, Dict[str, Any]] = {}
        
        # 加载持久化的数据源配置
        self._load_persistent_sources()
        # 加载配置的数据源
        self._load_sources()
        # 设置数据源优先级
        self._setup_priorities()
        # 初始化健康检查
        self._initialize_health_check()
        
        logger.info(f"数据源管理器初始化完成，已加载 {len(self.sources)} 个数据源")
    
    def _load_persistent_sources(self):
        """
        从数据库加载持久化的数据源配置
        """
        logger.info("开始从数据库加载持久化的数据源配置...")
        try:
            # 从数据库获取所有数据源配置
            db_sources = self.storage_manager.get_all_data_sources()
            
            # 合并到内存配置中
            for source in db_sources:
                source_id = source['source_id']
                source_type, source_name = source_id.split(':', 1) if ':' in source_id else ('exchange', source_id)
                
                # 确保类型配置存在
                if source_type not in self.config:
                    self.config[source_type] = {}
                
                # 使用数据库中的配置更新内存配置
                self.config[source_type][source_name] = {
                    **self.config[source_type].get(source_name, {}),
                    **json.loads(source['config']) if isinstance(source['config'], str) else source['config'],
                    'enabled': source['enabled']
                }
                
                logger.info(f"从数据库加载数据源配置: {source_id}")
                
        except Exception as e:
            logger.error(f"加载持久化数据源配置失败: {str(e)}")
    
    def _persist_source_config(self, source_id: str, source_type: str, source_name: str, config: Dict[str, Any]):
        """
        将数据源配置持久化到数据库
        
        Args:
            source_id: 数据源ID
            source_type: 数据源类型
            source_name: 数据源名称
            config: 数据源配置
        """
        try:
            # 保存到数据库
            success = self.storage_manager.save_data_source(
                source_id=source_id,
                source_type=source_type,
                name=source_name,
                config=config,
                enabled=config.get('enabled', True)
            )
            
            if success:
                logger.debug(f"数据源配置持久化成功: {source_id}")
            else:
                logger.warning(f"数据源配置持久化失败: {source_id}")
                
        except Exception as e:
            logger.error(f"持久化数据源配置时出错: {str(e)}")
    
    def _load_sources(self):
        """
        动态加载所有配置的数据源
        """
        logger.info("开始加载数据源...")
        for source_type, source_configs in self.config.items():
            # 跳过优先级配置
            if source_type == 'priorities':
                continue
            
            # 确保类型配置是字典
            if not isinstance(source_configs, dict):
                logger.warning(f"数据源类型 {source_type} 配置格式错误，跳过")
                continue
            
            # 获取模块信息
            module_info = self.source_types.get(source_type)
            if not module_info:
                logger.warning(f"不支持的数据源类型: {source_type}")
                continue
            
            # 遍历该类型下的所有数据源
            for source_name, source_config in source_configs.items():
                if not source_config.get('enabled', True):
                    logger.debug(f"数据源 {source_name} ({source_type}) 已禁用，跳过加载")
                    continue
                
                try:
                    # 动态导入数据源类
                    module_info = self.source_types.get(source_type)
                    if not module_info:
                        logger.warning(f"不支持的数据源类型: {source_type}")
                        continue
                        
                    module_name = f"{module_info['module_prefix']}{source_name}"
                    module_path = f"..{module_info['base_dir']}.{module_name}"
                    
                    logger.info(f"尝试导入模块: {module_path}")
                    module = importlib.import_module(module_path, package=__name__)
                    
                    # 查找数据源类
                    source_class = None
                    for name, cls in inspect.getmembers(module, inspect.isclass):
                        if hasattr(cls, 'fetch_ohlcv') or hasattr(cls, 'fetch_trades'):
                            source_class = cls
                            break
                    
                    if not source_class:
                        raise ImportError(f"在模块 {module_path} 中未找到有效的数据源类")
                    
                    # 创建数据源实例
                    instance = source_class(config=source_config)
                    source_id = f"{source_type}:{source_name}"
                    self.sources[source_id] = instance
                    
                    # 初始化统计信息
                    self.source_stats[source_id] = {
                        'total_calls': 0,
                        'successful_calls': 0,
                        'failed_calls': 0,
                        'total_time': 0,
                        'last_success_time': None,
                        'last_fail_time': None,
                        'error_count': 0,
                        'consecutive_errors': 0
                    }
                    
                    # 将数据源配置持久化到数据库
                    self._persist_source_config(source_id, source_type, source_name, source_config)
                    
                    logger.info(f"成功加载数据源: {source_id}")
                    
                except Exception as e:
                    logger.error(f"加载数据源 {source_name} ({source_type}) 失败: {str(e)}")
    
    def _setup_priorities(self):
        """
        设置数据源优先级
        """
        # 默认优先级配置
        default_priorities = {
            'ohlcv': ['exchange:*', 'aggregator:*', 'web:*'],
            'trades': ['exchange:*', 'aggregator:*', 'web:*'],
            'markets': ['exchange:*', 'aggregator:*', 'web:*']
        }
        
        # 从配置中获取优先级设置
        priority_config = self.config.get('priorities', default_priorities)
        
        # 解析优先级模式到具体数据源ID列表
        for data_type, patterns in priority_config.items():
            self.source_priorities[data_type] = []
            
            for pattern in patterns:
                source_type, source_name = pattern.split(':', 1)
                
                if source_name == '*':
                    # 匹配所有该类型的数据源
                    for source_id in self.sources.keys():
                        if source_id.startswith(f"{source_type}:"):
                            self.source_priorities[data_type].append(source_id)
                else:
                    # 匹配特定数据源
                    source_id = f"{source_type}:{source_name}"
                    if source_id in self.sources:
                        self.source_priorities[data_type].append(source_id)
            
        logger.debug(f"数据源优先级设置完成: {self.source_priorities}")
    
    def _initialize_health_check(self):
        """
        初始化数据源健康检查
        """
        # 首先为所有数据源初始化默认健康状态
        for source_id in self.sources.keys():
            self.source_health[source_id] = {
                'status': 'unknown',  # unknown, healthy, degraded, unhealthy
                'last_check': None,
                'response_time': None,
                'error_rate': 0.0,
                'available_since': None
            }
        
        # 加载持久化的健康状态
        self._load_persistent_health_status()
        # 加载持久化的统计信息
        self._load_persistent_stats()
        
        # 异步执行初始健康检查
        self.check_all_sources_health()
    
    def _load_persistent_health_status(self):
        """
        从数据库加载数据源健康状态
        """
        try:
            for source_id in self.sources.keys():
                health_data = self.storage_manager.get_source_health(source_id)
                if health_data:
                    self.source_health[source_id] = health_data
                    logger.debug(f"加载数据源健康状态: {source_id} - {health_data.get('status')}")
        except Exception as e:
            logger.error(f"加载数据源健康状态失败: {str(e)}")
    
    def _load_persistent_stats(self):
        """
        从数据库加载数据源统计信息
        """
        try:
            for source_id in self.sources.keys():
                stats_data = self.storage_manager.get_source_stats(source_id)
                if stats_data:
                    # 合并统计信息
                    for key, value in stats_data.items():
                        if key != 'source_id' and key != 'updated_at':
                            if source_id not in self.source_stats:
                                self.source_stats[source_id] = {}
                            self.source_stats[source_id][key] = value
                    logger.debug(f"加载数据源统计信息: {source_id}")
        except Exception as e:
            logger.error(f"加载数据源统计信息失败: {str(e)}")
    
    def update_source_health(self, source_id: str, health_data: Dict[str, Any]):
        """
        更新数据源健康状态并持久化
        
        Args:
            source_id: 数据源ID
            health_data: 健康状态数据
        """
        # 更新内存中的健康状态
        self.source_health[source_id] = health_data
        
        # 持久化到数据库
        try:
            self.storage_manager.save_source_health(
                source_id=source_id,
                status=health_data.get('status', 'unknown'),
                last_check=health_data.get('last_check'),
                response_time=health_data.get('response_time'),
                error_rate=health_data.get('error_rate', 0),
                available_since=health_data.get('available_since')
            )
        except Exception as e:
            logger.error(f"持久化数据源健康状态失败: {str(e)}")
    
    def update_source_stats(self, source_id: str, stats_update: Dict[str, Any]):
        """
        更新数据源统计信息并持久化
        
        Args:
            source_id: 数据源ID
            stats_update: 统计信息更新
        """
        # 初始化统计信息（如果不存在）
        if source_id not in self.source_stats:
            self.source_stats[source_id] = {
                'total_calls': 0,
                'successful_calls': 0,
                'failed_calls': 0,
                'total_time': 0,
                'last_success_time': None,
                'last_fail_time': None,
                'error_count': 0,
                'consecutive_errors': 0
            }
        
        # 更新内存中的统计信息
        for key, value in stats_update.items():
            if key in self.source_stats[source_id]:
                # 处理不同类型的更新
                if key == 'total_calls' or key == 'successful_calls' or key == 'failed_calls' or key == 'error_count' or key == 'consecutive_errors':
                    self.source_stats[source_id][key] += value
                elif key == 'total_time':
                    self.source_stats[source_id][key] += value
                else:
                    self.source_stats[source_id][key] = value
        
        # 持久化到数据库
        try:
            stats = self.source_stats[source_id]
            self.storage_manager.save_source_stats(
                source_id=source_id,
                total_calls=stats.get('total_calls', 0),
                successful_calls=stats.get('successful_calls', 0),
                failed_calls=stats.get('failed_calls', 0),
                total_time=stats.get('total_time', 0),
                last_success_time=stats.get('last_success_time'),
                last_fail_time=stats.get('last_fail_time'),
                error_count=stats.get('error_count', 0),
                consecutive_errors=stats.get('consecutive_errors', 0)
            )
        except Exception as e:
            logger.error(f"持久化数据源统计信息失败: {str(e)}")
    
    def check_all_sources_health(self):
        """
        检查所有数据源的健康状态
        """
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {executor.submit(self.check_source_health, source_id): source_id 
                      for source_id in self.sources.keys()}
            
            for future in as_completed(futures):
                source_id = futures[future]
                try:
                    future.result()
                except Exception as e:
                    logger.error(f"检查数据源 {source_id} 健康状态时出错: {str(e)}")
    
    def check_source_health(self, source_id: str) -> Dict[str, Any]:
        """
        检查单个数据源的健康状态
        
        Args:
            source_id: 数据源ID
            
        Returns:
            健康状态信息
        """
        if source_id not in self.sources:
            raise ValueError(f"数据源 {source_id} 不存在")
        
        source = self.sources[source_id]
        start_time = time.time()
        status = 'unknown'
        
        try:
            # 尝试获取一个简单的市场列表来测试健康状态
            if hasattr(source, 'load_markets'):
                source.load_markets()
                response_time = time.time() - start_time
                status = 'healthy'
            elif hasattr(source, 'fetch_markets'):
                markets = source.fetch_markets()
                if markets and isinstance(markets, list):
                    response_time = time.time() - start_time
                    status = 'healthy'
                else:
                    response_time = time.time() - start_time
                    status = 'degraded'
            else:
                # 尝试简单的ohlcv请求测试
                if hasattr(source, 'fetch_ohlcv'):
                    source.fetch_ohlcv('BTC/USDT', '1h', limit=1)
                    response_time = time.time() - start_time
                    status = 'healthy'
                else:
                    response_time = time.time() - start_time
                    status = 'unknown'
            
        except Exception as e:
            response_time = time.time() - start_time
            status = 'unhealthy'
            logger.warning(f"数据源 {source_id} 健康检查失败: {str(e)}")
        
        # 更新健康状态
        stats = self.source_stats.get(source_id, {})
        error_rate = stats.get('failed_calls', 0) / max(1, stats.get('total_calls', 1))
        
        self.source_health[source_id] = {
            'status': status,
            'last_check': time.time(),
            'response_time': response_time,
            'error_rate': error_rate,
            'available_since': time.time() if status == 'healthy' else self.source_health[source_id].get('available_since')
        }
        
        return self.source_health[source_id]
    
    def get_healthy_sources(self, data_type: str = None) -> List[str]:
        """
        获取所有健康的数据源
        
        Args:
            data_type: 数据类型 (ohlcv, trades, markets)
            
        Returns:
            健康数据源ID列表
        """
        healthy_sources = []
        
        # 获取指定数据类型的优先级列表
        if data_type and data_type in self.source_priorities:
            sources_to_check = self.source_priorities[data_type]
        else:
            sources_to_check = list(self.sources.keys())
        
        for source_id in sources_to_check:
            health = self.source_health.get(source_id, {})
            if health.get('status') in ['healthy', 'degraded']:
                # 如果是degraded状态，检查错误率是否在可接受范围内
                if health.get('status') == 'degraded' and health.get('error_rate', 0) > 0.5:
                    continue
                healthy_sources.append(source_id)
        
        return healthy_sources
    
    def fetch_data_with_fallback(self, data_type: str, symbol: str, timeframe: str = None,
                                since: Optional[int] = None, limit: Optional[int] = None,
                                **kwargs) -> Tuple[Any, str]:
        """
        使用自动回退机制获取数据
        
        Args:
            data_type: 数据类型 (ohlcv, trades, markets)
            symbol: 交易对
            timeframe: 时间周期
            since: 开始时间戳
            limit: 数据量限制
            **kwargs: 其他参数
            
        Returns:
            (数据, 使用的数据源ID)
        """
        # 获取健康且符合数据类型的数据源，按优先级排序
        healthy_sources = self.get_healthy_sources(data_type)
        if not healthy_sources:
            # 尝试所有数据源，包括不健康的
            logger.warning(f"没有健康的数据源，尝试所有可用数据源")
            if data_type in self.source_priorities:
                healthy_sources = self.source_priorities[data_type]
            else:
                healthy_sources = list(self.sources.keys())
        
        last_error = None
        
        for source_id in healthy_sources:
            start_time = time.time()
            self.source_stats[source_id]['total_calls'] += 1
            
            try:
                source = self.sources[source_id]
                data = None
                
                # 根据数据类型调用相应的方法
                if data_type == 'ohlcv' and hasattr(source, 'fetch_ohlcv'):
                    data = source.fetch_ohlcv(symbol, timeframe, since=since, limit=limit, **kwargs)
                elif data_type == 'trades' and hasattr(source, 'fetch_trades'):
                    data = source.fetch_trades(symbol, since=since, limit=limit, **kwargs)
                elif data_type == 'markets' and hasattr(source, 'fetch_markets'):
                    data = source.fetch_markets(**kwargs)
                else:
                    logger.warning(f"数据源 {source_id} 不支持 {data_type} 类型数据")
                    continue
                
                if data is not None:
                    # 更新统计信息
                    elapsed_time = time.time() - start_time
                    self.source_stats[source_id]['successful_calls'] += 1
                    self.source_stats[source_id]['total_time'] += elapsed_time
                    self.source_stats[source_id]['last_success_time'] = time.time()
                    self.source_stats[source_id]['consecutive_errors'] = 0
                    
                    logger.info(f"从数据源 {source_id} 成功获取 {data_type} 数据: {symbol}, 耗时: {elapsed_time:.2f}s")
                    
                    # 如果之前是不健康状态，更新为健康
                    if self.source_health[source_id].get('status') == 'unhealthy':
                        self.check_source_health(source_id)
                    
                    return data, source_id
                    
            except Exception as e:
                elapsed_time = time.time() - start_time
                self.source_stats[source_id]['failed_calls'] += 1
                self.source_stats[source_id]['last_fail_time'] = time.time()
                self.source_stats[source_id]['consecutive_errors'] += 1
                
                # 如果连续错误超过阈值，标记为不健康
                if self.source_stats[source_id]['consecutive_errors'] >= 3:
                    self.source_health[source_id]['status'] = 'unhealthy'
                    logger.warning(f"数据源 {source_id} 连续 {self.source_stats[source_id]['consecutive_errors']} 次失败，标记为不健康")
                
                last_error = e
                logger.warning(f"从数据源 {source_id} 获取数据失败: {str(e)}, 尝试下一个数据源")
        
        # 所有数据源都失败
        error_msg = f"无法从任何数据源获取 {data_type} 数据: {symbol}"
        if last_error:
            error_msg += f", 最后错误: {str(last_error)}"
        
        logger.error(error_msg)
        raise DataFetchError(error_msg)
    
    def fetch_ohlcv(self, symbol: str, timeframe: str, since: Optional[int] = None,
                   limit: Optional[int] = None, **kwargs) -> Tuple[List, str]:
        """
        获取OHLCV数据
        
        Args:
            symbol: 交易对
            timeframe: 时间周期
            since: 开始时间戳
            limit: 数据量限制
            **kwargs: 其他参数
            
        Returns:
            (OHLCV数据列表, 使用的数据源ID)
        """
        return self.fetch_data_with_fallback('ohlcv', symbol, timeframe, since, limit, **kwargs)
    
    def fetch_trades(self, symbol: str, since: Optional[int] = None,
                    limit: Optional[int] = None, **kwargs) -> Tuple[List, str]:
        """
        获取交易历史数据
        
        Args:
            symbol: 交易对
            since: 开始时间戳
            limit: 数据量限制
            **kwargs: 其他参数
            
        Returns:
            (交易数据列表, 使用的数据源ID)
        """
        return self.fetch_data_with_fallback('trades', symbol, None, since, limit, **kwargs)
    
    def fetch_markets(self, **kwargs) -> Tuple[List, str]:
        """
        获取市场列表
        
        Args:
            **kwargs: 其他参数
            
        Returns:
            (市场列表, 使用的数据源ID)
        """
        return self.fetch_data_with_fallback('markets', None, None, None, None, **kwargs)
    
    def get_source_info(self, source_id: Optional[str] = None) -> Dict[str, Any]:
        """
        获取数据源信息
        
        Args:
            source_id: 数据源ID，为None时获取所有数据源信息
            
        Returns:
            数据源信息字典
        """
        if source_id:
            if source_id not in self.sources:
                raise ValueError(f"数据源 {source_id} 不存在")
            
            return {
                'id': source_id,
                'type': source_id.split(':', 1)[0],
                'name': source_id.split(':', 1)[1],
                'config': self._get_source_config(source_id),
                'health': self.source_health.get(source_id, {}),
                'stats': self.source_stats.get(source_id, {})
            }
        else:
            # 获取所有数据源信息
            all_sources = {}
            for sid in self.sources.keys():
                all_sources[sid] = self.get_source_info(sid)
            return all_sources
    
    def _get_source_config(self, source_id: str) -> Dict[str, Any]:
        """
        获取数据源配置
        
        Args:
            source_id: 数据源ID
            
        Returns:
            配置字典
        """
        source_type, source_name = source_id.split(':', 1)
        if source_type in self.config:
            return self.config[source_type].get(source_name, {})
        return {}
    
    def update_source_config(self, source_id: str, config: Dict[str, Any]) -> bool:
        """
        更新数据源配置
        
        Args:
            source_id: 数据源ID
            config: 新的配置
            
        Returns:
            是否更新成功
        """
        if source_id not in self.sources:
            raise ValueError(f"数据源 {source_id} 不存在")
        
        try:
            source_type, source_name = source_id.split(':', 1)
            
            # 更新内存中的配置
            if source_type not in self.config:
                self.config[source_type] = {}
            
            # 合并配置
            existing_config = self.config[source_type].get(source_name, {})
            existing_config.update(config)
            self.config[source_type][source_name] = existing_config
            
            # 更新数据源实例配置
            source = self.sources[source_id]
            if hasattr(source, 'update_config'):
                source.update_config(existing_config)
            
            # 持久化到数据库
            self._persist_source_config(source_id, source_type, source_name, existing_config)
            
            logger.info(f"更新数据源 {source_id} 配置成功")
            return True
            
        except Exception as e:
            logger.error(f"更新数据源 {source_id} 配置失败: {str(e)}")
            return False
    
    def reload_source(self, source_id: str) -> bool:
        """
        重新加载数据源
        
        Args:
            source_id: 数据源ID
            
        Returns:
            是否重新加载成功
        """
        if source_id not in self.sources:
            raise ValueError(f"数据源 {source_id} 不存在")
        
        try:
            # 保存配置
            config = self._get_source_config(source_id)
            
            # 删除旧实例
            del self.sources[source_id]
            
            # 重新加载
            source_type, source_name = source_id.split(':', 1)
            type_config = self.source_types.get(source_type, {})
            
            # 动态导入数据源模块
            module_path = f"src.{type_config.get('base_dir', 'exchanges')}.{type_config.get('module_prefix', '')}{source_name.lower()}"
            module = importlib.import_module(module_path)
            
            # 查找数据源类
            source_class = None
            for name, cls in inspect.getmembers(module, inspect.isclass):
                if hasattr(cls, 'fetch_ohlcv') or hasattr(cls, 'fetch_trades'):
                    source_class = cls
                    break
            
            if not source_class:
                raise ImportError(f"在模块 {module_path} 中未找到有效的数据源类")
            
            # 创建新实例
            instance = source_class(config=config)
            self.sources[source_id] = instance
            
            # 重置统计信息
            self.source_stats[source_id] = {
                'total_calls': 0,
                'successful_calls': 0,
                'failed_calls': 0,
                'total_time': 0,
                'last_success_time': None,
                'last_fail_time': None,
                'error_count': 0,
                'consecutive_errors': 0
            }
            
            # 重新检查健康状态
            self.check_source_health(source_id)
            
            logger.info(f"重新加载数据源 {source_id} 成功")
            return True
            
        except Exception as e:
            logger.error(f"重新加载数据源 {source_id} 失败: {str(e)}")
            return False
    
    def get_system_stats(self) -> Dict[str, Any]:
        """
        获取系统统计信息
        
        Returns:
            统计信息字典
        """
        total_calls = sum(stats.get('total_calls', 0) for stats in self.source_stats.values())
        successful_calls = sum(stats.get('successful_calls', 0) for stats in self.source_stats.values())
        failed_calls = sum(stats.get('failed_calls', 0) for stats in self.source_stats.values())
        
        healthy_count = sum(1 for health in self.source_health.values() 
                          if health.get('status') == 'healthy')
        degraded_count = sum(1 for health in self.source_health.values() 
                            if health.get('status') == 'degraded')
        unhealthy_count = sum(1 for health in self.source_health.values() 
                             if health.get('status') == 'unhealthy')
        
        return {
            'total_sources': len(self.sources),
            'healthy_sources': healthy_count,
            'degraded_sources': degraded_count,
            'unhealthy_sources': unhealthy_count,
            'total_calls': total_calls,
            'successful_calls': successful_calls,
            'failed_calls': failed_calls,
            'success_rate': successful_calls / max(1, total_calls),
            'last_health_check': max(health.get('last_check', 0) for health in self.source_health.values())
        }


# 全局数据源管理器实例
global_source_manager: Optional[SourceManager] = None


def get_source_manager() -> SourceManager:
    """
    获取全局数据源管理器实例
    
    Returns:
        数据源管理器实例
    """
    global global_source_manager
    if global_source_manager is None:
        global_source_manager = SourceManager()
    return global_source_manager


def initialize_source_manager(config: Optional[Dict] = None):
    """
    初始化全局数据源管理器
    
    Args:
        config: 数据源配置字典
    """
    global global_source_manager
    global_source_manager = SourceManager(config=config)
    return global_source_manager