"""
直接检查交易引擎数据
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService
import time

def check_trading_engine_data():
    """检查交易引擎中的实际数据"""
    print("=== 检查交易引擎实际数据 ===\n")

    # 创建交易引擎
    data_service = IntelligentRealDataService()
    trading_engine = IntelligentTradingEngine(data_service)

    print(f"交易引擎初始化状态:")
    print(f"  运行状态: {trading_engine.is_running}")
    print(f"  交易历史数量: {len(trading_engine.trading_history)}")
    print(f"  当前持仓数量: {len(trading_engine.positions)}")
    print(f"  账户余额: {trading_engine.account_balance}")
    print(f"  总盈亏: {trading_engine.total_pnl}")

    print("\n=== 交易历史详情 ===")
    if trading_engine.trading_history:
        for i, trade in enumerate(trading_engine.trading_history):
            print(f"\n交易 {i+1}:")
            print(f"  动作: {trade.get('action', 'N/A')}")
            print(f"  交易对: {trade.get('symbol', 'N/A')}")
            print(f"  时间戳: {trade.get('timestamp', 'N/A')}")

            timestamp = trade.get('timestamp')
            if timestamp:
                print(f"  时间戳类型: {type(timestamp)}")
                if isinstance(timestamp, (int, float)):
                    if timestamp > 0:
                        time_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(timestamp))
                        print(f"  转换时间: {time_str}")
                        print(f"  距现在秒数: {time.time() - timestamp:.0f}")
                    else:
                        print(f"  错误: 时间戳 <= 0")
                else:
                    print(f"  错误: 时间戳不是数字类型")
            else:
                print(f"  错误: 没有时间戳字段")

            print(f"  价格: {trade.get('price', 'N/A')}")
            print(f"  手续费: {trade.get('fee', 'N/A')}")
            print(f"  原因: {trade.get('reason', 'N/A')}")
    else:
        print("  没有交易历史记录！")
        print("  这就是问题所在 - Web界面显示的是当前时间因为没有真实的交易数据")

    print("\n=== 模拟一笔交易来测试 ===")

    # 手动添加一笔测试交易
    test_trade = {
        'action': 'open_position',
        'symbol': 'BTC/USDT',
        'side': 'long',
        'size': 0.001,
        'price': 50000.0,
        'leverage': 3,
        'fee': 5.0,
        'timestamp': time.time() - 3600,  # 1小时前
        'reason': '测试交易数据'
    }

    trading_engine.trading_history.append(test_trade)
    print(f"添加了测试交易，时间戳: {test_trade['timestamp']}")
    print(f"转换时间: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(test_trade['timestamp']))}")

    return trading_engine

if __name__ == "__main__":
    engine = check_trading_engine_data()