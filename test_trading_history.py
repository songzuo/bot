"""
测试交易历史功能
"""

import sys
import os
import time

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine

def test_trading_history():
    print("=== 测试交易历史功能 ===")
    
    # 初始化服务
    print("1. 初始化服务...")
    data_service = IntelligentRealDataService()
    trading_engine = IntelligentTradingEngine(data_service)
    
    # 启动交易引擎
    print("2. 启动交易引擎...")
    success, message = trading_engine.start_trading()
    print(f"   启动结果: success={success}, message='{message}'")
    
    # 模拟一些交易
    print("\n3. 模拟交易记录...")
    
    # 添加一些开仓记录
    for i in range(5):
        trade_record = {
            'action': 'open_position',
            'symbol': f'BTC/USDT',
            'side': 'long' if i % 2 == 0 else 'short',
            'size': 0.1 + i * 0.05,
            'price': 50000 + i * 1000,
            'leverage': 5,
            'margin': 1000 + i * 200,
            'fee': 5 + i * 1,
            'timestamp': time.time() - (5 - i) * 3600,  # 不同时间的记录
            'reason': f'测试开仓 {i+1}'
        }
        trading_engine.trading_history.append(trade_record)
        print(f"   添加开仓记录 {i+1}: {trade_record['symbol']} {trade_record['side']}")
    
    # 添加一些平仓记录
    for i in range(3):
        trade_record = {
            'action': 'close_position',
            'symbol': f'ETH/USDT',
            'side': 'long' if i % 2 == 0 else 'short',
            'size': 1.0 + i * 0.5,
            'price': 3000 + i * 100,
            'entry_price': 2900 + i * 100,
            'exit_price': 3000 + i * 100,
            'leverage': 3,
            'pnl': 100 + i * 50,
            'fee': 3 + i * 0.5,
            'reason': f'测试平仓 {i+1}',
            'timestamp': time.time() - (3 - i) * 1800  # 不同时间的记录
        }
        trading_engine.trading_history.append(trade_record)
        print(f"   添加平仓记录 {i+1}: {trade_record['symbol']} {trade_record['side']}")
    
    print(f"\n4. 交易历史统计:")
    print(f"   总交易记录数: {len(trading_engine.trading_history)}")
    
    # 分类统计
    open_positions = [t for t in trading_engine.trading_history if t['action'] == 'open_position']
    close_positions = [t for t in trading_engine.trading_history if t['action'] == 'close_position']
    
    print(f"   开仓记录数: {len(open_positions)}")
    print(f"   平仓记录数: {len(close_positions)}")
    
    # 测试分页功能
    print("\n5. 测试分页功能...")
    page = 1
    limit = 3
    offset = (page - 1) * limit
    total_trades = len(trading_engine.trading_history)
    total_pages = (total_trades + limit - 1) // limit if limit > 0 else 1
    
    print(f"   总记录数: {total_trades}")
    print(f"   每页记录数: {limit}")
    print(f"   总页数: {total_pages}")
    
    # 获取第一页数据
    if limit > 0:
        history_page = trading_engine.trading_history[-(offset + limit):-offset] if offset < total_trades else []
    else:
        history_page = trading_engine.trading_history
    
    print(f"   第{page}页记录数: {len(history_page)}")
    for i, trade in enumerate(history_page):
        action_text = '开仓' if trade['action'] == 'open_position' else '平仓'
        print(f"     {i+1}. {action_text} {trade['symbol']} {trade['side']} @{trade['price']}")
    
    print("\n=== 测试完成 ===")

if __name__ == "__main__":
    test_trading_history()