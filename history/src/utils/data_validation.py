#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据验证模块
提供多数据源数据一致性验证、错误处理和可靠性评分功能
"""

import logging
import statistics
from typing import List, Dict, Optional, Any, Tuple
import numpy as np
from datetime import datetime, timedelta
import time

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DataConsistencyValidator:
    """
    数据一致性验证器
    用于验证来自不同数据源的数据的一致性和可靠性
    """
    
    def __init__(self, config: Optional[Dict] = None):
        """
        初始化数据一致性验证器
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        
        # 默认配置
        self.default_thresholds = {
            'price_deviation_threshold': 0.05,  # 5% 的价格偏差阈值
            'minimum_sources': 2,               # 最少需要的数据源数量
            'consensus_required': 0.6,          # 60% 的数据源达成共识
            'reliability_weight_factor': 0.3,   # 可靠性权重因子
            'response_time_threshold': 5.0,     # 响应时间阈值（秒）
            'stability_weight_factor': 0.2      # 稳定性权重因子
        }
        
        # 合并用户配置和默认配置
        self.thresholds = {**self.default_thresholds, **self.config.get('thresholds', {})}
        
        # 数据源可靠性跟踪
        self.source_reliability = {}
        
        # 数据源响应时间跟踪
        self.source_response_times = {}
        
        # 数据源历史表现记录
        self.source_history = {}
        
        # 初始化错误统计
        self.error_statistics = {
            'total_errors': 0,
            'error_types': {},
            'source_errors': {}
        }
        
        logger.info("数据一致性验证器初始化完成")
        
    def validate_price_consistency(self, prices: List[Tuple[str, float]], symbol: str) -> Dict[str, Any]:
        """
        验证不同数据源的价格一致性
        
        Args:
            prices: 包含(数据源ID, 价格)元组的列表
            symbol: 交易对
            
        Returns:
            包含验证结果的字典
        """
        if not prices:
            return {
                'success': False,
                'message': '没有提供价格数据',
                'valid_prices': [],
                'invalid_prices': [],
                'consensus_price': None,
                'deviation_stats': {},
                'reliability_scores': {}
            }
        
        logger.info(f"开始验证 {symbol} 的价格一致性，共 {len(prices)} 个数据源")
        
        # 按数据源和价格分离
        source_ids = [source for source, _ in prices]
        price_values = [price for _, price in prices]
        
        # 计算基本统计量
        mean_price = statistics.mean(price_values) if price_values else 0
        median_price = statistics.median(price_values) if price_values else 0
        std_dev = statistics.stdev(price_values) if len(price_values) > 1 else 0
        
        # 计算每个价格的偏差
        deviations = []
        valid_prices = []
        invalid_prices = []
        
        # 获取每个数据源的可靠性评分
        reliability_scores = {source: self._get_source_reliability(source) for source in source_ids}
        
        for source, price in prices:
            # 计算偏差百分比
            deviation_pct = abs(price - mean_price) / mean_price if mean_price > 0 else 0
            
            # 结合数据源可靠性进行综合评估
            adjusted_threshold = self._adjust_threshold_for_reliability(reliability_scores[source])
            
            if deviation_pct <= adjusted_threshold:
                valid_prices.append((source, price, deviation_pct))
                logger.debug(f"验证通过: {source} 价格 {price:.2f}，偏差 {deviation_pct:.2%}")
            else:
                invalid_prices.append((source, price, deviation_pct))
                logger.warning(f"验证失败: {source} 价格 {price:.2f}，偏差 {deviation_pct:.2%} 超过阈值 {adjusted_threshold:.2%}")
            
            deviations.append({
                'source': source,
                'price': price,
                'deviation_pct': deviation_pct,
                'reliability_score': reliability_scores[source]
            })
        
        # 检查是否有足够的有效价格
        has_consensus = len(valid_prices) >= self.thresholds['minimum_sources'] and \
                        len(valid_prices) / len(prices) >= self.thresholds['consensus_required']
        
        # 计算加权共识价格
        consensus_price = None
        if valid_prices:
            # 使用可靠性作为权重
            weights = [reliability_scores[source] for source, _, _ in valid_prices]
            valid_price_values = [price for _, price, _ in valid_prices]
            
            # 归一化权重
            total_weight = sum(weights)
            if total_weight > 0:
                normalized_weights = [w / total_weight for w in weights]
                consensus_price = sum(p * w for p, w in zip(valid_price_values, normalized_weights))
        
        # 记录数据源表现
        self._update_source_performance(valid_prices, invalid_prices)
        
        result = {
            'success': has_consensus,
            'message': '价格一致性验证通过' if has_consensus else '未达到足够的共识',
            'symbol': symbol,
            'total_sources': len(prices),
            'valid_sources_count': len(valid_prices),
            'invalid_sources_count': len(invalid_prices),
            'valid_prices': valid_prices,
            'invalid_prices': invalid_prices,
            'consensus_price': consensus_price,
            'mean_price': mean_price,
            'median_price': median_price,
            'std_dev': std_dev,
            'deviation_stats': deviations,
            'reliability_scores': reliability_scores,
            'timestamp': datetime.now().isoformat()
        }
        
        logger.info(f"价格一致性验证完成: {result['message']}")
        
        return result
    
    def _adjust_threshold_for_reliability(self, reliability_score: float) -> float:
        """
        根据数据源可靠性调整偏差阈值
        高可靠性数据源可以有更大的偏差容忍度
        
        Args:
            reliability_score: 数据源可靠性评分
            
        Returns:
            调整后的偏差阈值
        """
        # 可靠性分数范围: 0-1
        # 可靠性越高，阈值可以越大
        base_threshold = self.thresholds['price_deviation_threshold']
        adjustment_factor = 1 + (reliability_score * 0.5)  # 最高可以增加50%的容忍度
        
        return base_threshold * adjustment_factor
    
    def _get_source_reliability(self, source_id: str) -> float:
        """
        获取数据源的可靠性评分
        
        Args:
            source_id: 数据源ID
            
        Returns:
            可靠性评分 (0-1)
        """
        if source_id not in self.source_reliability:
            # 初始化数据源可靠性为中等水平
            self.source_reliability[source_id] = 0.5
            self.source_history[source_id] = {
                'success_count': 0,
                'failure_count': 0,
                'total_attempts': 0,
                'avg_response_time': 0,
                'response_time_history': [],
                'last_success': None,
                'last_failure': None
            }
        
        # 基础可靠性分数
        base_reliability = self.source_reliability[source_id]
        
        # 获取历史数据
        history = self.source_history[source_id]
        
        # 计算成功率
        if history['total_attempts'] > 0:
            success_rate = history['success_count'] / history['total_attempts']
        else:
            success_rate = 0.5
        
        # 计算响应时间评分（响应时间越短，评分越高）
        if history['avg_response_time'] > 0:
            response_threshold = self.thresholds['response_time_threshold']
            response_score = max(0, 1 - (history['avg_response_time'] / response_threshold))
        else:
            response_score = 0.5
        
        # 计算时间衰减因子（最近的成功更重要）
        recency_factor = 1.0
        if history['last_success']:
            time_since_success = (datetime.now() - history['last_success']).total_seconds() / 3600  # 小时
            recency_factor = max(0.5, 1 - (time_since_success / 24))  # 24小时后降为0.5
        
        # 综合计算可靠性评分
        reliability_score = (
            0.5 * success_rate +
            0.3 * response_score +
            0.2 * recency_factor
        )
        
        # 更新可靠性评分
        self.source_reliability[source_id] = reliability_score
        
        return reliability_score
    
    def _update_source_performance(self, valid_prices: List, invalid_prices: List):
        """
        更新数据源性能记录
        
        Args:
            valid_prices: 验证通过的价格列表
            invalid_prices: 验证失败的价格列表
        """
        current_time = datetime.now()
        
        # 更新成功的数据源
        for source, _, _ in valid_prices:
            if source not in self.source_history:
                self._initialize_source_history(source)
            
            history = self.source_history[source]
            history['success_count'] += 1
            history['total_attempts'] += 1
            history['last_success'] = current_time
        
        # 更新失败的数据源
        for source, _, _ in invalid_prices:
            if source not in self.source_history:
                self._initialize_source_history(source)
            
            history = self.source_history[source]
            history['failure_count'] += 1
            history['total_attempts'] += 1
            history['last_failure'] = current_time
    
    def _initialize_source_history(self, source_id: str):
        """
        初始化数据源历史记录
        
        Args:
            source_id: 数据源ID
        """
        self.source_history[source_id] = {
            'success_count': 0,
            'failure_count': 0,
            'total_attempts': 0,
            'avg_response_time': 0,
            'response_time_history': [],
            'last_success': None,
            'last_failure': None
        }
        self.source_reliability[source_id] = 0.5
    
    def record_response_time(self, source_id: str, response_time: float):
        """
        记录数据源响应时间
        
        Args:
            source_id: 数据源ID
            response_time: 响应时间（秒）
        """
        if source_id not in self.source_response_times:
            self.source_response_times[source_id] = []
            self._initialize_source_history(source_id)
        
        # 添加响应时间到历史记录
        self.source_response_times[source_id].append(response_time)
        
        # 只保留最近的100个响应时间
        if len(self.source_response_times[source_id]) > 100:
            self.source_response_times[source_id].pop(0)
        
        # 更新平均响应时间
        avg_response_time = statistics.mean(self.source_response_times[source_id])
        self.source_history[source_id]['avg_response_time'] = avg_response_time
        
        logger.debug(f"数据源 {source_id} 响应时间: {response_time:.2f}秒, 平均: {avg_response_time:.2f}秒")
    
    def register_error(self, source_id: str, error_type: str, error_message: str):
        """
        注册数据源错误
        
        Args:
            source_id: 数据源ID
            error_type: 错误类型
            error_message: 错误消息
        """
        # 更新总错误计数
        self.error_statistics['total_errors'] += 1
        
        # 更新错误类型计数
        if error_type not in self.error_statistics['error_types']:
            self.error_statistics['error_types'][error_type] = 0
        self.error_statistics['error_types'][error_type] += 1
        
        # 更新数据源错误计数
        if source_id not in self.error_statistics['source_errors']:
            self.error_statistics['source_errors'][source_id] = 0
        self.error_statistics['source_errors'][source_id] += 1
        
        # 更新数据源历史
        if source_id not in self.source_history:
            self._initialize_source_history(source_id)
        
        history = self.source_history[source_id]
        history['failure_count'] += 1
        history['total_attempts'] += 1
        history['last_failure'] = datetime.now()
        
        # 降低数据源可靠性
        if source_id in self.source_reliability:
            self.source_reliability[source_id] = max(0.1, self.source_reliability[source_id] * 0.95)
        
        logger.error(f"数据源 {source_id} 错误 ({error_type}): {error_message}")
    
    def get_fault_tolerance_strategy(self, source_id: str, error_type: str) -> Dict[str, Any]:
        """
        获取容错策略
        
        Args:
            source_id: 数据源ID
            error_type: 错误类型
            
        Returns:
            容错策略字典
        """
        # 根据错误类型和数据源可靠性决定容错策略
        reliability = self._get_source_reliability(source_id)
        
        # 基础策略
        strategies = {
            'timeout': {
                'retry_count': 3,
                'backoff_factor': 2.0,
                'use_fallback': True
            },
            'connection_error': {
                'retry_count': 2,
                'backoff_factor': 1.5,
                'use_fallback': True
            },
            'http_error': {
                'retry_count': 1,
                'backoff_factor': 1.0,
                'use_fallback': True
            },
            'data_error': {
                'retry_count': 0,
                'backoff_factor': 0,
                'use_fallback': True
            },
            'rate_limit': {
                'retry_count': 1,
                'backoff_factor': 5.0,
                'use_fallback': True
            }
        }
        
        # 获取对应的策略，如果没有则使用默认策略
        strategy = strategies.get(error_type, {
            'retry_count': 1,
            'backoff_factor': 1.0,
            'use_fallback': True
        })
        
        # 根据可靠性调整策略
        if reliability < 0.3:
            # 低可靠性数据源，减少重试
            strategy['retry_count'] = max(0, strategy['retry_count'] - 1)
        elif reliability > 0.8:
            # 高可靠性数据源，可能是临时错误，可以多尝试几次
            strategy['retry_count'] = min(5, strategy['retry_count'] + 1)
        
        return strategy
    
    def get_reliability_report(self) -> Dict[str, Any]:
        """
        获取可靠性报告
        
        Returns:
            可靠性报告字典
        """
        report = {
            'timestamp': datetime.now().isoformat(),
            'source_reliability': {}
        }
        
        for source_id in self.source_reliability:
            reliability = self._get_source_reliability(source_id)
            history = self.source_history[source_id]
            
            report['source_reliability'][source_id] = {
                'reliability_score': reliability,
                'success_count': history['success_count'],
                'failure_count': history['failure_count'],
                'total_attempts': history['total_attempts'],
                'success_rate': history['success_count'] / history['total_attempts'] if history['total_attempts'] > 0 else 0,
                'avg_response_time': history['avg_response_time'],
                'last_success': history['last_success'].isoformat() if history['last_success'] else None,
                'last_failure': history['last_failure'].isoformat() if history['last_failure'] else None,
                'error_count': self.error_statistics['source_errors'].get(source_id, 0)
            }
        
        # 添加错误统计
        report['error_statistics'] = self.error_statistics
        
        return report
    
    def clean_up_old_records(self):
        """
        清理旧记录，优化内存使用
        """
        cutoff_time = datetime.now() - timedelta(days=7)  # 保留7天的数据
        
        # 清理响应时间记录
        for source_id in list(self.source_response_times.keys()):
            # 只保留最近的100条记录
            if len(self.source_response_times[source_id]) > 100:
                self.source_response_times[source_id] = self.source_response_times[source_id][-100:]
        
        logger.info("已清理旧记录")

