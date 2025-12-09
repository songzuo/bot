#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
综合价格获取模块
支持多数据源轮巡、故障转移和数据验证
整合全球数据源和中国地区数据源
增强版支持数据源统计、健康检查和动态刷新
"""

import time
import requests
import logging
import threading
from typing import Dict, List, Optional, Any, Tuple, Set
from datetime import datetime, timedelta
import pandas as pd
import random
from collections import defaultdict

from ..utils.exceptions import DataFetchError, SourceValidationError
from ..utils.data_validation import get_data_validator, get_error_handler, DataConsistencyValidator, ErrorHandler
from .advanced_price_fetcher import AdvancedPriceFetcher

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ComprehensivePriceFetcher(AdvancedPriceFetcher):
    """
    综合价格获取器，继承自AdvancedPriceFetcher
    添加中国地区数据源支持和增强的数据验证机制
    """
    
    def __init__(self, config: Optional[Dict] = None):
        """
        初始化综合价格获取器
        
        Args:
            config: 配置字典，包含数据源设置
        """
        super().__init__(config)
        logger.info("初始化综合价格获取器，添加中国地区数据源支持")
        
        # 扩展数据源配置，添加中国地区数据源
        self._extend_with_china_sources()
        
        # 初始化数据验证器和错误处理器
        self.validator = get_data_validator(config)
        self.error_handler = get_error_handler(self.validator)
        
        # 配置数据验证阈值
        self.validation_config = config.get('validation', {})
        
        # 初始化统计锁
        self.statistics_lock = threading.RLock()
        
        # 初始化数据源统计信息
        self._initialize_source_statistics()
        
        logger.info("数据验证和错误处理机制已初始化")
    
    def _initialize_source_statistics(self):
        """
        初始化数据源统计信息
        跟踪每个数据源的请求次数、成功次数、失败次数、平均响应时间等
        """
        # 从data_sources中获取所有源ID
        all_source_ids = {source['id'] for source in self.data_sources}
        
        # 统计数据结构
        self.source_statistics = {
            source_id: {
                'requests': 0,
                'successes': 0,
                'failures': 0,
                'total_response_time': 0.0,
                'avg_response_time': 0.0,
                'error_codes': defaultdict(int),
                'last_success': None,
                'last_failure': None,
                'consecutive_failures': 0,
                'last_checked': datetime.now().isoformat(),
                'health_status': 'unknown'  # unknown, healthy, warning, critical
            } for source_id in all_source_ids
        }
        
        # 全局统计
        self.global_statistics = {
            'total_requests': 0,
            'total_successes': 0,
            'total_failures': 0,
            'start_time': datetime.now().isoformat(),
            'last_reset_time': datetime.now().isoformat()
        }
        
        logger.info("数据源统计信息初始化完成")
    
    def update_source_statistics(self, source_id: str, success: bool, 
                               response_time: float = 0, error_code: Optional[str] = None):
        """
        更新数据源统计信息
        
        Args:
            source_id: 数据源ID
            success: 是否成功
            response_time: 响应时间（秒）
            error_code: 错误码（如果失败）
        """
        with self.statistics_lock:
            # 更新特定数据源的统计信息
            if source_id in self.source_statistics:
                stats = self.source_statistics[source_id]
                stats['requests'] += 1
                stats['total_response_time'] += response_time
                
                if success:
                    stats['successes'] += 1
                    stats['consecutive_failures'] = 0
                    stats['last_success'] = datetime.now().isoformat()
                    
                    # 更新健康状态
                    if stats['failures'] == 0:
                        stats['health_status'] = 'healthy'
                    elif stats['failures'] / stats['requests'] < 0.1:
                        stats['health_status'] = 'healthy'
                    elif stats['failures'] / stats['requests'] < 0.3:
                        stats['health_status'] = 'warning'
                else:
                    stats['failures'] += 1
                    stats['consecutive_failures'] += 1
                    stats['last_failure'] = datetime.now().isoformat()
                    
                    # 记录错误码
                    if error_code:
                        stats['error_codes'][error_code] += 1
                    
                    # 更新健康状态
                    if stats['consecutive_failures'] > 5 or stats['failures'] / stats['requests'] > 0.5:
                        stats['health_status'] = 'critical'
                    elif stats['failures'] / stats['requests'] > 0.1:
                        stats['health_status'] = 'warning'
                
                # 更新平均响应时间
                if stats['requests'] > 0:
                    stats['avg_response_time'] = stats['total_response_time'] / stats['requests']
                
                stats['last_checked'] = datetime.now().isoformat()
            
            # 更新全局统计
            self.global_statistics['total_requests'] += 1
            if success:
                self.global_statistics['total_successes'] += 1
            else:
                self.global_statistics['total_failures'] += 1
    
    def _calculate_uptime(self) -> Dict[str, Any]:
        """
        计算系统运行时间
        
        Returns:
            运行时间信息
        """
        start_time = datetime.fromisoformat(self.global_statistics['start_time'])
        current_time = datetime.now()
        
        uptime_delta = current_time - start_time
        total_seconds = uptime_delta.total_seconds()
        
        hours = int(total_seconds // 3600)
        minutes = int((total_seconds % 3600) // 60)
        seconds = int(total_seconds % 60)
        
        return {
            'total_seconds': round(total_seconds, 2),
            'formatted': f"{hours}h {minutes}m {seconds}s",
            'start_time': self.global_statistics['start_time'],
            'last_reset_time': self.global_statistics['last_reset_time']
        }
        
    def _extend_with_china_sources(self):
        """
        扩展数据源配置，添加中国地区数据源
        """
        # 添加中国地区数据源
        china_sources = [
            {
                'id': 'itick',
                'type': 'aggregator',
                'priority': 5,
                'enabled': True,
                'rate_limit': 15,
                'api_url': 'https://api.itick.com',
                'endpoints': {
                    'historical': '/v1/crypto/historical',
                    'current': '/v1/crypto/latest'
                }
            },
            {
                'id': 'tsanghi',  # 沧海数据
                'type': 'aggregator',
                'priority': 6,
                'enabled': True,
                'rate_limit': 10,
                'api_url': 'https://tsanghi.com/api/fin',
                'endpoints': {
                    'historical': '/crypto/daily',
                    'current': '/crypto/quote'
                }
            },
            {
                'id': 'infoway',
                'type': 'aggregator',
                'priority': 7,
                'enabled': True,
                'rate_limit': 20,
                'api_url': 'https://api.infoway.com',
                'endpoints': {
                    'historical': '/v1/crypto/history',
                    'current': '/v1/crypto/price'
                }
            },
            {
                'id': 'okx',  # 欧易交易所，国内可访问
                'type': 'exchange',
                'priority': 8,
                'enabled': True,
                'rate_limit': 60,
                'api_url': 'https://www.okx.com/api/v5',
                'endpoints': {
                    'historical': '/market/history-candles',
                    'current': '/market/ticker'
                }
            },
            {
                'id': 'huobi',  # 火币交易所，国内可访问
                'type': 'exchange',
                'priority': 9,
                'enabled': True,
                'rate_limit': 60,
                'api_url': 'https://api.huobi.pro',
                'endpoints': {
                    'historical': '/market/history/kline',
                    'current': '/market/detail/merged'
                }
            }
        ]
        
        # 将中国地区数据源添加到现有数据源列表
        # 先过滤掉可能已存在的相同ID的数据源
        existing_ids = {source['id'] for source in self.data_sources}
        new_sources = [source for source in china_sources if source['id'] not in existing_ids]
        
        # 添加新数据源
        self.data_sources.extend(new_sources)
        
        # 按优先级重新排序
        self.data_sources.sort(key=lambda x: x.get('priority', 999))
        
        logger.info(f"已添加 {len(new_sources)} 个中国地区数据源")
        logger.info(f"当前可用数据源: {', '.join([s['id'] for s in self.data_sources if s.get('enabled', True)])}")
    
    def _fetch_from_aggregator(self, source: Dict, symbol: str, days: int) -> Optional[float]:
        """
        从聚合平台获取历史数据，扩展支持中国地区数据源
        
        Args:
            source: 数据源配置
            symbol: 交易对
            days: 天数
            
        Returns:
            最低价，如果失败返回None
        """
        source_id = source['id']
        
        # 定义获取函数
        def fetch_with_super():
            return super()._fetch_from_aggregator(source, symbol, days)
        
        def fetch_from_itick():
            return self._fetch_from_itick(symbol, days)
        
        def fetch_from_tsanghi():
            return self._fetch_from_tsanghi(symbol, days)
        
        def fetch_from_infoway():
            return self._fetch_from_infoway(symbol, days)
        
        # 确定要使用的函数
        if source_id in ['coingecko', 'cryptocompare']:
            success, result = self.error_handler.handle_request_with_retry(
                fetch_with_super, source_id=source_id,
                max_retries=self.config.get('max_retries', 3)
            )
            if success:
                return result
        elif source_id == 'itick':
            success, result = self.error_handler.handle_request_with_retry(
                fetch_from_itick, source_id=source_id,
                max_retries=self.config.get('max_retries', 3)
            )
            if success:
                return result
        elif source_id == 'tsanghi':
            success, result = self.error_handler.handle_request_with_retry(
                fetch_from_tsanghi, source_id=source_id,
                max_retries=self.config.get('max_retries', 3)
            )
            if success:
                return result
        elif source_id == 'infoway':
            success, result = self.error_handler.handle_request_with_retry(
                fetch_from_infoway, source_id=source_id,
                max_retries=self.config.get('max_retries', 3)
            )
            if success:
                return result
        
        return None
    
    def _fetch_from_exchange(self, source: Dict, symbol: str, days: int) -> Optional[float]:
        """
        从交易所获取历史数据，扩展支持中国地区交易所
        
        Args:
            source: 数据源配置
            symbol: 交易对
            days: 天数
            
        Returns:
            最低价，如果失败返回None
        """
        source_id = source['id']
        
        # 定义获取函数
        def fetch_with_super():
            return super()._fetch_from_exchange(source, symbol, days)
        
        def fetch_from_okx():
            return self._fetch_current_from_okx(symbol)
        
        def fetch_from_huobi():
            return self._fetch_current_from_huobi(symbol)
        
        # 确定要使用的函数
        if source_id in ['binance', 'coinbase']:
            success, result = self.error_handler.handle_request_with_retry(
                fetch_with_super, source_id=source_id,
                max_retries=self.config.get('max_retries', 3)
            )
            if success:
                return result
        elif source_id == 'okx':
            success, result = self.error_handler.handle_request_with_retry(
                fetch_from_okx, source_id=source_id,
                max_retries=self.config.get('max_retries', 3)
            )
            if success:
                return result
        elif source_id == 'huobi':
            success, result = self.error_handler.handle_request_with_retry(
                fetch_from_huobi, source_id=source_id,
                max_retries=self.config.get('max_retries', 3)
            )
            if success:
                return result
        
        return None
    
    def _fetch_from_itick(self, symbol: str, days: int) -> Optional[float]:
        """
        从iTick获取历史数据
        """
        try:
            logger.info(f"尝试从iTick获取 {symbol} 的历史数据")
            
            # 获取API密钥
            api_key = self.config.get('api_keys', {}).get('itick', 'demo_key')
            
            # 转换交易对格式
            base, quote = symbol.split('/')
            
            # 计算日期范围
            end_date = datetime.now().strftime('%Y-%m-%d')
            start_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
            
            url = f"https://api.itick.com/v1/crypto/historical"
            params = {
                'symbol': base,
                'currency': quote,
                'start_date': start_date,
                'end_date': end_date,
                'interval': 'daily',
                'api_key': api_key
            }
            
            # 添加请求头，模拟浏览器行为
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Content-Type': 'application/json'
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=20)
            
            # 处理响应
            if response.status_code == 401:
                logger.warning("iTick API密钥无效或不可用")
                return None
            
            response.raise_for_status()
            
            data = response.json()
            
            if 'data' not in data or not data['data']:
                logger.warning(f"iTick未返回 {symbol} 的数据")
                return None
            
            # 找出最低价
            prices = [entry.get('low', entry.get('price', 0)) for entry in data['data'] if entry.get('low') or entry.get('price')]
            if prices:
                return min(prices)
            
        except requests.exceptions.RequestException as e:
            logger.error(f"iTick API请求失败: {str(e)}")
        except Exception as e:
            logger.error(f"iTick处理失败: {str(e)}")
        
        # 失败则返回None
        return None
    
    def _fetch_from_tsanghi(self, symbol: str, days: int) -> Optional[float]:
        """
        从沧海数据获取历史数据
        """
        try:
            logger.info(f"尝试从沧海数据获取 {symbol} 的历史数据")
            
            # 获取API密钥
            api_key = self.config.get('api_keys', {}).get('tsanghi', 'demo_token')
            
            # 转换交易对格式
            base, quote = symbol.split('/')
            
            # 计算日期范围
            end_date = datetime.now().strftime('%Y-%m-%d')
            start_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
            
            url = f"https://tsanghi.com/api/fin/crypto/daily"
            params = {
                'token': api_key,
                'ticker': base,
                'currency': quote,
                'start_date': start_date,
                'end_date': end_date
            }
            
            # 添加请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Content-Type': 'application/json'
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=20)
            
            if response.status_code != 200:
                logger.warning(f"沧海数据返回非200状态码: {response.status_code}")
                return None
            
            data = response.json()
            
            if not data:
                logger.warning(f"沧海数据未返回 {symbol} 的数据")
                return None
            
            # 找出最低价
            prices = [entry.get('low', entry.get('price', 0)) for entry in data if entry.get('low') or entry.get('price')]
            if prices:
                return min(prices)
            
        except requests.exceptions.RequestException as e:
            logger.error(f"沧海数据API请求失败: {str(e)}")
        except Exception as e:
            logger.error(f"沧海数据处理失败: {str(e)}")
        
        # 失败则返回None
        return None
    
    def _fetch_from_infoway(self, symbol: str, days: int) -> Optional[float]:
        """
        从Infoway获取历史数据
        """
        try:
            logger.info(f"尝试从Infoway获取 {symbol} 的历史数据")
            
            # 获取API密钥
            api_key = self.config.get('api_keys', {}).get('infoway', 'demo_key')
            
            # 转换交易对格式
            base, quote = symbol.split('/')
            
            # 计算时间戳
            end_timestamp = int(time.time())
            start_timestamp = end_timestamp - (days * 24 * 60 * 60)
            
            url = f"https://api.infoway.com/v1/crypto/history"
            params = {
                'symbol': f"{base}{quote}",
                'from': start_timestamp,
                'to': end_timestamp,
                'interval': 'day',
                'apikey': api_key
            }
            
            # 添加请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Content-Type': 'application/json'
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=20)
            
            if response.status_code != 200:
                logger.warning(f"Infoway返回非200状态码: {response.status_code}")
                return None
            
            data = response.json()
            
            if 'data' not in data or not data['data']:
                logger.warning(f"Infoway未返回 {symbol} 的数据")
                return None
            
            # 找出最低价
            prices = [entry.get('low', entry.get('price', 0)) for entry in data['data'] if entry.get('low') or entry.get('price')]
            if prices:
                return min(prices)
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Infoway API请求失败: {str(e)}")
        except Exception as e:
            logger.error(f"Infoway处理失败: {str(e)}")
        
        # 失败则返回None
        return None
    
    def _fetch_from_okx(self, symbol: str, days: int) -> Optional[float]:
        """
        从OKX交易所获取历史数据
        """
        try:
            logger.info(f"尝试从OKX获取 {symbol} 的历史数据")
            
            # 转换交易对格式
            okx_symbol = symbol.replace('/', '-').upper()
            
            # 计算时间戳
            end_time = int(time.time() * 1000)
            start_time = end_time - (days * 24 * 60 * 60 * 1000)
            
            # 计算需要的K线数量
            limit = days * 24
            if limit > 100:
                limit = 100  # OKX的限制
            
            url = f"https://www.okx.com/api/v5/market/history-candles"
            params = {
                'instId': okx_symbol,
                'bar': '1H',
                'after': start_time,
                'before': end_time,
                'limit': limit
            }
            
            # 添加请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=20)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('code') != '0' or not data.get('data'):
                logger.warning(f"OKX返回错误或无数据: {data.get('msg')}")
                return None
            
            klines = data['data']
            
            if not klines:
                logger.warning(f"OKX未返回 {symbol} 的K线数据")
                return None
            
            # 找出最低价 (OKX K线格式: [timestamp, open, high, low, close, volume, ...])
            lowest_price = min(float(kline[3]) for kline in klines)
            return lowest_price
            
        except requests.exceptions.RequestException as e:
            logger.error(f"OKX API请求失败: {str(e)}")
        except Exception as e:
            logger.error(f"OKX处理失败: {str(e)}")
        
        return None
    
    def _fetch_from_huobi(self, symbol: str, days: int) -> Optional[float]:
        """
        从火币交易所获取历史数据
        """
        try:
            logger.info(f"尝试从火币获取 {symbol} 的历史数据")
            
            # 转换交易对格式
            huobi_symbol = symbol.replace('/', '').lower()
            
            # 计算时间戳
            end_time = int(time.time() * 1000)
            start_time = end_time - (days * 24 * 60 * 60 * 1000)
            
            # 计算需要的K线数量
            limit = days * 24
            if limit > 2000:
                limit = 2000  # 火币的限制
            
            url = f"https://api.huobi.pro/market/history/kline"
            params = {
                'symbol': huobi_symbol,
                'period': '1hour',
                'from': start_time,
                'to': end_time,
                'size': limit
            }
            
            # 添加请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=20)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('status') != 'ok' or not data.get('data'):
                logger.warning(f"火币返回错误或无数据: {data.get('err-msg')}")
                return None
            
            klines = data['data']
            
            if not klines:
                logger.warning(f"火币未返回 {symbol} 的K线数据")
                return None
            
            # 找出最低价 (火币K线格式: {"id": timestamp, "open": float, "high": float, "low": float, "close": float, ...})
            lowest_price = min(float(kline['low']) for kline in klines)
            return lowest_price
            
        except requests.exceptions.RequestException as e:
            logger.error(f"火币API请求失败: {str(e)}")
        except Exception as e:
            logger.error(f"火币处理失败: {str(e)}")
        
        return None
    
    def _mock_price_for_source(self, symbol: str, source_id: str) -> Optional[float]:
        logger.warning(f"模拟数据已禁用: {source_id} {symbol}")
        self.validator.register_error(source_id, 'mock_data_disabled', '模拟数据功能已禁用')
        return None
    
    def get_consensus_price_with_regional_focus(self, symbol: str, days: int = 1, region: Optional[str] = None) -> Dict[str, Any]:
        """
        获取特定地区的共识价格
        
        Args:
            symbol: 交易对
            days: 天数
            region: 地区，可选值: 'global', 'china', None(使用所有数据源)
            
        Returns:
            包含共识价格信息的字典
        """
        logger.info(f"正在获取 {symbol} 的{'全球' if region == 'global' else '中国地区' if region == 'china' else '所有地区'}共识价格")
        
        # 筛选数据源
        enabled_sources = [s for s in self.data_sources if s.get('enabled', True)]
        
        if region:
            if region == 'china':
                # 只使用中国地区数据源
                china_source_ids = {'itick', 'tsanghi', 'infoway', 'okx', 'huobi'}
                enabled_sources = [s for s in enabled_sources if s['id'] in china_source_ids]
            elif region == 'global':
                # 只使用全球数据源
                global_source_ids = {'coingecko', 'cryptocompare', 'binance', 'coinbase'}
                enabled_sources = [s for s in enabled_sources if s['id'] in global_source_ids]
        
        # 获取所有数据源的价格
        price_data = []
        sources_used = []
        fetch_start_time = time.time()
        
        # 创建数据源获取函数的映射
        fetch_functions = []
        for source in enabled_sources:
            try:
                self._check_rate_limit(source['id'])
                
                def create_fetch_func(src):
                    def fetch():
                        if src['type'] == 'aggregator':
                            return self._fetch_from_aggregator(src, symbol, days)
                        else:
                            return self._fetch_from_exchange(src, symbol, days)
                    return fetch
                
                fetch_functions.append((source['id'], create_fetch_func(source)))
                
            except Exception as e:
                logger.error(f"准备获取 {source['id']} 价格时出错: {str(e)}")
        
        # 如果没有可用的获取函数，返回错误
        if not fetch_functions:
            logger.error(f"无法从{region}地区获取有效的 {symbol} 价格，没有可用的数据源")
            return {
                'success': False,
                'symbol': symbol,
                'error': f'无法获取{region}地区的有效价格数据，没有可用的数据源',
                'sources_used': [],
                'region': region
            }
        
        # 尝试从所有数据源获取价格
        for source_id, fetch_func in fetch_functions:
            try:
                # 使用错误处理器获取价格
                success, price = self.error_handler.handle_request_with_retry(
                    fetch_func, source_id=source_id,
                    max_retries=self.config.get('max_retries', 2)
                )
                
                if success and price is not None:
                    # 使用新的数据验证器验证价格
                    if self._validate_price_with_enhanced_validator(price, symbol, source_id):
                        price_data.append((source_id, price))
                        sources_used.append(source_id)
                        logger.info(f"从 {source_id} 获取有效价格: {price:.2f}")
                
            except Exception as e:
                logger.error(f"获取 {source_id} 价格时出错: {str(e)}")
                # 记录错误
                self.validator.register_error(source_id, 'fetch_error', str(e))
        
        # 检查是否获取到任何有效价格
        if not price_data:
            logger.error(f"无法从{region}地区的任何数据源获取有效的 {symbol} 价格")
            return {
                'success': False,
                'symbol': symbol,
                'error': f'无法获取{region}地区的有效价格数据',
                'sources_used': [],
                'region': region,
                'fetch_duration': time.time() - fetch_start_time
            }
        
        # 使用数据一致性验证器进行深度验证
        validation_result = self.validator.validate_price_consistency(price_data, symbol)
        
        # 准备最终结果
        result = {
            'success': validation_result['success'],
            'symbol': symbol,
            'consensus_price': validation_result['consensus_price'],
            'sources_used': sources_used,
            'total_sources_attempted': len(fetch_functions),
            'valid_sources_count': validation_result['valid_sources_count'],
            'invalid_sources_count': validation_result['invalid_sources_count'],
            'price_statistics': {
                'mean_price': validation_result['mean_price'],
                'median_price': validation_result['median_price'],
                'std_dev': validation_result['std_dev'],
                'min_price': validation_result['min_price'],
                'max_price': validation_result['max_price']
            },
            'reliability_scores': validation_result['reliability_scores'],
            'timestamp': datetime.now().isoformat(),
            'region': region,
            'fetch_duration': time.time() - fetch_start_time,
            'validation_details': validation_result
        }
        
        # 如果没有达成共识，尝试使用容错机制
        if not result['success'] and validation_result['valid_prices']:
            logger.warning(f"未达成足够共识，但有部分有效价格，将使用容错模式")
            # 即使没有完全达成共识，仍然返回可用的价格信息
            result['success'] = True  # 将结果标记为成功，但带有警告
            result['warning'] = '未达成完全共识，但使用了经过筛选的价格数据'
        
        logger.info(f"获取共识价格完成: {'成功' if result['success'] else '失败'}")
        
        return result
    
    def _validate_price_with_enhanced_validator(self, price: float, symbol: str, source_id: str) -> bool:
        """
        使用增强的数据验证器验证价格
        
        Args:
            price: 价格值
            symbol: 交易对
            source_id: 数据源ID
            
        Returns:
            是否有效
        """
        # 基础价格范围检查
        base_price_ranges = {
            'BTC/USDT': (50000, 150000),
            'ETH/USDT': (2000, 5000),
            'BTC/USD': (50000, 150000),
            'ETH/USD': (2000, 5000)
        }
        
        # 获取该交易对的价格范围
        if symbol in base_price_ranges:
            min_price, max_price = base_price_ranges[symbol]
            # 如果价格超出合理范围，考虑数据源可靠性
            if not (min_price <= price <= max_price):
                reliability = self.validator._get_source_reliability(source_id)
                
                # 低可靠性数据源的异常价格更可能是错误的
                if reliability < 0.5:
                    logger.warning(f"数据源 {source_id} 的价格 {price} 超出合理范围且可靠性低，拒绝此数据")
                    return False
                else:
                    # 高可靠性数据源的异常价格可能是市场波动
                    logger.warning(f"数据源 {source_id} 的价格 {price} 超出合理范围，但可靠性高，接受此数据")
        
        # 检查价格是否为正数
        if price <= 0:
            logger.warning(f"数据源 {source_id} 返回无效价格 {price}")
            return False
        
        # 检查价格是否为合理的浮点数
        if not isinstance(price, (int, float)) or abs(price) > 1e9:  # 价格过大可能是API错误
            logger.warning(f"数据源 {source_id} 返回不合理的价格类型或值 {price}")
            return False
        
        return True
    
    def get_system_health_report(self) -> Dict[str, Any]:
        """
        获取系统健康报告
        
        Returns:
            包含系统健康状态的字典
        """
        # 获取验证器和错误处理器的报告
        validator_report = self.validator.get_reliability_report()
        error_handler_report = self.error_handler.get_health_report()
        
        # 计算系统整体健康分数
        source_reliabilities = validator_report['source_reliability']
        if source_reliabilities:
            avg_reliability = sum(s['reliability_score'] for s in source_reliabilities.values()) / len(source_reliabilities)
        else:
            avg_reliability = 0.5
        
        # 基于可靠性和重试成功率计算健康分数
        retry_success_rate = error_handler_report.get('retry_success_rate', 0)
        
        # 可靠性权重0.7，重试成功率权重0.3
        health_score = (avg_reliability * 0.7) + (retry_success_rate * 0.3)
        
        # 确定健康状态
        if health_score >= 0.8:
            health_status = 'excellent'
        elif health_score >= 0.6:
            health_status = 'good'
        elif health_score >= 0.4:
            health_status = 'fair'
        else:
            health_status = 'poor'
        
        # 按健康状态分组数据源（从统计信息）
        with self.statistics_lock:
            sources_by_status = {
                'healthy': [],
                'warning': [],
                'critical': [],
                'unknown': []
            }
            
            for source_id, stats in self.source_statistics.items():
                status = stats['health_status']
                sources_by_status[status].append({
                    'source_id': source_id,
                    'success_rate': stats['successes'] / stats['requests'] if stats['requests'] > 0 else 0,
                    'avg_response_time': stats['avg_response_time'],
                    'consecutive_failures': stats['consecutive_failures'],
                    'last_checked': stats['last_checked']
                })
            
            # 计算整体统计成功率
            total_requests = self.global_statistics['total_requests']
            if total_requests > 0:
                overall_success_rate = self.global_statistics['total_successes'] / total_requests
            else:
                overall_success_rate = 0
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'health_score': health_score,
            'health_status': health_status,
            'average_source_reliability': avg_reliability,
            'retry_success_rate': retry_success_rate,
            'data_validator_report': validator_report,
            'error_handler_report': error_handler_report,
            'available_data_sources': [s['id'] for s in self.data_sources if s.get('enabled', True)],
            'total_data_sources': len(self.data_sources),
            # 添加新的统计信息
            'sources_by_health_status': sources_by_status,
            'overall_success_rate': round(overall_success_rate * 100, 2),
            'global_statistics': self.global_statistics.copy(),
            'uptime': self._calculate_uptime()
        }
        
        return report
    
    def reset_source_statistics(self, source_id: Optional[str] = None):
        """
        重置数据源统计信息
        
        Args:
            source_id: 数据源ID，如果为None则重置所有
        """
        if source_id:
            # 重置特定数据源
            if source_id in self.validator.source_history:
                del self.validator.source_history[source_id]
            if source_id in self.validator.source_reliability:
                del self.validator.source_reliability[source_id]
            if source_id in self.validator.source_response_times:
                del self.validator.source_response_times[source_id]
            
            # 重置本地统计
            with self.statistics_lock:
                if source_id in self.source_statistics:
                    # 保留源ID但重置所有统计值
                    self.source_statistics[source_id] = {
                        'requests': 0,
                        'successes': 0,
                        'failures': 0,
                        'total_response_time': 0.0,
                        'avg_response_time': 0.0,
                        'error_codes': defaultdict(int),
                        'last_success': None,
                        'last_failure': None,
                        'consecutive_failures': 0,
                        'last_checked': datetime.now().isoformat(),
                        'health_status': 'unknown'
                    }
                    
            logger.info(f"已重置数据源 {source_id} 的统计信息")
        else:
            # 重置所有
            self.validator.source_history.clear()
            self.validator.source_reliability.clear()
            self.validator.source_response_times.clear()
            self.validator.error_statistics = {
                'total_errors': 0,
                'error_types': {},
                'source_errors': {}
            }
            self.error_handler.retry_stats = {
                'total_retries': 0,
                'successful_retries': 0,
                'failed_retries': 0,
                'retry_history': []
            }
            
            # 重置本地统计
            old_statistics = self.reset_source_statistics()
            
            logger.info("已重置所有数据源统计信息")
    
    def reset_source_statistics(self):
        """
        重置数据源统计信息
        用于定期刷新统计数据，确保数据的时效性
        """
        with self.statistics_lock:
            old_statistics = self.source_statistics
            self._initialize_source_statistics()
            self.global_statistics['last_reset_time'] = datetime.now().isoformat()
            
            # 记录重置操作
            reset_time = datetime.now().isoformat()
            logger.info(f"[{reset_time}] 数据源统计信息已重置")
            
            return old_statistics

    # ===== 新增：当前价格获取器（OKX / Huobi） =====
    def _fetch_current_from_okx(self, symbol: str) -> Optional[float]:
        try:
            okx_symbol = symbol.replace('/', '-').upper()
            url = "https://www.okx.com/api/v5/market/ticker"
            params = { 'instId': okx_symbol }
            headers = { 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36' }
            response = requests.get(url, params=params, headers=headers, timeout=20)
            response.raise_for_status()
            data = response.json()
            if data.get('code') != '0' or not data.get('data'):
                return None
            last = data['data'][0].get('last')
            return float(last) if last else None
        except Exception:
            return None

    def _fetch_current_from_huobi(self, symbol: str) -> Optional[float]:
        try:
            huobi_symbol = symbol.replace('/', '').lower()
            url = "https://api.huobi.pro/market/detail/merged"
            params = { 'symbol': huobi_symbol }
            headers = { 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36' }
            response = requests.get(url, params=params, headers=headers, timeout=20)
            response.raise_for_status()
            data = response.json()
            if data.get('status') != 'ok' or not data.get('tick'):
                return None
            last = data['tick'].get('close')
            return float(last) if last else None
        except Exception:
            return None
    
    def set_source_priority(self, source_id: str, priority: int):
        """
        设置数据源优先级
        
        Args:
            source_id: 数据源ID
            priority: 优先级值，越小优先级越高
        """
        for source in self.data_sources:
            if source['id'] == source_id:
                source['priority'] = priority
                logger.info(f"已将数据源 {source_id} 的优先级设置为 {priority}")
                # 重新排序数据源
                self.data_sources.sort(key=lambda x: x.get('priority', 999))
                return True
        
        logger.warning(f"未找到数据源 {source_id}")
        return False

# 单例模式
# 直接复用 integrated_server 的 data_fetcher（已含 Jinse→CMC→漂移优先级）
from ..fetcher_adapter import get_comprehensive_price_fetcher, set_shared_fetcher
