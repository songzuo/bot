import logging
import time
from typing import Dict, List, Optional, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

from ..utils.exceptions import DataSourceError, ValidationError
from ..exchanges.base_exchange import BaseExchange
from ..aggregators.base_aggregator import BaseAggregator
from ..scrapers.base_scraper import BaseScraper
from ..core.config_manager import ConfigManager

logger = logging.getLogger(__name__)


class SourceValidator:
    """
    数据源验证器
    
    负责验证各种数据源的配置和可用性，确保数据源能够正常工作
    """
    
    # 数据源类型映射
    SOURCE_TYPES = {
        'exchange': BaseExchange,
        'aggregator': BaseAggregator,
        'scraper': BaseScraper,
    }
    
    # 验证超时时间（秒）
    DEFAULT_TIMEOUT = 30
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化数据源验证器
        
        Args:
            config: 验证器配置
        """
        self.config = config or {}
        self.timeout = self.config.get('timeout', self.DEFAULT_TIMEOUT)
        self.max_workers = self.config.get('max_workers', 5)
        self.test_symbol = self.config.get('test_symbol', 'BTC/USDT')
        self.test_timeframe = self.config.get('test_timeframe', '1d')
        
        # 线程锁
        self._lock = threading.Lock()
        
        logger.info("数据源验证器初始化完成")
    
    def validate_source(self, source_type: str, source_name: str, 
                        config: Dict[str, Any], test_data_fetch: bool = True) -
                        Dict[str, Any]:
        """
        验证单个数据源
        
        Args:
            source_type: 数据源类型 (exchange, aggregator, scraper)
            source_name: 数据源名称
            config: 数据源配置
            test_data_fetch: 是否测试数据获取功能
            
        Returns:
            验证结果
            
        Raises:
            ValidationError: 验证失败
        """
        result = {
            'source_type': source_type,
            'source_name': source_name,
            'valid': False,
            'error': None,
            'latency': None,
            'features': {},
            'details': {},
        }
        
        try:
            # 验证数据源类型
            if source_type not in self.SOURCE_TYPES:
                raise ValidationError(f"未知的数据源类型: {source_type}")
            
            logger.info(f"验证数据源: {source_type}.{source_name}")
            
            # 创建数据源实例
            start_time = time.time()
            source = self._create_source_instance(source_type, source_name, config)
            result['latency'] = time.time() - start_time
            
            # 获取数据源元数据
            result['features'] = self._get_source_features(source)
            
            # 测试数据获取（如果启用）
            if test_data_fetch:
                test_result = self._test_data_fetch(source, source_type, source_name)
                result['details'].update(test_result)
            
            # 检查健康状态
            health_status = self._check_health(source)
            result['details']['health_status'] = health_status
            
            # 设置验证结果
            result['valid'] = True
            result['error'] = None
            
            logger.info(f"数据源 {source_type}.{source_name} 验证成功")
            
        except Exception as e:
            error_msg = str(e)
            result['valid'] = False
            result['error'] = error_msg
            logger.error(f"数据源 {source_type}.{source_name} 验证失败: {error_msg}")
            
        return result
    
    def _create_source_instance(self, source_type: str, source_name: str,
                               config: Dict[str, Any]) -> Any:
        """
        创建数据源实例
        
        Args:
            source_type: 数据源类型
            source_name: 数据源名称
            config: 配置
            
        Returns:
            数据源实例
        """
        base_class = self.SOURCE_TYPES[source_type]
        
        # 尝试使用工厂方法创建实例
        try:
            # 对于交易所，使用get_exchange函数
            if source_type == 'exchange':
                from ..exchanges.factory import get_exchange
                return get_exchange(source_name, config)
            # 对于聚合平台
            elif source_type == 'aggregator':
                from ..aggregators.base_aggregator import get_aggregator
                return get_aggregator(source_name, config)
            # 对于网页抓取器
            elif source_type == 'scraper':
                from ..scrapers.base_scraper import get_scraper
                return get_scraper(source_name, config)
        except ImportError:
            logger.warning(f"无法导入 {source_type} 工厂函数，尝试直接实例化")
        
        # 直接实例化（备用方案）
        try:
            # 动态导入类
            module_name = f"{source_type}s.{source_type}_{source_name.lower()}"
            class_name = source_name
            
            # 特殊处理类名格式
            if source_type == 'exchange':
                # 交易所类名通常是驼峰式
                pass
            elif source_type == 'aggregator':
                # 聚合平台类名格式
                if not class_name.startswith(source_type.capitalize()):
                    class_name = f"{source_type.capitalize()}{source_name}"
            elif source_type == 'scraper':
                # 网页抓取器类名格式
                if not class_name.endswith('Scraper'):
                    class_name = f"{source_name}Scraper"
            
            # 动态导入
            module = __import__(f"..{source_type}s.{source_type}_{source_name.lower()}", 
                               fromlist=[class_name], package=__name__)
            source_class = getattr(module, class_name)
            
            return source_class(config)
            
        except Exception as e:
            raise ValidationError(f"无法创建数据源实例 {source_type}.{source_name}: {str(e)}")
    
    def _get_source_features(self, source: Any) -> Dict[str, bool]:
        """
        获取数据源支持的功能
        
        Args:
            source: 数据源实例
            
        Returns:
            功能支持情况字典
        """
        features = {
            'fetch_ohlcv': False,
            'fetch_trades': False,
            'fetch_markets': False,
            'fetch_tickers': False,
            'fetch_balance': False,
            'fetch_order_book': False,
        }
        
        # 检查方法是否存在
        for feature in features:
            if hasattr(source, feature):
                features[feature] = True
        
        # 添加数据源类型特定信息
        if hasattr(source, 'get_metadata'):
            try:
                metadata = source.get_metadata()
                if isinstance(metadata, dict):
                    features.update(metadata.get('features', {}))
            except Exception as e:
                logger.warning(f"获取数据源元数据失败: {str(e)}")
        
        return features
    
    def _test_data_fetch(self, source: Any, source_type: str, source_name: str) -
                        Dict[str, Any]:
        """
        测试数据获取功能
        
        Args:
            source: 数据源实例
            source_type: 数据源类型
            source_name: 数据源名称
            
        Returns:
            测试结果
        """
        test_results = {
            'market_test': False,
            'ohlcv_test': False,
            'market_count': 0,
            'ohlcv_count': 0,
        }
        
        # 测试获取市场数据
        if hasattr(source, 'fetch_markets'):
            try:
                markets = source.fetch_markets()
                test_results['market_test'] = True
                test_results['market_count'] = len(markets) if markets else 0
                logger.info(f"数据源 {source_type}.{source_name} 市场数据测试成功，获取 {test_results['market_count']} 个交易对")
            except Exception as e:
                logger.warning(f"数据源 {source_type}.{source_name} 市场数据测试失败: {str(e)}")
        
        # 测试获取OHLCV数据
        if hasattr(source, 'fetch_ohlcv'):
            try:
                ohlcv_data = source.fetch_ohlcv(
                    self.test_symbol, 
                    self.test_timeframe,
                    limit=10
                )
                test_results['ohlcv_test'] = True
                test_results['ohlcv_count'] = len(ohlcv_data) if ohlcv_data else 0
                logger.info(f"数据源 {source_type}.{source_name} OHLCV数据测试成功，获取 {test_results['ohlcv_count']} 条数据")
            except Exception as e:
                logger.warning(f"数据源 {source_type}.{source_name} OHLCV数据测试失败: {str(e)}")
        
        return test_results
    
    def _check_health(self, source: Any) -> Dict[str, Any]:
        """
        检查数据源健康状态
        
        Args:
            source: 数据源实例
            
        Returns:
            健康状态
        """
        health_status = {
            'status': 'unknown',
            'timestamp': time.time(),
        }
        
        # 尝试调用check_health方法
        if hasattr(source, 'check_health'):
            try:
                health_result = source.check_health()
                health_status.update(health_result)
            except Exception as e:
                logger.warning(f"检查数据源健康状态失败: {str(e)}")
                health_status['status'] = 'error'
                health_status['error'] = str(e)
        else:
            # 默认健康状态
            health_status['status'] = 'unknown'
        
        return health_status
    
    def validate_all_sources(self, config_manager: ConfigManager, 
                            test_data_fetch: bool = False) -> List[Dict[str, Any]]:
        """
        验证配置管理器中的所有数据源
        
        Args:
            config_manager: 配置管理器实例
            test_data_fetch: 是否测试数据获取功能
            
        Returns:
            所有数据源的验证结果列表
        """
        results = []
        
        # 获取所有数据源配置
        sources_config = self._extract_sources_config(config_manager)
        
        # 使用线程池并行验证
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有验证任务
            future_to_source = {}
            
            for source_type, source_configs in sources_config.items():
                for source_name, config in source_configs.items():
                    future = executor.submit(
                        self.validate_source,
                        source_type,
                        source_name,
                        config,
                        test_data_fetch
                    )
                    future_to_source[future] = (source_type, source_name)
            
            # 收集结果
            for future in as_completed(future_to_source):
                source_type, source_name = future_to_source[future]
                try:
                    result = future.result(timeout=self.timeout)
                    with self._lock:
                        results.append(result)
                except TimeoutError:
                    result = {
                        'source_type': source_type,
                        'source_name': source_name,
                        'valid': False,
                        'error': f"验证超时（{self.timeout}秒）",
                    }
                    with self._lock:
                        results.append(result)
                except Exception as e:
                    result = {
                        'source_type': source_type,
                        'source_name': source_name,
                        'valid': False,
                        'error': f"验证过程发生异常: {str(e)}",
                    }
                    with self._lock:
                        results.append(result)
        
        # 按类型和名称排序
        results.sort(key=lambda x: (x['source_type'], x['source_name']))
        
        # 统计信息
        total = len(results)
        valid = sum(1 for r in results if r['valid'])
        
        logger.info(f"数据源验证完成: 总数 {total}, 有效 {valid}, 无效 {total - valid}")
        
        return results
    
    def _extract_sources_config(self, config_manager: ConfigManager) -> Dict[str, Dict[str, Dict]]:
        """
        从配置管理器中提取所有数据源配置
        
        Args:
            config_manager: 配置管理器实例
            
        Returns:
            数据源配置字典 {source_type: {source_name: config}}
        """
        sources_config = {
            'exchange': {},
            'aggregator': {},
            'scraper': {},
        }
        
        # 提取交易所配置
        exchanges_config = config_manager.get('exchanges', {})
        for exchange_name, config in exchanges_config.items():
            # 确保配置是字典类型
            if isinstance(config, dict):
                sources_config['exchange'][exchange_name] = config
            else:
                sources_config['exchange'][exchange_name] = {}
        
        # 提取聚合平台配置
        aggregators_config = config_manager.get('aggregators', {})
        for aggregator_name, config in aggregators_config.items():
            if isinstance(config, dict):
                sources_config['aggregator'][aggregator_name] = config
            else:
                sources_config['aggregator'][aggregator_name] = {}
        
        # 提取网页抓取器配置
        scrapers_config = config_manager.get('scrapers', {})
        for scraper_name, config in scrapers_config.items():
            if isinstance(config, dict):
                sources_config['scraper'][scraper_name] = config
            else:
                sources_config['scraper'][scraper_name] = {}
        
        return sources_config
    
    def generate_source_report(self, validation_results: List[Dict[str, Any]]) -> str:
        """
        生成数据源验证报告
        
        Args:
            validation_results: 验证结果列表
            
        Returns:
            格式化的报告字符串
        """
        report_lines = []
        report_lines.append("=== 数据源验证报告 ===")
        report_lines.append(f"生成时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append("")
        
        # 统计信息
        total = len(validation_results)
        valid = sum(1 for r in validation_results if r['valid'])
        report_lines.append(f"总数据源数量: {total}")
        report_lines.append(f"有效数据源: {valid}")
        report_lines.append(f"无效数据源: {total - valid}")
        report_lines.append("")
        
        # 按类型分组显示
        for source_type in ['exchange', 'aggregator', 'scraper']:
            type_results = [r for r in validation_results if r['source_type'] == source_type]
            if not type_results:
                continue
            
            report_lines.append(f"\n--- {source_type.upper()} 类型数据源 ({len(type_results)}) ---")
            
            for result in type_results:
                status = "✓ 有效" if result['valid'] else "✗ 无效"
                report_lines.append(f"{result['source_name']}: {status}")
                
                if not result['valid']:
                    error = result.get('error', '未知错误')
                    report_lines.append(f"  错误: {error}")
                else:
                    latency = result.get('latency', 0)
                    report_lines.append(f"  延迟: {latency:.2f}s")
                    
                    # 显示功能支持情况
                    features = result.get('features', {})
                    supported_features = [f for f, supported in features.items() if supported]
                    if supported_features:
                        report_lines.append(f"  支持功能: {', '.join(supported_features)}")
        
        report_lines.append("\n=== 报告结束 ===")
        
        return '\n'.join(report_lines)
    
    def get_source_recommendations(self, validation_results: List[Dict[str, Any]],
                                 symbol: str, timeframe: str) -> List[Dict[str, Any]]:
        """
        获取数据源推荐
        
        Args:
            validation_results: 验证结果列表
            symbol: 交易对
            timeframe: 时间周期
            
        Returns:
            推荐的数据源列表，按优先级排序
        """
        # 筛选有效数据源
        valid_sources = [r for r in validation_results if r['valid']]
        
        # 评分和排序
        scored_sources = []
        
        for source in valid_sources:
            score = 0
            
            # 基础评分：数据源类型权重
            if source['source_type'] == 'exchange':
                score += 100  # 交易所权重最高
            elif source['source_type'] == 'aggregator':
                score += 80   # 聚合平台次之
            elif source['source_type'] == 'scraper':
                score += 60   # 网页抓取最低
            
            # 延迟评分
            latency = source.get('latency', 999)
            score += max(0, 20 - min(int(latency * 10), 20))  # 延迟越低分数越高
            
            # 功能支持评分
            features = source.get('features', {})
            if features.get('fetch_ohlcv', False):
                score += 30
            if features.get('fetch_trades', False):
                score += 20
                
            # 测试数据可用性评分
            details = source.get('details', {})
            if details.get('ohlcv_test', False):
                score += 50
                ohlcv_count = details.get('ohlcv_count', 0)
                score += min(ohlcv_count // 10, 20)  # 数据量评分
            
            scored_sources.append({
                **source,
                'score': score,
            })
        
        # 按分数排序
        scored_sources.sort(key=lambda x: x['score'], reverse=True)
        
        return scored_sources


# 全局验证器实例
_validator_instance = None


def get_source_validator(config: Dict[str, Any] = None) -> SourceValidator:
    """
    获取全局数据源验证器实例
    
    Args:
        config: 验证器配置
        
    Returns:
        SourceValidator实例
    """
    global _validator_instance
    
    if _validator_instance is None:
        _validator_instance = SourceValidator(config)
    
    return _validator_instance


def validate_source(source_type: str, source_name: str, 
                    config: Dict[str, Any], test_data_fetch: bool = True) -
                    Dict[str, Any]:
    """
    便捷函数：验证单个数据源
    
    Args:
        source_type: 数据源类型
        source_name: 数据源名称
        config: 配置
        test_data_fetch: 是否测试数据获取
        
    Returns:
        验证结果
    """
    validator = get_source_validator()
    return validator.validate_source(source_type, source_name, config, test_data_fetch)