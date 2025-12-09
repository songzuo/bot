"""
测试Flask重启对交易引擎状态的影响
"""

import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine

# 全局变量模拟实际应用中的情况
global_trading_engine = None

def initialize_system():
    """模拟系统初始化"""
    global global_trading_engine
    
    print("初始化系统...")
    data_service = IntelligentRealDataService()
    global_trading_engine = IntelligentTradingEngine(data_service)
    
    # 启动交易引擎
    print("启动交易引擎...")
    success, message = global_trading_engine.start_trading()
    print(f"启动结果: success={success}, message='{message}'")
    print(f"交易引擎状态: is_running={global_trading_engine.is_running}")
    
    return data_service, global_trading_engine

def simulate_flask_restart():
    """模拟Flask重启"""
    global global_trading_engine
    
    print("\n=== 模拟Flask重启 ===")
    print("Flask重启后，全局变量会被重置")
    
    # 重置全局变量（模拟重启）
    global_trading_engine = None
    print("Flask重启完成，全局变量已重置")
    print(f"重启后交易引擎状态: global_trading_engine={global_trading_engine}")

def test_with_persistence():
    """测试使用持久化状态"""
    print("\n=== 测试使用持久化状态 ===")
    
    # 初始化系统
    data_service, trading_engine = initialize_system()
    
    # 模拟Flask重启
    simulate_flask_restart()
    
    # 检查重启后是否能恢复状态
    if global_trading_engine is None:
        print("✗ 重启后交易引擎状态丢失")
        print("需要重新初始化系统来恢复状态")
    else:
        print("✓ 重启后交易引擎状态保持")

if __name__ == "__main__":
    test_with_persistence()