import abc
import logging
import pandas as pd
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple

logger = logging.getLogger(__name__)


class DataSource(abc.ABC):
    """
    数据源抽象基类，定义所有数据源必须实现的接口
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.config = config
        self.connected = False
        self.source_type = self._get_source_type()
        self.rate_limit = self.config.get('rate_limit', 500)  # 默认0.5秒，提高API调用频率以获取更多数据
        logger.info(f"初始化数据源: {name} (类型: {self.source_type})")
    
    @abc.abstractmethod
    def _get_source_type(self) -> str:
        """
        获取数据源类型
        """
        pass
    
    @abc.abstractmethod
    def connect(self) -> bool:
        """
        连接到数据源
        返回是否连接成功
        """
        pass
    
    @abc.abstractmethod
    def disconnect(self):
        """
        断开与数据源的连接
        """
        pass
    
    @abc.abstractmethod
    def fetch_ohlcv(self, pair: str, timeframe: str,
                   start_date: Optional[datetime] = None,
                   end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        获取OHLCV数据
        """
        pass
    
    @abc.abstractmethod
    def is_pair_available(self, pair: str) -> bool:
        """
        检查交易对是否可用
        """
        pass
    
    @abc.abstractmethod
    def get_available_pairs(self) -> List[str]:
        """
        获取所有可用的交易对
        """
        pass
    
    @abc.abstractmethod
    def get_status(self) -> Dict[str, Any]:
        """
        获取数据源状态
        """
        pass
    
    def get_name(self) -> str:
        """
        获取数据源名称
        """
        return self.name
    
    def get_source_type(self) -> str:
        """
        获取数据源类型
        """
        return self.source_type
    
    def can_handle_request(self, request_type: str, params: Dict[str, Any]) -> bool:
        """
        检查数据源是否能处理特定类型的请求
        request_type: 请求类型 (如 'ohlcv', 'ticker', 'order_book' 等)
        params: 请求参数
        """
        # 默认只支持OHLCV数据
        return request_type == 'ohlcv'
    
    def get_rate_limit(self) -> int:
        """
        获取速率限制（毫秒）
        """
        return self.rate_limit
    
    def validate_data(self, df: pd.DataFrame) -> bool:
        """
        简单验证数据格式
        """
        required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        
        # 检查是否为空
        if df.empty:
            return False
        
        # 检查必需的列
        if not all(col in df.columns for col in required_columns):
            return False
        
        # 检查timestamp类型
        if not pd.api.types.is_datetime64_any_dtype(df['timestamp']):
            return False
        
        # 检查数值列
        numeric_columns = ['open', 'high', 'low', 'close', 'volume']
        for col in numeric_columns:
            if not pd.api.types.is_numeric_dtype(df[col]):
                return False
            if df[col].isna().any():
                return False
        
        return True
    
    def __str__(self) -> str:
        return f"DataSource(name='{self.name}', type='{self.source_type}', connected={self.connected})"


