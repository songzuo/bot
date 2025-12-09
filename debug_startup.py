"""
调试系统启动过程
"""

import time
import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine

def debug_startup():
    print("=== 调试系统启动过程 ===")
    print(f"配置文件路径: {os.path.abspath('config.py')}")
    print(f"AUTO_START_TRADING = {config.AUTO_START_TRADING}")
    
    # 初始化服务
    print("\n1. 初始化数据服务...")
    data_service = IntelligentRealDataService()
    print(f"   数据服务初始化完成，交易对数量: {len(data_service.market_data)}")
    
    print("\n2. 初始化交易引擎...")
    trading_engine = IntelligentTradingEngine(data_service)
    print(f"   交易引擎初始化完成，初始状态: is_running={trading_engine.is_running}")
    
    # 检查自动启动
    print("\n3. 检查自动启动配置...")
    if config.AUTO_START_TRADING:
        print("   配置要求自动启动交易引擎")
        print("   尝试启动交易引擎...")
        success, message = trading_engine.start_trading()
        print(f"   启动结果: success={success}, message='{message}'")
        print(f"   启动后状态: is_running={trading_engine.is_running}")
        
        # 等待一段时间观察
        print("\n4. 等待5秒观察交易引擎状态...")
        time.sleep(5)
        print(f"   5秒后状态: is_running={trading_engine.is_running}")
        
        if trading_engine.is_running:
            print("   ✓ 交易引擎正在运行")
        else:
            print("   ✗ 交易引擎未运行")
    else:
        print("   配置不要求自动启动交易引擎")
    
    print("\n=== 调试完成 ===")

if __name__ == "__main__":
    debug_startup()