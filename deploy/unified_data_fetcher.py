"""
统一数据获取器适配器
整合 history/main.py 的采集逻辑到 integrated_server
实现 Jinse→CMC→漂移 的数据源优先级
"""

import logging
import os
import sys
import threading
import time
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta

# 添加history目录到Python路径
history_path = os.path.join(os.path.dirname(__file__), 'history')
if history_path not in sys.path:
    sys.path.insert(0, history_path)

logger = logging.getLogger(__name__)

class UnifiedDataFetcher:
    """
    统一数据获取器
    整合history服务的综合价格获取器与现有系统
    """
    
    def __init__(self):
        self.history_service = None
        self.price_fetcher = None
        self.config = None
        self._initialized = False
        self._init_lock = threading.Lock()
        self._last_health_check = 0
        self._health_check_interval = 60  # 60秒健康检查一次
        self._source_health = {}
        self._fallback_enabled = True
        
    def initialize(self, config: Optional[Dict] = None) -> bool:
        """
        初始化统一数据获取器
        
        Args:
            config: 配置字典
            
        Returns:
            是否初始化成功
        """
        with self._init_lock:
            if self._initialized:
                return True
                
            try:
                logger.info("正在初始化统一数据获取器...")
                
                # 设置默认配置
                if config is None:
                    config = self._get_default_config()
                self.config = config
                
                # 导入history服务的组件
                from src.core.comprehensive_price_fetcher import ComprehensivePriceFetcher
                from config import Config as HistoryConfig
                
                # 创建history配置
                history_config = HistoryConfig()
                
                # 应用自定义配置
                if 'price_fetcher' in config:
                    pf_config = config['price_fetcher']
                    for key, value in pf_config.items():
                        if hasattr(history_config, key.upper()):
                            setattr(history_config, key.upper(), value)
                
                # 创建价格获取器
                price_fetcher_config = {
                    'max_retries': getattr(history_config, 'MAX_RETRIES', 3),
                    'retry_delay': getattr(history_config, 'RETRY_DELAY', 2),
                    'timeout': getattr(history_config, 'TIMEOUT', 10),
                    'validation': {
                        'price_deviation_threshold': getattr(history_config, 'PRICE_DEVIATION_THRESHOLD', 0.05),
                        'min_valid_sources': getattr(history_config, 'MIN_VALID_SOURCES', 2),
                        'consensus_threshold': getattr(history_config, 'CONSENSUS_THRESHOLD', 0.7)
                    },
                    'use_cached_prices': getattr(history_config, 'USE_CACHED_PRICES', True)
                }
                
                self.price_fetcher = ComprehensivePriceFetcher(price_fetcher_config)
                
                # 初始化数据源健康状态
                self._initialize_source_health()
                
                self._initialized = True
                logger.info("统一数据获取器初始化成功！")
                return True
                
            except Exception as e:
                logger.error(f"初始化统一数据获取器失败: {str(e)}")
                import traceback
                traceback.print_exc()
                return False
    
    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            'price_fetcher': {
                'max_retries': 3,
                'retry_delay': 2,
                'timeout': 10,
                'price_deviation_threshold': 0.05,
                'min_valid_sources': 2,
                'consensus_threshold': 0.7,
                'use_cached_prices': True,
                'spike_threshold_pct': 0.12,  # 价格突变检测阈值
                'cross_divergence_pct': 0.08  # 跨源验证阈值
            },
            'data_sources': {
                'priority_order': ['jinse', 'cmc', 'coingecko', 'cryptocompare', 'binance', 'okx', 'huobi'],
                'enabled_regions': ['global', 'china'],
                'fallback_to_drift': True
            }
        }
    
    def _initialize_source_health(self):
        """初始化数据源健康状态"""
        priority_sources = [
            'jinse', 'cmc', 'coingecko', 'cryptocompare', 
            'binance', 'okx', 'huobi', 'itick', 'tsanghi', 'infoway'
        ]
        
        for source in priority_sources:
            self._source_health[source] = {
                'status': 'unknown',
                'last_check': 0,
                'consecutive_failures': 0,
                'consecutive_successes': 0,
                'avg_response_time': 0,
                'reliability_score': 0.5
            }
    
    def get_price_with_fallback(self, symbol: str, region: Optional[str] = None) -> Optional[float]:
        """
        获取价格，使用Jinse→CMC→漂移的优先级
        
        Args:
            symbol: 交易对符号，如 'BTC/USDT'
            region: 地区，可选值: 'global', 'china', None(使用所有数据源)
            
        Returns:
            价格，如果所有源都失败则返回 None
        """
        if not self._initialized:
            if not self.initialize():
                logger.error("统一数据获取器初始化失败，无法获取价格")
                return None
        
        try:
            # 优先尝试Jinse和CMC
            result = self._fetch_from_primary_sources(symbol, region)
            if result and result.get('success'):
                price = result.get('consensus_price')
                if price and price > 0:
                    logger.info(f"从主要数据源获取 {symbol} 价格成功: {price}")
                    return float(price)
            
            # 主要源失败，尝试其他数据源
            logger.warning(f"主要数据源获取 {symbol} 价格失败，尝试备用数据源")
            result = self._fetch_from_fallback_sources(symbol, region)
            if result and result.get('success'):
                price = result.get('consensus_price')
                if price and price > 0:
                    logger.info(f"从备用数据源获取 {symbol} 价格成功: {price}")
                    return float(price)
            
            # 所有外部源都失败，使用漂移价格
            if self._fallback_enabled:
                logger.warning(f"所有外部数据源获取 {symbol} 价格失败，使用漂移价格")
                return self._get_drift_price(symbol)
            
            logger.error(f"无法获取 {symbol} 的价格，所有数据源都失败")
            return None
            
        except Exception as e:
            logger.error(f"获取 {symbol} 价格时出错: {str(e)}")
            return None
    
    def _fetch_from_primary_sources(self, symbol: str, region: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """从主要数据源获取价格 (Jinse, CMC)"""
        try:
            # 优先使用中国地区数据源（包含Jinse）
            china_result = self.price_fetcher.get_consensus_price_with_regional_focus(
                symbol=symbol,
                days=1,
                region='china'
            )
            
            if china_result and china_result.get('success'):
                sources_used = china_result.get('sources_used', [])
                # 检查是否使用了Jinse或CMC
                primary_sources = ['jinse', 'cmc', 'itick', 'tsanghi', 'infoway']
                if any(source in sources_used for source in primary_sources):
                    logger.info(f"从中国地区数据源获取 {symbol} 价格成功，使用源: {sources_used}")
                    return china_result
            
            # 中国地区源失败，尝试全球数据源
            global_result = self.price_fetcher.get_consensus_price_with_regional_focus(
                symbol=symbol,
                days=1,
                region='global'
            )
            
            if global_result and global_result.get('success'):
                logger.info(f"从全球数据源获取 {symbol} 价格成功")
                return global_result
            
            return None
            
        except Exception as e:
            logger.error(f"从主要数据源获取 {symbol} 价格失败: {str(e)}")
            return None
    
    def _fetch_from_fallback_sources(self, symbol: str, region: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """从备用数据源获取价格"""
        try:
            # 不指定地区，使用所有可用数据源
            result = self.price_fetcher.get_consensus_price_with_regional_focus(
                symbol=symbol,
                days=1,
                region=None
            )
            
            return result
            
        except Exception as e:
            logger.error(f"从备用数据源获取 {symbol} 价格失败: {str(e)}")
            return None
    
    def _get_drift_price(self, symbol: str) -> Optional[float]:
        """获取漂移价格（基于历史价格的微小变化）"""
        try:
            # 这里可以实现基于历史价格的漂移逻辑
            # 暂时返回None，让调用方处理
            logger.warning(f"漂移价格功能未实现，返回None")
            return None
        except Exception as e:
            logger.error(f"获取漂移价格失败: {str(e)}")
            return None
    
    def get_batch_prices(self, symbols: List[str], region: Optional[str] = None) -> Dict[str, Optional[float]]:
        """
        批量获取多个交易对的价格
        
        Args:
            symbols: 交易对列表
            region: 地区，可选值: 'global', 'china', None(使用所有数据源)
            
        Returns:
            交易对到价格的映射字典
        """
        results = {}
        for symbol in symbols:
            results[symbol] = self.get_price_with_fallback(symbol, region)
        return results
    
    def get_system_health(self) -> Dict[str, Any]:
        """获取系统健康状态"""
        if not self._initialized:
            return {
                'status': 'uninitialized',
                'message': '系统未初始化'
            }
        
        try:
            # 获取价格获取器的健康报告
            health_report = self.price_fetcher.get_system_health_report()
            
            # 简化健康状态
            health_score = health_report.get('health_score', 0)
            if health_score >= 0.8:
                status = 'healthy'
            elif health_score >= 0.6:
                status = 'warning'
            else:
                status = 'critical'
            
            return {
                'status': status,
                'health_score': health_score,
                'health_status': health_report.get('health_status', 'unknown'),
                'average_source_reliability': health_report.get('average_source_reliability', 0),
                'overall_success_rate': health_report.get('overall_success_rate', 0),
                'available_data_sources': health_report.get('available_data_sources', []),
                'sources_by_health_status': health_report.get('sources_by_health_status', {}),
                'uptime': health_report.get('uptime', {}),
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"获取系统健康状态失败: {str(e)}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def enable_fallback(self, enabled: bool = True):
        """启用/禁用降级回退"""
        self._fallback_enabled = enabled
        logger.info(f"降级回退已{'启用' if enabled else '禁用'}")
    
    def update_config(self, config: Dict[str, Any]):
        """更新配置"""
        if self.config:
            self.config.update(config)
            logger.info("配置已更新")


# 单例实例
_unified_fetcher = None
_unified_fetcher_lock = threading.Lock()

def get_unified_data_fetcher() -> UnifiedDataFetcher:
    """获取统一数据获取器单例"""
    global _unified_fetcher
    
    if _unified_fetcher is None:
        with _unified_fetcher_lock:
            if _unified_fetcher is None:
                _unified_fetcher = UnifiedDataFetcher()
    
    return _unified_fetcher

def initialize_unified_data_fetcher(config: Optional[Dict] = None) -> bool:
    """
    初始化统一数据获取器
    
    Args:
        config: 配置字典
        
    Returns:
        是否初始化成功
    """
    fetcher = get_unified_data_fetcher()
    return fetcher.initialize(config)