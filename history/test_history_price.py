#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
历史价格获取功能演示脚本
用于直接测试我们的多数据源轮巡和故障转移功能
"""

import logging
import sys
import time
from datetime import datetime, timedelta

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger('history_price_test')

# 添加项目根目录到Python路径
sys.path.append('e:\\iflow\\bot2\\freqtrade-2025.10\\history')

try:
    from src.core.advanced_price_fetcher import AdvancedPriceFetcher
    from src.core.price_validator import PriceValidator
    from src.core.failover_strategy import FailoverStrategy
    from src.utils.exceptions import AllSourcesFailedError
    logger.info("✅ 成功导入所有必要的模块")
except ImportError as e:
    logger.error(f"❌ 导入模块失败: {e}")
    sys.exit(1)


def test_historical_low_price():
    """
    测试获取历史最低价功能
    """
    logger.info("===== 开始测试历史最低价获取功能 =====")
    
    # 初始化组件
    fetcher = AdvancedPriceFetcher()
    validator = PriceValidator()
    failover = FailoverStrategy(fetcher, validator)
    
    # 测试的交易对
    symbols = ['BTC/USDT', 'ETH/USDT']
    
    # 计算时间范围（过去7天）
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)
    
    # 格式化日期
    start_date_str = start_date.strftime('%Y-%m-%d')
    end_date_str = end_date.strftime('%Y-%m-%d')
    
    logger.info(f"时间范围: {start_date_str} 到 {end_date_str}")
    
    for symbol in symbols:
        logger.info(f"\n----- 测试 {symbol} 历史最低价获取 -----")
        
        try:
            # 使用failover策略获取历史最低价
            result = failover.get_historical_low_price(
                symbol=symbol,
                start_date=start_date_str,
                end_date=end_date_str
            )
            
            logger.info(f"✅ 成功获取 {symbol} 历史数据")
            logger.info(f"  共识最低价: ${result['consensus_low_price']:.2f}")
            logger.info(f"  数据源数量: {len(result['source_prices'])}")
            logger.info(f"  验证状态: {'通过' if result['validation_passed'] else '失败'}")
            
            # 显示各数据源的价格
            if result['source_prices']:
                logger.info("  各数据源价格:")
                for source, price_info in result['source_prices'].items():
                    logger.info(f"    - {source}: ${price_info['price']:.2f} (时间: {price_info['timestamp']})")
            
            # 显示验证详情
            if 'validation_details' in result:
                logger.info("  验证详情:")
                for detail in result['validation_details']:
                    logger.info(f"    - {detail}")
            
        except AllSourcesFailedError as e:
            logger.error(f"❌ 所有数据源都无法获取 {symbol} 历史数据")
            logger.error(f"  错误详情: {str(e)}")
            if hasattr(e, 'source_errors'):
                logger.error("  各数据源错误:")
                for source, error in e.source_errors.items():
                    logger.error(f"    - {source}: {error}")
        except Exception as e:
            logger.error(f"❌ 获取 {symbol} 历史数据时发生未知错误: {str(e)}")
        
        # 添加延迟，避免触发API速率限制
        time.sleep(2)
    
    logger.info("\n===== 历史最低价获取功能测试完成 =====")


def test_yesterday_low_price():
    """
    测试获取昨日最低价功能
    """
    logger.info("\n===== 开始测试昨日最低价获取功能 =====")
    
    # 初始化组件
    fetcher = AdvancedPriceFetcher()
    validator = PriceValidator()
    failover = FailoverStrategy(fetcher, validator)
    
    # 测试的交易对
    symbols = ['BTC/USDT', 'ETH/USDT']
    
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    logger.info(f"查询日期: {yesterday}")
    
    for symbol in symbols:
        logger.info(f"\n----- 测试 {symbol} 昨日最低价获取 -----")
        
        try:
            # 使用failover策略获取昨日最低价
            result = failover.get_historical_low_price(
                symbol=symbol,
                start_date=yesterday,
                end_date=yesterday  # 同一天开始和结束，获取单日数据
            )
            
            logger.info(f"✅ 成功获取 {symbol} 昨日数据")
            logger.info(f"  共识最低价: ${result['consensus_low_price']:.2f}")
            logger.info(f"  数据源数量: {len(result['source_prices'])}")
            
        except AllSourcesFailedError as e:
            logger.error(f"❌ 所有数据源都无法获取 {symbol} 昨日数据")
            logger.error(f"  错误详情: {str(e)}")
        except Exception as e:
            logger.error(f"❌ 获取 {symbol} 昨日数据时发生未知错误: {str(e)}")
        
        time.sleep(2)
    
    logger.info("\n===== 昨日最低价获取功能测试完成 =====")


if __name__ == "__main__":
    logger.info("启动历史价格获取功能验证...")
    
    try:
        # 测试历史最低价
        test_historical_low_price()
        
        # 测试昨日最低价
        test_yesterday_low_price()
        
        logger.info("\n🎉 所有测试完成！")
    except KeyboardInterrupt:
        logger.info("测试被用户中断")
    except Exception as e:
        logger.error(f"测试过程中发生严重错误: {str(e)}")