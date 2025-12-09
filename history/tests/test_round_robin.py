#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多数据源轮巡功能测试套件
验证轮巡策略、故障检测和数据一致性
"""

import unittest
import logging
import json
import time
from unittest.mock import patch, MagicMock, mock_open, call
from datetime import datetime, timedelta
import random

# 设置测试日志
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('test_round_robin')

# 导入我们的核心模块
try:
    import sys
    import os
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
    
    from src.core.advanced_price_fetcher import AdvancedPriceFetcher
    from src.core.price_validator import PriceValidator
    from src.core.failover_strategy import FailoverStrategy, DataSourceHealth
    from src.utils.exceptions import DataFetchError, RateLimitError, FailoverError
except ImportError as e:
    logger.error(f"导入模块失败: {e}")
    raise

class TestDataSourceHealth(unittest.TestCase):
    """
    测试数据源健康状态管理类
    """
    
    def setUp(self):
        """
        设置测试环境
        """
        self.source_id = "test_source"
        self.health = DataSourceHealth(self.source_id)
    
    def test_initial_state(self):
        """
        测试初始状态
        """
        self.assertEqual(self.health.source_id, self.source_id)
        self.assertEqual(self.health.health_score, 100.0)
        self.assertTrue(self.health.is_healthy)
        self.assertTrue(self.health.is_active)
        self.assertEqual(self.health.failures, 0)
        self.assertEqual(self.health.successes, 0)
        self.assertEqual(self.health.current_status, 'healthy')
    
    def test_record_success(self):
        """
        测试记录成功请求
        """
        self.health.record_success(response_time=0.5)
        self.assertEqual(self.health.successes, 1)
        self.assertEqual(self.health.failures, 0)
        self.assertEqual(self.health.health_score, 105.0)  # 应该被限制在100
        self.assertEqual(self.health.health_score, 100.0)
        self.assertEqual(self.health.current_status, 'healthy')
    
    def test_record_failure(self):
        """
        测试记录失败请求
        """
        self.health.record_failure()
        self.assertEqual(self.health.failures, 1)
        self.assertEqual(self.health.successes, 0)
        self.assertEqual(self.health.health_score, 85.0)
        
        # 连续失败应该降低健康分数
        self.health.record_failure()
        self.health.record_failure()
        self.assertEqual(self.health.failures, 3)
        self.assertEqual(self.health.health_score, 55.0)
        self.assertEqual(self.health.current_status, 'degraded')
    
    def test_health_summary(self):
        """
        测试健康状态摘要
        """
        self.health.record_success(response_time=0.5)
        self.health.record_failure()
        
        summary = self.health.get_health_summary()
        self.assertEqual(summary['source_id'], self.source_id)
        self.assertEqual(summary['failures'], 1)
        self.assertEqual(summary['successes'], 1)
        self.assertEqual(summary['total_requests'], 2)
        self.assertEqual(summary['success_rate'], 50.0)

class TestAdvancedPriceFetcher(unittest.TestCase):
    """
    测试高级价格获取器
    """
    
    def setUp(self):
        """
        设置测试环境
        """
        self.config = {
            'data_sources': [
                {'id': 'source1', 'name': 'Source 1', 'priority': 1},
                {'id': 'source2', 'name': 'Source 2', 'priority': 2},
                {'id': 'source3', 'name': 'Source 3', 'priority': 3}
            ]
        }
        self.fetcher = AdvancedPriceFetcher(self.config)
    
    @patch('src.core.advanced_price_fetcher.requests.get')
    def test_get_current_price_success(self, mock_get):
        """
        测试成功获取当前价格
        """
        # 模拟成功响应
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'bitcoin': {'usd': 95000.0}}
        mock_get.return_value = mock_response
        
        # 调用方法
        price = self.fetcher.get_current_price('BTC/USDT', source_id='source1')
        
        # 验证结果
        self.assertEqual(price, 95000.0)
    
    @patch('src.core.advanced_price_fetcher.requests.get')
    def test_round_robin_on_failure(self, mock_get):
        """
        测试在失败时的轮巡功能
        """
        # 模拟前两个请求失败，第三个成功
        responses = [
            MagicMock(status_code=500, json=MagicMock(return_value={})),
            MagicMock(status_code=429, json=MagicMock(return_value={})),
            MagicMock(status_code=200, json=MagicMock(return_value={'bitcoin': {'usd': 95000.0}}))
        ]
        
        mock_get.side_effect = responses
        
        # 调用方法（不指定source_id，让它自动轮巡）
        with patch.object(self.fetcher, '_get_source_by_id') as mock_get_source:
            # 模拟获取数据源
            mock_get_source.side_effect = [
                {'id': 'source1', 'name': 'Source 1'},
                {'id': 'source2', 'name': 'Source 2'},
                {'id': 'source3', 'name': 'Source 3'}
            ]
            
            # 调用获取价格方法
            price = self.fetcher._fetch_price_with_round_robin('BTC/USDT')
            
            # 验证结果
            self.assertEqual(price, 95000.0)
            # 验证调用了3次
            self.assertEqual(mock_get.call_count, 3)

class TestPriceValidator(unittest.TestCase):
    """
    测试价格验证器
    """
    
    def setUp(self):
        """
        设置测试环境
        """
        self.config = {
            'price_validation': {
                'max_price_deviation': 0.05,  # 5% 最大偏差
                'min_sources_required': 2,
                'price_ranges': {
                    'BTC/USDT': {'min': 50000, 'max': 100000},
                    'ETH/USDT': {'min': 2000, 'max': 4000}
                }
            }
        }
        self.validator = PriceValidator(self.config)
    
    def test_validate_price_within_range(self):
        """
        测试价格在有效范围内
        """
        self.assertTrue(self.validator.validate_price_range('BTC/USDT', 95000))
        self.assertTrue(self.validator.validate_price_range('ETH/USDT', 3000))
    
    def test_validate_price_outside_range(self):
        """
        测试价格在有效范围外
        """
        self.assertFalse(self.validator.validate_price_range('BTC/USDT', 110000))
        self.assertFalse(self.validator.validate_price_range('ETH/USDT', 1500))
    
    def test_calculate_consensus_price(self):
        """
        测试计算共识价格
        """
        # 正常情况 - 价格接近
        prices = [95000, 95100, 94900]
        consensus = self.validator.calculate_consensus_price(prices)
        self.assertEqual(consensus, 95000)  # 平均值
        
        # 有异常值的情况
        prices = [95000, 95100, 94900, 100000]  # 100000是异常值
        consensus = self.validator.calculate_consensus_price(prices, remove_outliers=True)
        self.assertEqual(consensus, 95000)  # 移除异常值后的平均值
    
    def test_validate_price_consistency(self):
        """
        测试验证价格一致性
        """
        # 一致性好的价格
        prices = {
            'source1': 95000,
            'source2': 95100,
            'source3': 94900
        }
        is_consistent, consensus = self.validator.validate_price_consistency('BTC/USDT', prices)
        self.assertTrue(is_consistent)
        self.assertEqual(consensus, 95000)
        
        # 一致性差的价格
        prices = {
            'source1': 95000,
            'source2': 95100,
            'source3': 100000  # 偏差太大
        }
        is_consistent, consensus = self.validator.validate_price_consistency('BTC/USDT', prices)
        self.assertFalse(is_consistent)

class TestFailoverStrategy(unittest.TestCase):
    """
    测试故障转移策略
    """
    
    def setUp(self):
        """
        设置测试环境
        """
        self.config = {
            'health_check_interval': 30,
            'failure_threshold': 3,
            'max_retries': 2,
            'base_retry_delay': 0.1,
            'backoff_factor': 2.0
        }
        self.failover = FailoverStrategy(self.config)
    
    def test_get_best_available_source(self):
        """
        测试获取最佳可用数据源
        """
        # 初始化健康状态
        self.failover.initialize_health_monitoring(['source1', 'source2', 'source3'])
        
        # 设置不同的健康分数
        self.failover.data_source_health['source1'].health_score = 90
        self.failover.data_source_health['source2'].health_score = 80
        self.failover.data_source_health['source3'].health_score = 70
        
        # 获取最佳数据源
        best_source = self.failover.get_best_available_source()
        self.assertEqual(best_source, 'source1')
        
        # 排除最佳数据源
        best_source = self.failover.get_best_available_source(exclude_sources={'source1'})
        self.assertEqual(best_source, 'source2')
    
    def test_execute_with_failover_success(self):
        """
        测试成功执行带故障转移的操作
        """
        # 模拟操作函数
        def mock_operation(symbol, source_id=None):
            return 95000.0
        
        # 模拟初始化
        self.failover.initialize_health_monitoring(['source1'])
        
        # 执行操作
        result = self.failover.execute_with_failover(
            mock_operation,
            'test_operation',
            'BTC/USDT'
        )
        
        self.assertEqual(result, 95000.0)
    
    def test_execute_with_failover_fallback(self):
        """
        测试在主数据源失败时的回退
        """
        # 记录调用次数
        call_count = {'count': 0}
        
        # 模拟操作函数 - 第一次失败，第二次成功
        def mock_operation(symbol, source_id=None):
            call_count['count'] += 1
            if call_count['count'] == 1:
                raise DataFetchError("模拟失败", status_code=500)
            return 95000.0
        
        # 初始化健康状态
        self.failover.initialize_health_monitoring(['source1', 'source2'])
        
        # 执行操作
        result = self.failover.execute_with_failover(
            mock_operation,
            'test_operation',
            'BTC/USDT'
        )
        
        self.assertEqual(result, 95000.0)
        self.assertEqual(call_count['count'], 2)
    
    def test_execute_with_failover_all_fail(self):
        """
        测试所有数据源都失败的情况
        """
        # 模拟操作函数 - 总是失败
        def mock_operation(symbol, source_id=None):
            raise DataFetchError("模拟失败", status_code=500)
        
        # 初始化健康状态
        self.failover.initialize_health_monitoring(['source1', 'source2'])
        
        # 执行操作，应该抛出FailoverError
        with self.assertRaises(FailoverError):
            self.failover.execute_with_failover(
                mock_operation,
                'test_operation',
                'BTC/USDT'
            )

class TestIntegration(unittest.TestCase):
    """
    集成测试 - 测试完整的轮巡流程
    """
    
    def setUp(self):
        """
        设置测试环境
        """
        self.config = {
            'data_sources': [
                {'id': 'source1', 'name': 'Source 1', 'priority': 1},
                {'id': 'source2', 'name': 'Source 2', 'priority': 2},
                {'id': 'source3', 'name': 'Source 3', 'priority': 3}
            ],
            'price_validation': {
                'max_price_deviation': 0.05,
                'min_sources_required': 2
            },
            'max_retries': 2,
            'base_retry_delay': 0.1
        }
        self.failover = FailoverStrategy(self.config)
    
    @patch('src.core.advanced_price_fetcher.AdvancedPriceFetcher.get_current_price')
    def test_round_robin_integration(self, mock_get_price):
        """
        测试完整的轮巡集成流程
        """
        # 模拟不同的响应
        mock_get_price.side_effect = [
            # 第一次调用失败
            DataFetchError("Source 1 失败", status_code=500),
            # 第二次调用返回有效价格
            95000.0
        ]
        
        # 初始化健康状态
        self.failover.initialize_health_monitoring(['source1', 'source2'])
        
        # 执行操作
        result = self.failover.execute_with_failover(
            self.failover.price_fetcher.get_current_price,
            '获取价格',
            'BTC/USDT'
        )
        
        # 验证结果
        self.assertEqual(result, 95000.0)
        # 验证调用了两次
        self.assertEqual(mock_get_price.call_count, 2)

# 性能测试类
class TestPerformance(unittest.TestCase):
    """
    性能测试 - 测试轮巡的性能和可靠性
    """
    
    def setUp(self):
        """
        设置测试环境
        """
        self.config = {
            'data_sources': [
                {'id': 'source1', 'name': 'Source 1', 'priority': 1},
                {'id': 'source2', 'name': 'Source 2', 'priority': 2},
                {'id': 'source3', 'name': 'Source 3', 'priority': 3}
            ],
            'max_retries': 2,
            'base_retry_delay': 0.01  # 减少测试时间
        }
        self.failover = FailoverStrategy(self.config)
    
    def test_round_robin_performance(self):
        """
        测试轮巡性能 - 模拟高并发场景
        """
        # 记录成功和失败次数
        success_count = 0
        failure_count = 0
        total_time = 0
        
        # 模拟操作函数 - 80%的成功率
        def mock_operation(symbol, source_id=None):
            if random.random() < 0.8:
                # 80%概率成功
                time.sleep(0.01)  # 模拟网络延迟
                return 95000.0 + random.uniform(-1000, 1000)
            else:
                # 20%概率失败
                time.sleep(0.01)
                raise DataFetchError("模拟失败", status_code=random.choice([500, 503, 429]))
        
        # 初始化健康状态
        self.failover.initialize_health_monitoring(['source1', 'source2', 'source3'])
        
        # 执行多次请求
        num_requests = 20
        for i in range(num_requests):
            start_time = time.time()
            try:
                result = self.failover.execute_with_failover(
                    mock_operation,
                    '性能测试',
                    'BTC/USDT'
                )
                success_count += 1
            except FailoverError:
                failure_count += 1
            finally:
                total_time += time.time() - start_time
        
        # 打印性能统计
        logger.info(f"性能测试结果:")
        logger.info(f"  总请求数: {num_requests}")
        logger.info(f"  成功数: {success_count}")
        logger.info(f"  失败数: {failure_count}")
        logger.info(f"  成功率: {success_count / num_requests * 100:.2f}%")
        logger.info(f"  平均响应时间: {total_time / num_requests * 1000:.2f}ms")
        
        # 验证成功率应该很高
        self.assertGreaterEqual(success_count, num_requests * 0.9)  # 至少90%成功率

# 运行测试
if __name__ == '__main__':
    # 创建测试套件
    test_suite = unittest.TestSuite()
    
    # 添加所有测试类
    test_suite.addTest(unittest.makeSuite(TestDataSourceHealth))
    test_suite.addTest(unittest.makeSuite(TestAdvancedPriceFetcher))
    test_suite.addTest(unittest.makeSuite(TestPriceValidator))
    test_suite.addTest(unittest.makeSuite(TestFailoverStrategy))
    test_suite.addTest(unittest.makeSuite(TestIntegration))
    
    # 性能测试可以选择性运行
    # test_suite.addTest(unittest.makeSuite(TestPerformance))
    
    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    # 输出结果摘要
    print(f"\n测试结果摘要:")
    print(f"  运行测试数: {result.testsRun}")
    print(f"  失败数: {len(result.failures)}")
    print(f"  错误数: {len(result.errors)}")
    print(f"  跳过数: {len(result.skipped)}")
    
    if result.wasSuccessful():
        print("\n✅ 所有测试通过！")
    else:
        print("\n❌ 测试失败！")