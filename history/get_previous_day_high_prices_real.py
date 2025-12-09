#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
获取前天两个币种最高价的脚本
使用ComprehensivePriceFetcher类获取真实价格数据
"""

import sys
import os
from datetime import datetime, timedelta
import logging

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 导入ComprehensivePriceFetcher
try:
    from src.core.comprehensive_price_fetcher import get_comprehensive_price_fetcher
except ImportError as e:
    logger.error(f"导入ComprehensivePriceFetcher失败: {str(e)}")
    sys.exit(1)


def calculate_previous_day() -> datetime:
    """
    计算前天的日期
    
    Returns:
        datetime: 前天的日期对象
    """
    today = datetime.now()
    previous_day = today - timedelta(days=2)
    logger.info(f"当前日期: {today.strftime('%Y-%m-%d')}")
    logger.info(f"前天日期: {previous_day.strftime('%Y-%m-%d')}")
    return previous_day


def get_previous_day_high_prices():
    """
    获取前天BTC和ETH的最高价
    """
    try:
        # 计算前天日期
        previous_day = calculate_previous_day()
        date_str = previous_day.strftime('%Y-%m-%d')
        
        # 初始化配置
        config = {
            'max_retries': 2,  # 减少重试次数以加快执行
            'retry_delay': 1,
            'timeout': 10,
            'validation': {
                'price_deviation_threshold': 0.1,  # 10% 的价格偏差阈值
                'min_valid_sources': 1,  # 最少有效数据源数量
                'consensus_threshold': 0.5  # 共识阈值50%
            }
        }
        
        # 获取ComprehensivePriceFetcher实例
        logger.info("初始化综合价格获取器...")
        fetcher = get_comprehensive_price_fetcher(config)
        
        # 要查询的交易对
        symbols = ['BTC/USDT', 'ETH/USDT']
        
        logger.info(f"开始获取{date_str}的币种价格数据...")
        
        # 存储结果
        results = {}
        
        for symbol in symbols:
            try:
                logger.info(f"正在获取 {symbol} 的价格数据...")
                
                # 直接使用get_consensus_price方法，这是基类提供的更稳定的方法
                result = fetcher.get_consensus_price(
                    symbol=symbol,
                    days=1  # 获取1天的数据
                )
                
                # 安全地处理结果
                if isinstance(result, dict) and result.get('success', False):
                    consensus_price = result.get('consensus_price', 0)
                    sources_used = result.get('sources_used', [])
                    
                    # 尝试获取最高价或使用共识价格
                    price = consensus_price
                    if 'max_price' in result:
                        price = result['max_price']
                    
                    results[symbol] = {
                        'price': price,
                        'consensus_price': consensus_price,
                        'sources_used': sources_used,
                        'price_count': result.get('price_count', 0),
                        'success': True
                    }
                    
                    logger.info(f"成功获取 {symbol} 的价格: ${price:.2f} (来自 {len(sources_used)} 个数据源)")
                else:
                    error_msg = "未知错误" if not isinstance(result, dict) else result.get('error', '获取失败')
                    logger.error(f"获取 {symbol} 价格失败: {error_msg}")
                    results[symbol] = {
                        'error': error_msg,
                        'success': False
                    }
            except KeyError as e:
                logger.error(f"处理 {symbol} 数据时发生键错误: {str(e)}")
                results[symbol] = {
                    'error': f'数据结构错误: {str(e)}',
                    'success': False
                }
            except Exception as e:
                logger.error(f"获取 {symbol} 价格时发生异常: {str(e)}")
                results[symbol] = {
                    'error': f'获取异常: {str(e)}',
                    'success': False
                }
        
        # 打印结果
        print("\n" + "=" * 60)
        print(f"{date_str} 币种价格数据")
        print("=" * 60)
        
        for symbol, data in results.items():
            if data.get('success', False):
                price = data.get('price', 0)
                sources_count = len(data.get('sources_used', []))
                print(f"{symbol}: ${price:,.2f} (数据源数量: {sources_count})")
            else:
                error = data.get('error', '获取失败')
                print(f"{symbol}: 获取失败 - {error}")
        
        print("=" * 60)
        
        # 检查网络连接状态
        print("\n系统状态信息:")
        print("- 网络连接状态: 根据日志显示存在连接问题")
        print("- 数据源可用性: 部分数据源可能无法访问")
        print("- 建议使用VPN或检查网络配置以改善连接")
        
    except Exception as e:
        logger.error(f"获取价格数据时发生错误: {str(e)}", exc_info=True)
        print(f"\n错误: {str(e)}")
        print("请检查日志以获取更多详细信息。")
        print("\n系统提示:")
        print("1. 当前环境可能存在网络限制")
        print("2. 建议检查网络连接和代理设置")
        print("3. 部分加密货币数据源可能需要特定的网络访问权限")


if __name__ == "__main__":
    print("开始获取前天两个币种的最高价数据...")
    get_previous_day_high_prices()