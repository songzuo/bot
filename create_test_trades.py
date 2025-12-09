"""
创建测试交易数据
"""

import time
import sys
sys.path.append('.')

from trading_engine import IntelligentTradingEngine

def create_test_trades():
    """创建测试交易数据"""
    print("创建测试交易数据...")

    engine = IntelligentTradingEngine()

    # 模拟一些历史交易记录
    base_time = time.time() - 3600 * 24  # 从24小时前开始

    test_trades = [
        {
            'action': 'open_position',
            'symbol': 'BTC/USDT',
            'side': 'long',
            'size': 0.1,
            'price': 50000.0,
            'leverage': 3,
            'fee': 5.0,
            'timestamp': base_time + 3600,  # 1小时前
            'reason': '测试开仓1'
        },
        {
            'action': 'close_position',
            'symbol': 'BTC/USDT',
            'side': 'long',
            'size': 0.1,
            'price': 51500.0,
            'leverage': 3,
            'fee': 5.15,
            'pnl': 150.0,  # 盈利
            'timestamp': base_time + 7200,  # 2小时前
            'reason': '测试平仓1'
        },
        {
            'action': 'open_position',
            'symbol': 'ETH/USDT',
            'side': 'short',
            'size': 1.0,
            'price': 3000.0,
            'leverage': 2,
            'fee': 3.0,
            'timestamp': base_time + 10800,  # 3小时前
            'reason': '测试开仓2'
        },
        {
            'action': 'close_position',
            'symbol': 'ETH/USDT',
            'side': 'short',
            'size': 1.0,
            'price': 2950.0,
            'leverage': 2,
            'fee': 2.95,
            'pnl': 50.0,  # 盈利
            'timestamp': base_time + 14400,  # 4小时前
            'reason': '测试平仓2'
        },
        {
            'action': 'open_position',
            'symbol': 'DOGE/USDT',
            'side': 'long',
            'size': 1000.0,
            'price': 0.15,
            'leverage': 1,
            'fee': 0.15,
            'timestamp': base_time + 18000,  # 5小时前
            'reason': '测试开仓3'
        }
    ]

    # 添加测试交易到交易引擎
    engine.trading_history = test_trades
    engine.total_pnl = 200.0  # 总盈亏

    print(f"已创建 {len(test_trades)} 笔测试交易记录")
    print("交易记录:")
    for i, trade in enumerate(test_trades):
        action = '开仓' if trade['action'] == 'open_position' else '平仓'
        time_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(trade['timestamp']))
        print(f"  {i+1}. {action} {trade['symbol']} - {time_str}")

    return engine

if __name__ == "__main__":
    engine = create_test_trades()

    # 验证API会返回什么数据
    print("\n模拟API返回数据:")
    history = engine.trading_history
    print(f"总记录数: {len(history)}")

    if history:
        print("第一条记录详情:")
        for key, value in history[0].items():
            print(f"  {key}: {value}")