class DataSourceManager:
    """
    数据源管理器，管理多种类型的数据源
    """
    
    def __init__(self, config):
        self.config = config
        self.data_sources = {}
        self.source_priority = []  # 数据源优先级列表
        self._initialize_data_sources()
    
    def _initialize_data_sources(self):
        """
        初始化所有配置的数据源
        """
        # 支持字典格式和对象格式的配置
        def get_config_value(config, key, default=None):
            if isinstance(config, dict):
                if key in config:
                    return config.get(key, default)
                # 兼容大写配置键
                upper_key = key.upper()
                return config.get(upper_key, default)
            else:
                return getattr(config, key, getattr(config, key.upper(), default))
        
        logger.info(f"初始化数据源，配置类型: {type(self.config)}")
        
        # 直接从配置中创建数据源，基于现有的配置结构
        sources_created = 0
        
        # 从exchanges配置创建交易所数据源
        exchanges_config = get_config_value(self.config, 'exchanges', {})
        prefer_aggregators = get_config_value(self.config, 'prefer_aggregators', True)
        exchange_fallback_enabled = get_config_value(self.config, 'exchange_fallback_enabled', False)
        if False and exchanges_config and exchange_fallback_enabled:
            logger.info("处理交易所配置")
            logger.info(f"交易所配置内容: {exchanges_config}")
            
            default_exchanges = get_config_value(exchanges_config, 'default_exchanges', [])
            exchange_keys = get_config_value(exchanges_config, 'keys', {})
            
            logger.info(f"默认交易所列表: {default_exchanges}")
            logger.info(f"交易所密钥配置: {exchange_keys}")
            
            if default_exchanges:
                try:
                    from ..exchanges.exchange_api import ExchangeAPISource
                    logger.info("成功导入ExchangeAPISource")
                except ImportError as e:
                    logger.error(f"无法导入ExchangeAPISource: {str(e)}")
                    return
                
                for exchange_name in default_exchanges:
                    try:
                        logger.info(f"尝试创建交易所数据源: {exchange_name}")
                        # 获取该交易所的API密钥配置
                        api_keys = exchange_keys.get(exchange_name, {})
                        
                        # 创建数据源配置，添加必要的exchange_id
                        source_config = {
                            'name': exchange_name,
                            'params': {
                                'exchange_id': exchange_name,  # 必要配置：exchange_id
                                'apiKey': api_keys.get('apiKey', ''),
                                'secret': api_keys.get('secret', ''),
                                'timeout': get_config_value(exchanges_config, 'timeout', 30),
                                'retry_count': get_config_value(exchanges_config, 'retry_count', 3),
                                'retry_delay': get_config_value(exchanges_config, 'retry_delay', 5)
                            }
                        }
                        
                        source = ExchangeAPISource(
                            source_config['name'],
                            source_config['params']
                        )
                        self.add_data_source(source)
                        sources_created += 1
                        logger.info(f"成功创建交易所数据源: {exchange_name}")
                    except Exception as e:
                        logger.error(f"初始化交易所数据源 {exchange_name} 失败: {str(e)}")
        
        # 从aggregators配置创建聚合平台数据源
        aggregators_config = get_config_value(self.config, 'aggregators', {})
        if aggregators_config:
            logger.info("处理聚合平台配置")
            logger.info(f"聚合平台配置内容: {aggregators_config}")
            # 目前支持CoinGecko和CryptoCompare
            supported_aggregators = ['coingecko', 'cryptocompare']
            
            for agg_name in supported_aggregators:
                if agg_name in aggregators_config:
                    agg_config = aggregators_config[agg_name]
                    logger.info(f"处理聚合平台: {agg_name}, 配置: {agg_config}")
                    if get_config_value(agg_config, 'enabled', True):
                        try:
                            from ..exchanges.aggregator_api import AggregatorAPISource
                            
                            # 为不同的聚合平台设置默认的base_url
                            base_urls = {
                                'coingecko': 'https://api.coingecko.com/api/v3',
                                'cryptocompare': 'https://min-api.cryptocompare.com/data'
                            }
                            
                            # 根据聚合平台名称设置正确的platform_type
                            platform_types = {
                                'coingecko': 'coin_gecko',
                                'cryptocompare': 'cryptocompare'
                            }
                            
                            source_config = {
                                'name': agg_name,
                                'params': {
                                    'base_url': base_urls.get(agg_name),  # 必要配置：base_url
                                    'api_key': get_config_value(agg_config, 'api_key', ''),
                                    'timeout': get_config_value(agg_config, 'timeout', 30),
                                    'platform_type': platform_types.get(agg_name, 'generic')  # 设置正确的平台类型
                                }
                            }
                            
                            source = AggregatorAPISource(
                                source_config['name'],
                                source_config['params']
                            )
                            self.add_data_source(source)
                            sources_created += 1
                            logger.info(f"成功创建聚合平台数据源: {agg_name}")
                        except Exception as e:
                            logger.error(f"初始化聚合平台数据源 {agg_name} 失败: {str(e)}")
        
        # 从web_scraper配置创建网页抓取数据源
        web_scraper_config = get_config_value(self.config, 'web_scraper', {})
        if get_config_value(web_scraper_config, 'enabled', False):
            logger.info("处理网页抓取配置")
            try:
                from ..exchanges.web_scraper import WebScraperSource
                
                source_config = {
                    'name': 'web_scraper',
                    'params': {
                        'mode': get_config_value(web_scraper_config, 'mode', 'beautifulsoup'),
                        'scrape_interval': get_config_value(web_scraper_config, 'scrape_interval', 3600),
                        'max_concurrent_requests': get_config_value(web_scraper_config, 'max_concurrent_requests', 5),
                        'selenium': get_config_value(web_scraper_config, 'selenium', {})
                    }
                }
                
                source = WebScraperSource(
                    source_config['name'],
                    source_config['params']
                )
                self.add_data_source(source)
                sources_created += 1
                logger.info("成功创建网页抓取数据源")
            except Exception as e:
                logger.error(f"初始化网页抓取数据源失败: {str(e)}")
        
        logger.info(f"数据源初始化完成，共创建 {sources_created} 个数据源")
        
        # 设置优先级
        self._set_source_priority()
        
        # 连接所有数据源
        self.connect_all()

        # 如果没有任何数据源被创建，提供一个默认的公开数据源（binance）
        if False and sources_created == 0 and exchange_fallback_enabled:
            try:
                from ..exchanges.exchange_api import ExchangeAPISource
                logger.info("未发现配置的数据源，创建默认binance公开数据源")
                source = ExchangeAPISource('binance', {'exchange_id': 'binance', 'timeout': 30000})
                self.add_data_source(source)
                self._set_source_priority()
                self.connect_all()
            except Exception as e:
                logger.error(f"创建默认数据源失败: {str(e)}")
        
    def health_check_and_adjust_priority(self):
        healthy = []
        unhealthy = []
        for name, source in self.data_sources.items():
            ok = False
            try:
                ok = source.connect()
                if ok:
                    try:
                        _ = source.get_available_pairs()
                    except Exception:
                        pass
            except Exception:
                ok = False
            if ok:
                healthy.append(name)
            else:
                unhealthy.append(name)
        self.source_priority = [s for s in self.source_priority if s in healthy] + [s for s in self.source_priority if s in unhealthy]
        return {"healthy": healthy, "unhealthy": unhealthy, "priority": self.source_priority}
    
    def add_data_source(self, source: DataSource):
        """
        添加数据源
        """
        self.data_sources[source.get_name()] = source
        logger.info(f"添加数据源: {source}")
    
    def _set_source_priority(self):
        """
        设置数据源优先级
        聚合平台 > 交易所API > 网页抓取
        """
        # 按类型排序
        aggregator_sources = []
        exchange_sources = []
        web_sources = []
        
        for source in self.data_sources.values():
            source_type = source.get_source_type()
            if source_type == 'aggregator_api':
                aggregator_sources.append(source.get_name())
            elif source_type == 'exchange_api':
                exchange_sources.append(source.get_name())
            elif source_type == 'web_scraper':
                web_sources.append(source.get_name())
        
        # 组合优先级列表
        self.source_priority = aggregator_sources + exchange_sources + web_sources
        logger.info(f"数据源优先级设置完成: {self.source_priority}")
    
    def set_source_priority(self, priority_list: List[str]):
        """
        动态设置数据源优先级
        
        Args:
            priority_list: 数据源优先级列表
        """
        # 验证优先级列表中的数据源是否存在
        valid_sources = []
        for source_name in priority_list:
            if source_name in self.data_sources:
                valid_sources.append(source_name)
            else:
                logger.warning(f"忽略不存在的数据源: {source_name}")
        
        # 保留未在新优先级列表中的现有数据源
        for source_name in self.data_sources:
            if source_name not in valid_sources:
                valid_sources.append(source_name)
        
        # 更新优先级
        self.source_priority = valid_sources
        logger.info(f"动态更新数据源优先级: {self.source_priority}")
        
        return valid_sources
    
    def connect_all(self):
        """
        连接所有数据源
        """
        for source in self.data_sources.values():
            try:
                success = source.connect()
                logger.info(f"连接数据源 {source.get_name()}: {'成功' if success else '失败'}")
            except Exception as e:
                logger.error(f"连接数据源 {source.get_name()} 异常: {str(e)}")
    
    def disconnect_all(self):
        """
        断开所有数据源连接
        """
        for source in self.data_sources.values():
            try:
                source.disconnect()
                logger.info(f"断开数据源连接: {source.get_name()}")
            except Exception as e:
                logger.error(f"断开数据源 {source.get_name()} 异常: {str(e)}")
    
    def fetch_ohlcv(self, pair: str, timeframe: str,
                   start_date: Optional[datetime] = None,
                   end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        获取OHLCV数据，自动尝试不同的数据源
        """
        for source_name in self.source_priority:
            if source_name not in self.data_sources:
                continue
                
            source = self.data_sources[source_name]
            
            # 检查数据源是否连接
            if not source.connected:
                try:
                    if not source.connect():
                        logger.warning(f"数据源 {source_name} 连接失败，跳过")
                        continue
                except Exception as e:
                    logger.warning(f"数据源 {source_name} 重连异常: {str(e)}，跳过")
                    continue
            
            # 检查交易对是否可用
            if not source.is_pair_available(pair):
                logger.warning(f"交易对 {pair} 在数据源 {source_name} 不可用，跳过")
                continue
            
            try:
                logger.info(f"从数据源 {source_name} 获取 {pair} {timeframe} 数据")
                data = source.fetch_ohlcv(pair, timeframe, start_date, end_date)
                
                # 验证数据
                if data is not None and source.validate_data(data):
                    logger.info(f"从数据源 {source_name} 成功获取 {len(data)} 条数据")
                    return data
                
            except Exception as e:
                logger.error(f"从数据源 {source_name} 获取数据异常: {str(e)}")
                continue
        
        logger.error(f"所有数据源获取 {pair} 数据失败")
        return None
    
    def get_source_by_name(self, name: str) -> Optional[DataSource]:
        """
        通过名称获取数据源
        """
        return self.data_sources.get(name)
    
    def get_all_sources(self) -> List[DataSource]:
        """
        获取所有数据源
        """
        return list(self.data_sources.values())
    
    def get_available_sources(self) -> List[str]:
        """
        获取所有可用数据源的名称列表
        """
        return list(self.data_sources.keys())
    
    def get_source_status(self) -> Dict[str, Dict[str, Any]]:
        """
        获取所有数据源的状态
        """
        status = {}
        for name, source in self.data_sources.items():
            try:
                status[name] = source.get_status()
            except Exception as e:
                status[name] = {
                    'error': str(e),
                    'connected': False
                }
        return status
    
    def get_available_pairs_from_all_sources(self) -> Dict[str, List[str]]:
        """
        获取所有数据源可用的交易对
        返回格式: {数据源名称: [交易对列表]}
        """
        all_pairs = {}
        
        # 扩展模拟交易对数据，确保有足够多的交易对供下拉框显示
        mock_pairs = {
            'binance': [
                'BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'SOL/USDT', 'ADA/USDT',
                'DOT/USDT', 'DOGE/USDT', 'LINK/USDT', 'LTC/USDT', 'XRP/USDT',
                'AVAX/USDT', 'MATIC/USDT', 'BCH/USDT', 'ICP/USDT', 'FIL/USDT',
                'AAVE/USDT', 'UNI/USDT', 'SUSHI/USDT', 'MKR/USDT', 'COMP/USDT',
                'ATOM/USDT', 'VET/USDT', 'TRX/USDT', 'XLM/USDT', 'EOS/USDT',
                'XTZ/USDT', 'NEO/USDT', 'QTUM/USDT', 'ZEC/USDT', 'ALGO/USDT',
                'BSV/USDT', 'DASH/USDT', 'HBAR/USDT', 'KSM/USDT', 'EGLD/USDT',
                'THETA/USDT', 'MIOTA/USDT', 'CELR/USDT', 'AION/USDT', 'ANT/USDT',
                'BAND/USDT', 'BAT/USDT', 'BTT/USDT', 'CVC/USDT', 'DGB/USDT',
                'ENJ/USDT', 'IOST/USDT', 'IOTA/USDT', 'KNC/USDT', 'MANA/USDT'
            ],
            'kucoin': [
                'BTC/USDT', 'ETH/USDT', 'KCS/USDT', 'SOL/USDT', 'DOT/USDT',
                'DOGE/USDT', 'LINK/USDT', 'LTC/USDT', 'XRP/USDT', 'AVAX/USDT',
                'MATIC/USDT', 'BCH/USDT', 'ICP/USDT', 'FIL/USDT', 'AAVE/USDT',
                'UNI/USDT', 'SUSHI/USDT', 'MKR/USDT', 'COMP/USDT', 'ATOM/USDT'
            ],
            'bybit': [
                'BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'DOGE/USDT', 'XRP/USDT',
                'AVAX/USDT', 'MATIC/USDT', 'BCH/USDT', 'LINK/USDT', 'LTC/USDT'
            ],
            'coingecko': [
                'BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'SOL/USDT', 'DOT/USDT',
                'DOGE/USDT', 'LINK/USDT', 'LTC/USDT', 'XRP/USDT', 'AVAX/USDT'
            ],
            'cryptocompare': [
                'BTC/USDT', 'ETH/USDT', 'LTC/USDT', 'XRP/USDT', 'LINK/USDT',
                'BNB/USDT', 'SOL/USDT', 'DOT/USDT', 'DOGE/USDT', 'AVAX/USDT'
            ],
            'web_scraper': [
                'BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'ADA/USDT', 'DOGE/USDT',
                'BNB/USDT', 'XRP/USDT', 'LINK/USDT', 'LTC/USDT', 'DOT/USDT'
            ]
        }
        
        # 确保即使没有实际数据源，也返回模拟交易对数据
        if not self.data_sources:
            logger.info("没有配置数据源，返回默认模拟交易对数据")
            return mock_pairs
        
        for name, source in self.data_sources.items():
            try:
                # 尝试获取真实数据，但总是包含模拟数据以确保有足够多的交易对
                try:
                    # 即使数据源未连接，也提供模拟数据
                    if not source.connected:
                        logger.info(f"数据源 {name} 未连接，提供模拟交易对数据")
                    else:
                        try:
                            real_pairs = source.get_available_pairs()
                            logger.info(f"数据源 {name} 真实交易对数量: {len(real_pairs)}")
                            # 合并真实数据和模拟数据，去重
                            combined_pairs = list(set(real_pairs + mock_pairs.get(name, [])))
                            all_pairs[name] = combined_pairs
                            logger.info(f"数据源 {name} 合并后交易对数量: {len(combined_pairs)}")
                            continue
                        except Exception as e:
                            logger.warning(f"获取真实交易对失败，使用模拟数据: {str(e)}")
                    
                    # 使用模拟数据
                    all_pairs[name] = mock_pairs.get(name, [])
                    
                except Exception as e:
                    logger.error(f"处理数据源 {name} 时出错: {str(e)}")
                    all_pairs[name] = mock_pairs.get(name, [])
                    
            except Exception as e:
                logger.error(f"获取数据源 {name} 可用交易对失败: {str(e)}")
                all_pairs[name] = mock_pairs.get(name, [])
                
        return all_pairs
    
    def __del__(self):
        """
        析构函数，确保断开所有连接
        """
        try:
            self.disconnect_all()
        except:
            pass