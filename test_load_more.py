"""
测试"查看更多历史记录"功能
"""

import sys
import os
import time
import json

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine
from web_interface import create_web_interface

def test_load_more_function():
    print("=== 测试'查看更多历史记录'功能 ===")
    
    # 初始化服务
    print("1. 初始化服务...")
    data_service = IntelligentRealDataService()
    trading_engine = IntelligentTradingEngine(data_service)
    
    # 添加测试数据（超过20条记录）
    print("2. 添加测试交易记录...")
    for i in range(35):
        trade_record = {
            'action': 'open_position' if i % 2 == 0 else 'close_position',
            'symbol': f'BTC/USDT',
            'side': 'long' if i % 3 == 0 else 'short',
            'size': 0.1 + i * 0.01,
            'price': 50000 + i * 100,
            'leverage': 5,
            'margin': 1000 + i * 10,
            'fee': 5 + i * 0.1,
            'timestamp': time.time() - (35 - i) * 300,  # 按时间顺序添加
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
        
        # 检查是否包含"查看更多历史记录"按钮
        if '查看更多历史记录' in content:
            print("   ✓ 响应中包含'查看更多历史记录'按钮")
        else:
            print("   ✗ 响应中不包含'查看更多历史记录'按钮")
            
        # 检查是否显示了正确的记录数量
        expected_text = f'显示 20 / {len(trading_engine.trading_history)} 笔'
        if expected_text in content:
            print(f"   ✓ 响应中显示了正确的记录数量: {expected_text}")
        else:
            print(f"   ✗ 响应中未显示正确的记录数量，期望: {expected_text}")
            
        # 检查是否有交易历史表格
        if '<table id="trading-history-table">' in content:
            print("   ✓ 响应中包含交易历史表格")
        else:
            print("   ✗ 响应中不包含交易历史表格")
            
        # 检查是否包含提示信息
        if '点击下方按钮可加载更多历史记录' in content:
            print("   ✓ 响应中包含提示信息")
        else:
            print("   ✗ 响应中不包含提示信息")
    
    # 测试API接口
    print("\n6. 测试API接口...")
    with app.test_client() as client:
        # 测试第一页
        response = client.get('/api/v1/trading/history?page=1&limit=20')
        print(f"   第一页API响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            data = json.loads(response.data)
            if data.get('success'):
                history_count = len(data['data']['history'])
                total_trades = data['data']['pagination']['total_trades']
                has_next = data['data']['pagination']['has_next']
                print(f"   第一页记录数: {history_count}")
                print(f"   总记录数: {total_trades}")
                print(f"   是否有下一页: {has_next}")
                print("   ✓ API接口工作正常")
            else:
                print("   ✗ API接口返回失败")
        else:
            print("   ✗ API接口响应错误")
            
        # 测试第二页
        response = client.get('/api/v1/trading/history?page=2&limit=20')
        print(f"   第二页API响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            data = json.loads(response.data)
            if data.get('success'):
                history_count = len(data['data']['history'])
                has_next = data['data']['pagination']['has_next']
                print(f"   第二页记录数: {history_count}")
                print(f"   是否有下一页: {has_next}")
                print("   ✓ API分页功能正常")
            else:
                print("   ✗ API分页接口返回失败")
        else:
            print("   ✗ API分页接口响应错误")
    
    print("\n=== 测试完成 ===")

if __name__ == "__main__":
    test_load_more_function()