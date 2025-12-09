#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
高级历史价格获取模块
支持多数据源轮巡、故障转移和数据验证
"""

import time
import requests
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import pandas as pd

from ..utils.exceptions import DataFetchError, SourceValidationError

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AdvancedPriceFetcher:
    """
    高级价格获取器，支持多数据源轮巡和故障转移
    """
    
    def __init__(self, config: Optional[Dict] = None):
        """
        初始化价格获取器
        
        Args:
            config: 配置字典，包含数据源设置
        """
        self.config = config or {}
        self.data_sources = self._initialize_data_sources()
        self.retry_settings = self._get_retry_settings()
        self.last_fetch_time = {}
        
    def _initialize_data_sources(self) -> List[Dict]:
        """
        初始化数据源配置
        
        Returns:
            数据源配置列表
        """
        # 默认数据源配置
        default_sources = [
            {
                'id': 'coingecko',
                'type': 'aggregator',
                'priority': 1,
                'enabled': True,
                'rate_limit': 10,  # 每分钟请求数
                'api_url': 'https://api.coingecko.com/api/v3',
                'endpoints': {
                    'historical': '/coins/{coin_id}/market_chart',
                    'current': '/simple/price'
                }
            },
            {
                'id': 'cryptocompare',
                'type': 'aggregator',
                'priority': 2,
                'enabled': True,
                'rate_limit': 30,
                'api_url': 'https://min-api.cryptocompare.com/data',
                'endpoints': {
                    'historical': '/histohour',
                    'current': '/price'
                }
            },
            {
                'id': 'binance',
                'type': 'exchange',
                'priority': 3,
                'enabled': True,
                'rate_limit': 1200,
                'api_url': 'https://api.binance.com/api/v3',
                'endpoints': {
                    'historical': '/klines',
                    'current': '/ticker/price'
                }
            },
            {
                'id': 'coinbase',
                'type': 'exchange',
                'priority': 4,
                'enabled': True,
                'rate_limit': 10,
                'api_url': 'https://api.coinbase.com/v2',
                'endpoints': {
                    'historical': '/prices/{pair}/historic',
                    'current': '/prices/{pair}/spot'
                }
            }
        ]
        
        # 合并配置文件中的数据源
        config_sources = self.config.get('data_sources', [])
        
        # 如果配置中有数据源，使用配置的，否则使用默认的
        if config_sources:
            # 按优先级排序
            config_sources.sort(key=lambda x: x.get('priority', 999))
            return config_sources
        
        return default_sources
    
    def _get_retry_settings(self) -> Dict:
        """
        获取重试设置
        
        Returns:
            重试设置字典
        """
        return {
            'max_retries': self.config.get('max_retries', 3),
            'retry_delay': self.config.get('retry_delay', 2),  # 秒
            'backoff_factor': self.config.get('backoff_factor', 1.5)
        }
    
    def _check_rate_limit(self, source_id: str) -> bool:
        """
        检查速率限制
        
        Args:
            source_id: 数据源ID
            
        Returns:
            是否允许请求
        """
        now = time.time()
        last_time = self.last_fetch_time.get(source_id, 0)
        
        # 获取数据源的速率限制
        source = next((s for s in self.data_sources if s['id'] == source_id), None)
        if not source:
            return True
        
        rate_limit = source.get('rate_limit', 60)
        min_interval = 60 / rate_limit  # 两次请求的最小间隔（秒）
        
        if now - last_time < min_interval:
            # 需要等待
            wait_time = min_interval - (now - last_time)
            time.sleep(wait_time)
            
        # 更新最后请求时间
        self.last_fetch_time[source_id] = time.time()
        return True
    
    def get_historical_lowest_price(self, symbol: str, days: int = 1) -> Tuple[Optional[float], str]:
        """
        获取历史最低价，支持多数据源轮巡
        
        Args:
            symbol: 交易对符号，如 'BTC/USDT'
            days: 天数，默认为1天
            
        Returns:
            (最低价, 数据源ID) 的元组，如果获取失败则返回 (None, "error")
        """
        logger.info(f"正在获取 {symbol} 的历史最低价 (过去{days}天)")
        
        # 尝试所有启用的数据源，按优先级排序
        enabled_sources = [s for s in self.data_sources if s.get('enabled', True)]
        enabled_sources.sort(key=lambda x: x.get('priority', 999))
        
        all_errors = []
        
        for source in enabled_sources:
            source_id = source['id']
            source_type = source['type']
            
            try:
                logger.info(f"尝试从数据源 {source_id} 获取 {symbol} 的历史数据")
                
                # 检查速率限制
                self._check_rate_limit(source_id)
                
                # 根据数据源类型调用不同的获取方法
                if source_type == 'aggregator':
                    lowest_price = self._fetch_from_aggregator(source, symbol, days)
                elif source_type == 'exchange':
                    lowest_price = self._fetch_from_exchange(source, symbol, days)
                else:
                    logger.warning(f"未知的数据源类型: {source_type}")
                    continue
                
                if lowest_price is not None:
                    logger.info(f"成功从 {source_id} 获取到 {symbol} 的最低价: {lowest_price}")
                    return (lowest_price, source_id)
                
            except Exception as e:
                error_msg = f"从 {source_id} 获取数据失败: {str(e)}"
                logger.error(error_msg)
                all_errors.append(error_msg)
                
                # 重试机制
                retry_count = 0
                max_retries = self.retry_settings['max_retries']
                retry_delay = self.retry_settings['retry_delay']
                backoff_factor = self.retry_settings['backoff_factor']
                
                while retry_count < max_retries:
                    try:
                        retry_count += 1
                        wait_time = retry_delay * (backoff_factor ** (retry_count - 1))
                        logger.info(f"正在重试第 {retry_count}/{max_retries} 次，等待 {wait_time:.2f}秒")
                        time.sleep(wait_time)
                        
                        self._check_rate_limit(source_id)
                        
                        if source_type == 'aggregator':
                            lowest_price = self._fetch_from_aggregator(source, symbol, days)
                        elif source_type == 'exchange':
                            lowest_price = self._fetch_from_exchange(source, symbol, days)
                        
                        if lowest_price is not None:
                            logger.info(f"重试成功，从 {source_id} 获取到 {symbol} 的最低价: {lowest_price}")
                            return (lowest_price, source_id)
                            
                    except Exception as retry_e:
                        logger.error(f"第 {retry_count} 次重试失败: {str(retry_e)}")
        
        # 所有数据源都失败
        error_msg = f"所有数据源获取 {symbol} 历史最低价失败: {'; '.join(all_errors)}"
        logger.error(error_msg)
        return (None, "error")
    
    def _fetch_from_aggregator(self, source: Dict, symbol: str, days: int) -> Optional[float]:
        """
        从聚合平台获取当前价格
        """
        source_id = source['id']
        
        if source_id == 'coingecko':
            return self._fetch_current_from_coingecko(symbol)
        elif source_id == 'cryptocompare':
            return self._fetch_current_from_cryptocompare(symbol)
        
        return None
    
    def _fetch_from_exchange(self, source: Dict, symbol: str, days: int) -> Optional[float]:
        """
        从交易所获取当前价格
        """
        source_id = source['id']
        
        if source_id == 'binance':
            return self._fetch_current_from_binance(symbol)
        elif source_id == 'coinbase':
            return self._fetch_current_from_coinbase(symbol)
        
        return None
    
    def _fetch_current_from_coingecko(self, symbol: str) -> Optional[float]:
        """
        从CoinGecko获取当前价格
        """
        try:
            # 映射交易对到CoinGecko的ID
            coin_map = {
                'BTC/USDT': 'bitcoin',
                'ETH/USDT': 'ethereum',
                'BTC/USD': 'bitcoin',
                'ETH/USD': 'ethereum'
            }
            
            coin_id = coin_map.get(symbol, symbol.split('/')[0].lower())
            vs_currency = symbol.split('/')[1].lower()
            
            # 对于USDT，使用usd
            if vs_currency == 'usdt':
                vs_currency = 'usd'
            
            url = 'https://api.coingecko.com/api/v3/simple/price'
            params = {
                'ids': coin_id,
                'vs_currencies': vs_currency,
                'include_last_updated_at': 'true'
            }
            
            # 尝试添加API密钥（如果配置了）
            api_key = self.config.get('api_keys', {}).get('coingecko')
            headers = {}
            if api_key:
                headers['x-cg-api-key'] = api_key
            
            response = requests.get(url, params=params, headers=headers, timeout=15)
            
            if response.status_code == 401:
                # 尝试使用公开API（有限制但可能工作）
                logger.warning("CoinGecko API密钥无效或过期，尝试使用公开API")
                response = requests.get(url, params=params, timeout=15)
            
            response.raise_for_status()
            
            data = response.json()
            if coin_id not in data:
                return None
            px = data[coin_id].get(vs_currency)
            return float(px) if px else None
            
        except requests.exceptions.RequestException as e:
            logger.error(f"CoinGecko API请求失败: {str(e)}")
            # 尝试使用另一个端点
            try:
                url = 'https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart/range'.format(coin_id=coin_id)
                
                # 计算时间戳
                to_timestamp = int(time.time())
                from_timestamp = to_timestamp - (days * 24 * 60 * 60)
                
                params = {
                    'vs_currency': vs_currency,
                    'from': from_timestamp,
                    'to': to_timestamp
                }
                
                response = requests.get(url, params=params, headers=headers, timeout=15)
                response.raise_for_status()
                
                data = response.json()
                prices = data.get('prices', [])
                
                if prices:
                    lowest_price = min(price[1] for price in prices)
                    return lowest_price
            
            except Exception as e2:
                logger.error(f"CoinGecko备用端点也失败: {str(e2)}")
                
        except Exception as e:
            logger.error(f"CoinGecko处理失败: {str(e)}")
            
        return None
    
    def _fetch_current_from_cryptocompare(self, symbol: str) -> Optional[float]:
        """
        从CryptoCompare获取当前价格
        """
        try:
            from_currency = symbol.split('/')[0]
            to_currency = symbol.split('/')[1]
            url = 'https://min-api.cryptocompare.com/data/price'
            params = {
                'fsym': from_currency,
                'tsyms': to_currency
            }
            
            # 添加API密钥（如果有）
            api_key = self.config.get('api_keys', {}).get('cryptocompare')
            if api_key:
                params['api_key'] = api_key
            
            response = requests.get(url, params=params, timeout=15)
            response.raise_for_status()
            
            data = response.json()
            px = data.get(to_currency)
            return float(px) if px else None
            
        except Exception as e:
            logger.error(f"CryptoCompare获取失败: {str(e)}")
            
        return None
    
    def _fetch_current_from_binance(self, symbol: str) -> Optional[float]:
        """
        从Binance获取当前价格
        """
        try:
            # 转换交易对格式
            binance_symbol = symbol.replace('/', '').upper()
            url = 'https://api.binance.com/api/v3/ticker/price'
            params = { 'symbol': binance_symbol }
            response = requests.get(url, params=params, timeout=15)
            response.raise_for_status()
            data = response.json()
            px = data.get('price')
            return float(px) if px else None
        except Exception as e:
            logger.error(f"Binance获取失败: {str(e)}")
        return None
    
    def _fetch_current_from_coinbase(self, symbol: str) -> Optional[float]:
        """
        从Coinbase获取当前价格
        """
        try:
            # 转换交易对格式
            coinbase_pair = symbol.lower().replace('/', '-')
            
            # 获取当前价格
            url = f"https://api.coinbase.com/v2/prices/{coinbase_pair}/spot"
            response = requests.get(url, timeout=15)
            response.raise_for_status()
            
            current_price = float(response.json()['data']['amount'])
            return current_price
        
        except Exception as e:
            logger.error(f"Coinbase获取失败: {str(e)}")
        
        return None
    
    def validate_price_data(self, price: float, symbol: str, source_id: str) -> bool:
        """
        验证价格数据的合理性
        
        Args:
            price: 价格数据
            symbol: 交易对
            source_id: 数据源ID
            
        Returns:
            是否有效
        """
        # 基本验证
        if price is None or not isinstance(price, (int, float)):
            return False
        
        if price <= 0:
            return False
        
        # 价格范围验证（根据不同币种设置合理范围）
        price_ranges = {
            'BTC': (1000, 1000000),  # 比特币价格范围
            'ETH': (100, 100000),    # 以太坊价格范围
            'default': (0.0001, 1000000)  # 默认范围
        }
        
        base_coin = symbol.split('/')[0]
        price_range = price_ranges.get(base_coin, price_ranges['default'])
        
        if not (price_range[0] <= price <= price_range[1]):
            logger.warning(f"价格 {price} 超出 {symbol} 的合理范围 {price_range}")
            return False
        
        logger.info(f"价格数据验证通过: {symbol} = {price} 来自 {source_id}")
        return True
    
    def get_consensus_price(self, symbol: str, days: int = 1) -> Dict[str, Any]:
        """
        获取共识价格，通过多个数据源的结果进行验证和确认
        
        Args:
            symbol: 交易对
            days: 天数
            
        Returns:
            包含共识价格信息的字典
        """
        logger.info(f"正在获取 {symbol} 的共识价格")
        
        # 获取所有数据源的价格
        prices = []
        sources_used = []
        
        enabled_sources = [s for s in self.data_sources if s.get('enabled', True)]
        
        for source in enabled_sources:
            try:
                self._check_rate_limit(source['id'])
                
                if source['type'] == 'aggregator':
                    price = self._fetch_from_aggregator(source, symbol, days)
                else:
                    price = self._fetch_from_exchange(source, symbol, days)
                
                if price and self.validate_price_data(price, symbol, source['id']):
                    prices.append(price)
                    sources_used.append(source['id'])
                    logger.info(f"从 {source['id']} 获取有效价格: {price}")
                    
            except Exception as e:
                logger.error(f"获取 {source['id']} 价格时出错: {str(e)}")
        
        if not prices:
            logger.error(f"无法从任何数据源获取有效的 {symbol} 价格")
            return {
                'success': False,
                'symbol': symbol,
                'error': '无法获取有效价格数据',
                'sources_used': []
            }
        
        # 计算共识价格（移除异常值后取平均）
        # 使用四分位距法移除异常值
        df = pd.DataFrame({'price': prices})
        q1 = df['price'].quantile(0.25)
        q3 = df['price'].quantile(0.75)
        iqr = q3 - q1
        
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr
        
        filtered_prices = df[(df['price'] >= lower_bound) & (df['price'] <= upper_bound)]['price'].tolist()
        
        if not filtered_prices:
            # 如果全部被过滤，使用原始数据
            filtered_prices = prices
            logger.warning(f"所有价格都被视为异常值，使用原始数据")
        
        consensus_price = sum(filtered_prices) / len(filtered_prices)
        
        return {
            'success': True,
            'symbol': symbol,
            'consensus_price': consensus_price,
            'sources_used': sources_used,
            'price_count': len(prices),
            'filtered_price_count': len(filtered_prices),
            'min_price': min(prices),
            'max_price': max(prices),
            'timestamp': datetime.now().isoformat()
        }

# 全局实例
_advanced_price_fetcher = None

def get_advanced_price_fetcher(config: Optional[Dict] = None) -> AdvancedPriceFetcher:
    """
    获取高级价格获取器的单例实例
    
    Args:
        config: 配置字典
        
    Returns:
        AdvancedPriceFetcher实例
    """
    global _advanced_price_fetcher
    
    if _advanced_price_fetcher is None:
        _advanced_price_fetcher = AdvancedPriceFetcher(config)
    elif config:
        # 如果提供了新配置，更新实例
        _advanced_price_fetcher.config.update(config)
    
    return _advanced_price_fetcher
