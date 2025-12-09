"""
测试真实交易引擎运行和数据生成
"""

import sys
import os
import time
import threading
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService
from models import TradingSignal

def test_real_trading():
    """测试真实的交易引擎运行"""
    print("=== 测试真实交易引擎运行和数据生成 ===\n")

    # 创建服务
    data_service = IntelligentRealDataService()
    trading_engine = IntelligentTradingEngine(data_service)

    print(f"初始状态:")
    print(f"  交易引擎运行: {trading_engine.is_running}")
    print(f"  交易历史: {len(trading_engine.trading_history)}")

    # 启动交易引擎
    print("\n=== 启动交易引擎 ===")
    success, message = trading_engine.start_trading()
    print(f"启动结果: {success}, 消息: {message}")
    print(f"运行状态: {trading_engine.is_running}")

    # 检查数据服务
    print("\n=== 检查数据服务 ===")
    try:
        data_service.update_market_data()
        print(f"数据服务更新成功")
        print(f"市场数据数量: {len(data_service.market_data)}")

        if data_service.market_data:
            for symbol, data in list(data_service.market_data.items())[:3]:
                print(f"  {symbol}: {data.current_price}")
    except Exception as e:
        print(f"数据服务错误: {e}")

    # 手动创建交易信号来测试
    print("\n=== 手动创建交易信号测试 ===")
    try:
        # 创建一个测试信号
        test_signal = TradingSignal(
            symbol='BTC/USDT',
            signal_type='long',
            confidence=0.8,
            entry_price=50000.0,
            stop_loss=49000.0,
            take_profit=52000.0,
            leverage=3,
            reason='手动测试信号',
            timestamp=time.time()
        )

        # 执行交易
        success = trading_engine.execute_trade(test_signal)
        print(f"手动交易执行结果: {success}")
        print(f"交易历史数量: {len(trading_engine.trading_history)}")
        print(f"持仓数量: {len(trading_engine.positions)}")

        if trading_engine.trading_history:
            latest_trade = trading_engine.trading_history[-1]
            print(f"\n最新交易记录:")
            print(f"  动作: {latest_trade.get('action')}")
            print(f"  交易对: {latest_trade.get('symbol')}")
            print(f"  时间戳: {latest_trade.get('timestamp')}")
            timestamp = latest_trade.get('timestamp')
            if timestamp:
                time_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(timestamp))
                print(f"  转换时间: {time_str}")

        # 测试平仓
        if trading_engine.positions:
            print("\n=== 测试平仓 ===")
            symbol = list(trading_engine.positions.keys())[0]
            print(f"平仓 {symbol}")
            trading_engine._close_position(symbol, 'manual_test', 51000.0)
            print(f"交易历史数量: {len(trading_engine.trading_history)}")

            if trading_engine.trading_history:
                close_trade = trading_engine.trading_history[-1]
                print(f"平仓记录:")
                print(f"  动作: {close_trade.get('action')}")
                print(f"  时间戳: {close_trade.get('timestamp')}")
                timestamp = close_trade.get('timestamp')
                if timestamp:
                    time_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(timestamp))
                    print(f"  转换时间: {time_str}")

    except Exception as e:
        print(f"手动交易测试错误: {e}")
        import traceback
        traceback.print_exc()

    # 等待一段时间看看是否有自动交易
    print("\n=== 等待自动交易（30秒） ===")
    time.sleep(30)

    print(f"\n等待后状态:")
    print(f"  交易历史数量: {len(trading_engine.trading_history)}")
    print(f"  持仓数量: {len(trading_engine.positions)}")

    if trading_engine.trading_history:
        print("\n所有交易记录:")
        for i, trade in enumerate(trading_engine.trading_history):
            timestamp = trade.get('timestamp')
            time_str = "N/A"
            if timestamp:
                time_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(timestamp))
            print(f"  {i+1}. {trade.get('action')} {trade.get('symbol')} @ {trade.get('price')} - {time_str}")

    # 停止交易引擎
    print("\n=== 停止交易引擎 ===")
    trading_engine.stop_trading()
    print(f"停止后状态: {trading_engine.is_running}")

if __name__ == "__main__":
    test_real_trading()