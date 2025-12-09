"""
测试时间显示
"""

import time

def test_time_display():
    """测试时间显示"""
    print("=== 测试交易时间显示 ===")

    # 创建模拟的交易数据
    base_time = time.time() - 3600 * 2  # 2小时前
    mock_trades = [
        {
            'action': 'open_position',
            'symbol': 'BTC/USDT',
            'side': 'long',
            'size': 0.001,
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
            'size': 0.001,
            'price': 51500.0,
            'leverage': 3,
            'fee': 5.15,
            'pnl': 150.0,
            'timestamp': base_time + 7200,  # 2小时前
            'reason': '测试平仓1'
        }
    ]

    print("模拟交易数据:")
    for i, trade in enumerate(mock_trades):
        action = '开仓' if trade['action'] == 'open_position' else '平仓'
        timestamp = trade['timestamp']
        time_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(timestamp))
        print(f"  {i+1}. {action} {trade['symbol']}")
        print(f"     时间戳: {timestamp}")
        print(f"     转换时间: {time_str}")

    print("\n=== 测试JavaScript时间转换逻辑 ===")

    # 模拟前端的时间转换逻辑
    for i, trade in enumerate(mock_trades):
        tradeTimestamp = trade['timestamp']
        # 模拟JavaScript的 new Date(timestamp * 1000).toLocaleString()
        time_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(tradeTimestamp))

        print(f"交易 {i+1} 前端应该显示的时间: {time_str}")

if __name__ == "__main__":
    test_time_display()