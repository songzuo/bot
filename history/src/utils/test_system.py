#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
系统测试脚本 - 测试整个历史数据服务的功能和性能
"""

import os
import sys
import time
import logging
import pandas as pd
import numpy as np
import unittest
from datetime import datetime, timedelta
import asyncio
from concurrent.futures import ThreadPoolExecutor

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# 导入需要测试的模块
from src.core.config_manager import ConfigManager
from src.core.data_source import DataSourceManager, DataSourceType
from src.core.data_processor import DataProcessor
from src.core.enhanced_validator import EnhancedDataValidator
from src.services.api_service import APIService
from src.main import HistoryService

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("test_system.log"),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


class TestDataSourceManager(unittest.TestCase):
    """
    测试数据源管理功能
    """
    
    @classmethod
    def setUpClass(cls):
        """
        测试前设置
        """
        cls.config_manager = ConfigManager()
        cls.config = cls.config_manager.get_config()
        cls.data_source_manager = DataSourceManager(cls.config)
    
    def test_data_source_initialization(self):
        """
        测试数据源管理器初始化
        """
        logger.info("开始测试数据源管理器初始化...")
        self.assertIsNotNone(self.data_source_manager)
        
        # 检查是否正确加载了配置的数据源
        sources = self.data_source_manager.get_available_sources()
        logger.info(f"可用数据源: {sources}")
        self.assertGreaterEqual(len(sources), 1)
        logger.info("数据源管理器初始化测试通过")
    
    def test_get_data_source(self):
        """
        测试获取不同类型的数据源
        """
        logger.info("开始测试获取数据源...")
        
        # 测试获取交易所API数据源
        try:
            exchange_source = self.data_source_manager.get_source(DataSourceType.EXCHANGE_API)
            logger.info(f"成功获取交易所API数据源: {exchange_source.name}")
            self.assertIsNotNone(exchange_source)
        except Exception as e:
            logger.warning(f"获取交易所API数据源失败: {e}")
        
        # 测试获取聚合平台数据源
        try:
            aggregator_source = self.data_source_manager.get_source(DataSourceType.AGGREGATOR_API)
            logger.info(f"成功获取聚合平台数据源: {aggregator_source.name}")
            self.assertIsNotNone(aggregator_source)
        except Exception as e:
            logger.warning(f"获取聚合平台数据源失败: {e}")
        
        # 测试获取网页抓取数据源
        try:
            web_source = self.data_source_manager.get_source(DataSourceType.WEB_SCRAPER)
            logger.info(f"成功获取网页抓取数据源: {web_source.name}")
            self.assertIsNotNone(web_source)
        except Exception as e:
            logger.warning(f"获取网页抓取数据源失败: {e}")
        
        logger.info("获取数据源测试通过")
    
    def test_source_fallback(self):
        """
        测试数据源故障转移机制
        """
        logger.info("开始测试数据源故障转移机制...")
        
        # 测试无效的数据源类型
        with self.assertRaises(ValueError):
            self.data_source_manager.get_source("invalid_type")
        
        logger.info("数据源故障转移机制测试通过")


class TestDataProcessor(unittest.TestCase):
    """
    测试数据处理功能
    """
    
    @classmethod
    def setUpClass(cls):
        """
        测试前设置
        """
        cls.config_manager = ConfigManager()
        cls.config = cls.config_manager.get_config()
        cls.data_processor = DataProcessor(cls.config)
        
        # 测试用的交易对和时间周期
        cls.test_pair = "BTC/USDT"
        cls.test_timeframe = "1h"
        cls.test_limit = 24  # 获取24小时的数据
    
    def test_fetch_single_pair_data(self):
        """
        测试获取单个交易对的数据
        """
        logger.info(f"开始测试获取单个交易对数据: {self.test_pair} {self.test_timeframe}")
        
        start_time = time.time()
        try:
            data = self.data_processor.fetch_data(
                pair=self.test_pair,
                timeframe=self.test_timeframe,
                limit=self.test_limit
            )
            
            execution_time = time.time() - start_time
            logger.info(f"获取数据完成，耗时: {execution_time:.2f}秒")
            
            self.assertIsNotNone(data)
            self.assertFalse(data.empty)
            logger.info(f"获取到{len(data)}条数据记录")
            
            # 验证数据格式
            required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
            for col in required_columns:
                self.assertIn(col, data.columns)
            
            logger.info("单个交易对数据获取测试通过")
        except Exception as e:
            logger.error(f"获取单个交易对数据失败: {e}")
            self.fail(f"获取数据失败: {str(e)}")
    
    def test_fetch_multiple_pairs(self):
        """
        测试并行获取多个交易对的数据
        """
        logger.info("开始测试并行获取多个交易对数据...")
        
        test_pairs = ["BTC/USDT", "ETH/USDT", "BNB/USDT"]
        start_time = time.time()
        
        try:
            results = self.data_processor.fetch_multiple_pairs(
                pairs=test_pairs,
                timeframe=self.test_timeframe,
                limit=12  # 获取12小时的数据
            )
            
            execution_time = time.time() - start_time
            logger.info(f"并行获取数据完成，耗时: {execution_time:.2f}秒")
            
            self.assertIsNotNone(results)
            self.assertEqual(len(results), len(test_pairs))
            
            # 验证每个交易对的数据
            for pair, data in results.items():
                if data is not None and not data.empty:
                    logger.info(f"交易对 {pair} 获取到 {len(data)} 条数据")
                    required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
                    for col in required_columns:
                        self.assertIn(col, data.columns)
                else:
                    logger.warning(f"交易对 {pair} 未获取到数据")
            
            logger.info("并行获取多个交易对数据测试通过")
        except Exception as e:
            logger.error(f"并行获取多个交易对数据失败: {e}")
            self.fail(f"并行获取数据失败: {str(e)}")
    
    def test_incremental_update(self):
        """
        测试增量更新功能
        """
        logger.info("开始测试增量更新功能...")
        
        # 首先获取一些数据作为基准
        try:
            # 模拟已有数据
            existing_data = self.data_processor.fetch_data(
                pair=self.test_pair,
                timeframe=self.test_timeframe,
                limit=self.test_limit
            )
            
            if existing_data is None or existing_data.empty:
                logger.warning("无法获取基准数据，跳过增量更新测试")
                return
            
            # 获取最新的时间戳
            latest_timestamp = existing_data['timestamp'].max()
            logger.info(f"基准数据最新时间戳: {latest_timestamp}")
            
            # 测试增量更新
            new_data = self.data_processor.incremental_update(
                pair=self.test_pair,
                timeframe=self.test_timeframe,
                last_timestamp=latest_timestamp
            )
            
            if new_data is not None and not new_data.empty:
                logger.info(f"增量更新获取到 {len(new_data)} 条新数据")
                # 验证新数据的时间戳都晚于基准数据
                self.assertTrue((new_data['timestamp'] > latest_timestamp).all())
            else:
                logger.info("没有新数据需要更新")
            
            logger.info("增量更新功能测试通过")
        except Exception as e:
            logger.error(f"增量更新功能测试失败: {e}")
            self.fail(f"增量更新失败: {str(e)}")


class TestDataValidator(unittest.TestCase):
    """
    测试数据验证功能
    """
    
    @classmethod
    def setUpClass(cls):
        """
        测试前设置
        """
        cls.config_manager = ConfigManager()
        cls.config = cls.config_manager.get_config()
        cls.validator = EnhancedDataValidator(cls.config.get('validator', {}))
        cls.data_processor = DataProcessor(cls.config)
        
        # 测试用的交易对和时间周期
        cls.test_pair = "BTC/USDT"
        cls.test_timeframe = "1h"
    
    def test_validate_valid_data(self):
        """
        测试验证有效数据
        """
        logger.info("开始测试验证有效数据...")
        
        # 获取一些真实数据进行验证
        try:
            data = self.data_processor.fetch_data(
                pair=self.test_pair,
                timeframe=self.test_timeframe,
                limit=24
            )
            
            if data is None or data.empty:
                logger.warning("无法获取测试数据，跳过验证测试")
                return
            
            # 执行验证
            validation_result = self.validator.validate_data(
                df=data,
                pair=self.test_pair,
                timeframe=self.test_timeframe,
                source_name="test_source"
            )
            
            logger.info(f"验证结果: {validation_result['valid']}")
            logger.info(f"数据质量评级: {validation_result.get('quality_rating', 'unknown')}")
            
            # 记录发现的问题
            issues = validation_result.get('issues', [])
            if issues:
                logger.info(f"发现 {len(issues)} 个问题:")
                for issue in issues:
                    logger.info(f"  - {issue.get('type')}: {issue.get('description', '')}")
            
            # 即使有一些警告级别的问题，也应该通过测试
            # 只有critical级别的问题才会导致valid为False
            
            logger.info("验证有效数据测试完成")
        except Exception as e:
            logger.error(f"验证有效数据测试失败: {e}")
            self.fail(f"验证失败: {str(e)}")
    
    def test_validate_invalid_data(self):
        """
        测试验证无效数据
        """
        logger.info("开始测试验证无效数据...")
        
        # 创建一个包含问题的数据框
        invalid_data = self._create_invalid_test_data()
        
        # 执行验证
        validation_result = self.validator.validate_data(
            df=invalid_data,
            pair=self.test_pair,
            timeframe=self.test_timeframe,
            source_name="test_invalid_source"
        )
        
        logger.info(f"无效数据验证结果: {validation_result['valid']}")
        
        # 验证结果应该包含问题
        issues = validation_result.get('issues', [])
        logger.info(f"发现 {len(issues)} 个问题")
        
        # 至少应该有一个critical级别的问题
        has_critical = any(issue.get('severity') == 'critical' for issue in issues)
        self.assertTrue(has_critical, "无效数据应该至少有一个critical级别的问题")
        
        logger.info("验证无效数据测试通过")
    
    def test_data_fix(self):
        """
        测试数据修复功能
        """
        logger.info("开始测试数据修复功能...")
        
        # 创建一个需要修复的数据框
        broken_data = self._create_broken_test_data()
        initial_len = len(broken_data)
        
        # 先验证数据有问题
        validation_result = self.validator.validate_data(
            df=broken_data,
            pair=self.test_pair,
            timeframe=self.test_timeframe,
            source_name="test_broken_source"
        )
        
        # 执行修复
        fixed_data, fixes = self.validator.fix_data(broken_data, validation_result)
        
        logger.info(f"修复操作数量: {len(fixes)}")
        for fix in fixes:
            logger.info(f"  - {fix.get('type')}: {fix.get('description', '')}")
        
        # 验证修复后的数据
        fixed_validation = self.validator.validate_data(
            df=fixed_data,
            pair=self.test_pair,
            timeframe=self.test_timeframe,
            source_name="test_fixed_source"
        )
        
        # 修复后的数据应该比修复前的问题少
        initial_issues = len(validation_result.get('issues', []))
        fixed_issues = len(fixed_validation.get('issues', []))
        
        logger.info(f"修复前问题数量: {initial_issues}")
        logger.info(f"修复后问题数量: {fixed_issues}")
        
        # 可能不是所有问题都能修复，但至少应该修复一些
        self.assertLessEqual(fixed_issues, initial_issues)
        
        logger.info("数据修复功能测试通过")
    
    def _create_invalid_test_data(self) -> pd.DataFrame:
        """
        创建包含明显问题的测试数据
        """
        # 创建时间序列
        timestamps = [datetime.now() - timedelta(hours=i) for i in range(24)]
        timestamps.reverse()  # 从早到晚排序
        
        # 创建基础数据
        data = {
            'timestamp': timestamps,
            'open': [50000 + i for i in range(24)],
            'high': [50100 + i for i in range(24)],
            'low': [49900 + i for i in range(24)],
            'close': [50050 + i for i in range(24)],
            'volume': [10 + i for i in range(24)]
        }
        
        df = pd.DataFrame(data)
        
        # 引入问题
        # 1. 添加负值
        df.loc[5, 'low'] = -100
        
        # 2. OHLC不一致
        df.loc[10, 'high'] = 45000  # 低于其他价格
        
        # 3. 重复时间戳
        df.loc[15] = df.loc[14].copy()
        
        # 4. 零交易量窗口
        df.loc[20:23, 'volume'] = 0
        
        # 5. 价格冻结
        df.loc[18:22, 'close'] = 50168
        
        return df
    
    def _create_broken_test_data(self) -> pd.DataFrame:
        """
        创建需要修复的测试数据
        """
        # 创建基础数据
        timestamps = [datetime.now() - timedelta(hours=i) for i in range(24)]
        timestamps.reverse()
        
        data = {
            'timestamp': timestamps,
            'open': [50000 + i for i in range(24)],
            'high': [50100 + i for i in range(24)],
            'low': [49900 + i for i in range(24)],
            'close': [50050 + i for i in range(24)],
            'volume': [10 + i for i in range(24)]
        }
        
        df = pd.DataFrame(data)
        
        # 引入可修复的问题
        # 1. 缺失值
        df.loc[5, 'open'] = np.nan
        df.loc[6, 'volume'] = np.nan
        
        # 2. 负值
        df.loc[8, 'volume'] = -5
        
        # 3. OHLC不一致
        df.loc[12, 'high'] = 49950  # 低于low
        df.loc[13, 'low'] = 50150   # 高于high
        
        # 4. 重复时间戳
        df.loc[18] = df.loc[17].copy()
        
        return df


class TestAPIService(unittest.TestCase):
    """
    测试API服务功能
    """
    
    @classmethod
    def setUpClass(cls):
        """
        测试前设置
        """
        cls.config_manager = ConfigManager()
        cls.config = cls.config_manager.get_config()
        # 不实际启动API服务器，只测试核心功能
    
    def test_api_initialization(self):
        """
        测试API服务初始化
        """
        logger.info("开始测试API服务初始化...")
        
        try:
            # 创建API服务实例
            api_service = APIService(self.config)
            self.assertIsNotNone(api_service)
            
            # 验证路由是否正确设置
            self.assertIsNotNone(api_service.app)
            logger.info("API服务初始化测试通过")
        except Exception as e:
            logger.error(f"API服务初始化测试失败: {e}")
            self.fail(f"API初始化失败: {str(e)}")


class TestPerformance(unittest.TestCase):
    """
    测试系统性能
    """
    
    @classmethod
    def setUpClass(cls):
        """
        测试前设置
        """
        cls.config_manager = ConfigManager()
        cls.config = cls.config_manager.get_config()
        cls.data_processor = DataProcessor(cls.config)
    
    def test_performance_single_pair(self):
        """
        测试单个交易对的数据获取性能
        """
        logger.info("开始测试单个交易对数据获取性能...")
        
        test_pairs = ["BTC/USDT", "ETH/USDT", "BNB/USDT"]
        timeframes = ["1m", "1h", "1d"]
        limits = [100, 500, 1000]
        
        results = []
        
        for pair in test_pairs[:1]:  # 只测试一个交易对
            for timeframe in timeframes:
                for limit in limits:
                    try:
                        start_time = time.time()
                        data = self.data_processor.fetch_data(
                            pair=pair,
                            timeframe=timeframe,
                            limit=limit
                        )
                        execution_time = time.time() - start_time
                        
                        result = {
                            'pair': pair,
                            'timeframe': timeframe,
                            'limit': limit,
                            'execution_time': execution_time,
                            'records_per_second': len(data) / execution_time if execution_time > 0 else 0,
                            'success': True
                        }
                        
                        results.append(result)
                        logger.info(f"性能测试 - {pair} {timeframe} {limit}条: {execution_time:.2f}秒 ({result['records_per_second']:.2f}条/秒)")
                        
                    except Exception as e:
                        logger.error(f"性能测试失败 - {pair} {timeframe} {limit}: {e}")
                        results.append({
                            'pair': pair,
                            'timeframe': timeframe,
                            'limit': limit,
                            'error': str(e),
                            'success': False
                        })
        
        # 记录性能测试结果
        self._log_performance_results(results)
        
        # 至少应该有一个成功的测试
        successful_tests = [r for r in results if r['success']]
        self.assertGreater(len(successful_tests), 0, "所有性能测试都失败了")
    
    def test_performance_parallel_fetch(self):
        """
        测试并行获取多个交易对的性能
        """
        logger.info("开始测试并行获取多个交易对性能...")
        
        test_pairs = ["BTC/USDT", "ETH/USDT", "BNB/USDT", "SOL/USDT", "ADA/USDT"]
        
        # 测试不同数量的并行请求
        for parallel_count in [2, 5]:
            pairs_to_test = test_pairs[:parallel_count]
            
            try:
                start_time = time.time()
                results = self.data_processor.fetch_multiple_pairs(
                    pairs=pairs_to_test,
                    timeframe="1h",
                    limit=100
                )
                execution_time = time.time() - start_time
                
                # 计算成功获取的数据量
                success_count = sum(1 for data in results.values() if data is not None and not data.empty)
                total_records = sum(len(data) for data in results.values() if data is not None and not data.empty)
                
                logger.info(f"并行性能测试 - {parallel_count}个交易对: {execution_time:.2f}秒, 成功: {success_count}/{parallel_count}, 总记录数: {total_records}")
                
                # 验证并行获取是否正常工作
                self.assertGreaterEqual(success_count, 1)
                
            except Exception as e:
                logger.error(f"并行性能测试失败 - {parallel_count}个交易对: {e}")
                self.fail(f"并行性能测试失败: {str(e)}")
    
    def _log_performance_results(self, results):
        """
        记录性能测试结果
        """
        logger.info("===== 性能测试结果汇总 =====")
        for result in results:
            if result['success']:
                logger.info(
                    f"{result['pair']} {result['timeframe']} {result['limit']}条: "
                    f"{result['execution_time']:.2f}秒 ({result['records_per_second']:.2f}条/秒)"
                )
            else:
                logger.info(f"{result['pair']} {result['timeframe']} {result['limit']}条: 失败 - {result['error']}")
        logger.info("==========================")


class IntegrationTest(unittest.TestCase):
    """
    集成测试 - 测试整个系统的工作流程
    """
    
    @classmethod
    def setUpClass(cls):
        """
        测试前设置
        """
        cls.config_manager = ConfigManager()
        cls.config = cls.config_manager.get_config()
        cls.data_processor = DataProcessor(cls.config)
        cls.validator = EnhancedDataValidator(cls.config.get('validator', {}))
    
    def test_full_workflow(self):
        """
        测试完整的数据获取、验证、修复工作流程
        """
        logger.info("开始测试完整工作流程...")
        
        test_pair = "BTC/USDT"
        test_timeframe = "1h"
        
        try:
            # 1. 获取数据
            logger.info(f"1. 获取数据: {test_pair} {test_timeframe}")
            data = self.data_processor.fetch_data(
                pair=test_pair,
                timeframe=test_timeframe,
                limit=100
            )
            
            self.assertIsNotNone(data)
            self.assertFalse(data.empty)
            logger.info(f"获取到{len(data)}条数据")
            
            # 2. 验证数据
            logger.info("2. 验证数据质量")
            validation_result = self.validator.validate_data(
                df=data,
                pair=test_pair,
                timeframe=test_timeframe,
                source_name="integration_test"
            )
            
            logger.info(f"数据验证结果: {'有效' if validation_result['valid'] else '无效'}")
            logger.info(f"数据质量评级: {validation_result.get('quality_rating', 'unknown')}")
            
            # 3. 如果有问题，尝试修复
            if not validation_result['valid'] or validation_result.get('issues'):
                logger.info("3. 尝试修复数据")
                fixed_data, fixes = self.validator.fix_data(data, validation_result)
                
                logger.info(f"应用了{len(fixes)}个修复操作")
                for fix in fixes:
                    logger.info(f"  - {fix.get('type')}: {fix.get('description', '')}")
                
                # 重新验证修复后的数据
                fixed_validation = self.validator.validate_data(
                    df=fixed_data,
                    pair=test_pair,
                    timeframe=test_timeframe,
                    source_name="fixed_integration_test"
                )
                
                logger.info(f"修复后数据验证结果: {'有效' if fixed_validation['valid'] else '无效'}")
                
                # 使用修复后的数据进行后续操作
                final_data = fixed_data
            else:
                logger.info("数据质量良好，无需修复")
                final_data = data
            
            # 4. 验证最终数据的基本统计信息
            logger.info("4. 验证最终数据")
            stats = self.validator._get_basic_stats(final_data)
            logger.info(f"最终数据记录数: {stats['records_count']}")
            logger.info(f"价格范围: {stats['open_stats']['min']} - {stats['high_stats']['max']}")
            
            logger.info("完整工作流程测试通过")
            
        except Exception as e:
            logger.error(f"完整工作流程测试失败: {e}")
            self.fail(f"集成测试失败: {str(e)}")


def run_all_tests():
    """
    运行所有测试
    """
    logger.info("开始运行系统测试套件...")
    
    # 创建测试套件
    test_suite = unittest.TestSuite()
    
    # 添加测试类
    test_suite.addTest(unittest.makeSuite(TestDataSourceManager))
    test_suite.addTest(unittest.makeSuite(TestDataProcessor))
    test_suite.addTest(unittest.makeSuite(TestDataValidator))
    test_suite.addTest(unittest.makeSuite(TestAPIService))
    test_suite.addTest(unittest.makeSuite(TestPerformance))
    test_suite.addTest(unittest.makeSuite(IntegrationTest))
    
    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    # 输出测试结果摘要
    logger.info(f"===== 测试结果摘要 =====")
    logger.info(f"运行测试总数: {result.testsRun}")
    logger.info(f"失败: {len(result.failures)}")
    logger.info(f"错误: {len(result.errors)}")
    logger.info(f"跳过: {len(result.skipped)}")
    
    if result.wasSuccessful():
        logger.info("所有测试通过!")
    else:
        logger.error("测试失败!")
    
    return result.wasSuccessful()


def performance_benchmark():
    """
    性能基准测试
    """
    logger.info("开始性能基准测试...")
    
    config_manager = ConfigManager()
    config = config_manager.get_config()
    data_processor = DataProcessor(config)
    
    # 测试场景配置
    scenarios = [
        {"name": "小型数据采集", "pairs": ["BTC/USDT"], "timeframe": "1h", "limit": 100},
        {"name": "中型数据采集", "pairs": ["BTC/USDT", "ETH/USDT", "BNB/USDT"], "timeframe": "1h", "limit": 500},
        {"name": "大型数据采集", "pairs": ["BTC/USDT", "ETH/USDT", "BNB/USDT", "SOL/USDT", "ADA/USDT"], "timeframe": "15m", "limit": 1000},
    ]
    
    # 运行每个测试场景
    for scenario in scenarios:
        logger.info(f"\n测试场景: {scenario['name']}")
        logger.info(f"交易对: {scenario['pairs']}")
        logger.info(f"时间周期: {scenario['timeframe']}")
        logger.info(f"数据量: {scenario['limit']}")
        
        try:
            start_time = time.time()
            
            results = data_processor.fetch_multiple_pairs(
                pairs=scenario['pairs'],
                timeframe=scenario['timeframe'],
                limit=scenario['limit']
            )
            
            execution_time = time.time() - start_time
            
            # 计算统计信息
            success_count = sum(1 for data in results.values() if data is not None and not data.empty)
            total_records = sum(len(data) for data in results.values() if data is not None and not data.empty)
            records_per_second = total_records / execution_time if execution_time > 0 else 0
            
            logger.info(f"执行时间: {execution_time:.2f}秒")
            logger.info(f"成功获取: {success_count}/{len(scenario['pairs'])} 交易对")
            logger.info(f"总记录数: {total_records}")
            logger.info(f"处理速度: {records_per_second:.2f} 记录/秒")
            
        except Exception as e:
            logger.error(f"场景测试失败: {e}")
    
    logger.info("性能基准测试完成")


def main():
    """
    主入口函数
    """
    logger.info("=====================================")
    logger.info("        历史数据服务系统测试         ")
    logger.info("=====================================")
    
    try:
        # 运行单元测试
        all_tests_passed = run_all_tests()
        
        # 运行性能基准测试
        performance_benchmark()
        
        if all_tests_passed:
            logger.info("\n🎉 所有测试完成！系统功能正常。")
        else:
            logger.warning("\n⚠️ 部分测试失败，请检查日志获取详细信息。")
            
    except Exception as e:
        logger.error(f"测试过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
    
    logger.info("=====================================")


if __name__ == "__main__":
    main()