#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试数据源轮巡功能并获取比特币和以太坊的历史最低价及实时价格
"""

import os
import sys
import time
from datetime import datetime, timedelta
import logging
import json

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.source_manager import get_source_manager

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def get_24h_ago_timestamp():
    """获取24小时前的时间戳（毫秒）"""
    return int((datetime.now() - timedelta(days=1)).timestamp() * 1000)

def get_today_timestamp():
    """获取今天0点的时间戳（毫秒）"""
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    return int(today.timestamp() * 1000)

def find_lowest_price(ohlcv_data):
    """从OHLCV数据中找出最低价"""
    if not ohlcv_data:
        return None
    
    # OHLCV格式：[timestamp, open, high, low, close, volume]
    lowest = float('inf')
    for candle in ohlcv_data:
        if len(candle) >= 5:
            low_price = candle[3]  # low 价格在索引3
            if low_price < lowest:
                lowest = low_price
    
    return lowest if lowest != float('inf') else None

def fetch_historical_low(symbol, timeframe='1h'):
    """获取昨天的最低价"""
    logger.info(f"正在获取 {symbol} 的历史数据...")
    
    # 获取时间戳
    since = get_24h_ago_timestamp()
    
    # 使用数据源管理器获取OHLCV数据
    manager = get_source_manager()
    
    # 尝试获取数据，使用轮巡功能
    try:
        # 获取24小时的数据，每小时一个candle，需要24个
        ohlcv_data, source_id = manager.fetch_data_with_fallback(
            data_type='ohlcv', 
            symbol=symbol, 
            timeframe=timeframe, 
            since=since,
            limit=24
        )
        
        logger.info(f"成功从数据源 {source_id} 获取到 {len(ohlcv_data)} 条 {symbol} 的OHLCV数据")
        
        # 找出最低价
        lowest_price = find_lowest_price(ohlcv_data)
        
        return {
            'symbol': symbol,
            'source': source_id,
            'lowest_price': lowest_price,
            'data_points': len(ohlcv_data)
        }
    except Exception as e:
        logger.error(f"获取 {symbol} 历史数据失败: {str(e)}")
        return {
            'symbol': symbol,
            'error': str(e),
            'lowest_price': None
        }

def fetch_current_price(symbol):
    """获取实时价格"""
    logger.info(f"正在获取 {symbol} 的实时价格...")
    
    # 使用数据源管理器获取市场数据
    manager = get_source_manager()
    
    try:
        # 首先尝试获取最新的OHLCV数据（最近一根candle）
        ohlcv_data, source_id = manager.fetch_data_with_fallback(
            data_type='ohlcv',
            symbol=symbol,
            timeframe='1m',
            limit=1
        )
        
        if ohlcv_data and len(ohlcv_data[0]) >= 5:
            current_price = ohlcv_data[0][4]  # close 价格在索引4
            logger.info(f"成功从数据源 {source_id} 获取到 {symbol} 的实时价格: {current_price}")
            return {
                'symbol': symbol,
                'source': source_id,
                'current_price': current_price
            }
        else:
            logger.warning(f"无法从OHLCV数据中提取 {symbol} 的实时价格")
            # 尝试获取市场行情（如果支持）
            try:
                markets, source_id = manager.fetch_markets()
                # 查找特定市场的价格
                for market in markets:
                    if market.get('symbol') == symbol or market.get('id') == symbol:
                        current_price = market.get('last') or market.get('close') or market.get('price')
                        if current_price:
                            logger.info(f"成功从市场数据中获取到 {symbol} 的价格: {current_price}")
                            return {
                                'symbol': symbol,
                                'source': source_id,
                                'current_price': current_price
                            }
            except Exception as e2:
                logger.error(f"尝试获取市场数据失败: {str(e2)}")
            
            raise Exception("无法获取实时价格数据")
            
    except Exception as e:
        logger.error(f"获取 {symbol} 实时价格失败: {str(e)}")
        return {
            'symbol': symbol,
            'error': str(e),
            'current_price': None
        }

def print_results(btc_result, eth_result):
    """打印结果"""
    print("="*60)
    print("加密货币价格查询结果")
    print(f"查询时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60)
    
    # 打印比特币结果
    print("\n[比特币 (BTC/USDT)]")
    if btc_result.get('lowest_price') is not None:
        print(f"昨天最低价: ${btc_result['lowest_price']:.2f}")
        print(f"数据源: {btc_result['source']}")
    else:
        print(f"获取昨天最低价失败: {btc_result.get('error', '未知错误')}")
    
    if btc_result.get('current_price') is not None:
        print(f"实时价格: ${btc_result['current_price']:.2f}")
    else:
        print(f"获取实时价格失败: {btc_result.get('current_price_error', '未知错误')}")
    
    # 打印以太坊结果
    print("\n[以太坊 (ETH/USDT)]")
    if eth_result.get('lowest_price') is not None:
        print(f"昨天最低价: ${eth_result['lowest_price']:.2f}")
        print(f"数据源: {eth_result['source']}")
    else:
        print(f"获取昨天最低价失败: {eth_result.get('error', '未知错误')}")
    
    if eth_result.get('current_price') is not None:
        print(f"实时价格: ${eth_result['current_price']:.2f}")
    else:
        print(f"获取实时价格失败: {eth_result.get('current_price_error', '未知错误')}")
    
    print("="*60)

def main():
    """主函数"""
    try:
        print("开始测试数据源轮巡功能...")
        print("正在初始化数据源管理器...")
        
        # 初始化数据源管理器
        manager = get_source_manager()
        print("数据源管理器初始化成功")
        
        # 显示可用的数据源
        sources = manager.get_source_info()
        print(f"\n已加载的数据源数量: {len(sources)}")
        for source_id, info in sources.items():
            print(f"- {source_id} (状态: {info.get('health', {}).get('status', 'unknown')})")
        
        # 等待几秒钟让数据源健康检查完成
        print("\n等待数据源健康检查完成...")
        time.sleep(3)
        
        # 检查健康的数据源
        healthy_sources = manager.get_healthy_sources()
        print(f"\n健康的数据源数量: {len(healthy_sources)}")
        for source_id in healthy_sources:
            print(f"- {source_id}")
        
        # 手动执行一次健康检查
        print("\n执行数据源健康检查...")
        for source_id in sources:
            try:
                health_status = manager._check_source_health(source_id)
                print(f"{source_id} 健康检查结果: {health_status}")
            except Exception as e:
                print(f"{source_id} 健康检查失败: {str(e)}")
        
        # 获取比特币数据
        btc_result = fetch_historical_low('BTC/USDT')
        print(f"比特币历史数据获取结果: {btc_result}")
        btc_current = fetch_current_price('BTC/USDT')
        print(f"比特币实时价格获取结果: {btc_current}")
        btc_result['current_price'] = btc_current.get('current_price')
        btc_result['current_price_error'] = btc_current.get('error')
        
        # 获取以太坊数据
        eth_result = fetch_historical_low('ETH/USDT')
        print(f"以太坊历史数据获取结果: {eth_result}")
        eth_current = fetch_current_price('ETH/USDT')
        print(f"以太坊实时价格获取结果: {eth_current}")
        eth_result['current_price'] = eth_current.get('current_price')
        eth_result['current_price_error'] = eth_current.get('error')
        
        # 打印结果
        print_results(btc_result, eth_result)
        
        # 保存结果到文件
        results = {
            'timestamp': datetime.now().isoformat(),
            'btc': btc_result,
            'eth': eth_result
        }
        
        with open('price_results.json', 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        print("\n结果已保存到 price_results.json 文件")
        
    except Exception as e:
        print(f"\n发生错误: {str(e)}")
        import traceback
        print("\n错误堆栈:")
        traceback.print_exc()

if __name__ == "__main__":
    main()