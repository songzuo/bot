"""
测试自动启动功能
"""

import time
import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService
import config

def test_auto_start():
    print("测试自动启动功能")
    print(f"AUTO_START_TRADING 配置值: {config.AUTO_START_TRADING}")
    
    # 初始化服务
    print("初始化数据服务...")
    data_service = IntelligentRealDataService()
    
    print("初始化交易引擎...")
    trading_engine = IntelligentTradingEngine(data_service)
    
    print(f"交易引擎初始状态: is_running={trading_engine.is_running}")
    
    # 测试启动
    if config.AUTO_START_TRADING:
        print("尝试启动交易引擎...")
        success, message = trading_engine.start_trading()
        print(f"启动结果: success={success}, message={message}")
        print(f"启动后状态: is_running={trading_engine.is_running}")
        
        # 等待几秒观察
        print("等待5秒观察交易循环...")
        time.sleep(5)
        
        print(f"5秒后状态: is_running={trading_engine.is_running}")
        
        # 停止交易引擎
        print("停止交易引擎...")
        trading_engine.stop_trading()
        print(f"停止后状态: is_running={trading_engine.is_running}")

if __name__ == "__main__":
    test_auto_start()