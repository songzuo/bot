
# 内存数据清空脚本
# 在系统重启时自动执行以确保内存数据与数据库同步

import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from trading_engine import IntelligentTradingEngine

def clear_memory_data():
    """清空交易引擎内存数据"""
    print("清空内存数据...")
    # 重置内存中的持仓数据
    if hasattr(IntelligentTradingEngine, '_instance') and IntelligentTradingEngine._instance:
        engine = IntelligentTradingEngine._instance
        engine.positions.clear()
        engine.trading_history.clear()
        engine.fund_transactions.clear()
        engine.open_orders.clear()
        print("内存数据已清空")
    else:
        print("交易引擎未初始化，内存数据无需清空")

if __name__ == "__main__":
    clear_memory_data()
