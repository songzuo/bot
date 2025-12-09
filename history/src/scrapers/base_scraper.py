import logging
import time
import datetime
from typing import Dict, List, Optional, Any
from abc import ABC, abstractmethod
import random

from ..utils.exceptions import DataSourceError, RateLimitError

logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    """
    网页抓取数据源抽象基类
    
    提供网页抓取数据源的统一接口和基础功能
    """
    
    # 数据源类型常量
    TYPE = "scraper"
    
    # 基础配置
    DEFAULT_CONFIG = {
        'timeout': 30,         # 请求超时时间（秒）
        'max_retries': 3,      # 最大重试次数
        'retry_delay': 1.0,    # 重试延迟（秒）
        'rate_limit_delay': 2.0,  # 速率限制延迟（秒）
        'user_agents': [       # 用户代理列表，用于轮换避免被屏蔽
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/109.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/109.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36',
        ],
        'proxy_enabled': False,  # 是否启用代理
        'proxies': [],          # 代理列表
        'headers': {},          # 自定义HTTP头
    }
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化网页抓取器
        
        Args:
            config: 配置字典
        """
        # 合并配置
        self.config = self.DEFAULT_CONFIG.copy()
        if config:
            self.config.update(config)
        
        # 记录请求统计
        self.request_count = 0
        self.last_request_time = 0
        
        # 初始化代理和用户代理轮换器
        self.proxy_index = 0
        self.user_agent_index = 0
        
        # 记录失败的URL
        self.failed_urls = set()
        
        # 健康状态
        self.health_status = {
            'status': 'unknown',
            'last_check': 0,
            'error_count': 0,
            'success_count': 0,
        }
        
        logger.info(f"初始化 {self.__class__.__name__} 网页抓取器完成")
    
    @abstractmethod
    def fetch_ohlcv(self, symbol: str, timeframe: str, since: Optional[int] = None,
                   limit: Optional[int] = None, **kwargs) -> List[List]:
        """
        获取OHLCV数据
        
        Args:
            symbol: 交易对
            timeframe: 时间周期
            since: 开始时间戳（毫秒）
            limit: 数据量限制
            **kwargs: 其他参数
            
        Returns:
            OHLCV数据列表 [[timestamp, open, high, low, close, volume], ...]
        """
        pass
    
    @abstractmethod
    def fetch_trades(self, symbol: str, since: Optional[int] = None,
                    limit: Optional[int] = None, **kwargs) -> List[Dict[str, Any]]:
        """
        获取交易历史数据
        
        Args:
            symbol: 交易对
            since: 开始时间戳（毫秒）
            limit: 数据量限制
            **kwargs: 其他参数
            
        Returns:
            交易数据列表
        """
        pass
    
    @abstractmethod
    def fetch_markets(self) -> List[Dict[str, Any]]:
        """
        获取所有可用交易对
        
        Returns:
            交易对信息列表
        """
        pass
    
    def _prepare_request_headers(self) -> Dict[str, str]:
        """
        准备请求头，包括轮换用户代理
        
        Returns:
            请求头字典
        """
        headers = self.config['headers'].copy()
        
        # 轮换用户代理
        user_agents = self.config['user_agents']
        headers['User-Agent'] = user_agents[self.user_agent_index]
        
        # 更新用户代理索引
        self.user_agent_index = (self.user_agent_index + 1) % len(user_agents)
        
        # 添加其他标准头
        headers.setdefault('Accept', 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8')
        headers.setdefault('Accept-Language', 'en-US,en;q=0.5')
        headers.setdefault('Accept-Encoding', 'gzip, deflate, br')
        headers.setdefault('Connection', 'keep-alive')
        headers.setdefault('Upgrade-Insecure-Requests', '1')
        
        return headers
    
    def _get_next_proxy(self) -> Optional[str]:
        """
        获取下一个代理（如果启用）
        
        Returns:
            代理URL或None
        """
        if not self.config['proxy_enabled'] or not self.config['proxies']:
            return None
        
        proxy = self.config['proxies'][self.proxy_index]
        self.proxy_index = (self.proxy_index + 1) % len(self.config['proxies'])
        return proxy
    
    def _rate_limit_handler(self):
        """
        处理速率限制，确保请求之间有适当的延迟
        """
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        
        # 计算需要等待的时间
        required_delay = self.config['rate_limit_delay']
        if time_since_last_request < required_delay:
            sleep_time = required_delay - time_since_last_request
            # 添加一些随机变化以更自然
            sleep_time += random.uniform(0.1, 0.5)
            logger.debug(f"应用速率限制，等待 {sleep_time:.2f} 秒")
            time.sleep(sleep_time)
        
        # 更新最后请求时间
        self.last_request_time = time.time()
        self.request_count += 1
    
    def _request_with_retry(self, url: str, method: str = 'GET', **kwargs) -> Any:
        """
        带重试机制的请求方法
        
        Args:
            url: 请求URL
            method: 请求方法
            **kwargs: 其他请求参数
            
        Returns:
            请求响应
            
        Raises:
            DataSourceError: 数据源错误
        """
        if url in self.failed_urls and len(self.failed_urls) > 0:
            # 如果URL在失败列表中，先检查是否应该重试
            retry_time = self._should_retry_failed_url(url)
            if retry_time < time.time():
                self.failed_urls.remove(url)
            else:
                raise DataSourceError(f"URL {url} 暂时不可用，稍后再试")
        
        retry_count = 0
        last_error = None
        
        while retry_count <= self.config['max_retries']:
            try:
                # 应用速率限制
                self._rate_limit_handler()
                
                # 准备请求头
                kwargs.setdefault('headers', {})
                kwargs['headers'].update(self._prepare_request_headers())
                
                # 设置超时
                kwargs.setdefault('timeout', self.config['timeout'])
                
                # 添加代理
                proxy = self._get_next_proxy()
                if proxy:
                    kwargs['proxies'] = {
                        'http': proxy,
                        'https': proxy,
                    }
                
                # 执行请求
                response = self._make_request(url, method, **kwargs)
                
                # 更新健康状态
                self._update_health_status(True)
                
                return response
                
            except Exception as e:
                retry_count += 1
                last_error = e
                
                # 更新健康状态
                self._update_health_status(False)
                
                # 检查是否是速率限制错误
                if isinstance(e, RateLimitError):
                    logger.warning(f"速率限制错误，等待 {self.config['retry_delay'] * (2 ** retry_count)} 秒后重试")
                    time.sleep(self.config['retry_delay'] * (2 ** retry_count))
                else:
                    logger.warning(f"请求失败 {retry_count}/{self.config['max_retries']}: {str(e)}")
                    
                    # 指数退避
                    if retry_count < self.config['max_retries']:
                        delay = self.config['retry_delay'] * (2 ** retry_count)
                        # 添加随机抖动
                        delay += random.uniform(0.1, 1.0)
                        logger.info(f"{delay:.2f} 秒后重试")
                        time.sleep(delay)
        
        # 所有重试都失败，将URL添加到失败列表
        self.failed_urls.add(url)
        logger.error(f"请求 {url} 失败，已将URL添加到失败列表")
        
        # 转换为适当的错误类型
        if isinstance(last_error, RateLimitError):
            raise last_error
        else:
            raise DataSourceError(f"所有重试均失败: {str(last_error)}")
    
    def _make_request(self, url: str, method: str = 'GET', **kwargs) -> Any:
        """
        实际执行HTTP请求的方法（由子类实现）
        
        Args:
            url: 请求URL
            method: 请求方法
            **kwargs: 其他请求参数
            
        Returns:
            请求响应
        """
        # 子类必须实现此方法
        raise NotImplementedError("子类必须实现 _make_request 方法")
    
    def _update_health_status(self, success: bool):
        """
        更新健康状态
        
        Args:
            success: 请求是否成功
        """
        if success:
            self.health_status['success_count'] += 1
            self.health_status['error_count'] = 0  # 重置错误计数
        else:
            self.health_status['error_count'] += 1
        
        self.health_status['last_check'] = time.time()
        
        # 根据错误率更新状态
        total = self.health_status['success_count'] + self.health_status['error_count']
        if total > 0:
            error_rate = self.health_status['error_count'] / total
            if error_rate < 0.1:
                self.health_status['status'] = 'healthy'
            elif error_rate < 0.3:
                self.health_status['status'] = 'degraded'
            else:
                self.health_status['status'] = 'unhealthy'
    
    def _should_retry_failed_url(self, url: str) -> float:
        """
        计算失败URL的重试时间
        
        Args:
            url: 失败的URL
            
        Returns:
            可以重试的时间戳
        """
        # 简单策略：失败的URL在5分钟后可重试
        return time.time() + 300
    
    def _parse_timestamp(self, timestamp_str: str, format_str: str) -> int:
        """
        解析时间戳字符串
        
        Args:
            timestamp_str: 时间戳字符串
            format_str: 时间格式字符串
            
        Returns:
            毫秒级时间戳
        """
        try:
            dt = datetime.datetime.strptime(timestamp_str, format_str)
            return int(dt.timestamp() * 1000)
        except ValueError as e:
            logger.error(f"解析时间戳失败 {timestamp_str}: {str(e)}")
            raise DataSourceError(f"解析时间戳失败: {str(e)}")
    
    def check_health(self) -> Dict[str, Any]:
        """
        检查数据源健康状态
        
        Returns:
            健康状态信息
        """
        # 更新最后检查时间
        self.health_status['last_check'] = time.time()
        
        # 执行健康检查
        try:
            # 尝试获取一个简单的市场数据作为健康检查
            markets = self.fetch_markets()
            if markets and len(markets) > 0:
                self.health_status['status'] = 'healthy'
                self.health_status['last_success'] = time.time()
        except Exception as e:
            logger.error(f"健康检查失败: {str(e)}")
            self.health_status['status'] = 'unhealthy'
            self.health_status['last_error'] = str(e)
        
        # 添加一些额外信息
        status_copy = self.health_status.copy()
        status_copy['request_count'] = self.request_count
        status_copy['failed_url_count'] = len(self.failed_urls)
        
        return status_copy
    
    def get_metadata(self) -> Dict[str, Any]:
        """
        获取数据源元数据
        
        Returns:
            元数据字典
        """
        return {
            'type': self.TYPE,
            'name': self.__class__.__name__,
            'config': {
                'timeout': self.config['timeout'],
                'max_retries': self.config['max_retries'],
                'rate_limit_delay': self.config['rate_limit_delay'],
                'proxy_enabled': self.config['proxy_enabled'],
            },
            'stats': {
                'request_count': self.request_count,
                'failed_url_count': len(self.failed_urls),
                'health_status': self.health_status['status'],
            },
        }
    
    @classmethod
    def create(cls, config: Dict[str, Any] = None) -> 'BaseScraper':
        """
        工厂方法，创建实例
        
        Args:
            config: 配置字典
            
        Returns:
            BaseScraper实例
        """
        return cls(config)
    
    def close(self):
        """
        清理资源
        """
        logger.info(f"关闭 {self.__class__.__name__} 网页抓取器")
        # 子类可以覆盖此方法以清理特定资源
        self.failed_urls.clear()
        

# 工厂函数，用于动态创建网页抓取器
_scraper_registry = {}


def register_scraper(name: str):
    """
    注册网页抓取器类
    
    Args:
        name: 抓取器名称
        
    Returns:
        注册装饰器
    """
    def decorator(cls):
        if not issubclass(cls, BaseScraper):
            raise TypeError(f"{cls.__name__} 必须是 BaseScraper 的子类")
        _scraper_registry[name] = cls
        logger.info(f"注册网页抓取器: {name} = {cls.__name__}")
        return cls
    return decorator


def get_scraper(name: str, config: Dict[str, Any] = None) -> BaseScraper:
    """
    获取网页抓取器实例
    
    Args:
        name: 抓取器名称
        config: 配置字典
        
    Returns:
        BaseScraper实例
        
    Raises:
        ValueError: 抓取器未找到
    """
    if name not in _scraper_registry:
        raise ValueError(f"未知的网页抓取器: {name}")
    
    return _scraper_registry[name](config)


def list_scrapers() -> List[str]:
    """
    列出所有可用的网页抓取器
    
    Returns:
        抓取器名称列表
    """
    return list(_scraper_registry.keys())