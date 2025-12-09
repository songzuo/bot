"""
完整测试Web界面功能
"""

import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine
from web_interface import create_web_interface

def test_full_web():
    print("=== 完整测试Web界面功能 ===")
    
    # 初始化服务
    print("1. 初始化服务...")
    data_service = IntelligentRealDataService()
    trading_engine = IntelligentTradingEngine(data_service)
    
    # 启动交易引擎
    print("2. 启动交易引擎...")
    success, message = trading_engine.start_trading()
    print(f"   启动结果: success={success}, message='{message}'")
    print(f"   交易引擎状态: is_running={trading_engine.is_running}")
    
    # 创建Flask应用
    print("\n3. 创建Flask应用...")
    app = Flask(__name__)
    
    # 注册Web界面
    print("4. 注册Web界面...")
    create_web_interface(app, data_service, trading_engine)
    
    # 模拟Web请求
    print("\n5. 模拟Web请求...")
    with app.test_client() as client:
        response = client.get('/')
        print(f"   响应状态码: {response.status_code}")
        print(f"   响应内容长度: {len(response.data)}")
        
        # 检查响应内容中是否包含运行状态
        content = response.data.decode('utf-8')
        if '运行中' in content:
            print("   ✓ 响应中包含'运行中'状态")
        elif '已停止' in content:
            print("   ✗ 响应中显示'已停止'状态")
        else:
            print("   ? 响应中未找到明确状态")
        
        # 检查是否包含交易引擎状态信息
        if str(trading_engine.is_running) in content:
            print("   ✓ 响应中包含正确的交易引擎状态")
        else:
            print("   ✗ 响应中未包含正确的交易引擎状态")
    
    print("\n=== 测试完成 ===")

if __name__ == "__main__":
    test_full_web()