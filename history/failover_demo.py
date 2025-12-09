#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
容错和故障转移策略演示脚本
演示如何使用FailoverStrategy进行多数据源轮巡和故障转移
"""

import logging
import time
import json
from datetime import datetime
import random

# 设置日志
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('failover_demo')

# 导入我们的核心模块
try:
    from src.core.advanced_price_fetcher import AdvancedPriceFetcher
    from src.core.price_validator import PriceValidator
    from src.core.failover_strategy import FailoverStrategy, get_failover_strategy
    from src.utils.exceptions import FailoverError, DataFetchError
except ImportError as e:
    logger.error(f"导入模块失败: {e}")
    logger.error("请确保您在正确的目录下运行脚本")
    import sys
    sys.exit(1)

class FailoverDemo:
    """
    容错和故障转移演示类
    """
    
    def __init__(self):
        """
        初始化演示环境
        """
        # 配置
        self.config = {
            'health_check_interval': 30,  # 健康检查间隔（秒）
            'failure_threshold': 3,        # 故障阈值
            'max_retries': 3,              # 最大重试次数
            'base_retry_delay': 1,         # 基础重试延迟
            'max_retries_delay': 10,       # 最大重试延迟
            'backoff_factor': 2.0,         # 退避因子
            'circuit_breaker_failure_threshold': 5,  # 断路器故障阈值
            'circuit_breaker_reset_timeout': 60,     # 断路器重置超时
            'data_sources': [
                {'id': 'coingecko', 'name': 'CoinGecko', 'priority': 1},
                {'id': 'cryptocompare', 'name': 'CryptoCompare', 'priority': 2},
                {'id': 'binance', 'name': 'Binance', 'priority': 3},
                {'id': 'coinbase', 'name': 'Coinbase', 'priority': 4}
            ],
            'price_validation': {
                'max_price_deviation': 0.05,  # 最大价格偏差（5%）
                'min_sources_required': 2,    # 最小数据源数量
                'price_ranges': {
                    'BTC/USDT': {'min': 50000, 'max': 100000},
                    'ETH/USDT': {'min': 2000, 'max': 4000}
                }
            }
        }
        
        # 初始化故障转移策略
        self.failover_strategy = get_failover_strategy(self.config)
        self.results_file = 'failover_demo_results.json'
        self.results = []
    
    def run_demo(self):
        """
        运行演示
        """
        logger.info("开始容错和故障转移策略演示")
        logger.info(f"配置: {json.dumps(self.config, indent=2)}")
        
        try:
            # 等待健康检查线程启动
            logger.info("等待健康检查初始化...")
            time.sleep(2)
            
            # 演示1: 正常获取价格
            self._demo_normal_price_fetch()
            
            # 演示2: 模拟部分数据源失败
            self._demo_partial_failures()
            
            # 演示3: 重试机制
            self._demo_retry_mechanism()
            
            # 演示4: 多币种查询
            self._demo_multi_currency()
            
            # 演示5: 健康状态监控
            self._demo_health_monitoring()
            
            # 保存结果
            self._save_results()
            
            logger.info("演示完成！")
            
        except Exception as e:
            logger.error(f"演示过程中发生错误: {str(e)}")
        finally:
            # 停止健康监控
            self.failover_strategy.stop_health_monitoring()
    
    def _demo_normal_price_fetch(self):
        """
        演示1: 正常获取价格
        """
        logger.info("\n=== 演示1: 正常获取价格 ===")
        
        try:
            # 使用故障转移策略获取价格
            historical_price = self.failover_strategy.execute_with_failover(
                self.failover_strategy.price_fetcher.get_historical_lowest_price,
                '获取历史最低价',
                'BTC/USDT',
                days=7
            )
            
            current_price = self.failover_strategy.execute_with_failover(
                self.failover_strategy.price_fetcher.get_current_price,
                '获取当前价格',
                'BTC/USDT'
            )
            
            logger.info(f"BTC/USDT 历史最低价: {historical_price}")
            logger.info(f"BTC/USDT 当前价格: {current_price}")
            
            # 添加到结果
            self.results.append({
                'demo': 'normal_price_fetch',
                'timestamp': datetime.now().isoformat(),
                'btc_historical_low': historical_price,
                'btc_current_price': current_price
            })
            
        except FailoverError as e:
            logger.error(f"所有数据源都失败了: {e}")
        except Exception as e:
            logger.error(f"获取价格时发生错误: {e}")
    
    def _demo_partial_failures(self):
        """
        演示2: 模拟部分数据源失败
        """
        logger.info("\n=== 演示2: 模拟部分数据源失败 ===")
        
        # 模拟部分数据源失败（通过将它们添加到排除列表）
        # 这里我们只是记录日志，实际的故障转移会在execute_with_failover中自动处理
        
        # 尝试多次获取价格，以模拟不同数据源的可用性
        success_count = 0
        failure_count = 0
        
        for i in range(5):
            try:
                logger.info(f"尝试 {i+1}/5 获取ETH价格")
                price = self.failover_strategy.execute_with_failover(
                    self.failover_strategy.price_fetcher.get_current_price,
                    '获取ETH当前价格',
                    'ETH/USDT'
                )
                success_count += 1
                logger.info(f"成功获取ETH价格: {price}")
            except FailoverError as e:
                failure_count += 1
                logger.error(f"所有数据源都失败了: {e}")
            except Exception as e:
                failure_count += 1
                logger.error(f"获取价格时发生错误: {e}")
            
            # 随机延迟，模拟不同的请求间隔
            time.sleep(random.uniform(0.5, 2.0))
        
        # 添加到结果
        self.results.append({
            'demo': 'partial_failures',
            'timestamp': datetime.now().isoformat(),
            'total_attempts': 5,
            'success_count': success_count,
            'failure_count': failure_count
        })
    
    def _demo_retry_mechanism(self):
        """
        演示3: 重试机制
        """
        logger.info("\n=== 演示3: 重试机制 ===")
        
        # 创建一个故意失败几次然后成功的测试函数
        def flaky_price_function(symbol, source_id=None):
            # 模拟随机失败，50%的概率失败
            if random.random() < 0.5:
                raise DataFetchError(f"模拟数据源 {source_id} 临时失败", status_code=503)
            # 成功时返回一个随机价格
            return round(random.uniform(90000, 95000), 2)
        
        try:
            price = self.failover_strategy.execute_with_failover(
                flaky_price_function,
                '测试重试机制',
                'BTC/USDT'
            )
            
            logger.info(f"通过重试机制成功获取价格: {price}")
            
            # 添加到结果
            self.results.append({
                'demo': 'retry_mechanism',
                'timestamp': datetime.now().isoformat(),
                'success': True,
                'retrieved_price': price
            })
            
        except FailoverError as e:
            logger.error(f"即使使用重试机制也失败了: {e}")
            # 添加到结果
            self.results.append({
                'demo': 'retry_mechanism',
                'timestamp': datetime.now().isoformat(),
                'success': False,
                'error': str(e)
            })
    
    def _demo_multi_currency(self):
        """
        演示4: 多币种查询
        """
        logger.info("\n=== 演示4: 多币种查询 ===")
        
        symbols = ['BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'ADA/USDT']
        currency_results = {}
        
        for symbol in symbols:
            try:
                logger.info(f"查询 {symbol} 价格")
                current_price = self.failover_strategy.execute_with_failover(
                    self.failover_strategy.price_fetcher.get_current_price,
                    f'获取{symbol}当前价格',
                    symbol
                )
                currency_results[symbol] = {
                    'current_price': current_price,
                    'success': True
                }
                logger.info(f"成功获取 {symbol}: {current_price}")
            except Exception as e:
                currency_results[symbol] = {
                    'error': str(e),
                    'success': False
                }
                logger.error(f"获取 {symbol} 失败: {e}")
            
            # 延迟，避免请求过快
            time.sleep(1)
        
        # 添加到结果
        self.results.append({
            'demo': 'multi_currency',
            'timestamp': datetime.now().isoformat(),
            'results': currency_results
        })
    
    def _demo_health_monitoring(self):
        """
        演示5: 健康状态监控
        """
        logger.info("\n=== 演示5: 健康状态监控 ===")
        
        # 手动触发一次健康检查
        logger.info("手动执行健康检查...")
        self.failover_strategy.perform_health_check()
        
        # 获取健康状态摘要
        health_summary = self.failover_strategy.get_health_summary()
        
        logger.info("\n数据源健康状态:")
        for source_id, health_data in health_summary['sources'].items():
            logger.info(f"  {source_id}: ")
            logger.info(f"    状态: {health_data['status']}")
            logger.info(f"    健康分数: {health_data['health_score']:.1f}")
            logger.info(f"    成功率: {health_data['success_rate']:.1f}%")
            logger.info(f"    失败次数: {health_data['failures']}")
            logger.info(f"    成功次数: {health_data['successes']}")
        
        # 添加到结果
        self.results.append({
            'demo': 'health_monitoring',
            'timestamp': datetime.now().isoformat(),
            'summary': health_summary
        })
    
    def _save_results(self):
        """
        保存演示结果
        """
        try:
            with open(self.results_file, 'w', encoding='utf-8') as f:
                json.dump(self.results, f, ensure_ascii=False, indent=2)
            logger.info(f"\n演示结果已保存到 {self.results_file}")
        except Exception as e:
            logger.error(f"保存结果失败: {e}")

if __name__ == "__main__":
    # 创建并运行演示
    demo = FailoverDemo()
    demo.run_demo()