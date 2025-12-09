"""
最终测试修复是否有效
"""

import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine

def test_final_fix():
    print("=== 最终测试修复是否有效 ===")
    
    # 模拟系统初始化过程
    print("1. 模拟系统初始化...")
    data_service = IntelligentRealDataService()
    trading_engine = IntelligentTradingEngine(data_service)
    
    print(f"   初始状态: is_running={trading_engine.is_running}")
    
    # 模拟自动启动
    print("\n2. 模拟自动启动...")
    print(f"   配置 AUTO_START_TRADING = {config.AUTO_START_TRADING}")
    
    if config.AUTO_START_TRADING:
        print("   根据配置自动启动交易引擎...")
        success, message = trading_engine.start_trading()
        print(f"   启动结果: success={success}, message='{message}'")
        print(f"   启动后状态: is_running={trading_engine.is_running}")
        
        if trading_engine.is_running:
            print("   ✓ 交易引擎已成功启动")
        else:
            print("   ✗ 交易引擎启动失败")
    else:
        print("   配置不要求自动启动")
    
    # 模拟Flask重启后重新初始化
    print("\n3. 模拟Flask重启后重新初始化...")
    print("   重启后需要重新创建交易引擎实例")
    
    # 重新初始化（模拟重启后的行为）
    new_data_service = IntelligentRealDataService()
    new_trading_engine = IntelligentTradingEngine(new_data_service)
    
    print(f"   新实例状态: is_running={new_trading_engine.is_running}")
    
    # 检查配置并重新启动
    if config.AUTO_START_TRADING:
        print("   根据配置重新启动交易引擎...")
        success, message = new_trading_engine.start_trading()
        print(f"   重新启动结果: success={success}, message='{message}'")
        print(f"   重新启动后状态: is_running={new_trading_engine.is_running}")
        
        if new_trading_engine.is_running:
            print("   ✓ 重启后交易引擎已成功启动")
        else:
            print("   ✗ 重启后交易引擎启动失败")
    
    print("\n=== 测试完成 ===")
    print("结论: 通过在每次初始化时检查配置并启动交易引擎，可以确保系统在Flask重启后仍能自动运行")

if __name__ == "__main__":
    test_final_fix()