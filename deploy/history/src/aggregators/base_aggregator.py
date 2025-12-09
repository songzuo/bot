import logging
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ..utils.logger import setup_logger
from ..utils.exceptions import DataSourceError, RateLimitError

logger = setup_logger(__name__)


class BaseAggregator(ABC):
    """
    聚合平台数据源基类
    
    所有聚合平台数据源都应该继承此类并实现相应的方法
    """
    
    # 聚合平台名称
    NAME = "base_aggregator"
    
    # 支持的时间周期
    SUPPORTED_TIMEFRAMES = [
        '1m', '3m', '5m', '15m', '30m',
        '1h', '2h', '4h', '6h', '8h', '12h',
        '1d', '3d',
        '1w',
        '1M'
    ]
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化聚合平台数据源
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        self.api_key = self.config.get('api_key', '')
        self.api_secret = self.config.get('api_secret', '')
        self.base_url = self.config.get('base_url', '')
        self.timeout = self.config.get('timeout', 30)
        self.max_retries = self.config.get('max_retries', 3)
        self.retry_delay = self.config.get('retry_delay', 1.0)
        self.rate_limit_per_minute = self.config.get('rate_limit_per_minute', 60)
        
        # 请求计数器和时间戳
        self.request_count = 0
        self.last_reset_time = time.time()
        
        # 初始化会话
        self.session = self._create_session()
        
        # 市场缓存
        self.markets = {}
        self.markets_last_updated = 0
        self.markets_ttl = self.config.get('markets_ttl', 3600)  # 默认1小时
        
        logger.info(f"初始化聚合平台数据源: {self.NAME}")
    
    def _create_session(self) -> requests.Session:
        """
        创建请求会话
        
        Returns:
            requests.Session: 配置好的会话对象
        """
        session = requests.Session()
        
        # 设置重试策略
        retry_strategy = Retry(
            total=self.max_retries,
            backoff_factor=self.retry_delay,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # 设置默认超时
        session.timeout = self.timeout
        
        return session
    
    def _check_rate_limit(self):
        """
        检查并应用速率限制
        
        Raises:
            RateLimitError: 当超过速率限制时抛出
        """
        current_time = time.time()
        
        # 每分钟重置计数器
        if current_time - self.last_reset_time > 60:
            self.request_count = 0
            self.last_reset_time = current_time
        
        # 检查是否超过限制
        if self.request_count >= self.rate_limit_per_minute:
            wait_time = 60 - (current_time - self.last_reset_time) + 0.1
            logger.warning(f"速率限制已达到，等待 {wait_time:.2f} 秒")
            time.sleep(wait_time)
            self.request_count = 0
            self.last_reset_time = time.time()
        
        # 增加计数
        self.request_count += 1
    
    def _prepare_request(self, method: str, endpoint: str, 
                        params: Dict = None, data: Dict = None, 
                        headers: Dict = None) -> Dict[str, Any]:
        """
        准备请求参数
        
        Args:
            method: HTTP方法
            endpoint: API端点
            params: URL参数
            data: 请求体数据
            headers: 请求头
            
        Returns:
            准备好的请求参数
        """
        # 检查速率限制
        self._check_rate_limit()
        
        # 构建URL
        url = f"{self.base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        
        # 准备头信息
        if not headers:
            headers = {}
        
        # 添加API密钥（如果需要）
        if self.api_key:
            headers['X-API-KEY'] = self.api_key
            
        return {
            'method': method,
            'url': url,
            'params': params or {},
            'data': data or {},
            'headers': headers
        }
    
    def _send_request(self, **kwargs) -> Dict:
        """
        发送HTTP请求
        
        Args:
            **kwargs: 请求参数
            
        Returns:
            响应数据
            
        Raises:
            DataSourceError: 当请求失败时抛出
        """
        try:
            start_time = time.time()
            response = self.session.request(**kwargs)
            elapsed = time.time() - start_time
            
            logger.debug(f"请求 {kwargs['url']} 耗时: {elapsed:.2f}s, 状态码: {response.status_code}")
            
            # 检查状态码
            if response.status_code == 429:
                raise RateLimitError(f"速率限制: {response.text}")
            elif response.status_code >= 400:
                raise DataSourceError(f"请求失败: HTTP {response.status_code}, {response.text}")
            
            # 解析响应
            try:
                return response.json()
            except ValueError:
                logger.warning(f"无法解析JSON响应: {response.text}")
                return {}
                
        except requests.exceptions.RequestException as e:
            raise DataSourceError(f"网络请求错误: {str(e)}")
    
    def _ensure_markets_loaded(self):
        """
        确保市场数据已加载且未过期
        """
        current_time = time.time()
        if not self.markets or current_time - self.markets_last_updated > self.markets_ttl:
            self.load_markets()
    
    def load_markets(self, reload: bool = False) -> Dict[str, Any]:
        """
        加载市场数据
        
        Args:
            reload: 是否强制重新加载
            
        Returns:
            市场数据字典
        """
        if not reload and self.markets and time.time() - self.markets_last_updated < self.markets_ttl:
            return self.markets
        
        try:
            markets_data = self.fetch_markets()
            
            # 标准化市场数据格式
            standardized_markets = {}
            for market in markets_data:
                symbol = market.get('symbol') or market.get('pair')
                if symbol:
                    standardized_markets[symbol] = market
            
            self.markets = standardized_markets
            self.markets_last_updated = time.time()
            logger.info(f"从 {self.NAME} 加载了 {len(self.markets)} 个市场")
            
            return self.markets
            
        except Exception as e:
            logger.error(f"加载市场数据失败: {str(e)}")
            # 如果有缓存的市场数据，返回缓存
            if self.markets:
                logger.warning("使用缓存的市场数据")
                return self.markets
            raise
    
    def get_market(self, symbol: str) -> Dict[str, Any]:
        """
        获取指定交易对的市场信息
        
        Args:
            symbol: 交易对
            
        Returns:
            市场信息
            
        Raises:
            ValueError: 当交易对不存在时抛出
        """
        self._ensure_markets_loaded()
        
        if symbol not in self.markets:
            # 尝试重新加载市场数据
            self.load_markets(reload=True)
            if symbol not in self.markets:
                raise ValueError(f"交易对 {symbol} 在 {self.NAME} 中不存在")
        
        return self.markets[symbol]
    
    def update_config(self, config: Dict[str, Any]):
        """
        更新配置
        
        Args:
            config: 新的配置
        """
        self.config.update(config)
        
        # 更新API凭证
        if 'api_key' in config:
            self.api_key = config['api_key']
        if 'api_secret' in config:
            self.api_secret = config['api_secret']
        
        # 更新速率限制
        if 'rate_limit_per_minute' in config:
            self.rate_limit_per_minute = config['rate_limit_per_minute']
        
        # 更新超时设置
        if 'timeout' in config:
            self.timeout = config['timeout']
            self.session.timeout = self.timeout
        
        logger.info(f"更新了 {self.NAME} 的配置")
    
    def validate_timeframe(self, timeframe: str) -> bool:
        """
        验证时间周期是否受支持
        
        Args:
            timeframe: 时间周期
            
        Returns:
            是否支持
        """
        return timeframe in self.SUPPORTED_TIMEFRAMES
    
    def convert_symbol_to_internal(self, symbol: str) -> str:
        """
        将标准交易对符号转换为聚合平台内部符号格式
        
        Args:
            symbol: 标准交易对符号 (如 BTC/USDT)
            
        Returns:
            聚合平台内部符号格式
        """
        # 默认实现，子类可以重写
        return symbol
    
    def convert_symbol_from_internal(self, internal_symbol: str) -> str:
        """
        将聚合平台内部符号格式转换为标准交易对符号
        
        Args:
            internal_symbol: 聚合平台内部符号格式
            
        Returns:
            标准交易对符号 (如 BTC/USDT)
        """
        # 默认实现，子类可以重写
        return internal_symbol
    
    def convert_timeframe_to_internal(self, timeframe: str) -> str:
        """
        将标准时间周期转换为聚合平台内部时间周期格式
        
        Args:
            timeframe: 标准时间周期 (如 1h)
            
        Returns:
            聚合平台内部时间周期格式
        """
        # 默认实现，子类可以重写
        return timeframe
    
    def convert_timestamp(self, timestamp: Any) -> int:
        """
        转换时间戳为毫秒时间戳
        
        Args:
            timestamp: 时间戳 (可能是字符串、浮点数或其他格式)
            
        Returns:
            毫秒时间戳
        """
        if isinstance(timestamp, int):
            # 检查是否为秒级时间戳
            if timestamp < 10**12:  # 小于2001年的毫秒时间戳
                return timestamp * 1000
            return timestamp
        elif isinstance(timestamp, float):
            return int(timestamp * 1000)
        elif isinstance(timestamp, str):
            try:
                return int(float(timestamp) * 1000)
            except ValueError:
                raise ValueError(f"无法转换时间戳: {timestamp}")
        
        raise TypeError(f"不支持的时间戳类型: {type(timestamp)}")
    
    def standardize_ohlcv(self, raw_ohlcv: List[Any]) -> List[List]:
        """
        标准化OHLCV数据格式
        
        Args:
            raw_ohlcv: 原始OHLCV数据
            
        Returns:
            标准化的OHLCV数据 [timestamp, open, high, low, close, volume]
        """
        # 默认实现，子类应该重写
        return raw_ohlcv
    
    def standardize_trade(self, raw_trade: Dict[str, Any]) -> Dict[str, Any]:
        """
        标准化交易数据格式
        
        Args:
            raw_trade: 原始交易数据
            
        Returns:
            标准化的交易数据
        """
        # 默认实现，子类应该重写
        standardized = {
            'id': raw_trade.get('id') or raw_trade.get('trade_id') or '',
            'timestamp': self.convert_timestamp(raw_trade.get('timestamp') or raw_trade.get('time')),
            'datetime': raw_trade.get('datetime') or '',
            'symbol': self.convert_symbol_from_internal(raw_trade.get('symbol') or raw_trade.get('pair')),
            'price': float(raw_trade.get('price') or 0),
            'amount': float(raw_trade.get('amount') or raw_trade.get('quantity') or 0),
            'cost': float(raw_trade.get('cost') or 0),
            'type': raw_trade.get('type') or 'limit',
            'side': raw_trade.get('side') or 'buy',
        }
        
        # 计算成本（如果未提供）
        if standardized['cost'] == 0:
            standardized['cost'] = standardized['price'] * standardized['amount']
        
        return standardized
    
    @abstractmethod
    def fetch_markets(self) -> List[Dict[str, Any]]:
        """
        获取所有市场数据
        
        Returns:
            市场数据列表
        """
        pass
    
    @abstractmethod
    def fetch_ohlcv(self, symbol: str, timeframe: str, since: Optional[int] = None,
                   limit: Optional[int] = None, **kwargs) -> List[List]:
        """
        获取OHLCV数据
        
        Args:
            symbol: 交易对
            timeframe: 时间周期
            since: 开始时间戳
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
            since: 开始时间戳
            limit: 数据量限制
            **kwargs: 其他参数
            
        Returns:
            交易数据列表
        """
        pass
    
    def close(self):
        """
        关闭会话和释放资源
        """
        if hasattr(self, 'session'):
            self.session.close()
            logger.info(f"关闭了 {self.NAME} 的会话")
    
    def __del__(self):
        """
        析构函数，确保资源被释放
        """
        self.close()


# 聚合平台类型常量
AGGREGATOR_TYPES = {
    'cryptocompare': 'CryptoCompare',
    'coingecko': 'CoinGecko',
    'binance_data': 'BinanceData',
    'kraken_data': 'KrakenData',
    'huobi_data': 'HuobiData',
    'bitfinex_data': 'BitfinexData',
    'okx_data': 'OKXData',
    'gateio_data': 'GateIOData',
    'kucoin_data': 'KuCoinData',
    'ftx_data': 'FTXData',
    'bitstamp_data': 'BitstampData',
    'bittrex_data': 'BittrexData',
    'bybit_data': 'BybitData',
    'bitflyer_data': 'BitFlyerData',
    'upbit_data': 'UpbitData',
    'zb_data': 'ZBData',
    'hitbtc_data': 'HitBTCData',
    'coinbase_data': 'CoinbaseData',
    'gemini_data': 'GeminiData'
}


def get_aggregator_class(aggregator_name: str) -> type:
    """
    根据聚合平台名称获取对应的类
    
    Args:
        aggregator_name: 聚合平台名称
        
    Returns:
        聚合平台类
        
    Raises:
        ImportError: 当聚合平台类不存在时抛出
    """
    importlib = __import__('importlib')
    
    # 标准化聚合平台名称
    aggregator_name = aggregator_name.lower()
    
    # 尝试导入聚合平台模块
    try:
        module_name = f"src.aggregators.aggregator_{aggregator_name}"
        module = importlib.import_module(module_name)
        
        # 获取类名
        class_name = AGGREGATOR_TYPES.get(aggregator_name, aggregator_name.capitalize())
        
        # 获取类
        if hasattr(module, class_name):
            return getattr(module, class_name)
        
        # 尝试查找任何继承自BaseAggregator的类
        for name, cls in module.__dict__.items():
            if isinstance(cls, type) and issubclass(cls, BaseAggregator) and cls != BaseAggregator:
                return cls
        
        raise ImportError(f"在模块 {module_name} 中未找到有效的聚合平台类")
        
    except ImportError as e:
        logger.error(f"导入聚合平台 {aggregator_name} 失败: {str(e)}")
        raise
    except Exception as e:
        logger.error(f"获取聚合平台 {aggregator_name} 类失败: {str(e)}")
        raise ImportError(f"无法获取聚合平台类: {str(e)}")


def create_aggregator(aggregator_name: str, config: Dict[str, Any] = None) -> BaseAggregator:
    """
    创建聚合平台实例
    
    Args:
        aggregator_name: 聚合平台名称
        config: 配置字典
        
    Returns:
        聚合平台实例
    """
    cls = get_aggregator_class(aggregator_name)
    return cls(config=config)