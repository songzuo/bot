"""
测试分页功能
"""

import sys
import os
import time

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine

def test_pagination():
    print("=== 测试分页功能 ===")
    
    # 初始化服务
    print("1. 初始化服务...")
    data_service = IntelligentRealDataService()
    trading_engine = IntelligentTradingEngine(data_service)
    
    # 添加测试数据
    print("2. 添加测试交易记录...")
    for i in range(50):
        trade_record = {
            'action': 'open_position' if i % 2 == 0 else 'close_position',
            'symbol': f'BTC/USDT',
            'side': 'long' if i % 3 == 0 else 'short',
            'size': 0.1 + i * 0.01,
            'price': 50000 + i * 100,
            'leverage': 5,
            'margin': 1000 + i * 10,
            'fee': 5 + i * 0.1,
            'timestamp': time.time() - (50 - i) * 300,  # 按时间顺序添加
            'reason': f'测试交易 {i+1}'
        }
        trading_engine.trading_history.append(trade_record)
    
    print(f"   总交易记录数: {len(trading_engine.trading_history)}")
    
    # 测试分页逻辑
    print("\n3. 测试分页逻辑...")
    
    # 模拟API分页请求
    def get_paginated_history(page, limit):
        total_trades = len(trading_engine.trading_history)
        total_pages = (total_trades + limit - 1) // limit if limit > 0 else 1
        offset = (page - 1) * limit
        
        if limit > 0:
            # 计算正确的索引范围（从最新开始取）
            start_idx = max(0, total_trades - offset - limit)
            end_idx = max(0, total_trades - offset)
            history = trading_engine.trading_history[start_idx:end_idx]
        else:
            history = trading_engine.trading_history
            
        return {
            "history": history,
            "pagination": {
                "page": page,
                "limit": limit,
                "total_trades": total_trades,
                "total_pages": total_pages,
                "has_next": page < total_pages,
                "has_prev": page > 1
            }
        }
    
    # 测试第一页
    print("   测试第1页 (limit=10):")
    result = get_paginated_history(1, 10)
    print(f"     记录数: {len(result['history'])}")
    print(f"     总页数: {result['pagination']['total_pages']}")
    print(f"     有下一页: {result['pagination']['has_next']}")
    print(f"     有上一页: {result['pagination']['has_prev']}")
    
    # 显示第一页的最后几条记录（应该是最新的）
    print("     最新记录:")
    for i, trade in enumerate(result['history'][-3:]):  # 显示最后3条
        timestamp = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(trade['timestamp']))
        action_text = '开仓' if trade['action'] == 'open_position' else '平仓'
        print(f"       {len(result['history'])-2+i}. {timestamp} {action_text} {trade['symbol']} {trade['side']}")
    
    # 测试第二页
    print("\n   测试第2页 (limit=10):")
    result = get_paginated_history(2, 10)
    print(f"     记录数: {len(result['history'])}")
    print(f"     有下一页: {result['pagination']['has_next']}")
    print(f"     有上一页: {result['pagination']['has_prev']}")
    
    print("\n=== 测试完成 ===")

if __name__ == "__main__":
    test_pagination()