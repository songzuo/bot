"""
测试分页API返回的数据
"""

import sys
sys.path.append('.')

from trading_engine import IntelligentTradingEngine
import time

def test_pagination_logic():
    """测试分页逻辑"""
    print("测试分页API逻辑...")

    # 模拟一些交易数据
    trading_engine = IntelligentTradingEngine()

    # 添加一些模拟交易数据
    mock_trades = []
    for i in range(50):
        mock_trades.append({
            'timestamp': time.time() - (50-i) * 3600,  # 从早到晚
            'symbol': f'BTC/USDT',
            'action': 'open_position' if i % 2 == 0 else 'close_position',
            'side': 'long' if i % 3 == 0 else 'short',
            'size': 0.01,
            'price': 50000 + i,
            'fee': 5.0,
            'pnl': i * 10 if i % 2 == 1 else 0
        })

    trading_engine.trading_history = mock_trades

    total_trades = len(trading_engine.trading_history)
    print(f"总交易数: {total_trades}")

    # 测试分页逻辑
    for page in [1, 2, 3]:
        limit = 20
        offset = (page - 1) * limit

        # 当前的SB逻辑
        start_idx = max(0, total_trades - offset - limit)
        end_idx = max(0, total_trades - offset)
        history = trading_engine.trading_history[start_idx:end_idx]

        print(f"\nPage {page}:")
        print(f"  offset: {offset}")
        print(f"  start_idx: {start_idx}, end_idx: {end_idx}")
        print(f"  返回数据条数: {len(history)}")
        if history:
            print(f"  第一条时间: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(history[0]['timestamp']))}")
            print(f"  最后一条时间: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(history[-1]['timestamp']))}")

if __name__ == "__main__":
    test_pagination_logic()