class ErrorHandler:
    """
    高级错误处理器
    提供统一的错误处理、重试和故障转移机制
    """
    
    def __init__(self, validator: Optional[DataConsistencyValidator] = None):
        """
        初始化错误处理器
        
        Args:
            validator: 数据一致性验证器实例
        """
        self.validator = validator or DataConsistencyValidator()
        self.retry_stats = {
            'total_retries': 0,
            'successful_retries': 0,
            'failed_retries': 0,
            'retry_history': []
        }
        
        logger.info("错误处理器初始化完成")
    
    def handle_request_with_retry(self, func, *args, source_id: str = 'unknown', max_retries: int = 3, **kwargs) -> Tuple[bool, Any]:
        """
        带重试的请求处理
        
        Args:
            func: 要执行的函数
            args: 函数参数
            source_id: 数据源ID
            max_retries: 最大重试次数
            kwargs: 函数关键字参数
            
        Returns:
            (是否成功, 结果或错误)
        """
        retry_count = 0
        last_error = None
        
        while retry_count <= max_retries:
            start_time = time.time()
            
            try:
                # 执行请求
                result = func(*args, **kwargs)
                
                # 记录成功的响应时间
                response_time = time.time() - start_time
                self.validator.record_response_time(source_id, response_time)
                
                # 如果是重试成功
                if retry_count > 0:
                    self.retry_stats['successful_retries'] += 1
                    self.retry_stats['retry_history'].append({
                        'source_id': source_id,
                        'retry_count': retry_count,
                        'success': True,
                        'error_type': None
                    })
                
                return True, result
                
            except requests.exceptions.Timeout as e:
                last_error = e
                error_type = 'timeout'
            except requests.exceptions.ConnectionError as e:
                last_error = e
                error_type = 'connection_error'
            except requests.exceptions.HTTPError as e:
                last_error = e
                error_type = 'http_error'
            except Exception as e:
                last_error = e
                error_type = 'unknown_error'
            
            # 记录错误
            self.validator.register_error(source_id, error_type, str(last_error))
            
            # 获取容错策略
            strategy = self.validator.get_fault_tolerance_strategy(source_id, error_type)
            
            # 如果策略不允许重试或已达到最大重试次数
            if retry_count >= min(max_retries, strategy['retry_count']):
                self.retry_stats['failed_retries'] += 1
                self.retry_stats['retry_history'].append({
                    'source_id': source_id,
                    'retry_count': retry_count,
                    'success': False,
                    'error_type': error_type
                })
                break
            
            # 计算退避时间
            retry_count += 1
            self.retry_stats['total_retries'] += 1
            
            backoff_time = strategy['backoff_factor'] * (2 ** (retry_count - 1)) + random.uniform(0, 0.5)
            logger.warning(f"数据源 {source_id} 请求失败 (尝试 {retry_count}/{max_retries})，{error_type}: {str(last_error)}")
            logger.info(f"将在 {backoff_time:.2f} 秒后重试")
            
            time.sleep(backoff_time)
        
        return False, last_error
    
    def execute_with_fault_tolerance(self, primary_func, fallback_funcs: List[Tuple[str, callable]], *args, **kwargs) -> Tuple[bool, Any, str]:
        """
        带容错的执行
        尝试主函数，如果失败则尝试备选函数
        
        Args:
            primary_func: 主函数
            fallback_funcs: 备选函数列表，每项为(source_id, func)
            args: 函数参数
            kwargs: 函数关键字参数
            
        Returns:
            (是否成功, 结果或错误, 使用的数据源ID)
        """
        # 先尝试主函数
        primary_success, primary_result = self.handle_request_with_retry(
            primary_func, *args, source_id='primary', **kwargs
        )
        
        if primary_success:
            return True, primary_result, 'primary'
        
        # 如果主函数失败，尝试备选函数
        for source_id, fallback_func in fallback_funcs:
            fallback_success, fallback_result = self.handle_request_with_retry(
                fallback_func, *args, source_id=source_id, **kwargs
            )
            
            if fallback_success:
                logger.info(f"成功使用备选数据源 {source_id}")
                return True, fallback_result, source_id
        
        # 所有函数都失败
        logger.error("所有数据源都失败")
        return False, primary_result, 'failed'
    
    def get_health_report(self) -> Dict[str, Any]:
        """
        获取健康报告
        
        Returns:
            健康报告字典
        """
        report = {
            'timestamp': datetime.now().isoformat(),
            'retry_statistics': self.retry_stats,
            'reliability_report': self.validator.get_reliability_report()
        }
        
        # 计算重试成功率
        if self.retry_stats['total_retries'] > 0:
            report['retry_success_rate'] = self.retry_stats['successful_retries'] / self.retry_stats['total_retries']
        else:
            report['retry_success_rate'] = 1.0
        
        return report

# 导入requests和random，因为在ErrorHandler中使用
import requests
import random

# 单例模式
data_validator_instance = None
error_handler_instance = None

def get_data_validator(config: Optional[Dict] = None) -> DataConsistencyValidator:
    """
    获取数据一致性验证器单例
    
    Args:
        config: 配置字典
        
    Returns:
        DataConsistencyValidator实例
    """
    global data_validator_instance
    
    if data_validator_instance is None:
        data_validator_instance = DataConsistencyValidator(config)
    elif config:
        # 更新配置
        data_validator_instance.config.update(config)
        data_validator_instance.thresholds = {**data_validator_instance.default_thresholds, **data_validator_instance.config.get('thresholds', {})}
    
    return data_validator_instance

def get_error_handler(validator: Optional[DataConsistencyValidator] = None) -> ErrorHandler:
    """
    获取错误处理器单例
    
    Args:
        validator: 数据一致性验证器实例
        
    Returns:
        ErrorHandler实例
    """
    global error_handler_instance
    
    if error_handler_instance is None:
        error_handler_instance = ErrorHandler(validator or get_data_validator())
    
    return error_handler_instance