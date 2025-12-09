import logging
import ccxt
import pandas as pd
import time
from datetime import datetime
from typing import Optional, Dict, Any, List
from ..core.data_source import DataSource

logger = logging.getLogger(__name__)


class ExchangeAPISource(DataSource):
    """
    交易所API数据源，基于CCXT库实现
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        # 确保有必要的配置项
        if 'exchange_id' not in config:
            raise ValueError(f"交易所API数据源 {name} 缺少必要配置: exchange_id")
        
        super().__init__(name, config)
        self.exchange_id = config['exchange_id']
        self.api_key = config.get('api_key', '')
        self.api_secret = config.get('api_secret', '')
        self.password = config.get('password', '')
        self.exchange = None
        self._markets_loaded = False
        
    def _get_source_type(self) -> str:
        return 'exchange_api'
    
    def connect(self) -> bool:
        """
        连接到交易所API
        """
        try:
            # 检查CCXT是否支持该交易所
            if not hasattr(ccxt, self.exchange_id):
                logger.error(f"CCXT不支持交易所: {self.exchange_id}")
                return False
            
            # 初始化交易所实例
            exchange_class = getattr(ccxt, self.exchange_id)
            exchange_config = {
                'enableRateLimit': True,
                'timeout': self.config.get('timeout', 30000),
            }
            
            # 添加API凭证（如果有）
            if self.api_key and self.api_secret:
                exchange_config['apiKey'] = self.api_key
                exchange_config['secret'] = self.api_secret
                if self.password:
                    exchange_config['password'] = self.password
            
            self.exchange = exchange_class(exchange_config)
            
            # 测试连接
            if hasattr(self.exchange, 'fetch_time'):
                server_time = self.exchange.fetch_time()
                logger.info(f"成功连接到交易所 {self.exchange_id}，服务器时间: {server_time}")
            else:
                logger.info(f"成功连接到交易所 {self.exchange_id}")
            
            self.connected = True
            return True
            
        except ccxt.BaseError as e:
            logger.error(f"CCXT错误 - 连接交易所 {self.exchange_id} 失败: {str(e)}")
        except Exception as e:
            logger.error(f"未知错误 - 连接交易所 {self.exchange_id} 失败: {str(e)}")
        
        self.connected = False
        return False
    
    def disconnect(self):
        """
        断开连接
        CCXT没有明确的disconnect方法，清理资源
        """
        self._markets_loaded = False
        self.connected = False
        logger.info(f"断开交易所 {self.exchange_id} 连接")
    
    def fetch_ohlcv(self, pair: str, timeframe: str,
                   start_date: Optional[datetime] = None,
                   end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        从交易所获取OHLCV数据
        """
        if not self.connected or not self.exchange:
            logger.error("数据源未连接")
            return None
        
        try:
            # 加载市场数据（如果需要）
            if not self._markets_loaded:
                self.exchange.load_markets()
                self._markets_loaded = True
            
            # 转换时间格式
            since = None
            # 设置更大的默认限制，确保能获取所有需要的数据
            limit = self.config.get('limit', 10000)
            
            if start_date:
                since = int(start_date.timestamp() * 1000)
            
            # 计算需要获取的数据量
            if start_date and end_date:
                minutes_per_candle = self._parse_timeframe(timeframe)
                if minutes_per_candle > 0:
                    total_minutes = (end_date - start_date).total_seconds() / 60
                    total_candles = int(total_minutes / minutes_per_candle)
                    
                    # 如果数据量过大，分批获取
                    if total_candles > limit:
                        return self._fetch_ohlcv_in_batches(pair, timeframe, start_date, end_date, limit)
            
            # 单次获取
            ohlcv_data = self.exchange.fetch_ohlcv(pair, timeframe, since=since, limit=limit)
            
            # 处理返回数据
            if ohlcv_data:
                df = pd.DataFrame(ohlcv_data, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                
                # 过滤结束时间
                if end_date:
                    df = df[df['timestamp'] <= end_date]
                
                # 确保数值类型
                numeric_columns = ['open', 'high', 'low', 'close', 'volume']
                df[numeric_columns] = df[numeric_columns].astype(float)
                
                return df
            
            return pd.DataFrame()
            
        except ccxt.NetworkError as e:
            logger.error(f"网络错误 - 获取 {pair} 数据失败: {str(e)}")
        except ccxt.ExchangeError as e:
            logger.error(f"交易所错误 - 获取 {pair} 数据失败: {str(e)}")
        except ccxt.RateLimitExceeded as e:
            logger.error(f"速率限制错误 - 获取 {pair} 数据失败: {str(e)}")
            # 等待并重试
            time.sleep(self.get_rate_limit() / 1000)
        except Exception as e:
            logger.error(f"未知错误 - 获取 {pair} 数据失败: {str(e)}")
        
        return None
    
    def _fetch_ohlcv_in_batches(self, pair: str, timeframe: str,
                               start_date: datetime, end_date: datetime, limit: int) -> Optional[pd.DataFrame]:
        """
        分批获取大量历史数据
        """
        all_data = []
        current_since = int(start_date.timestamp() * 1000)
        end_timestamp = int(end_date.timestamp() * 1000)
        minutes_per_candle = self._parse_timeframe(timeframe)
        batch_interval = limit * minutes_per_candle * 60 * 1000  # 毫秒
        max_retries = self.config.get('max_retries', 3)
        retry_count = 0
        
        while current_since < end_timestamp and retry_count < max_retries:
            try:
                logger.debug(f"批量获取 {pair} 数据: {datetime.fromtimestamp(current_since/1000)}")
                ohlcv_data = self.exchange.fetch_ohlcv(pair, timeframe,
                                                     since=current_since,
                                                     limit=limit)
                
                if not ohlcv_data:
                    logger.warning(f"批量获取返回空数据，终止获取")
                    break
                
                all_data.extend(ohlcv_data)
                
                # 更新下一批起始时间
                last_timestamp = ohlcv_data[-1][0]
                if last_timestamp >= end_timestamp or last_timestamp == current_since:
                    break
                
                current_since = last_timestamp
                
                # 遵守速率限制
                time.sleep(self.get_rate_limit() / 1000)
                
                # 重置重试计数
                retry_count = 0
                
            except Exception as e:
                retry_count += 1
                logger.error(f"批量获取数据失败 (尝试 {retry_count}/{max_retries}): {str(e)}")
                if retry_count < max_retries:
                    wait_time = (retry_count + 1) * 2  # 指数退避
                    logger.info(f"{wait_time}秒后重试...")
                    time.sleep(wait_time)
                else:
                    logger.error("达到最大重试次数，停止获取")
                    break
        
        if all_data:
            df = pd.DataFrame(all_data, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df = df[df['timestamp'] <= end_date]
            
            # 确保数值类型
            numeric_columns = ['open', 'high', 'low', 'close', 'volume']
            df[numeric_columns] = df[numeric_columns].astype(float)
            
            logger.info(f"批量获取完成，共 {len(df)} 条数据")
            return df
        
        return None
    
    def is_pair_available(self, pair: str) -> bool:
        """
        检查交易对是否可用
        """
        if not self.connected or not self.exchange:
            return False
        
        try:
            # 确保市场数据已加载
            if not self._markets_loaded:
                self.exchange.load_markets()
                self._markets_loaded = True
            
            return pair in self.exchange.markets
            
        except Exception as e:
            logger.warning(f"检查交易对 {pair} 可用性失败: {str(e)}")
            return False
    
    def get_available_pairs(self) -> List[str]:
        """
        获取所有可用的交易对
        """
        if not self.connected or not self.exchange:
            return []
        
        try:
            # 确保市场数据已加载
            if not self._markets_loaded:
                self.exchange.load_markets()
                self._markets_loaded = True
            
            return list(self.exchange.markets.keys())
            
        except Exception as e:
            logger.error(f"获取可用交易对失败: {str(e)}")
            return []
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取交易所状态
        """
        status = {
            'name': self.name,
            'exchange_id': self.exchange_id,
            'connected': self.connected,
            'type': 'exchange_api',
        }
        
        if self.connected and self.exchange:
            try:
                # 获取交易所基本信息
                status['has'] = dict(self.exchange.has)
                status['timeframes'] = list(self.exchange.timeframes.keys())
                
                # 获取服务器时间
                if hasattr(self.exchange, 'fetch_time'):
                    status['server_time'] = self.exchange.fetch_time()
                
                # 获取交易所费用信息
                if hasattr(self.exchange, 'fees'):
                    status['fees'] = dict(self.exchange.fees)
                    
            except Exception as e:
                status['error'] = str(e)
        
        return status
    
    def _parse_timeframe(self, timeframe: str) -> int:
        """
        解析时间周期字符串为分钟数
        """
        multipliers = {
            'm': 1,
            'h': 60,
            'd': 1440,
            'w': 10080
        }
        
        for suffix, multiplier in multipliers.items():
            if timeframe.endswith(suffix):
                try:
                    return int(timeframe[:-1]) * multiplier
                except ValueError:
                    return 0
        
        return 0
    
    def get_exchange_info(self) -> Optional[Dict[str, Any]]:
        """
        获取交易所详细信息
        """
        if not self.connected or not self.exchange:
            return None
        
        try:
            return {
                'id': self.exchange.id,
                'name': self.exchange.name,
                'countries': getattr(self.exchange, 'countries', []),
                'timeframes': list(self.exchange.timeframes.keys()),
                'has': dict(self.exchange.has),
            }
        except Exception as e:
            logger.error(f"获取交易所信息失败: {str(e)}")
            return None