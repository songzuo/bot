#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
综合测试入口脚本
运行所有轮巡和故障转移功能测试
"""

import os
import sys
import logging
import json
import time
import subprocess
from datetime import datetime

# 设置日志
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('comprehensive_tests')

class ComprehensiveTester:
    """
    综合测试运行器
    """
    
    def __init__(self):
        """
        初始化测试运行器
        """
        self.results_dir = 'test_results'
        self.test_start_time = None
        self.test_results = {
            'timestamp': datetime.now().isoformat(),
            'tests': [],
            'summary': {}
        }
        
        # 创建结果目录
        if not os.path.exists(self.results_dir):
            os.makedirs(self.results_dir)
            logger.info(f"创建结果目录: {self.results_dir}")
    
    def run_all_tests(self):
        """
        运行所有测试
        """
        logger.info("\n===== 开始综合测试 =====")
        self.test_start_time = time.time()
        
        try:
            # 1. 运行单元测试
            self._run_unit_tests()
            
            # 2. 运行故障转移演示
            self._run_failover_demo()
            
            # 3. 运行集成测试 - 模拟真实场景
            self._run_integration_test()
            
            # 4. 生成测试报告
            self._generate_test_report()
            
            logger.info("\n===== 综合测试完成 =====")
            
        except Exception as e:
            logger.error(f"测试过程中发生错误: {str(e)}")
        finally:
            # 计算总测试时间
            total_time = time.time() - self.test_start_time
            self.test_results['summary']['total_execution_time'] = total_time
            logger.info(f"总测试时间: {total_time:.2f}秒")
            
            # 保存结果
            self._save_results()
    
    def _run_unit_tests(self):
        """
        运行单元测试
        """
        logger.info("\n----- 运行单元测试 -----")
        
        test_file = 'tests/test_round_robin.py'
        if not os.path.exists(test_file):
            logger.error(f"测试文件不存在: {test_file}")
            return
        
        try:
            # 运行测试并捕获输出
            process = subprocess.Popen(
                [sys.executable, test_file],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            stdout, stderr = process.communicate()
            exit_code = process.returncode
            
            # 记录结果
            test_result = {
                'name': 'unit_tests',
                'timestamp': datetime.now().isoformat(),
                'exit_code': exit_code,
                'success': exit_code == 0
            }
            
            # 解析测试输出以获取更多信息
            if stdout:
                test_result['stdout'] = stdout
                # 提取测试统计信息
                if '测试结果摘要:' in stdout:
                    summary_lines = stdout.split('测试结果摘要:')[1].strip().split('\n')
                    for line in summary_lines:
                        if '运行测试数:' in line:
                            test_result['tests_run'] = int(line.split(':')[-1].strip())
                        elif '失败数:' in line:
                            test_result['failures'] = int(line.split(':')[-1].strip())
                        elif '错误数:' in line:
                            test_result['errors'] = int(line.split(':')[-1].strip())
                        elif '跳过数:' in line:
                            test_result['skipped'] = int(line.split(':')[-1].strip())
            
            if stderr:
                test_result['stderr'] = stderr
                logger.error(f"单元测试stderr: {stderr}")
            
            self.test_results['tests'].append(test_result)
            
            # 打印测试结果
            if exit_code == 0:
                logger.info("✅ 单元测试通过!")
            else:
                logger.error(f"❌ 单元测试失败, 退出码: {exit_code}")
                logger.error(stdout)
                
        except Exception as e:
            logger.error(f"运行单元测试时发生错误: {str(e)}")
    
    def _run_failover_demo(self):
        """
        运行故障转移演示
        """
        logger.info("\n----- 运行故障转移演示 -----")
        
        demo_file = 'failover_demo.py'
        if not os.path.exists(demo_file):
            logger.warning(f"演示文件不存在: {demo_file}")
            return
        
        try:
            # 运行演示并捕获输出
            process = subprocess.Popen(
                [sys.executable, demo_file],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            stdout, stderr = process.communicate()
            exit_code = process.returncode
            
            # 记录结果
            test_result = {
                'name': 'failover_demo',
                'timestamp': datetime.now().isoformat(),
                'exit_code': exit_code,
                'success': exit_code == 0
            }
            
            if stdout:
                test_result['stdout'] = stdout
            
            if stderr:
                test_result['stderr'] = stderr
                logger.error(f"演示stderr: {stderr}")
            
            self.test_results['tests'].append(test_result)
            
            # 检查演示结果文件
            demo_result_file = 'failover_demo_results.json'
            if os.path.exists(demo_result_file):
                with open(demo_result_file, 'r', encoding='utf-8') as f:
                    demo_results = json.load(f)
                test_result['demo_results'] = demo_results
                logger.info(f"✅ 故障转移演示结果已保存到 {demo_result_file}")
            
            if exit_code == 0:
                logger.info("✅ 故障转移演示成功完成!")
            else:
                logger.error(f"❌ 故障转移演示失败, 退出码: {exit_code}")
                
        except Exception as e:
            logger.error(f"运行故障转移演示时发生错误: {str(e)}")
    
    def _run_integration_test(self):
        """
        运行集成测试 - 模拟真实场景
        """
        logger.info("\n----- 运行集成测试 -----")
        
        try:
            # 导入我们的模块进行集成测试
            from src.core.failover_strategy import get_failover_strategy
            from src.utils.exceptions import FailoverError
            
            # 配置
            config = {
                'data_sources': [
                    {'id': 'coingecko', 'name': 'CoinGecko', 'priority': 1},
                    {'id': 'cryptocompare', 'name': 'CryptoCompare', 'priority': 2},
                    {'id': 'binance', 'name': 'Binance', 'priority': 3},
                    {'id': 'coinbase', 'name': 'Coinbase', 'priority': 4}
                ],
                'max_retries': 2,
                'base_retry_delay': 1
            }
            
            # 获取故障转移策略实例
            failover_strategy = get_failover_strategy(config)
            
            # 测试场景: 尝试获取多个加密货币的价格
            symbols = ['BTC/USDT', 'ETH/USDT']
            results = {}
            success_count = 0
            failure_count = 0
            
            for symbol in symbols:
                logger.info(f"测试获取 {symbol} 价格")
                try:
                    # 尝试获取历史最低价
                    historical_low = failover_strategy.execute_with_failover(
                        failover_strategy.price_fetcher.get_historical_lowest_price,
                        f'获取{symbol}历史最低价',
                        symbol,
                        days=7
                    )
                    
                    # 尝试获取当前价格
                    current_price = failover_strategy.execute_with_failover(
                        failover_strategy.price_fetcher.get_current_price,
                        f'获取{symbol}当前价格',
                        symbol
                    )
                    
                    results[symbol] = {
                        'historical_low': historical_low,
                        'current_price': current_price,
                        'success': True
                    }
                    success_count += 1
                    logger.info(f"✅ 成功获取 {symbol}: 历史最低={historical_low}, 当前={current_price}")
                    
                except FailoverError as e:
                    results[symbol] = {
                        'error': str(e),
                        'success': False
                    }
                    failure_count += 1
                    logger.error(f"❌ 所有数据源获取 {symbol} 失败: {e}")
                except Exception as e:
                    results[symbol] = {
                        'error': str(e),
                        'success': False
                    }
                    failure_count += 1
                    logger.error(f"❌ 获取 {symbol} 时发生错误: {e}")
                
                # 延迟，避免请求过快
                time.sleep(2)
            
            # 获取健康状态摘要
            health_summary = failover_strategy.get_health_summary()
            
            # 记录结果
            test_result = {
                'name': 'integration_test',
                'timestamp': datetime.now().isoformat(),
                'success_count': success_count,
                'failure_count': failure_count,
                'price_results': results,
                'health_summary': health_summary,
                'success': success_count > 0  # 至少有一个成功就算整体成功
            }
            
            self.test_results['tests'].append(test_result)
            
            if success_count > 0:
                logger.info(f"✅ 集成测试部分成功: {success_count}成功, {failure_count}失败")
            else:
                logger.error(f"❌ 集成测试全部失败: {failure_count}失败")
                
        except ImportError as e:
            logger.error(f"导入模块失败: {e}")
        except Exception as e:
            logger.error(f"运行集成测试时发生错误: {str(e)}")
    
    def _generate_test_report(self):
        """
        生成测试报告
        """
        logger.info("\n----- 生成测试报告 -----")
        
        # 计算测试统计信息
        total_tests = len(self.test_results['tests'])
        successful_tests = sum(1 for test in self.test_results['tests'] if test.get('success', False))
        failed_tests = total_tests - successful_tests
        
        # 更新摘要
        self.test_results['summary'].update({
            'total_tests': total_tests,
            'successful_tests': successful_tests,
            'failed_tests': failed_tests,
            'success_rate': (successful_tests / total_tests * 100) if total_tests > 0 else 0
        })
        
        # 生成报告文件
        report_file = os.path.join(self.results_dir, f'test_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json')
        
        try:
            with open(report_file, 'w', encoding='utf-8') as f:
                json.dump(self.test_results, f, ensure_ascii=False, indent=2)
            
            logger.info(f"✅ 测试报告已保存到: {report_file}")
            
            # 打印简要报告
            logger.info("\n测试报告摘要:")
            logger.info(f"  总测试数: {total_tests}")
            logger.info(f"  成功数: {successful_tests}")
            logger.info(f"  失败数: {failed_tests}")
            logger.info(f"  成功率: {self.test_results['summary']['success_rate']:.2f}%")
            
            # 详细列出每个测试的结果
            for test in self.test_results['tests']:
                status = "✅ 成功" if test.get('success', False) else "❌ 失败"
                logger.info(f"  - {test['name']}: {status}")
                
                # 如果是单元测试，显示更多详细信息
                if test['name'] == 'unit_tests' and 'tests_run' in test:
                    logger.info(f"    运行测试数: {test['tests_run']}, "
                                f"失败: {test.get('failures', 0)}, "
                                f"错误: {test.get('errors', 0)}")
                
                # 如果是集成测试，显示价格获取结果
                if test['name'] == 'integration_test' and 'price_results' in test:
                    for symbol, result in test['price_results'].items():
                        if result.get('success', False):
                            logger.info(f"    {symbol}: 历史最低={result.get('historical_low')}, "
                                        f"当前={result.get('current_price')}")
                        else:
                            logger.info(f"    {symbol}: {result.get('error', '未知错误')}")
                            
        except Exception as e:
            logger.error(f"生成测试报告失败: {str(e)}")
    
    def _save_results(self):
        """
        保存测试结果
        """
        results_file = os.path.join(self.results_dir, 'latest_results.json')
        
        try:
            with open(results_file, 'w', encoding='utf-8') as f:
                json.dump(self.test_results, f, ensure_ascii=False, indent=2)
            
            logger.info(f"✅ 最新测试结果已保存到: {results_file}")
            
        except Exception as e:
            logger.error(f"保存测试结果失败: {str(e)}")

# 主函数
if __name__ == '__main__':
    # 显示欢迎信息
    print("\n" + "="*60)
    print("        多数据源轮巡和故障转移功能综合测试")
    print("="*60)
    print("此测试将验证:")
    print("  1. 单元测试 - 验证各组件功能")
    print("  2. 故障转移演示 - 展示轮巡和故障恢复")
    print("  3. 集成测试 - 模拟真实使用场景")
    print("="*60 + "\n")
    
    # 运行测试
    tester = ComprehensiveTester()
    tester.run_all_tests()
    
    # 显示完成信息
    print("\n" + "="*60)
    print("测试完成！")
    print("请查看日志输出和测试报告以获取详细结果")
    print("="*60)