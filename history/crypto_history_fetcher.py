#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
加密货币历史价格获取主程序
实现多数据源轮巡、价格验证和故障转移功能
"""

import logging
import sys
import time
import json
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
import os

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('history_fetcher.log')
    ]
)
logger = logging.getLogger('crypto_history_fetcher')

# 添加项目根目录到Python路径
sys.path.append('.')

# 导入核心模块
from src.core.advanced_price_fetcher import AdvancedPriceFetcher
from src.core.price_validator import PriceValidator
from src.core.failover_strategy import FailoverStrategy
from src.utils.exceptions import AllSourcesFailedError, DataFetchError


class CryptoHistoryManager:
    """
    加密货币历史价格管理类
    提供高级接口获取历史价格和昨日最低价
    """
    
    def __init__(self):
        """初始化组件"""
        logger.info("初始化加密货币历史价格管理系统...")
        self.fetcher = AdvancedPriceFetcher()
        self.validator = PriceValidator()
        self.failover = FailoverStrategy(self.fetcher, self.validator)
        self.results_history = []  # 保存查询历史
        logger.info("系统初始化完成")
    
    def get_historical_low_price(self, symbol, start_date, end_date):
        """
        获取指定时间范围内的历史最低价
        
        Args:
            symbol: 交易对，如 'BTC/USDT'
            start_date: 开始日期，格式 'YYYY-MM-DD'
            end_date: 结束日期，格式 'YYYY-MM-DD'
            
        Returns:
            dict: 包含历史最低价信息的字典
        """
        logger.info(f"开始获取 {symbol} 从 {start_date} 到 {end_date} 的历史最低价")
        
        # 记录开始时间
        start_time = time.time()
        
        try:
            # 使用故障转移策略获取数据
            result = self.failover.get_historical_low_price(
                symbol=symbol,
                start_date=start_date,
                end_date=end_date
            )
            
            # 计算耗时
            elapsed_time = time.time() - start_time
            result['fetch_time'] = elapsed_time
            
            # 保存到历史记录
            self.results_history.append({
                'timestamp': datetime.now().isoformat(),
                'symbol': symbol,
                'time_range': {'start': start_date, 'end': end_date},
                'result': result
            })
            
            logger.info(f"✅ 成功获取 {symbol} 历史最低价: ${result['consensus_low_price']:.2f} (耗时: {elapsed_time:.2f}秒)")
            return result
            
        except AllSourcesFailedError as e:
            logger.error(f"❌ 所有数据源都无法获取 {symbol} 历史数据")
            error_info = {
                'symbol': symbol,
                'start_date': start_date,
                'end_date': end_date,
                'error': str(e),
                'source_errors': getattr(e, 'source_errors', {})
            }
            return {'success': False, 'error': error_info}
        
        except Exception as e:
            logger.error(f"❌ 获取 {symbol} 历史数据时发生未知错误: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def get_yesterday_low_price(self, symbol):
        """
        获取昨日最低价
        
        Args:
            symbol: 交易对，如 'BTC/USDT'
            
        Returns:
            dict: 包含昨日最低价信息的字典
        """
        yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
        logger.info(f"开始获取 {symbol} {yesterday} 的最低价")
        
        return self.get_historical_low_price(
            symbol=symbol,
            start_date=yesterday,
            end_date=yesterday
        )
    
    def save_results(self, filename='historical_price_results.json'):
        """
        保存查询结果到文件
        
        Args:
            filename: 保存文件名
        """
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(self.results_history, f, ensure_ascii=False, indent=2)
        logger.info(f"查询结果已保存到 {filename}")
    
    def visualize_results(self, symbol):
        """
        可视化查询结果（如果有matplotlib）
        
        Args:
            symbol: 交易对
        """
        try:
            symbol_results = [r for r in self.results_history if r['symbol'] == symbol]
            if not symbol_results:
                logger.warning(f"没有找到 {symbol} 的查询结果")
                return
            
            plt.figure(figsize=(10, 6))
            prices = [r['result'].get('consensus_low_price', 0) for r in symbol_results]
            timestamps = [r['timestamp'] for r in symbol_results]
            
            plt.plot(timestamps, prices, marker='o')
            plt.title(f'{symbol} 历史最低价查询结果')
            plt.xlabel('时间')
            plt.ylabel('价格 (USD)')
            plt.grid(True)
            plt.xticks(rotation=45)
            
            # 创建visualizations目录
            if not os.path.exists('visualizations'):
                os.makedirs('visualizations')
            
            # 保存图表
            chart_filename = f'visualizations/{symbol.replace("/", "_")}_history.png'
            plt.tight_layout()
            plt.savefig(chart_filename)
            logger.info(f"图表已保存到 {chart_filename}")
            
        except Exception as e:
            logger.error(f"可视化结果时发生错误: {str(e)}")


def main():
    """主函数 - 演示历史价格获取功能"""
    logger.info("启动加密货币历史价格获取系统...")
    
    # 初始化管理器
    manager = CryptoHistoryManager()
    
    # 测试的交易对
    symbols = ['BTC/USDT', 'ETH/USDT']
    
    print("\n===== 加密货币历史价格获取演示 =====\n")
    print(f"当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"可用数据源: {', '.join(manager.fetcher.data_sources.keys())}")
    print("\n" + "="*50)
    
    # 演示1: 获取过去7天的历史最低价
    print("\n1. 获取过去7天的历史最低价:")
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)
    start_date_str = start_date.strftime('%Y-%m-%d')
    end_date_str = end_date.strftime('%Y-%m-%d')
    print(f"时间范围: {start_date_str} 到 {end_date_str}")
    
    for symbol in symbols:
        print(f"\n----- {symbol} -----")
        result = manager.get_historical_low_price(symbol, start_date_str, end_date_str)
        
        if result.get('success') is False:
            print(f"❌ 获取失败: {result.get('error')}")
        else:
            print(f"✅ 成功获取数据")
            print(f"  共识最低价: ${result.get('consensus_low_price', 0):.2f}")
            print(f"  数据源数量: {len(result.get('source_prices', {}))}")
            print(f"  验证状态: {'通过' if result.get('validation_passed', False) else '失败'}")
            print(f"  获取耗时: {result.get('fetch_time', 0):.2f} 秒")
            
            # 显示各数据源的价格
            if result.get('source_prices'):
                print("  各数据源价格:")
                for source, price_info in result['source_prices'].items():
                    print(f"    - {source}: ${price_info.get('price', 0):.2f}")
        
        # 添加延迟，避免触发API速率限制
        time.sleep(3)
    
    # 演示2: 获取昨日最低价
    print("\n" + "="*50)
    print("\n2. 获取昨日最低价:")
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    print(f"查询日期: {yesterday}")
    
    for symbol in symbols:
        print(f"\n----- {symbol} -----")
        result = manager.get_yesterday_low_price(symbol)
        
        if result.get('success') is False:
            print(f"❌ 获取失败: {result.get('error')}")
        else:
            print(f"✅ 成功获取数据")
            print(f"  昨日共识最低价: ${result.get('consensus_low_price', 0):.2f}")
        
        time.sleep(3)
    
    # 保存结果
    manager.save_results()
    
    print("\n" + "="*50)
    print("\n🎉 演示完成！")
    print("• 查询结果已保存到 historical_price_results.json")
    print("• 详细日志已保存到 history_fetcher.log")
    print("\n系统将继续运行，监控数据源健康状态...")
    print("按 Ctrl+C 退出")
    
    try:
        # 监控模式
        while True:
            # 每30秒检查一次数据源健康状态
            time.sleep(30)
            logger.info("检查数据源健康状态...")
            for source, health in manager.failover.health_manager.health_scores.items():
                logger.info(f"  {source}: 健康分数 {health}")
                
    except KeyboardInterrupt:
        logger.info("系统已停止")
        print("\n系统已停止。")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.error(f"系统运行时发生严重错误: {str(e)}")
        print(f"\n❌ 系统错误: {str(e)}")
        sys.exit(1)