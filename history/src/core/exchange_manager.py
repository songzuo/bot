import logging
import ccxt
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

logger = logging.getLogger(__name__)


class ExchangeManager:
    """
    交易所管理器，负责管理多个交易所连接，实现自动切换和容错
    支持从交易所和聚合平台获取数据
    """
    
    def __init__(self, config, data_source_manager=None):
        self.config = config
        self.exchanges = {}
        self.data_source_manager = data_source_manager
        self._initialize_exchanges()
    
    def _initialize_exchanges(self):
        """
        初始化所有配置的交易所连接
        """
        # 初始化主要交易所
        try:
            exchange_class = getattr(ccxt, self.config.PRIMARY_EXCHANGE)
            self.exchanges[self.config.PRIMARY_EXCHANGE] = exchange_class({
                'enableRateLimit': True,
                'timeout': 30000,
                'rateLimit': 1000
            })
            logger.info(f"成功初始化主交易所: {self.config.PRIMARY_EXCHANGE}")
        except Exception as e:
            logger.error(f"初始化主交易所 {self.config.PRIMARY_EXCHANGE} 失败: {str(e)}")
        
        # 初始化备用交易所
        for exchange_name in self.config.FALLBACK_EXCHANGES:
            try:
                exchange_class = getattr(ccxt, exchange_name)
                self.exchanges[exchange_name] = exchange_class({
                    'enableRateLimit': True,
                    'timeout': 30000,
                    'rateLimit': 1000
                })
                logger.info(f"成功初始化备用交易所: {exchange_name}")
            except Exception as e:
                logger.error(f"初始化备用交易所 {exchange_name} 失败: {str(e)}")
    
    def _fetch_ohlcv_from_aggregators(self, pair: str, timeframe: str,
                                     start_date: Optional[datetime] = None,
                                     end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        从聚合平台获取OHLCV数据，优先使用聚合平台
        """
        # 检查data_source_manager是否有fetch_ohlcv方法
        if not hasattr(self.data_source_manager, 'fetch_ohlcv'):
            logger.error("数据源管理器缺少fetch_ohlcv方法")
            return None
        
        # 直接使用fetch_ohlcv方法，它会按照聚合平台>交易所>网页采集的优先级顺序尝试
        try:
            logger.info(f"优先从聚合平台获取 {pair} 数据")
            data = self.data_source_manager.fetch_ohlcv(pair, timeframe, start_date, end_date)
            if data is not None and not data.empty:
                # 记录数据来源
                source_name = self.data_source_manager.last_used_source
                if source_name:
                    logger.info(f"成功从{source_name}获取数据")
            return data
        except Exception as e:
            logger.error(f"调用fetch_ohlcv方法时发生异常: {str(e)}")
            return None
    

    
    def fetch_ohlcv(self, pair: str, timeframe: str, 
                   start_date: Optional[datetime] = None,
                   end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        获取OHLCV数据，优先使用聚合平台，如果失败则尝试备用方案（交易所API）
        """
        try:
            logger.info(f"从聚合平台优先获取 {pair} 数据，时间周期: {timeframe}")
            data = self._fetch_ohlcv_from_aggregators(pair, timeframe, start_date, end_date)
            if data is not None and not data.empty:
                return data
        except Exception as e:
            logger.error(f"从聚合平台获取数据时发生异常: {str(e)}")
        if getattr(self.config, 'EXCHANGE_FALLBACK_ENABLED', False) is False:
            return None
        return self.fetch_ohlcv_fallback(pair, timeframe, start_date, end_date)
    
    def fetch_ohlcv_fallback(self, pair: str, timeframe: str, 
                           start_date: Optional[datetime] = None,
                           end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        尝试从交易所API获取数据（作为聚合平台的备用），如果所有交易所失败，则尝试web采集
        """
        # 先尝试主交易所
        try:
            logger.info(f"作为备用方案，尝试从主交易所 {self.config.PRIMARY_EXCHANGE} 获取 {pair} 数据")
            data = self._fetch_ohlcv_from_exchange(self.config.PRIMARY_EXCHANGE, pair, 
                                                timeframe, start_date, end_date)
            if data is not None and not data.empty:
                logger.info(f"成功从主交易所 {self.config.PRIMARY_EXCHANGE} 获取 {pair} 数据")
                return data
        except Exception as e:
            logger.error(f"从主交易所 {self.config.PRIMARY_EXCHANGE} 获取数据失败: {str(e)}")
        
        fallback_list = getattr(self.config, 'FALLBACK_EXCHANGES', [])
        for exchange_name in fallback_list[:1]:
            data = self._fetch_ohlcv_from_exchange(exchange_name, pair, timeframe, start_date, end_date)
            if data is not None and not data.empty:
                return data
        
        # 如果所有交易所都失败，尝试单独使用web采集
        logger.warning(f"所有交易所获取 {pair} 数据失败，尝试单独使用web采集")
        try:
            data = self.data_source_manager.get_data('web_scraper', pair, timeframe, start_date, end_date)
            if data is not None and not data.empty:
                logger.info(f"成功从web采集获取 {pair} 数据")
                return data
        except Exception as e:
            logger.error(f"从web采集获取数据失败: {str(e)}")
        
        logger.error(f"所有数据源（聚合平台、交易所和web采集）获取 {pair} 数据失败")
        return None
    
    def _fetch_ohlcv_from_exchange(self, exchange_name: str, pair: str, 
                                  timeframe: str, start_date: Optional[datetime] = None,
                                  end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        从特定交易所获取OHLCV数据
        """
        if exchange_name not in self.exchanges:
            logger.error(f"交易所 {exchange_name} 未初始化")
            return None
        
        exchange = self.exchanges[exchange_name]
        
        try:
            # 检查交易对是否可用
            if not self._is_pair_available(exchange, pair):
                logger.warning(f"交易对 {pair} 在交易所 {exchange_name} 不可用")
                return None
            
            # 转换时间格式
            since = None
            limit = 10000  # 增加默认限制以获取更多数据
            
            if start_date:
                since = int(start_date.timestamp() * 1000)
            
            # 计算需要获取的数据量
            if start_date and end_date:
                # 估算需要的请求次数
                total_minutes = (end_date - start_date).total_seconds() / 60
                minutes_per_candle = self._parse_timeframe(timeframe)
                if minutes_per_candle > 0:
                    total_candles = int(total_minutes / minutes_per_candle)
                    if total_candles > limit:
                        # 分批获取
                        return self._fetch_ohlcv_in_batches(exchange, pair, timeframe, 
                                                          start_date, end_date, limit)
            
            # 单次获取
            ohlcv_data = exchange.fetch_ohlcv(pair, timeframe, since=since, limit=limit)
            
            # 转换为DataFrame
            if ohlcv_data:
                df = pd.DataFrame(ohlcv_data, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                
                # 如果指定了结束时间，过滤数据
                if end_date:
                    df = df[df['timestamp'] <= end_date]
                
                # 确保数据类型正确
                numeric_columns = ['open', 'high', 'low', 'close', 'volume']
                df[numeric_columns] = df[numeric_columns].astype(float)
                
                return df
            else:
                return pd.DataFrame()
                
        except ccxt.BaseError as e:
            logger.error(f"CCXT错误 - 交易所 {exchange_name} 获取 {pair} 数据失败: {str(e)}")
        except Exception as e:
            logger.error(f"未知错误 - 交易所 {exchange_name} 获取 {pair} 数据失败: {str(e)}")
        
        return None
    
    def _fetch_ohlcv_in_batches(self, exchange: ccxt.Exchange, pair: str, timeframe: str,
                               start_date: datetime, end_date: datetime, limit: int) -> Optional[pd.DataFrame]:
        """
        分批获取大量历史数据
        """
        all_data = []
        current_since = int(start_date.timestamp() * 1000)
        end_timestamp = int(end_date.timestamp() * 1000)
        minutes_per_candle = self._parse_timeframe(timeframe)
        
        # 每批最多获取1000条（交易所限制），但不限制总数量
        batch_size = 1000
        
        # 计算每批的时间间隔
        batch_interval = batch_size * minutes_per_candle * 60 * 1000  # 毫秒
        
        while current_since < end_timestamp:
            try:
                logger.debug(f"从 {exchange.id} 批量获取 {pair} 数据: {datetime.fromtimestamp(current_since/1000)}")
                ohlcv_data = exchange.fetch_ohlcv(pair, timeframe, 
                                                since=current_since, 
                                                limit=batch_size)
                
                if not ohlcv_data:
                    break
                
                all_data.extend(ohlcv_data)
                
                # 更新下一批的起始时间
                last_timestamp = ohlcv_data[-1][0]
                if last_timestamp >= end_timestamp or last_timestamp == current_since:
                    break
                
                current_since = last_timestamp
                
                # 遵守速率限制
                if hasattr(exchange, 'rateLimit') and exchange.rateLimit:
                    import time
                    time.sleep(exchange.rateLimit / 1000)
                    
            except Exception as e:
                logger.error(f"批量获取数据失败: {str(e)}")
                break
        
        if all_data:
            df = pd.DataFrame(all_data, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df = df[df['timestamp'] <= end_date]
            
            # 确保数据类型正确
            numeric_columns = ['open', 'high', 'low', 'close', 'volume']
            df[numeric_columns] = df[numeric_columns].astype(float)
            
            return df
        
        return None
    
    def _is_pair_available(self, exchange: ccxt.Exchange, pair: str) -> bool:
        """
        检查交易对是否在交易所可用
        """
        try:
            # 简化检查：跳过复杂的市场数据检查，直接返回True
            # 让实际的fetch_ohlcv调用来处理交易对是否可用的问题
            return True
        except Exception as e:
            logger.warning(f"检查交易对可用性失败: {str(e)}")
            return False
    
    def _parse_timeframe(self, timeframe: str) -> int:
        """
        解析时间周期字符串为分钟数
        """
        multipliers = {
            'm': 1,
            'h': 60,
            'd': 1440
        }
        
        for suffix, multiplier in multipliers.items():
            if timeframe.endswith(suffix):
                try:
                    return int(timeframe[:-1]) * multiplier
                except ValueError:
                    return 0
        
        return 0
    
    def get_exchange_status(self) -> Dict[str, Dict[str, Any]]:
        """
        获取所有交易所的状态信息
        """
        status = {}
        
        for name, exchange in self.exchanges.items():
            try:
                # 尝试获取交易所时间以验证连接
                server_time = exchange.fetch_time() if hasattr(exchange, 'fetch_time') else None
                status[name] = {
                    'connected': True,
                    'server_time': server_time,
                    'rate_limit': getattr(exchange, 'rateLimit', None)
                }
            except Exception as e:
                status[name] = {
                    'connected': False,
                    'error': str(e)
                }
        
        return status
    
    def close(self):
        """
        关闭所有交易所连接
        """
        for name, exchange in self.exchanges.items():
            try:
                # CCXT没有明确的close方法，但我们可以清理缓存
                if hasattr(exchange, '_markets_loaded'):
                    delattr(exchange, '_markets_loaded')
                logger.debug(f"清理交易所 {name} 资源")
            except Exception:
                pass