#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
价格数据验证和确认模块
实现多数据源价格数据的验证、确认和共识生成
"""

import logging
import statistics
from typing import Dict, List, Optional, Any, Tuple, Set
from datetime import datetime, timedelta
import numpy as np
import pandas as pd

from ..utils.exceptions import DataValidationError, AllSourcesFailedError

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class PriceValidator:
    """
    价格数据验证器
    负责验证从不同数据源获取的价格数据的有效性和一致性
    """
    
    def __init__(self, config: Optional[Dict] = None):
        """
        初始化价格验证器
        
        Args:
            config: 配置字典，包含验证参数
        """
        self.config = config or {}
        self.price_ranges = self._get_price_ranges()
        self.deviation_thresholds = self._get_deviation_thresholds()
        self.confidence_level = self._get_confidence_level()
        self.min_valid_sources = self._get_min_valid_sources()
    
    def _get_price_ranges(self) -> Dict[str, Tuple[float, float]]:
        """
        获取各加密货币的价格范围
        
        Returns:
            价格范围字典
        """
        # 默认价格范围配置
        default_ranges = {
            'BTC': (1000, 1000000),  # 比特币价格范围
            'ETH': (100, 100000),    # 以太坊价格范围
            'BNB': (10, 10000),      # BNB价格范围
            'SOL': (1, 10000),       # Solana价格范围
            'XRP': (0.01, 1000),     # XRP价格范围
            'default': (0.000001, 1000000)  # 默认范围
        }
        
        # 合并配置中的价格范围
        config_ranges = self.config.get('price_ranges', {})
        default_ranges.update(config_ranges)
        
        return default_ranges
    
    def _get_deviation_thresholds(self) -> Dict[str, float]:
        """
        获取偏差阈值配置
        
        Returns:
            偏差阈值字典
        """
        # 默认偏差阈值配置
        default_thresholds = {
            'min_confidence_threshold': 0.5,      # 最小置信度阈值
            'price_deviation_threshold': 0.05,    # 价格偏差阈值（5%）
            'iqr_multiplier': 1.5,               # IQR倍数，用于异常值检测
            'median_deviation_threshold': 0.10,   # 与中位数的偏差阈值（10%）
            'consensus_threshold': 0.03           # 共识阈值（3%）
        }
        
        # 合并配置中的阈值
        config_thresholds = self.config.get('deviation_thresholds', {})
        default_thresholds.update(config_thresholds)
        
        return default_thresholds
    
    def _get_confidence_level(self) -> Dict[str, float]:
        """
        获取置信度级别配置
        
        Returns:
            置信度级别字典
        """
        return self.config.get('confidence_levels', {
            'high': 0.8,     # 高置信度
            'medium': 0.6,   # 中等置信度
            'low': 0.4       # 低置信度
        })
    
    def _get_min_valid_sources(self) -> int:
        """
        获取最小有效数据源数量
        
        Returns:
            最小有效数据源数量
        """
        return self.config.get('min_valid_sources', 2)
    
    def validate_price_range(self, price: float, symbol: str) -> bool:
        """
        验证价格是否在合理范围内
        
        Args:
            price: 价格数据
            symbol: 交易对符号
            
        Returns:
            是否在合理范围内
        """
        if price is None or not isinstance(price, (int, float)):
            logger.warning(f"无效的价格数据类型: {type(price)}")
            return False
        
        if price <= 0:
            logger.warning(f"价格不能为负数或零: {price}")
            return False
        
        # 获取基础币种
        base_coin = symbol.split('/')[0] if '/' in symbol else symbol
        
        # 获取价格范围
        price_range = self.price_ranges.get(base_coin, self.price_ranges['default'])
        
        if not (price_range[0] <= price <= price_range[1]):
            logger.warning(f"价格 {price} 超出 {symbol} 的合理范围 {price_range}")
            return False
        
        return True
    
    def calculate_statistics(self, prices: List[float]) -> Dict[str, float]:
        """
        计算价格列表的统计信息
        
        Args:
            prices: 价格列表
            
        Returns:
            统计信息字典
        """
        if not prices:
            return {}
        
        # 基本统计
        mean_price = statistics.mean(prices)
        median_price = statistics.median(prices)
        stdev = statistics.stdev(prices) if len(prices) > 1 else 0
        min_price = min(prices)
        max_price = max(prices)
        
        # 计算四分位数
        q1 = np.percentile(prices, 25)
        q3 = np.percentile(prices, 75)
        iqr = q3 - q1
        
        # 计算价格偏差率
        price_range_pct = ((max_price - min_price) / median_price) * 100 if median_price > 0 else 0
        
        return {
            'mean': mean_price,
            'median': median_price,
            'stdev': stdev,
            'min': min_price,
            'max': max_price,
            'q1': q1,
            'q3': q3,
            'iqr': iqr,
            'price_range_pct': price_range_pct,
            'count': len(prices)
        }
    
    def detect_outliers(self, prices: List[float]) -> List[int]:
        """
        检测异常值索引
        
        Args:
            prices: 价格列表
            
        Returns:
            异常值索引列表
        """
        if len(prices) < 3:
            return []  # 数据点太少，无法检测异常值
        
        stats = self.calculate_statistics(prices)
        q1 = stats['q1']
        q3 = stats['q3']
        iqr = stats['iqr']
        
        iqr_multiplier = self.deviation_thresholds['iqr_multiplier']
        
        # 计算异常值边界
        lower_bound = q1 - iqr_multiplier * iqr
        upper_bound = q3 + iqr_multiplier * iqr
        
        # 找出异常值索引
        outlier_indices = []
        for i, price in enumerate(prices):
            if price < lower_bound or price > upper_bound:
                outlier_indices.append(i)
                logger.info(f"检测到异常值: {price} (索引: {i})")
        
        return outlier_indices
    
    def validate_against_median(self, price: float, median_price: float) -> bool:
        """
        验证价格是否与中位数偏差过大
        
        Args:
            price: 待验证价格
            median_price: 中位数价格
            
        Returns:
            是否有效
        """
        if median_price <= 0:
            return False
        
        deviation_threshold = self.deviation_thresholds['median_deviation_threshold']
        
        # 计算相对偏差
        deviation = abs(price - median_price) / median_price
        
        if deviation > deviation_threshold:
            logger.warning(f"价格 {price} 与中位数 {median_price} 的偏差过大: {deviation:.2%}")
            return False
        
        return True
    
    def validate_price_data(self, price: float, symbol: str, source: str) -> bool:
        """
        综合验证单条价格数据
        
        Args:
            price: 价格数据
            symbol: 交易对符号
            source: 数据源名称
            
        Returns:
            是否有效
        """
        try:
            # 价格范围验证
            if not self.validate_price_range(price, symbol):
                raise DataValidationError(
                    "价格超出合理范围", 
                    symbol=symbol, 
                    price=price, 
                    reason="range_validation_failed"
                )
            
            # 可以添加更多验证逻辑，如：
            # 1. 与最近已知价格比较
            # 2. 数据源特定验证
            # 3. 时间相关验证
            
            logger.info(f"价格数据验证通过: {symbol} = {price} 来自 {source}")
            return True
            
        except DataValidationError as e:
            logger.error(f"价格验证失败: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"验证过程中发生错误: {str(e)}")
            return False
    
    def generate_consensus_price(self, 
                               price_data: List[Tuple[float, str]], 
                               symbol: str, 
                               remove_outliers: bool = True) -> Dict[str, Any]:
        """
        从多个数据源生成共识价格
        
        Args:
            price_data: 价格和数据源的元组列表 [(price1, source1), (price2, source2), ...]
            symbol: 交易对符号
            remove_outliers: 是否移除异常值
            
        Returns:
            包含共识价格和置信度的字典
        """
        if not price_data:
            raise ValueError("价格数据不能为空")
        
        # 验证并过滤价格数据
        validated_prices = []
        invalid_sources = []
        sources_used = []
        
        for price, source in price_data:
            if self.validate_price_data(price, symbol, source):
                validated_prices.append(price)
                sources_used.append(source)
            else:
                invalid_sources.append(source)
        
        logger.info(f"验证结果: 有效数据源 {len(validated_prices)}, 无效数据源 {len(invalid_sources)}")
        
        if invalid_sources:
            logger.warning(f"以下数据源提供的价格无效: {', '.join(invalid_sources)}")
        
        # 检查有效数据源数量
        if len(validated_prices) < self.min_valid_sources:
            error_msg = f"有效数据源数量不足 (需要至少 {self.min_valid_sources}, 实际 {len(validated_prices)})"
            logger.error(error_msg)
            raise AllSourcesFailedError(
                error_msg,
                symbol=symbol,
                source_errors={source: "价格无效" for source in invalid_sources}
            )
        
        # 计算统计信息
        stats = self.calculate_statistics(validated_prices)
        
        # 异常值检测和移除
        final_prices = validated_prices.copy()
        final_sources = sources_used.copy()
        outliers_removed = []
        
        if remove_outliers and len(validated_prices) > self.min_valid_sources:
            outlier_indices = self.detect_outliers(validated_prices)
            
            # 从后向前移除，避免索引变化
            for i in sorted(outlier_indices, reverse=True):
                outliers_removed.append((final_prices[i], final_sources[i]))
                del final_prices[i]
                del final_sources[i]
            
            if outliers_removed:
                logger.info(f"已移除 {len(outliers_removed)} 个异常值")
                # 重新计算统计信息
                stats = self.calculate_statistics(final_prices)
        
        # 使用中位数作为共识价格（对异常值更不敏感）
        consensus_price = stats['median']
        
        # 计算价格一致性（置信度指标之一）
        price_consistency = 1.0
        if stats['median'] > 0:
            # 使用价格范围百分比计算一致性
            price_consistency = max(0, 1 - (stats['price_range_pct'] / 100))
        
        # 计算数据源数量因子
        source_count_factor = min(1.0, len(final_prices) / 5)  # 5个数据源为满分
        
        # 计算综合置信度
        confidence = (price_consistency * 0.7) + (source_count_factor * 0.3)
        
        # 确定置信度级别
        confidence_levels = self.confidence_level
        if confidence >= confidence_levels['high']:
            confidence_status = "high"
        elif confidence >= confidence_levels['medium']:
            confidence_status = "medium"
        else:
            confidence_status = "low"
        
        # 返回结果
        result = {
            'symbol': symbol,
            'consensus_price': consensus_price,
            'confidence': confidence,
            'confidence_status': confidence_status,
            'sources_used': final_sources,
            'source_count': len(final_sources),
            'outliers_removed': outliers_removed,
            'invalid_sources': invalid_sources,
            'statistics': {
                'mean': stats['mean'],
                'median': stats['median'],
                'stdev': stats['stdev'],
                'min': stats['min'],
                'max': stats['max'],
                'price_range_pct': stats['price_range_pct']
            },
            'timestamp': datetime.now().isoformat()
        }
        
        logger.info(f"为 {symbol} 生成共识价格: {consensus_price}, 置信度: {confidence:.2%} ({confidence_status})")
        
        return result
    
    def confirm_price(self, 
                     price: float, 
                     symbol: str, 
                     reference_prices: List[float] = None) -> Dict[str, Any]:
        """
        确认价格的可靠性
        
        Args:
            price: 待确认价格
            symbol: 交易对符号
            reference_prices: 参考价格列表
            
        Returns:
            确认结果字典
        """
        result = {
            'price': price,
            'symbol': symbol,
            'is_valid': True,
            'confirmation_status': 'confirmed',
            'issues': [],
            'timestamp': datetime.now().isoformat()
        }
        
        # 基础验证
        if not self.validate_price_range(price, symbol):
            result['is_valid'] = False
            result['confirmation_status'] = 'rejected'
            result['issues'].append('价格超出合理范围')
            return result
        
        # 如果有参考价格，进行交叉验证
        if reference_prices and len(reference_prices) > 0:
            # 计算与参考价格的偏差
            median_reference = statistics.median(reference_prices)
            
            if not self.validate_against_median(price, median_reference):
                deviation = abs(price - median_reference) / median_reference
                result['is_valid'] = False
                result['confirmation_status'] = 'deviation'
                result['issues'].append(f'与参考价格偏差过大: {deviation:.2%}')
                
                # 检查是否需要警告而非拒绝
                if deviation < self.deviation_thresholds['consensus_threshold'] * 2:
                    result['confirmation_status'] = 'warning'
                    result['is_valid'] = True
        
        logger.info(f"价格确认结果: {symbol} = {price}, 状态: {result['confirmation_status']}")
        
        return result
    
    def validate_sources_consistency(self, 
                                    source_prices: Dict[str, float], 
                                    symbol: str) -> Dict[str, Any]:
        """
        验证多个数据源之间的一致性
        
        Args:
            source_prices: 数据源价格字典 {source1: price1, source2: price2, ...}
            symbol: 交易对符号
            
        Returns:
            一致性验证结果
        """
        if not source_prices:
            return {
                'is_consistent': False,
                'message': '没有可用的数据源价格'
            }
        
        # 转换为元组列表
        price_data = [(price, source) for source, price in source_prices.items()]
        
        try:
            # 生成共识价格
            consensus_result = self.generate_consensus_price(price_data, symbol)
            
            # 计算每个数据源与共识价格的偏差
            source_deviations = {}
            for source, price in source_prices.items():
                if consensus_result['consensus_price'] > 0:
                    deviation = abs(price - consensus_result['consensus_price']) / consensus_result['consensus_price']
                    source_deviations[source] = {
                        'price': price,
                        'deviation': deviation,
                        'is_within_threshold': deviation <= self.deviation_thresholds['price_deviation_threshold']
                    }
            
            # 确定整体一致性
            consistent_sources = [s for s, d in source_deviations.items() if d['is_within_threshold']]
            consistency_ratio = len(consistent_sources) / len(source_prices)
            
            is_consistent = consistency_ratio >= self.confidence_level['medium']
            
            result = {
                'symbol': symbol,
                'is_consistent': is_consistent,
                'consistency_ratio': consistency_ratio,
                'consensus_price': consensus_result['consensus_price'],
                'confidence': consensus_result['confidence'],
                'source_deviations': source_deviations,
                'consistent_sources': consistent_sources,
                'inconsistent_sources': [s for s in source_prices if s not in consistent_sources],
                'timestamp': datetime.now().isoformat()
            }
            
            logger.info(f"数据源一致性验证: {symbol} {'一致' if is_consistent else '不一致'}, "
                       f"一致性比例: {consistency_ratio:.2%}")
            
            return result
            
        except Exception as e:
            logger.error(f"验证数据源一致性时出错: {str(e)}")
            return {
                'symbol': symbol,
                'is_consistent': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }

# 全局实例
_price_validator = None

def get_price_validator(config: Optional[Dict] = None) -> PriceValidator:
    """
    获取价格验证器的单例实例
    
    Args:
        config: 配置字典
        
    Returns:
        PriceValidator实例
    """
    global _price_validator
    
    if _price_validator is None:
        _price_validator = PriceValidator(config)
    elif config:
        # 更新配置
        _price_validator.config.update(config)
        # 重新初始化相关配置
        _price_validator.price_ranges = _price_validator._get_price_ranges()
        _price_validator.deviation_thresholds = _price_validator._get_deviation_thresholds()
        _price_validator.confidence_level = _price_validator._get_confidence_level()
        _price_validator.min_valid_sources = _price_validator._get_min_valid_sources()
    
    return _price_validator