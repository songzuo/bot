#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import logging
import time
from datetime import datetime, timedelta
from typing import List, Dict, Set, Optional
import threading

from ..core.comprehensive_price_fetcher import get_comprehensive_price_fetcher
from ..utils.currency_utils import normalize_symbol, get_symbol_mapping

logger = logging.getLogger(__name__)


class CurrencyService:
    """
    币种服务类，用于获取、管理和验证加密货币币种
    """
    
    def __init__(self, config):
        """
        初始化币种服务
        
        Args:
            config: 配置模块
        """
        self.config = config
        self._supported_pairs: Set[str] = set()
        self._symbol_mappings: Dict[str, Dict[str, str]] = {}
        self._last_updated: Optional[datetime] = None
        self._lock = threading.RLock()  # 可重入锁用于线程安全
        self._price_fetcher = get_comprehensive_price_fetcher()
        
        # 初始加载支持的币种
        self.initialize_pairs()
    
    def initialize_pairs(self):
        """
        初始化支持的币种列表
        """
        with self._lock:
            # 从配置中加载基础支持的币种
            self._supported_pairs.update(self.config.SUPPORTED_PAIRS)
            
            # 如果启用了动态获取交易对，则从交易所获取
            if self.config.ENABLE_DYNAMIC_PAIRS_FETCH:
                try:
                    self.fetch_all_exchange_pairs()
                    # 使用更健壮的方法来验证和获取交易对信息
                    self._discover_exchange_pairs()
                except Exception as e:
                    logger.error(f"动态获取交易对失败: {str(e)}")
                    logger.info("继续使用配置中的默认交易对")
            
            self._last_updated = datetime.now()
            logger.info(f"初始化完成，当前支持的交易对数量: {len(self._supported_pairs)}")
    
    def _discover_exchange_pairs(self):
        """
        从交易所发现并验证交易对
        
        这个方法会模拟从多个交易所获取交易对列表，并进行验证和标准化
        """
        # 模拟交易所API调用
        # 在实际实现中，这里应该调用Binance、Coinbase、OKX等交易所的API
        
        # 交易所前缀和符号映射
        exchanges = {
            'binance': ['BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT', 'XRPUSDT'],
            'coinbase': ['BTC-USD', 'ETH-USD', 'SOL-USD', 'ADA-USD', 'DOGE-USD'],
            'okx': ['BTC-USDT', 'ETH-USDT', 'BNB-USDT', 'DOT-USDT', 'LINK-USDT']
        }
        
        for exchange, pairs in exchanges.items():
            for raw_pair in pairs:
                try:
                    # 使用currency_utils进行标准化
                    normalized_pair = normalize_symbol(raw_pair)
                    if normalized_pair:
                        self._supported_pairs.add(normalized_pair)
                        # 缓存符号信息
                        if not hasattr(self, '_symbol_info_cache'):
                            self._symbol_info_cache = {}
                        self._symbol_info_cache[normalized_pair] = {
                            'exchange': exchange,
                            'normalized': normalized_pair,
                            'raw': raw_pair,
                            'last_verified': time.time()
                        }
                except Exception as e:
                    logger.debug(f"处理交易对 {raw_pair} 失败: {e}")
    
    def fetch_all_exchange_pairs(self):
        """
        从所有支持的交易所获取交易对列表
        """
        logger.info("开始从交易所获取交易对列表...")
        
        # 这里我们使用价格获取器作为媒介来获取交易对
        # 实际项目中，可能需要为每个交易所实现专门的交易对获取方法
        
        # 获取基础交易对（BTC、ETH等主流币种）
        base_currencies = self._get_common_base_currencies()
        
        # 为每种计价货币获取交易对
        for quote in self.config.DEFAULT_QUOTE_CURRENCIES:
            logger.info(f"获取以 {quote} 计价的交易对...")
            
            # 对于每种基础货币，尝试构建交易对
            for base in base_currencies:
                # 避免自身交易对（如 BTC/BTC）
                if base == quote:
                    continue
                
                # 构建交易对符号
                symbol = f"{base}/{quote}"
                
                # 验证交易对是否有效（通过尝试获取价格）
                if self._validate_pair(symbol):
                    normalized = normalize_symbol(symbol)
                    self._supported_pairs.add(normalized)
                    
                    # 如果达到最大支持数量，停止添加
                    if len(self._supported_pairs) >= self.config.MAX_SUPPORTED_PAIRS:
                        logger.info(f"已达到最大支持交易对数量: {self.config.MAX_SUPPORTED_PAIRS}")
                        break
            
            if len(self._supported_pairs) >= self.config.MAX_SUPPORTED_PAIRS:
                break
        
        logger.info(f"成功获取 {len(self._supported_pairs)} 个交易对")
    
    def _get_common_base_currencies(self) -> List[str]:
        """
        获取常见的基础货币列表
        
        Returns:
            基础货币列表
        """
        # 主流加密货币列表
        return [
            # 主流币种
            "BTC", "ETH", "BNB", "XRP", "SOL", "ADA", "DOGE", "DOT", "LTC", "LINK",
            "AVAX", "UNI", "ALGO", "ATOM", "BCH", "XLM", "TRX", "MATIC", "ETC", "FIL",
            "VET", "XTZ", "EOS", "NEAR", "ICP", "AAVE", "MKR", "COMP", "SNX", "YFI",
            # 大型稳定币（非USDT，USDT已在计价货币中）
            "USDC", "BUSD", "DAI", "UST",
            # 其他知名币种
            "THETA", "HBAR", "NEO", "ZEC", "ONT", "QTUM", "IOTA", "DASH", "XMR", "MKR"
        ]
    
    def _validate_pair(self, symbol: str) -> bool:
        """
        验证交易对是否有效
        
        Args:
            symbol: 交易对符号
            
        Returns:
            是否有效
        """
        try:
            # 尝试获取一个非常短期的价格数据来验证交易对
            result = self._price_fetcher.get_consensus_price(
                symbol=symbol, 
                days=1, 
                use_mock=False  # 不使用模拟数据进行验证
            )
            
            # 如果获取成功，则认为交易对有效
            return result.get('success', False)
        except Exception as e:
            # 记录错误但不抛出，继续验证其他交易对
            logger.debug(f"验证交易对 {symbol} 失败: {str(e)}")
            return False
    
    def is_pair_supported(self, symbol: str) -> bool:
        """
        检查交易对是否被支持
        
        Args:
            symbol: 交易对符号
            
        Returns:
            是否支持
        """
        normalized = normalize_symbol(symbol)
        with self._lock:
            return normalized in self._supported_pairs
    
    def get_all_pairs(self) -> List[str]:
        """
        获取所有支持的交易对
        
        Returns:
            交易对列表
        """
        with self._lock:
            # 如果列表为空或需要刷新，则重新获取
            if not self._supported_pairs or self._should_refresh():
                self.initialize_pairs()
            
            return list(self._supported_pairs)
    
    def get_currency_info(self, currency: str) -> Dict:
        """
        获取币种信息
        
        Args:
            currency: 币种符号
            
        Returns:
            dict: 币种信息字典
        """
        # 基础信息
        info = {
            'symbol': currency,
            'name': currency,
            'supported': False,
            'verification_status': 'unverified',
            'pairs': [],
            'last_updated': time.time()
        }
        
        # 检查该币种参与的所有交易对
        with self._lock:
            for pair in self._supported_pairs:
                if '/' in pair:
                    base, quote = pair.split('/')
                    if base == currency or quote == currency:
                        info['supported'] = True
                        info['pairs'].append(pair)
                        
                        # 如果有符号信息缓存，更新验证状态
                        if hasattr(self, '_symbol_info_cache') and pair in self._symbol_info_cache:
                            cache_info = self._symbol_info_cache[pair]
                            if base == currency:
                                info['verification_status'] = 'validated' if cache_info.get('is_valid', False) else 'pending'
                                info['last_updated'] = cache_info.get('last_verified', time.time())
        
        # 币种分类
        if currency in {'BTC', 'ETH'}:
            info['category'] = 'major'
        elif currency in {'USDT', 'USDC', 'BUSD', 'DAI'}:
            info['category'] = 'stablecoin'
        elif currency in {'ARB', 'OP', 'METIS', 'ZKS', 'IMX', 'SNX', 'LRC', 'POLYX'}:
            info['category'] = 'layer2'
        elif currency in {'UNI', 'AAVE', 'MKR', 'COMP', 'CRV', 'SUSHI', 'CAKE', '1INCH', 'DYDX', 'BAL'}:
            info['category'] = 'defi'
        elif currency in {'CFX', 'ICP', 'ONT', 'QTUM', 'NKN', 'CELR', 'LUNA', 'KAVA'}:
            info['category'] = 'chinese_related'
        else:
            info['category'] = 'altcoin'
        
        return info
    
    def get_pairs_by_quote(self, quote: str) -> List[str]:
        """
        获取指定计价货币的所有交易对
        
        Args:
            quote: 计价货币
            
        Returns:
            交易对列表
        """
        quote = quote.upper()
        with self._lock:
            return [pair for pair in self._supported_pairs if pair.endswith(f"/{quote}")]
    
    def refresh_pairs(self):
        """
        刷新交易对列表，从交易所更新最新的交易对信息
        
        Returns:
            int: 更新的交易对数量
        """
        start_count = len(self._supported_pairs)
        
        try:
            with self._lock:
                # 重新发现交易对
                self._discover_exchange_pairs()
                
                # 清理过期的缓存
                current_time = time.time()
                if hasattr(self, '_symbol_info_cache'):
                    expired_keys = [k for k, v in self._symbol_info_cache.items() 
                                if current_time - v.get('last_verified', 0) > 3600 * 24]  # 24小时过期
                    
                    for key in expired_keys:
                        del self._symbol_info_cache[key]
                
                new_count = len(self._supported_pairs) - start_count
                logger.info(f"刷新交易对完成，新增 {new_count} 个交易对")
                return new_count
        except Exception as e:
            logger.error(f"刷新交易对失败: {e}")
            return 0
    
    def add_pair(self, symbol: str) -> bool:
        """
        添加新的交易对
        
        Args:
            symbol: 交易对符号
            
        Returns:
            是否添加成功
        """
        try:
            # 导入标准化工具
            from ..utils.currency_utils import normalize_symbol, parse_symbol
            
            # 标准化交易对
            normalized = normalize_symbol(symbol)
            if not normalized:
                logger.error(f"无法标准化交易对: {symbol}")
                return False
            
            # 解析交易对获取基础货币和计价货币
            if '/' in normalized:
                base, quote = normalized.split('/')
            else:
                logger.error(f"无法解析交易对: {normalized}")
                return False
            
            # 验证交易对的有效性
            is_valid = self._validate_pair(normalized)
            
            with self._lock:
                if len(self._supported_pairs) >= self.config.MAX_SUPPORTED_PAIRS:
                    logger.warning(f"已达到最大支持交易对数量: {self.config.MAX_SUPPORTED_PAIRS}")
                    return False
                
                # 添加到支持列表
                self._supported_pairs.add(normalized)
                
                # 初始化符号信息缓存
                if not hasattr(self, '_symbol_info_cache'):
                    self._symbol_info_cache = {}
                
                # 更新符号信息缓存
                self._symbol_info_cache[normalized] = {
                    'base': base,
                    'quote': quote,
                    'normalized': normalized,
                    'is_valid': is_valid,
                    'last_verified': time.time()
                }
                
                self._last_updated = datetime.now()
                logger.info(f"成功添加交易对: {normalized} (验证状态: {'有效' if is_valid else '待验证'})")
                return True
        except Exception as e:
            logger.error(f"添加交易对 {symbol} 失败: {e}")
            return False
            
    def _validate_pair(self, symbol: str) -> bool:
        """
        验证交易对是否有效
        
        Args:
            symbol: 交易对符号
            
        Returns:
            是否有效
        """
        try:
            # 尝试获取一个非常短期的价格数据来验证交易对
            result = self._price_fetcher.get_consensus_price(
                symbol=symbol, 
                days=1, 
                use_mock=False  # 不使用模拟数据进行验证
            )
            
            # 如果获取成功，则认为交易对有效
            return result.get('success', False)
        except Exception as e:
            # 记录错误但不抛出，继续验证其他交易对
            logger.debug(f"验证交易对 {symbol} 失败: {str(e)}")
            return False
    
    def _should_refresh(self) -> bool:
        """
        检查是否应该刷新交易对列表
        
        Returns:
            是否应该刷新
        """
        if not self._last_updated:
            return True
        
        # 如果距离上次更新超过24小时，则刷新
        return (datetime.now() - self._last_updated) > timedelta(hours=24)
    
    def refresh_pairs(self):
        """
        手动刷新交易对列表
        """
        logger.info("手动刷新交易对列表...")
        self.initialize_pairs()
    
    def get_symbol_info(self, symbol: str) -> Dict[str, str]:
        """
        获取交易对的详细信息
        
        Args:
            symbol: 交易对符号
            
        Returns:
            交易对信息
        """
        normalized = normalize_symbol(symbol)
        
        # 解析交易对
        if '/' in normalized:
            base, quote = normalized.split('/')
        else:
            base, quote = normalized, ''
        
        return {
            'symbol': normalized,
            'base': base,
            'quote': quote,
            'supported': self.is_pair_supported(normalized)
        }


# 创建单例实例
_currency_service = None


def get_currency_service(config=None) -> CurrencyService:
    """
    获取币种服务实例
    
    Args:
        config: 配置对象
        
    Returns:
        CurrencyService实例
    """
    global _currency_service
    
    if _currency_service is None:
        if config is None:
            raise ValueError("首次调用必须提供配置对象")
        _currency_service = CurrencyService(config)
    
    return _currency_service