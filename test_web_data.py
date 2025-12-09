"""
测试Web界面数据获取
"""

import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine

def test_web_data():
    print("=== 测试Web界面数据获取 ===")
    
    # 初始化服务
    print("1. 初始化服务...")
    data_service = IntelligentRealDataService()
    trading_engine = IntelligentTradingEngine(data_service)
    
    # 启动交易引擎
    print("2. 启动交易引擎...")
    success, message = trading_engine.start_trading()
    print(f"   启动结果: success={success}, message='{message}'")
    print(f"   交易引擎状态: is_running={trading_engine.is_running}")
    
    # 获取Web界面需要的数据
    print("\n3. 获取Web界面数据...")
    
    # 获取市场数据
    current_data = data_service.get_all_market_data()
    market_stats = data_service.get_market_stats()
    print(f"   市场数据交易对数量: {len(current_data)}")
    print(f"   活跃交易对数量: {market_stats.get('active_pairs', 0)}")
    
    # 获取账户数据
    account_summary = trading_engine.get_account_summary()
    print(f"   账户摘要: is_running={account_summary.get('is_running', False)}")
    
    # 准备Web界面统计数据
    stats_data = {
        'active_pairs': market_stats.get('active_pairs', 0),
        'data_sources': market_stats.get('data_sources', 0),
        'open_positions': len(trading_engine.positions),
        'total_pnl': account_summary.get('total_pnl', 0),
        'account_balance': account_summary.get('account_balance', 0),
        'available_balance': account_summary.get('available_balance', 0),
        'unrealized_pnl': account_summary.get('total_unrealized_pnl', 0),
        'is_trading_running': trading_engine.is_running,  # 关键字段
        'strategy_mode': trading_engine.strategy_mode,
        'max_leverage': trading_engine.leverage_limits.get(trading_engine.strategy_mode, 5)
    }
    
    print(f"\n4. Web界面统计数据:")
    print(f"   is_trading_running: {stats_data['is_trading_running']}")
    print(f"   strategy_mode: {stats_data['strategy_mode']}")
    print(f"   max_leverage: {stats_data['max_leverage']}")
    
    print("\n=== 测试完成 ===")

if __name__ == "__main__":
    test_web_data()