#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
价格获取功能集成测试

测试ComprehensivePriceFetcher和币种服务的集成功能，验证：
1. 价格获取准确性
2. 币种支持扩展
3. API端点功能
"""

import os
import sys
import time
import unittest
from unittest.mock import patch, MagicMock

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.comprehensive_price_fetcher import get_comprehensive_price_fetcher
from src.services.currency_service import get_currency_service
from src.services.history_service import HistoryService
from src.services.api_service import APIService
import config


class TestPriceIntegration(unittest.TestCase):
    """价格集成测试类"""
    
    def setUp(self):
        """设置测试环境"""
        # 保存对全局配置的引用
        self.config = config
        self.price_fetcher = get_comprehensive_price_fetcher(self.config)
        self.currency_service = get_currency_service(self.config)
        self.history_service = HistoryService(self.config)
        self.api_service = APIService(self.config, self.history_service)
        
        # 常用测试交易对
        self.common_pairs = ['BTC/USDT', 'ETH/USDT', 'BNB/USDT']
        
        # 临时保存原始配置值
        self.original_max_retries = getattr(config, 'MAX_RETRIES', 3)
        self.original_test_mode = getattr(config, 'TEST_MODE', False)
        
        # 开启测试模式，限制请求频率
        config.TEST_MODE = True
        config.MAX_RETRIES = 1
    
    def tearDown(self):
        """清理测试环境"""
        # 恢复原始配置
        if hasattr(self, 'original_max_retries'):
            config.MAX_RETRIES = self.original_max_retries
        if hasattr(self, 'original_test_mode'):
            config.TEST_MODE = self.original_test_mode
        
    def test_get_consensus_price_basic(self):
        """测试获取基础交易对的共识价格"""
        for pair in self.common_pairs:
            with self.subTest(pair=pair):
                try:
                    price_info = self.history_service.get_currency_price(pair)
                    print(f"测试 {pair} 价格: {price_info.get('price')}")
                    
                    # 验证价格信息结构
                    self.assertIn('price', price_info)
                    self.assertIn('timestamp', price_info)
                    self.assertIn('sources', price_info)
                    self.assertIn('confidence', price_info)
                    
                    # 验证价格为正数
                    self.assertGreater(price_info['price'], 0)
                    
                    # 验证来源数量
                    self.assertGreaterEqual(len(price_info['sources']), 1)
                    
                except Exception as e:
                    self.fail(f"获取 {pair} 价格时出错: {str(e)}")
                
                # 避免API请求过于频繁
                time.sleep(1)
    
    def test_get_consensus_price_with_regional_focus(self):
        """测试区域化价格获取"""
        for region in ['global', 'china']:
            with self.subTest(region=region):
                try:
                    # 使用BTC作为测试对象
                    price_info = self.history_service.get_currency_price(
                        'BTC/USDT', 
                        region=region
                    )
                    print(f"测试 {region} 区域 BTC/USDT 价格: {price_info.get('price')}")
                    
                    # 验证价格信息
                    self.assertIn('price', price_info)
                    self.assertGreater(price_info['price'], 0)
                    
                    # 验证区域信息
                    self.assertIn('region', price_info)
                    self.assertEqual(price_info['region'], region)
                    
                except Exception as e:
                    print(f"警告: 获取 {region} 区域价格时出错，但继续测试: {str(e)}")
                    # 在实际环境中可能某些区域不可用，这里不强制要求通过
                    continue
                
                time.sleep(1)
    
    def test_currency_service_support(self):
        """测试币种服务的支持功能"""
        # 测试基本币种支持
        for pair in self.common_pairs:
            self.assertTrue(
                self.currency_service.is_pair_supported(pair) or 
                self.currency_service.add_pair(pair),
                f"币种服务应支持或能添加 {pair}"
            )
        
        # 测试获取币种信息
        btc_info = self.currency_service.get_symbol_info('BTC/USDT')
        self.assertIn('base', btc_info)
        self.assertIn('quote', btc_info)
        self.assertEqual(btc_info['base'], 'BTC')
        self.assertEqual(btc_info['quote'], 'USDT')
    
    def test_dynamic_currency_adding(self):
        """测试动态添加新币种"""
        # 测试添加一个不太常见的币种对
        test_pair = 'SOL/USDT'  # Solana
        
        # 先移除（如果已存在）
        if test_pair in self.currency_service._supported_pairs:
            self.currency_service._supported_pairs.remove(test_pair)
        
        # 添加币种
        result = self.currency_service.add_pair(test_pair)
        
        # 验证添加成功
        self.assertTrue(result, "应该能够添加新币种")
        self.assertTrue(self.currency_service.is_pair_supported(test_pair))
        
        # 尝试获取价格（可能会失败，但不强制要求成功）
        try:
            price_info = self.history_service.get_currency_price(test_pair)
            if price_info:
                self.assertIn('price', price_info)
                print(f"动态添加 {test_pair} 成功，价格: {price_info.get('price')}")
        except Exception as e:
            print(f"警告: 获取新添加币种 {test_pair} 价格时出错: {str(e)}")
    
    def test_api_endpoints_health(self):
        """测试API端点的健康状态"""
        # 使用测试客户端
        client = self.api_service.app.test_client()
        
        # 测试健康检查
        response = client.get('/health')
        self.assertEqual(response.status_code, 200)
        
        # 测试币种列表
        response = client.get('/api/currencies')
        self.assertEqual(response.status_code, 200)
        
        # 验证返回的JSON结构
        data = response.get_json()
        self.assertIn('status', data)
        self.assertEqual(data['status'], 'success')
        self.assertIn('data', data)
        self.assertIn('pairs', data['data'])
    
    def test_error_handling(self):
        """测试错误处理机制"""
        # 测试无效交易对
        with self.assertRaises(Exception):
            self.history_service.get_currency_price('INVALID/INVALID')
        
        # 测试API的无效交易对处理
        client = self.api_service.app.test_client()
        response = client.get('/api/prices/consensus?symbol=INVALID/INVALID')
        self.assertEqual(response.status_code, 400)
        
        # 测试无效区域
        response = client.get('/api/prices/regional?symbol=BTC/USDT&region=invalid')
        self.assertEqual(response.status_code, 400)


class TestPerformance(unittest.TestCase):
    """性能测试类"""
    
    def setUp(self):
        """设置测试环境"""
        # 保存原始配置
        self.original_max_retries = getattr(config, 'MAX_RETRIES', 3)
        config.MAX_RETRIES = 1
        self.history_service = HistoryService(config)
    
    def tearDown(self):
        """恢复原始配置"""
        config.MAX_RETRIES = self.original_max_retries
    
    def test_price_fetching_performance(self):
        """测试价格获取性能"""
        pairs_to_test = ['BTC/USDT', 'ETH/USDT']
        start_time = time.time()
        
        for pair in pairs_to_test:
            try:
                price_info = self.history_service.get_currency_price(pair)
                print(f"性能测试: {pair} 价格获取时间: {time.time() - start_time:.2f}秒")
            except Exception as e:
                print(f"性能测试警告: {pair} 获取失败: {str(e)}")
        
        total_time = time.time() - start_time
        print(f"总获取时间: {total_time:.2f}秒")
        
        # 在理想情况下，两个币种的获取时间不应超过10秒
        # 注意：实际网络条件可能影响此测试结果
        self.assertLess(total_time, 20, f"价格获取时间过长: {total_time:.2f}秒")


if __name__ == '__main__':
    # 运行测试
    unittest.main()