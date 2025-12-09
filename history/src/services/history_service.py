#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
历史数据服务类

提供历史数据管理和价格获取功能的核心服务
增强版支持多价格获取器架构、并行处理和高级数据验证
"""

import logging
import time
import asyncio
import concurrent.futures
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple, Set, Union
from functools import lru_cache

from src.core.comprehensive_price_fetcher import get_comprehensive_price_fetcher
from src.services.currency_service import get_currency_service
from src.utils.data_validation import get_data_validator


logger = logging.getLogger(__name__)


class HistoryService:
    """
    历史数据服务类
    
    负责管理历史数据的获取、存储和查询，以及集成价格获取功能
    增强版支持：
    - 多价格获取器架构
    - 并行批量处理
    - 高级数据验证和一致性检查
    - 自适应缓存策略
    - 历史数据分析功能
    """
    
    def __init__(self, config):
        """
        初始化历史数据服务
        
        Args:
            config: 配置模块，包含系统配置参数
        """
        self.config = config
        self._initialize_price_fetchers()
        self.currency_service = get_currency_service(config)
        self.validator = get_data_validator(config)
        
        # 缓存管理
        self.data_cache = {}
        self.cache_expiry = config.get('CACHE_EXPIRY', 60)  # 缓存过期时间（秒）
        self.max_cache_size = config.get('MAX_CACHE_SIZE', 1000)  # 最大缓存项数
        self.price_fetchers = {}
        self.failed_sources = set()
        self.last_refresh_time = time.time()
        self.refresh_interval = config.get('SOURCE_REFRESH_INTERVAL', 3600)  # 源刷新间隔（秒）
        
        # 初始化线程池
        self.executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=config.get('MAX_WORKERS', 10)
        )
        
        logger.info(f"历史数据服务初始化完成，缓存大小限制: {self.max_cache_size}")
    
    def _initialize_price_fetchers(self):
        """
        初始化多价格获取器架构
        支持多种价格获取器，实现故障转移和负载均衡
        """
        try:
            # 获取主要的综合价格获取器
            main_fetcher = get_comprehensive_price_fetcher(self.config)
            self.price_fetchers['main'] = main_fetcher
            
            # 后续可以根据需求添加更多专用获取器
            
            logger.info("多价格获取器架构初始化成功")
        except Exception as e:
            logger.error(f"初始化价格获取器失败: {str(e)}")
            self.price_fetchers = {}
            
    def _check_refresh_sources(self):
        """
        检查是否需要刷新数据源
        定期刷新以确保数据源状态最新
        """
        current_time = time.time()
        if current_time - self.last_refresh_time > self.refresh_interval:
            logger.info("开始刷新数据源状态")
            
            # 获取主要获取器并重置统计信息
            main_fetcher = self.price_fetchers.get('main')
            if main_fetcher:
                main_fetcher.reset_source_statistics()
                self.failed_sources.clear()
                
            self.last_refresh_time = current_time
            logger.info("数据源状态刷新完成")
    
    def get_currency_price(self, symbol: str, region: str = 'global', use_cache: bool = True, 
                         validate_data: bool = True) -> Dict[str, Any]:
        """
        获取指定币种的价格信息
        
        Args:
            symbol: 交易对符号，如 'BTC/USDT'
            region: 区域，可选 'global' 或 'china'
            use_cache: 是否使用缓存
            validate_data: 是否验证数据一致性
            
        Returns:
            包含价格信息的字典，增加了置信度、来源分布和验证结果
            
        Raises:
            Exception: 获取价格失败时抛出异常
        """
        # 验证参数
        if not symbol:
            raise ValueError("交易对符号不能为空")
        
        # 标准化交易对格式
        normalized_symbol = self._normalize_symbol(symbol)
        
        # 检查缓存
        cache_key = f"{normalized_symbol}_{region}"
        if use_cache and cache_key in self.data_cache:
            cached_data, timestamp = self.data_cache[cache_key]
            if time.time() - timestamp < self.cache_expiry:
                logger.debug(f"从缓存获取 {normalized_symbol} 价格")
                
                # 检查缓存数据是否需要验证
                if validate_data and 'validation_result' not in cached_data:
                    cached_data['validation_result'] = self.validator.validate_price_data(cached_data)
                    # 更新缓存中的数据
                    self.data_cache[cache_key] = (cached_data, timestamp)
                
                return cached_data
        
        # 验证交易对是否支持
        if not self.currency_service.is_pair_supported(normalized_symbol):
            # 尝试添加交易对，使用增强的交易对发现机制
            if not self.currency_service.add_pair(normalized_symbol):
                # 如果添加失败，尝试刷新交易对列表
                logger.info(f"尝试刷新交易对列表以支持 {normalized_symbol}")
                self.currency_service.refresh_pairs()
                if not self.currency_service.is_pair_supported(normalized_symbol):
                    raise ValueError(f"不支持的交易对: {normalized_symbol}")
        
        # 检查是否需要刷新数据源
        self._check_refresh_sources()
        
        # 获取价格，支持故障转移
        price_info = None
        retry_count = 0
        max_retries = self.config.get('MAX_RETRIES', 3)
        
        while retry_count < max_retries and price_info is None:
            try:
                if region == 'china' or getattr(self.config, 'ENABLE_REGIONAL_FOCUS', False):
                    # 使用区域化价格获取
                    price_info = self._get_regional_price(normalized_symbol, region)
                else:
                    # 使用共识价格获取
                    price_info = self._get_consensus_price(normalized_symbol)
                    
                # 数据验证
                if validate_data:
                    validation_result = self.validator.validate_price_data(price_info)
                    price_info['validation_result'] = validation_result
                    
                    # 如果数据验证失败但有备用数据，使用备用数据
                    if not validation_result['is_valid'] and validation_result.get('alternative_data'):
                        logger.warning(f"价格数据验证失败，使用备用数据: {normalized_symbol}")
                        price_info = validation_result['alternative_data']
                
                # 检查缓存大小并更新缓存
                if use_cache:
                    self._manage_cache_size()
                    self.data_cache[cache_key] = (price_info, time.time())
                
                return price_info
                
            except Exception as e:
                retry_count += 1
                logger.warning(f"获取 {normalized_symbol} 价格失败 (尝试 {retry_count}/{max_retries}): {str(e)}")
                
                # 实现指数退避
                if retry_count < max_retries:
                    backoff_time = min(2 ** retry_count, 30)  # 最多等待30秒
                    time.sleep(backoff_time)
                
        if price_info is None:
            # 所有尝试都失败，尝试从缓存中获取过期数据作为回退
            if use_cache and cache_key in self.data_cache:
                logger.warning(f"所有尝试都失败，返回过期缓存数据: {normalized_symbol}")
                expired_data, _ = self.data_cache[cache_key]
                expired_data['is_expired'] = True
                return expired_data
            
            raise RuntimeError(f"无法获取 {normalized_symbol} 的价格，所有尝试都失败")
    
    def _get_consensus_price(self, symbol: str) -> Dict[str, Any]:
        """
        获取共识价格，支持多获取器和故障转移
        
        Args:
            symbol: 标准化的交易对符号
            
        Returns:
            增强的价格信息字典，包含来源统计和置信度分析
        """
        # 遍历可用的价格获取器，实现故障转移
        for fetcher_name, fetcher in self.price_fetchers.items():
            try:
                # 调用价格获取器获取共识价格
                price_data = fetcher.get_consensus_price(symbol)
                
                # 收集币种信息增强返回结果
                currency_info = self.currency_service.get_currency_info(symbol.split('/')[0])
                
                # 构建增强的返回结果
                result = {
                    'symbol': symbol,
                    'price': price_data.get('price', 0),
                    'timestamp': datetime.now().isoformat(),
                    'sources': price_data.get('sources', []),
                    'source_count': len(price_data.get('sources', [])),
                    'confidence': price_data.get('confidence', 0),
                    'method': 'consensus',
                    'fetcher': fetcher_name,
                    'price_variation': price_data.get('price_variation', 0),
                    'currency_info': currency_info or {}
                }
                
                # 添加来源分布信息
                if 'source_distribution' in price_data:
                    result['source_distribution'] = price_data['source_distribution']
                
                logger.debug(f"成功从 {fetcher_name} 获取 {symbol} 的共识价格")
                return result
                
            except Exception as e:
                logger.error(f"从 {fetcher_name} 获取共识价格失败: {str(e)}")
                # 标记此获取器为暂时失败
                self.failed_sources.add(fetcher_name)
                continue
        
        # 如果所有获取器都失败，尝试重新初始化
        if not self.price_fetchers or all(f in self.failed_sources for f in self.price_fetchers):
            logger.warning("所有价格获取器都失败，尝试重新初始化")
            self._initialize_price_fetchers()
            
            # 再次尝试主要获取器
            main_fetcher = self.price_fetchers.get('main')
            if main_fetcher:
                try:
                    price_data = main_fetcher.get_consensus_price(symbol)
                    result = {
                        'symbol': symbol,
                        'price': price_data.get('price', 0),
                        'timestamp': datetime.now().isoformat(),
                        'sources': price_data.get('sources', []),
                        'confidence': price_data.get('confidence', 0),
                        'method': 'consensus',
                        'fetcher': 'main',
                        'reinitialized': True
                    }
                    return result
                except Exception as e:
                    logger.critical(f"重新初始化后仍无法获取共识价格: {str(e)}")
        
        raise RuntimeError(f"无法从任何价格获取器获取 {symbol} 的共识价格")
    
    def _get_regional_price(self, symbol: str, region: str) -> Dict[str, Any]:
        """
        获取区域化价格，支持增强的区域数据源选择
        
        Args:
            symbol: 标准化的交易对符号
            region: 区域
            
        Returns:
            增强的区域价格信息字典，包含区域特定数据
        """
        # 遍历可用的价格获取器，优先使用有区域支持的获取器
        for fetcher_name, fetcher in self.price_fetchers.items():
            try:
                # 调用价格获取器获取区域化价格
                price_data = fetcher.get_consensus_price_with_regional_focus(
                    symbol,
                    region=region
                )
                
                # 获取区域特定的币种信息
                currency_info = self.currency_service.get_currency_info(symbol.split('/')[0], region=region)
                
                # 构建增强的返回结果
                result = {
                    'symbol': symbol,
                    'price': price_data.get('price', 0),
                    'timestamp': datetime.now().isoformat(),
                    'sources': price_data.get('sources', []),
                    'source_count': len(price_data.get('sources', [])),
                    'confidence': price_data.get('confidence', 0),
                    'region': region,
                    'method': 'regional_focus',
                    'fetcher': fetcher_name,
                    'regional_sources': price_data.get('regional_sources', []),
                    'global_comparison': price_data.get('global_comparison', {}),
                    'currency_info': currency_info or {}
                }
                
                # 添加区域特定的统计信息
                if 'regional_statistics' in price_data:
                    result['regional_statistics'] = price_data['regional_statistics']
                
                logger.debug(f"成功从 {fetcher_name} 获取 {symbol} 在 {region} 区域的价格")
                return result
                
            except Exception as e:
                logger.error(f"从 {fetcher_name} 获取区域化价格失败: {str(e)}")
                self.failed_sources.add(fetcher_name)
                continue
        
        # 如果所有获取器都失败，尝试使用全局价格作为回退
        logger.warning(f"无法获取 {symbol} 在 {region} 区域的价格，尝试使用全局价格")
        try:
            # 使用全局价格作为回退
            global_price = self._get_consensus_price(symbol)
            global_price.update({
                'region': region,
                'method': 'fallback_global',
                'is_fallback': True
            })
            return global_price
        except Exception as e:
            logger.critical(f"全局价格作为回退也失败: {str(e)}")
            raise RuntimeError(f"无法获取 {symbol} 在 {region} 区域的价格")
    
    def _normalize_symbol(self, symbol: str) -> str:
        """
        标准化交易对符号格式
        
        Args:
            symbol: 原始交易对符号
            
        Returns:
            标准化的交易对符号
        """
        # 替换常见的分隔符为斜杠
        normalized = symbol.replace('_', '/').replace('-', '/').replace('.', '/')
        
        # 确保格式为 BASE/QUOTE
        parts = normalized.split('/')
        if len(parts) != 2:
            raise ValueError(f"无效的交易对格式: {symbol}")
        
        # 转换为大写并去除空格
        return f"{parts[0].strip().upper()}/{parts[1].strip().upper()}"
    
    def get_multiple_prices(self, symbols: List[str], region: str = 'global', 
                           parallel: bool = True, batch_size: int = 20) -> Dict[str, Dict[str, Any]]:
        """
        批量获取多个币种的价格，支持并行处理和批量优化
        
        Args:
            symbols: 交易对符号列表
            region: 区域
            parallel: 是否使用并行处理
            batch_size: 批处理大小，控制并发数量
            
        Returns:
            交易对到价格信息的映射字典，包含处理统计信息
        """
        # 去重并验证输入
        unique_symbols = list(set(symbols))
        results = {}
        failed_count = 0
        success_count = 0
        start_time = time.time()
        
        logger.info(f"开始批量获取 {len(unique_symbols)} 个交易对的价格")
        
        # 如果启用并行处理
        if parallel:
            # 分批处理以控制并发数量
            for i in range(0, len(unique_symbols), batch_size):
                batch = unique_symbols[i:i + batch_size]
                
                # 创建任务字典
                futures = {}
                
                # 提交任务到线程池
                for symbol in batch:
                    futures[self.executor.submit(
                        self._safe_get_price,
                        symbol=symbol,
                        region=region
                    )] = symbol
                
                # 收集结果
                for future in concurrent.futures.as_completed(futures):
                    symbol = futures[future]
                    try:
                        result = future.result()
                        if 'error' not in result:
                            success_count += 1
                        else:
                            failed_count += 1
                        results[symbol] = result
                    except Exception as e:
                        failed_count += 1
                        logger.error(f"并行获取 {symbol} 价格时发生异常: {str(e)}")
                        results[symbol] = {
                            'error': f"并行处理异常: {str(e)}",
                            'symbol': symbol,
                            'price': None
                        }
        else:
            # 串行处理
            for symbol in unique_symbols:
                try:
                    result = self.get_currency_price(symbol, region)
                    success_count += 1
                    results[symbol] = result
                except Exception as e:
                    failed_count += 1
                    logger.error(f"批量获取 {symbol} 价格失败: {str(e)}")
                    results[symbol] = {
                        'error': str(e),
                        'symbol': symbol,
                        'price': None
                    }
        
        # 添加处理统计信息
        processing_time = time.time() - start_time
        stats = {
            'total_symbols': len(unique_symbols),
            'success_count': success_count,
            'failed_count': failed_count,
            'processing_time': processing_time,
            'avg_time_per_symbol': processing_time / len(unique_symbols) if unique_symbols else 0,
            'region': region,
            'parallel_processing': parallel
        }
        
        logger.info(f"批量获取完成: 成功 {success_count}, 失败 {failed_count}, 耗时 {processing_time:.2f} 秒")
        
        # 将统计信息添加到结果中
        results['_stats'] = stats
        
        return results
    
    def _safe_get_price(self, symbol: str, region: str = 'global') -> Dict[str, Any]:
        """
        安全地获取价格，捕获所有异常
        用于并行处理场景
        
        Args:
            symbol: 交易对符号
            region: 区域
            
        Returns:
            价格信息或错误信息字典
        """
        try:
            return self.get_currency_price(symbol, region)
        except Exception as e:
            return {
                'error': str(e),
                'symbol': symbol,
                'price': None,
                'timestamp': datetime.now().isoformat()
            }
    
    def _manage_cache_size(self):
        """
        管理缓存大小，确保不超过最大限制
        使用LRU策略删除最旧的缓存项
        """
        if len(self.data_cache) >= self.max_cache_size:
            # 按时间戳排序，删除最旧的一半缓存
            sorted_items = sorted(
                self.data_cache.items(), 
                key=lambda x: x[1][1],  # 按时间戳排序
                reverse=False
            )
            
            items_to_remove = len(self.data_cache) - (self.max_cache_size // 2)
            for i in range(items_to_remove):
                if i < len(sorted_items):
                    del self.data_cache[sorted_items[i][0]]
            
            logger.info(f"缓存大小已优化，当前大小: {len(self.data_cache)}")
    
    def clear_cache(self, symbol: Optional[str] = None, region: Optional[str] = None):
        """
        清除价格缓存，可以选择性清除特定交易对或区域的缓存
        
        Args:
            symbol: 可选，特定交易对符号
            region: 可选，特定区域
        """
        if symbol:
            normalized_symbol = self._normalize_symbol(symbol)
            if region:
                # 清除特定交易对和区域的缓存
                cache_key = f"{normalized_symbol}_{region}"
                if cache_key in self.data_cache:
                    del self.data_cache[cache_key]
                    logger.info(f"已清除 {cache_key} 的缓存")
            else:
                # 清除特定交易对所有区域的缓存
                keys_to_delete = [
                    k for k in self.data_cache.keys() 
                    if k.startswith(f"{normalized_symbol}_")
                ]
                for key in keys_to_delete:
                    del self.data_cache[key]
                logger.info(f"已清除 {normalized_symbol} 所有区域的缓存，共 {len(keys_to_delete)} 项")
        else:
            # 清除所有缓存
            cache_size = len(self.data_cache)
            self.data_cache.clear()
            logger.info(f"价格缓存已全部清除，共 {cache_size} 项")
    
    def update_cache_expiry(self, expiry_seconds: int):
        """
        更新缓存过期时间
        
        Args:
            expiry_seconds: 缓存过期时间（秒）
        """
        if expiry_seconds > 0:
            self.cache_expiry = expiry_seconds
            logger.info(f"缓存过期时间已更新为 {expiry_seconds} 秒")
            
            # 可选：立即清除过期缓存
            self._clear_expired_cache()
    
    def _clear_expired_cache(self):
        """
        清除所有过期的缓存项
        可以在更新过期时间或定期调用
        """
        current_time = time.time()
        expired_keys = [
            key for key, (_, timestamp) in self.data_cache.items()
            if current_time - timestamp > self.cache_expiry
        ]
        
        for key in expired_keys:
            del self.data_cache[key]
        
        if expired_keys:
            logger.info(f"已清除 {len(expired_keys)} 项过期缓存")
    
    def get_supported_currencies(self, category: Optional[str] = None, 
                               region: Optional[str] = None) -> List[str]:
        """
        获取当前支持的币种列表，支持按类别和区域过滤
        
        Args:
            category: 可选，币种类别，如 'mainstream', 'defi', 'layer2' 等
            region: 可选，区域过滤
            
        Returns:
            过滤后的交易对符号列表
        """
        all_pairs = self.currency_service.get_all_pairs()
        
        # 如果没有过滤条件，直接返回所有交易对
        if not category and not region:
            return all_pairs
        
        filtered_pairs = []
        for pair in all_pairs:
            # 获取币种信息进行过滤
            base_currency = pair.split('/')[0]
            currency_info = self.currency_service.get_currency_info(base_currency)
            
            # 检查类别过滤
            if category and currency_info:
                pair_category = currency_info.get('category', '')
                if pair_category.lower() != category.lower():
                    continue
            
            # 检查区域过滤
            if region and currency_info:
                supported_regions = currency_info.get('supported_regions', [])
                if region not in supported_regions:
                    continue
            
            filtered_pairs.append(pair)
        
        logger.debug(f"按条件过滤后，返回 {len(filtered_pairs)} 个交易对")
        return filtered_pairs
    
    def add_supported_currency(self, symbol: str, category: Optional[str] = None) -> bool:
        """
        添加支持的币种，支持指定类别
        
        Args:
            symbol: 交易对符号
            category: 可选，币种类别
            
        Returns:
            是否添加成功
        """
        result = self.currency_service.add_pair(symbol, category=category)
        
        if result:
            # 添加成功后清除该交易对的缓存
            self.clear_cache(symbol)
            logger.info(f"成功添加支持的交易对: {symbol}")
        
        return result
    
    def get_historical_analysis(self, symbol: str, days: int = 7) -> Dict[str, Any]:
        """
        获取历史数据分析，包括价格趋势、波动性等
        
        Args:
            symbol: 交易对符号
            days: 分析的天数
            
        Returns:
            历史数据分析结果
        """
        normalized_symbol = self._normalize_symbol(symbol)
        main_fetcher = self.price_fetchers.get('main')
        
        if not main_fetcher:
            raise RuntimeError("价格获取器不可用，无法进行历史数据分析")
        
        try:
            # 从价格获取器获取历史数据
            historical_data = main_fetcher._fetch_from_aggregator(
                {'id': 'historical_analysis'}, 
                normalized_symbol, 
                days
            )
            
            # 构建分析结果
            analysis = {
                'symbol': normalized_symbol,
                'analysis_days': days,
                'timestamp': datetime.now().isoformat(),
                'price_data': historical_data or [],
                'summary': self._calculate_price_summary(historical_data or [])
            }
            
            return analysis
            
        except Exception as e:
            logger.error(f"获取历史数据分析失败: {str(e)}")
            raise
    
    def _calculate_price_summary(self, price_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        计算价格数据的汇总统计
        
        Args:
            price_data: 价格数据列表
            
        Returns:
            汇总统计信息
        """
        if not price_data:
            return {
                'min_price': 0,
                'max_price': 0,
                'avg_price': 0,
                'price_change_percent': 0,
                'volatility': 0,
                'trend': 'stable'
            }
        
        # 提取价格数据
        prices = [item.get('price', 0) for item in price_data if 'price' in item]
        
        if not prices:
            return {
                'min_price': 0,
                'max_price': 0,
                'avg_price': 0,
                'price_change_percent': 0,
                'volatility': 0,
                'trend': 'stable'
            }
        
        # 计算基本统计
        min_price = min(prices)
        max_price = max(prices)
        avg_price = sum(prices) / len(prices)
        
        # 计算价格变化百分比
        if len(prices) > 1:
            first_price = prices[0]
            last_price = prices[-1]
            price_change_percent = ((last_price - first_price) / first_price) * 100
            
            # 确定趋势
            if price_change_percent > 5:
                trend = 'bullish'
            elif price_change_percent < -5:
                trend = 'bearish'
            else:
                trend = 'stable'
        else:
            price_change_percent = 0
            trend = 'stable'
        
        # 计算简单波动率（价格范围相对于平均值的百分比）
        volatility = ((max_price - min_price) / avg_price * 100) if avg_price > 0 else 0
        
        return {
            'min_price': min_price,
            'max_price': max_price,
            'avg_price': avg_price,
            'price_change_percent': round(price_change_percent, 2),
            'volatility': round(volatility, 2),
            'trend': trend,
            'data_points': len(prices)
        }
    
    def get_system_health(self) -> Dict[str, Any]:
        """
        获取系统健康状态报告
        
        Returns:
            系统健康状态信息
        """
        # 获取价格获取器的健康报告
        fetcher_health = {}
        for fetcher_name, fetcher in self.price_fetchers.items():
            try:
                if hasattr(fetcher, 'get_system_health_report'):
                    fetcher_health[fetcher_name] = fetcher.get_system_health_report()
                else:
                    fetcher_health[fetcher_name] = {'status': 'unknown'}
            except Exception as e:
                fetcher_health[fetcher_name] = {
                    'status': 'error',
                    'error': str(e)
                }
        
        # 获取币种服务健康状态
        currency_health = {
            'supported_pairs_count': len(self.currency_service.get_all_pairs()),
            'last_refresh_time': self.last_refresh_time,
            'failed_sources': list(self.failed_sources)
        }
        
        # 缓存统计
        cache_stats = {
            'current_size': len(self.data_cache),
            'max_size': self.max_cache_size,
            'expiry_seconds': self.cache_expiry,
            'memory_usage': self._estimate_cache_memory_usage()
        }
        
        # 综合健康状态
        is_healthy = len(self.failed_sources) < len(self.price_fetchers)
        
        return {
            'timestamp': datetime.now().isoformat(),
            'is_healthy': is_healthy,
            'price_fetchers': fetcher_health,
            'currency_service': currency_health,
            'cache': cache_stats,
            'version': '1.1.0'  # 服务版本号
        }
    
    def _estimate_cache_memory_usage(self) -> Dict[str, Any]:
        """
        估计缓存的内存使用情况
        注意：这是一个粗略的估计
        
        Returns:
            内存使用估计信息
        """
        # 简单估计：每个缓存项大约1KB
        estimated_kb = len(self.data_cache) * 1
        
        return {
            'estimated_kb': estimated_kb,
            'estimated_mb': round(estimated_kb / 1024, 2),
            'method': 'estimate'
        }