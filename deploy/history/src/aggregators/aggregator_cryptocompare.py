import logging
from typing import Dict, List, Optional, Any
import time
import datetime

from .base_aggregator import BaseAggregator
from ..utils.exceptions import DataSourceError, RateLimitError

logger = logging.getLogger(__name__)


class CryptoCompare(BaseAggregator):
    """
    CryptoCompare 聚合平台数据源
    
    CryptoCompare 提供来自多个交易所的历史数据和实时市场数据
    """
    
    NAME = "CryptoCompare"
    
    # CryptoCompare API基础URL
    BASE_URL = "https://min-api.cryptocompare.com"
    
    # 支持的时间周期映射
    TIMEFRAME_MAPPING = {
        '1m': 1,      # 1分钟
        '3m': 3,      # 3分钟
        '5m': 5,      # 5分钟
        '15m': 15,    # 15分钟
        '30m': 30,    # 30分钟
        '1h': 60,     # 1小时
        '2h': 120,    # 2小时
        '4h': 240,    # 4小时
        '6h': 360,    # 6小时
        '8h': 480,    # 8小时
        '12h': 720,   # 12小时
        '1d': 1440,   # 1天
        '3d': 4320,   # 3天
        '1w': 10080,  # 1周
    }
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化CryptoCompare数据源
        
        Args:
            config: 配置字典
        """
        # 设置默认配置
        default_config = {
            'base_url': self.BASE_URL,
            'api_key': '',
            'timeout': 30,
            'max_retries': 3,
            'retry_delay': 1.0,
            'rate_limit_per_minute': 300,  # 免费API限制
            'preferred_exchange': 'CCCAGG',  # 默认使用聚合数据
            'markets_ttl': 3600,  # 市场数据缓存时间（秒）
        }
        
        # 合并用户配置和默认配置
        if config:
            default_config.update(config)
        
        super().__init__(config=default_config)
        
        # 交易所列表缓存
        self.exchanges = []
        self.exchanges_last_updated = 0
        
        logger.info(f"初始化 CryptoCompare 数据源完成")
    
    def convert_symbol_to_internal(self, symbol: str) -> str:
        """
        将标准交易对符号转换为CryptoCompare格式
        
        CryptoCompare使用格式如 'BTC', 'USDT' 而不是 'BTC/USDT'
        
        Args:
            symbol: 标准交易对符号 (如 BTC/USDT)
            
        Returns:
            CryptoCompare 格式的基础货币和计价货币元组
        """
        try:
            base, quote = symbol.split('/')
            return base, quote
        except ValueError:
            raise ValueError(f"无效的交易对格式: {symbol}。应为 'BASE/QUOTE' 格式")
    
    def convert_timeframe_to_internal(self, timeframe: str) -> int:
        """
        将标准时间周期转换为CryptoCompare分钟数
        
        Args:
            timeframe: 标准时间周期 (如 1h)
            
        Returns:
            分钟数
        """
        if timeframe not in self.TIMEFRAME_MAPPING:
            raise ValueError(f"不支持的时间周期: {timeframe}")
        return self.TIMEFRAME_MAPPING[timeframe]
    
    def fetch_exchanges(self) -> List[str]:
        """
        获取CryptoCompare支持的交易所列表
        
        Returns:
            交易所列表
        """
        current_time = time.time()
        
        # 检查缓存
        if self.exchanges and current_time - self.exchanges_last_updated < 86400:  # 缓存24小时
            return self.exchanges
        
        try:
            endpoint = "/data/v4/all/exchanges"
            request_params = self._prepare_request('GET', endpoint)
            response = self._send_request(**request_params)
            
            if 'Data' in response and 'exchanges' in response['Data']:
                self.exchanges = list(response['Data']['exchanges'].keys())
                self.exchanges_last_updated = current_time
                logger.info(f"获取到 {len(self.exchanges)} 个交易所")
                return self.exchanges
            else:
                raise DataSourceError(f"无效的交易所列表响应: {response}")
                
        except Exception as e:
            logger.error(f"获取交易所列表失败: {str(e)}")
            if self.exchanges:
                logger.warning("使用缓存的交易所列表")
                return self.exchanges
            raise
    
    def fetch_markets(self) -> List[Dict[str, Any]]:
        """
        获取所有交易对信息
        
        Returns:
            交易对信息列表
        """
        try:
            # CryptoCompare没有直接的市场列表API，我们可以获取所有支持的加密货币
            endpoint = "/data/all/coinlist"
            request_params = self._prepare_request('GET', endpoint)
            
            # 添加API密钥（如果有）
            if self.api_key:
                request_params['params']['api_key'] = self.api_key
            
            response = self._send_request(**request_params)
            
            if 'Data' not in response:
                raise DataSourceError(f"无效的市场数据响应: {response}")
            
            # 构建市场列表
            markets = []
            for symbol, data in response['Data'].items():
                # 我们创建一些常见的交易对
                for quote_currency in ['USDT', 'USD', 'BTC', 'ETH']:
                    market = {
                        'id': f"{symbol}_{quote_currency}",
                        'symbol': f"{symbol}/{quote_currency}",
                        'base': symbol,
                        'quote': quote_currency,
                        'active': data.get('IsTrading', True),
                        'precision': {
                            'price': 8,
                            'amount': 8
                        },
                        'info': data
                    }
                    markets.append(market)
            
            logger.info(f"获取到 {len(markets)} 个交易对")
            return markets
            
        except Exception as e:
            logger.error(f"获取市场数据失败: {str(e)}")
            raise
    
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
        try:
            # 转换交易对格式
            base, quote = self.convert_symbol_to_internal(symbol)
            
            # 转换时间周期
            try:
                aggregate = self.convert_timeframe_to_internal(timeframe)
            except ValueError:
                logger.warning(f"不支持的时间周期 {timeframe}，回退到 1h")
                aggregate = 60  # 默认1小时
                timeframe = '1h'
            
            # 设置默认limit
            if limit is None:
                limit = 2000
            
            # 限制最大数据量
            limit = min(limit, 2000)  # CryptoCompare免费版限制
            
            # 准备请求参数
            endpoint = "/data/v2/histominute" if aggregate == 1 else "/data/v2/histohour" if aggregate <= 720 else "/data/v2/histoday"
            
            params = {
                'fsym': base,
                'tsym': quote,
                'limit': limit - 1,  # CryptoCompare的limit是包括起始点的
                'aggregate': aggregate,
            }
            
            # 添加交易所参数
            exchange = kwargs.get('exchange', self.config.get('preferred_exchange'))
            if exchange and exchange != 'CCCAGG':
                params['e'] = exchange
            
            # 添加API密钥
            if self.api_key:
                params['api_key'] = self.api_key
            
            # 添加since参数（如果提供）
            if since:
                # 转换为秒级时间戳
                params['toTs'] = since // 1000
            
            request_params = self._prepare_request('GET', endpoint, params=params)
            response = self._send_request(**request_params)
            
            # 处理响应
            if 'Data' not in response or 'Data' not in response['Data']:
                raise DataSourceError(f"无效的OHLCV响应: {response}")
            
            ohlcv_data = response['Data']['Data']
            standardized_data = []
            
            for candle in ohlcv_data:
                # CryptoCompare返回的数据格式: {time, high, low, open, volumefrom, volumeto, close, conversionType, conversionSymbol}
                timestamp = candle['time'] * 1000  # 转换为毫秒
                open_price = float(candle['open'])
                high_price = float(candle['high'])
                low_price = float(candle['low'])
                close_price = float(candle['close'])
                volume = float(candle['volumefrom'])
                
                standardized_data.append([timestamp, open_price, high_price, low_price, close_price, volume])
            
            logger.info(f"从CryptoCompare获取 {symbol} {timeframe} OHLCV数据 {len(standardized_data)} 条")
            
            return standardized_data
            
        except RateLimitError:
            # 处理速率限制
            logger.error(f"CryptoCompare API速率限制")
            raise
        except Exception as e:
            logger.error(f"获取OHLCV数据失败 {symbol} {timeframe}: {str(e)}")
            raise DataFetchError(f"获取OHLCV数据失败: {str(e)}")
    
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
        try:
            # 转换交易对格式
            base, quote = self.convert_symbol_to_internal(symbol)
            
            # 设置默认limit
            if limit is None:
                limit = 100
            
            # 限制最大数据量
            limit = min(limit, 2000)  # CryptoCompare限制
            
            # 准备请求参数
            endpoint = "/data/v2/trades"
            
            params = {
                'fsym': base,
                'tsym': quote,
                'limit': limit,
            }
            
            # 添加交易所参数
            exchange = kwargs.get('exchange', self.config.get('preferred_exchange'))
            if exchange and exchange != 'CCCAGG':
                params['e'] = exchange
            
            # 添加API密钥
            if self.api_key:
                params['api_key'] = self.api_key
            
            # 添加since参数（如果提供）
            if since:
                params['toTs'] = since // 1000
            
            request_params = self._prepare_request('GET', endpoint, params=params)
            response = self._send_request(**request_params)
            
            # 处理响应
            if 'Data' not in response or 'Data' not in response['Data']:
                raise DataSourceError(f"无效的交易历史响应: {response}")
            
            trades_data = response['Data']['Data']
            standardized_trades = []
            
            for trade in trades_data:
                # CryptoCompare返回的数据格式: {id, time, price, amount, total, type}
                timestamp = trade['time'] * 1000  # 转换为毫秒
                
                # 转换交易类型
                side = 'buy' if trade.get('type') == 1 else 'sell'
                
                standardized_trade = {
                    'id': str(trade.get('id', '')),
                    'timestamp': timestamp,
                    'datetime': datetime.datetime.fromtimestamp(trade['time']).isoformat(),
                    'symbol': symbol,
                    'price': float(trade['price']),
                    'amount': float(trade['amount']),
                    'cost': float(trade['total']),
                    'type': 'market',  # CryptoCompare主要提供市场交易
                    'side': side,
                }
                
                standardized_trades.append(standardized_trade)
            
            logger.info(f"从CryptoCompare获取 {symbol} 交易历史 {len(standardized_trades)} 条")
            
            # 按时间戳排序（CryptoCompare有时返回无序数据）
            standardized_trades.sort(key=lambda x: x['timestamp'])
            
            return standardized_trades
            
        except RateLimitError:
            # 处理速率限制
            logger.error(f"CryptoCompare API速率限制")
            raise
        except Exception as e:
            logger.error(f"获取交易历史失败 {symbol}: {str(e)}")
            raise DataFetchError(f"获取交易历史失败: {str(e)}")
    
    def fetch_price(self, symbol: str, **kwargs) -> float:
        """
        获取最新价格
        
        Args:
            symbol: 交易对
            **kwargs: 其他参数
            
        Returns:
            最新价格
        """
        try:
            # 转换交易对格式
            base, quote = self.convert_symbol_to_internal(symbol)
            
            # 准备请求参数
            endpoint = "/data/price"
            
            params = {
                'fsym': base,
                'tsyms': quote,
            }
            
            # 添加交易所参数
            exchange = kwargs.get('exchange', self.config.get('preferred_exchange'))
            if exchange and exchange != 'CCCAGG':
                params['e'] = exchange
            
            # 添加API密钥
            if self.api_key:
                params['api_key'] = self.api_key
            
            request_params = self._prepare_request('GET', endpoint, params=params)
            response = self._send_request(**request_params)
            
            # 处理响应
            if quote not in response:
                raise DataSourceError(f"无效的价格响应: {response}")
            
            price = float(response[quote])
            logger.info(f"从CryptoCompare获取 {symbol} 最新价格: {price}")
            
            return price
            
        except Exception as e:
            logger.error(f"获取最新价格失败 {symbol}: {str(e)}")
            raise DataFetchError(f"获取最新价格失败: {str(e)}")
    
    def fetch_orderbook(self, symbol: str, limit: int = 100, **kwargs) -> Dict[str, Any]:
        """
        获取订单簿数据
        
        Args:
            symbol: 交易对
            limit: 订单簿深度
            **kwargs: 其他参数
            
        Returns:
            订单簿数据
        """
        try:
            # 转换交易对格式
            base, quote = self.convert_symbol_to_internal(symbol)
            
            # 准备请求参数
            endpoint = "/data/ob/l1"
            
            params = {
                'fsym': base,
                'tsym': quote,
                'limit': limit,
            }
            
            # 添加交易所参数
            exchange = kwargs.get('exchange', self.config.get('preferred_exchange'))
            if exchange and exchange != 'CCCAGG':
                params['e'] = exchange
            
            # 添加API密钥
            if self.api_key:
                params['api_key'] = self.api_key
            
            request_params = self._prepare_request('GET', endpoint, params=params)
            response = self._send_request(**request_params)
            
            # 处理响应
            if 'Data' not in response:
                raise DataSourceError(f"无效的订单簿响应: {response}")
            
            orderbook = {
                'timestamp': response['Data'].get('TIMESTAMP', time.time()) * 1000,
                'datetime': datetime.datetime.fromtimestamp(response['Data'].get('TIMESTAMP', time.time())).isoformat(),
                'symbol': symbol,
                'bids': [[float(response['Data']['BID']), float(response['Data']['BID_SIZE'])]],
                'asks': [[float(response['Data']['ASK']), float(response['Data']['ASK_SIZE'])]],
                'nonce': response['Data'].get('SEQ', 0)
            }
            
            logger.info(f"从CryptoCompare获取 {symbol} 订单簿")
            
            return orderbook
            
        except Exception as e:
            logger.error(f"获取订单簿失败 {symbol}: {str(e)}")
            raise DataFetchError(f"获取订单簿失败: {str(e)}")


# 修复导入错误
class DataFetchError(Exception):
    """数据获取错误"""
    pass