"""
完整测试交易历史功能
"""

import sys
import os
import time

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine
from web_interface import create_web_interface

def test_full_history():
    print("=== 完整测试交易历史功能 ===")
    
    # 初始化服务
    print("1. 初始化服务...")
    data_service = IntelligentRealDataService()
    trading_engine = IntelligentTradingEngine(data_service)
    
    # 添加测试数据
    print("2. 添加测试交易记录...")
    for i in range(30):
        trade_record = {
            'action': 'open_position' if i % 2 == 0 else 'close_position',
            'symbol': f'BTC/USDT',
            'side': 'long' if i % 3 == 0 else 'short',
            'size': 0.1 + i * 0.01,
            'price': 50000 + i * 100,
            'leverage': 5,
            'margin': 1000 + i * 10,
            'fee': 5 + i * 0.1,
            'timestamp': time.time() - (30 - i) * 300,  # 按时间顺序添加
            'reason': f'测试交易 {i+1}'
        }
        trading_engine.trading_history.append(trade_record)
    
    print(f"   总交易记录数: {len(trading_engine.trading_history)}")
    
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
        
        # 检查响应内容
        content = response.data.decode('utf-8')
        
        # 检查是否包含交易历史相关的元素
        if '交易历史' in content:
            print("   ✓ 响应中包含'交易历史'标题")
        else:
            print("   ✗ 响应中不包含'交易历史'标题")
            
        if '查看更多历史记录' in content:
            print("   ✓ 响应中包含'查看更多历史记录'按钮")
        else:
            print("   ✗ 响应中不包含'查看更多历史记录'按钮")
            
        # 检查是否显示了正确的交易记录数量
        if f'显示 20 / {len(trading_engine.trading_history)} 笔' in content:
            print("   ✓ 响应中显示了正确的交易记录数量")
        else:
            print("   ✗ 响应中未显示正确的交易记录数量")
            
        # 检查是否包含交易历史表格
        if '<table id="trading-history-table">' in content:
            print("   ✓ 响应中包含交易历史表格")
        else:
            print("   ✗ 响应中不包含交易历史表格")
    
    print("\n=== 测试完成 ===")

if __name__ == "__main__":
    test_full_history()