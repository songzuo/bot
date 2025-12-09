import logging
import requests
import pandas as pd
import time
from datetime import datetime
from typing import Optional, Dict, Any, List
from ..core.data_source import DataSource

logger = logging.getLogger(__name__)


class AggregatorAPISource(DataSource):
    """
    聚合平台API数据源，支持从第三方聚合平台获取历史数据
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        # 确保有必要的配置项
        if 'base_url' not in config:
            raise ValueError(f"聚合平台数据源 {name} 缺少必要配置: base_url")
        
        super().__init__(name, config)
        self.base_url = config['base_url']
        self.api_key = config.get('api_key', '')
        self.headers = config.get('headers', {})
        self.session = None
        self.timeout = config.get('timeout', 30)
        
        # 初始化请求头
        if self.api_key:
            self.headers['X-API-Key'] = self.api_key
            if self.platform_type == 'cryptocompare':
                self.headers['authorization'] = f'Apikey {self.api_key}'
            if self.platform_type == 'coin_gecko':
                self.headers['x-cg-pro-api-key'] = self.api_key
        
        # 支持的聚合平台类型
        self.platform_type = config.get('platform_type', 'generic')
        
        # 映射时间周期
        self.timeframe_mapping = config.get('timeframe_mapping', {})
    
    def _get_source_type(self) -> str:
        return 'aggregator_api'
    
    def connect(self) -> bool:
        """
        初始化HTTP会话
        """
        try:
            self.session = requests.Session()
            
            # 设置默认headers
            for key, value in self.headers.items():
                self.session.headers[key] = value
            
            # 测试连接
            test_endpoint = self.config.get('test_endpoint', '')
            if test_endpoint:
                response = self.session.get(
                    f"{self.base_url}{test_endpoint}",
                    timeout=self.timeout
                )
                response.raise_for_status()
                logger.info(f"成功连接到聚合平台 {self.name}")
            else:
                # 如果没有测试端点，默认连接成功
                logger.info(f"初始化聚合平台 {self.name} 会话")
            
            self.connected = True
            return True
            
        except requests.RequestException as e:
            logger.error(f"连接聚合平台 {self.name} 失败: {str(e)}")
        except Exception as e:
            logger.error(f"初始化聚合平台 {self.name} 异常: {str(e)}")
        
        self.connected = False
        return False
    
    def disconnect(self):
        """
        关闭HTTP会话
        """
        if self.session:
            self.session.close()
            self.session = None
        self.connected = False
        logger.info(f"关闭聚合平台 {self.name} 会话")
    
    def fetch_ohlcv(self, pair: str, timeframe: str,
                   start_date: Optional[datetime] = None,
                   end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        从聚合平台获取OHLCV数据
        """
        if not self.connected or not self.session:
            logger.error("数据源未连接")
            return None
        
        try:
            # 根据平台类型调用不同的数据获取方法
            if self.platform_type == 'binance_aggregator':
                return pd.DataFrame()
            elif self.platform_type == 'coin_gecko':
                return self._fetch_coin_gecko(pair, timeframe, start_date, end_date)
            elif self.platform_type == 'cryptocompare':
                return self._fetch_cryptocompare(pair, timeframe, start_date, end_date)
            else:
                return self._fetch_generic(pair, timeframe, start_date, end_date)
                
        except requests.RequestException as e:
            logger.error(f"HTTP请求错误 - 获取 {pair} 数据失败: {str(e)}")
        except Exception as e:
            logger.error(f"未知错误 - 获取 {pair} 数据失败: {str(e)}")
        
        return None
    
    def _fetch_generic(self, pair: str, timeframe: str,
                      start_date: Optional[datetime] = None,
                      end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        通用聚合平台数据获取方法
        """
        # 构建请求参数
        endpoint = self.config.get('ohlcv_endpoint', '/ohlcv')
        params = {
            'pair': pair,
            'timeframe': self._map_timeframe(timeframe),
        }
        
        # 添加时间参数
        if start_date:
            params['start_date'] = int(start_date.timestamp())
        if end_date:
            params['end_date'] = int(end_date.timestamp())
        
        # 添加自定义参数
        custom_params = self.config.get('custom_params', {})
        params.update(custom_params)
        
        # 发送请求
        response = self.session.get(
            f"{self.base_url}{endpoint}",
            params=params,
            timeout=self.timeout
        )
        response.raise_for_status()
        
        # 解析响应
        data = response.json()
        
        # 检查数据格式
        if not data or 'data' not in data:
            logger.warning(f"响应格式异常: {data}")
            return pd.DataFrame()
        
        # 转换为DataFrame
        df = pd.DataFrame(data['data'])
        
        # 映射列名
        column_mapping = self.config.get('column_mapping', {})
        if column_mapping:
            df = df.rename(columns=column_mapping)
        
        # 确保有必要的列
        required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        if not all(col in df.columns for col in required_columns):
            logger.warning(f"数据缺少必要的列: {required_columns}")
            return None
        
        # 转换timestamp为datetime
        if not pd.api.types.is_datetime64_any_dtype(df['timestamp']):
            # 尝试不同的时间格式
            if df['timestamp'].dtype == 'int64' or (df['timestamp'].apply(lambda x: isinstance(x, (int, float))).all()):
                # 假设是Unix时间戳
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
            else:
                df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        # 确保数值类型
        numeric_columns = ['open', 'high', 'low', 'close', 'volume']
        df[numeric_columns] = df[numeric_columns].astype(float)
        
        return df
    
    def _fetch_binance_aggregator(self, pair: str, timeframe: str,
                                start_date: Optional[datetime] = None,
                                end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        Binance风格的聚合器数据获取
        """
        # 构建Binance格式的参数
        endpoint = '/klines'
        
        # 检查是否需要分批获取
        if start_date and end_date:
            # 计算需要的总数据量
            minutes_per_candle = self._parse_timeframe(timeframe)
            if minutes_per_candle > 0:
                total_minutes = (end_date - start_date).total_seconds() / 60
                total_candles = int(total_minutes / minutes_per_candle)
                
                # 如果需要的数据量超过单批限制，使用分批获取
                if total_candles > 1000:
                    return self._fetch_klines_in_batches(pair, timeframe, start_date, end_date)
        
        # 单批获取
        params = {
            'symbol': pair.replace('/', ''),
            'interval': self._map_timeframe(timeframe),
            'limit': 10000  # 增加默认限制
        }
        
    def _fetch_klines_in_batches(self, pair: str, timeframe: str, 
                               start_date: datetime, end_date: datetime) -> Optional[pd.DataFrame]:
        """
        分批从聚合器获取K线数据
        """
        all_data = []
        current_start = int(start_date.timestamp() * 1000)
        end_timestamp = int(end_date.timestamp() * 1000)
        batch_size = 1000  # 每批最多获取1000条
        endpoint = '/klines'
        
        try:
            while current_start < end_timestamp:
                params = {
                    'symbol': pair.replace('/', ''),
                    'interval': self._map_timeframe(timeframe),
                    'limit': batch_size,
                    'startTime': current_start,
                    'endTime': end_timestamp
                }
                
                response = self.session.get(
                    f"{self.base_url}{endpoint}",
                    params=params,
                    timeout=self.timeout
                )
                
                response.raise_for_status()
                batch_data = response.json()
                
                if not batch_data:
                    break
                
                all_data.extend(batch_data)
                
                # 更新下一批起始时间
                current_start = batch_data[-1][0] + 1  # 最后一条数据的时间戳+1毫秒
                
                # 添加适当延时避免API限制
                if current_start < end_timestamp:
                    time.sleep(0.5)
            
            # 处理获取到的所有数据
            if all_data:
                df = pd.DataFrame(all_data, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                df = df[df['timestamp'] <= end_date]  # 确保不超过结束时间
                
                # 确保数值类型
                numeric_columns = ['open', 'high', 'low', 'close', 'volume']
                df[numeric_columns] = df[numeric_columns].astype(float)
                
                return df
            
            return None
            
        except Exception as e:
            logger.error(f"分批获取聚合器数据失败: {str(e)}")
            return None
            
    def _parse_timeframe(self, timeframe: str) -> int:
        """
        解析时间周期字符串，返回分钟数
        """
        # 移除空白字符
        timeframe = timeframe.strip()
        
        # 提取数字和单位
        import re
        match = re.match(r'(\d+)([mhdw])', timeframe.lower())
        if not match:
            return 0
        
        value = int(match.group(1))
        unit = match.group(2)
        
        # 转换为分钟
        if unit == 'm':
            return value
        elif unit == 'h':
            return value * 60
        elif unit == 'd':
            return value * 60 * 24
        elif unit == 'w':
            return value * 60 * 24 * 7
        
        return 0
        
    def _fetch_binance_aggregator(self, pair: str, timeframe: str,
                                start_date: Optional[datetime] = None,
                                end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        Binance风格的聚合器数据获取
        """
        try:
            # 构建Binance格式的参数
            endpoint = '/klines'
            
            # 检查是否需要分批获取
            if start_date and end_date:
                # 计算需要的总数据量
                minutes_per_candle = self._parse_timeframe(timeframe)
                if minutes_per_candle > 0:
                    total_minutes = (end_date - start_date).total_seconds() / 60
                    total_candles = int(total_minutes / minutes_per_candle)
                    
                    # 如果需要的数据量超过单批限制，使用分批获取
                    if total_candles > 1000:
                        return self._fetch_klines_in_batches(pair, timeframe, start_date, end_date)
            
            # 单批获取
            params = {
                'symbol': pair.replace('/', ''),
                'interval': self._map_timeframe(timeframe),
                'limit': 10000  # 增加默认限制
            }
            
            if start_date:
                params['startTime'] = int(start_date.timestamp() * 1000)
            if end_date:
                params['endTime'] = int(end_date.timestamp() * 1000)
            
            response = self.session.get(
                f"{self.base_url}{endpoint}",
                params=params,
                timeout=self.timeout
            )
            response.raise_for_status()
            
            # 解析Binance K线数据
            data = response.json()
            if not data:
                return pd.DataFrame()
            
            # Binance返回的数据格式：[timestamp, open, high, low, close, volume, ...]
            df = pd.DataFrame(data, columns=[
                'timestamp', 'open', 'high', 'low', 'close', 'volume',
                'close_time', 'quote_asset_volume', 'number_of_trades',
                'taker_buy_base_asset_volume', 'taker_buy_quote_asset_volume', 'ignore'
            ])
            
            # 转换时间戳
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            
            # 保留必要的列
            df = df[['timestamp', 'open', 'high', 'low', 'close', 'volume']]
            
            # 转换为数值类型
            numeric_columns = ['open', 'high', 'low', 'close', 'volume']
            df[numeric_columns] = df[numeric_columns].astype(float)
            
            return df
            
        except Exception as e:
            logger.error(f"获取Binance聚合器数据失败: {str(e)}")
            return None
    
    def _fetch_coin_gecko(self, pair: str, timeframe: str,
                         start_date: Optional[datetime] = None,
                         end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        CoinGecko API数据获取
        """
        # CoinGecko使用不同的交易对格式，需要拆分
        try:
            base, quote = pair.split('/')
        except ValueError:
            logger.error(f"CoinGecko: 无效的交易对格式: {pair}")
            return None
        
        # 构建参数
        endpoint = f"/coins/{base}/market_chart/range"
        params = {
            'vs_currency': quote.lower(),
        }
        
        if start_date:
            params['from'] = int(start_date.timestamp())
        if end_date:
            params['to'] = int(end_date.timestamp())
        else:
            # 默认到当前时间
            params['to'] = int(datetime.now().timestamp())
        
        response = self.session.get(
            f"{self.base_url}{endpoint}",
            params=params,
            timeout=self.timeout
        )
        response.raise_for_status()
        
        # 解析响应
        data = response.json()
        
        # 检查数据是否存在
        if 'prices' not in data or 'total_volumes' not in data:
            logger.warning(f"CoinGecko: 缺少必要的数据字段")
            return pd.DataFrame()
        
        # 转换为DataFrame
        prices_df = pd.DataFrame(data['prices'], columns=['timestamp', 'price'])
        volumes_df = pd.DataFrame(data['total_volumes'], columns=['timestamp', 'volume'])
        
        # 合并价格和交易量数据
        df = pd.merge(prices_df, volumes_df, on='timestamp', how='inner')
        
        # 对于CoinGecko，我们只有单一价格，这里简单处理为OHLC相同
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        df['open'] = df['price']
        df['high'] = df['price']
        df['low'] = df['price']
        df['close'] = df['price']
        
        # 保留必要的列
        df = df[['timestamp', 'open', 'high', 'low', 'close', 'volume']]
        
        return df
    
    def _fetch_cryptocompare(self, pair: str, timeframe: str,
                           start_date: Optional[datetime] = None,
                           end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        CryptoCompare API数据获取
        """
        try:
            base, quote = pair.split('/')
        except ValueError:
            logger.error(f"CryptoCompare: 无效的交易对格式: {pair}")
            return None
        
        # 构建参数
        endpoint = '/data/v2/histohour' if timeframe.endswith('h') else '/data/v2/histominute' if timeframe.endswith('m') else '/data/v2/histoday'
        params = {
            'fsym': base,
            'tsym': quote,
            'limit': 2000,  # CryptoCompare的限制
        }
        
        if start_date:
            params['toTs'] = int(start_date.timestamp())
        
        response = self.session.get(
            f"{self.base_url}{endpoint}",
            params=params,
            timeout=self.timeout
        )
        response.raise_for_status()
        
        # 解析响应
        data = response.json()
        
        if data.get('Response') != 'Success' or 'Data' not in data:
            logger.warning(f"CryptoCompare: API响应失败: {data.get('Message')}")
            return pd.DataFrame()
        
        # 转换为DataFrame
        df = pd.DataFrame(data['Data']['Data'])
        
        # 确保有必要的列
        if 'time' not in df.columns:
            logger.warning(f"CryptoCompare: 缺少时间字段")
            return None
        
        # 重命名列
        df = df.rename(columns={'time': 'timestamp'})
        
        # 转换时间戳
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
        
        # 保留必要的列
        df = df[['timestamp', 'open', 'high', 'low', 'close', 'volumefrom']]
        df = df.rename(columns={'volumefrom': 'volume'})
        
        return df
    
    def is_pair_available(self, pair: str) -> bool:
        """
        检查交易对是否可用
        """
        if not self.connected or not self.session:
            return False
        
        # 对于聚合平台，我们可以尝试获取少量数据或使用特定的API来检查
        try:
            # 尝试获取最近一条数据
            test_data = self.fetch_ohlcv(pair, '1h', 
                                       start_date=datetime.now() - pd.Timedelta(hours=2),
                                       end_date=datetime.now())
            return test_data is not None and not test_data.empty
        except Exception as e:
            logger.warning(f"检查交易对 {pair} 可用性失败: {str(e)}")
            return False
    
    def get_available_pairs(self) -> List[str]:
        """
        获取所有可用的交易对
        """
        if not self.connected or not self.session:
            return []
        
        try:
            # 调用平台特定的endpoint获取交易对列表
            endpoint = self.config.get('pairs_endpoint', '/pairs')
            response = self.session.get(
                f"{self.base_url}{endpoint}",
                timeout=self.timeout
            )
            response.raise_for_status()
            
            data = response.json()
            
            # 解析交易对列表
            pairs_key = self.config.get('pairs_key', 'pairs')
            if pairs_key in data:
                return data[pairs_key]
            else:
                # 尝试直接返回数据
                return data if isinstance(data, list) else []
                
        except Exception as e:
            logger.error(f"获取可用交易对失败: {str(e)}")
            return []
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取数据源状态
        """
        status = {
            'name': self.name,
            'base_url': self.base_url,
            'platform_type': self.platform_type,
            'connected': self.connected,
            'type': 'aggregator_api',
        }
        
        # 尝试获取API状态信息
        if self.connected and self.session and self.config.get('status_endpoint'):
            try:
                response = self.session.get(
                    f"{self.base_url}{self.config['status_endpoint']}",
                    timeout=self.timeout
                )
                if response.status_code == 200:
                    status_info = response.json()
                    status['api_status'] = status_info
            except Exception as e:
                logger.warning(f"获取API状态失败: {str(e)}")
        
        return status
    
    def _map_timeframe(self, timeframe: str) -> str:
        """
        映射时间周期到平台特定格式
        """
        if timeframe in self.timeframe_mapping:
            return self.timeframe_mapping[timeframe]
        
        # 默认映射
        mapping = {
            '1m': '1m',
            '5m': '5m',
            '15m': '15m',
            '30m': '30m',
            '1h': '1h',
            '4h': '4h',
            '1d': '1d',
            '1w': '1w'
        }
        
        return mapping.get(timeframe, timeframe)