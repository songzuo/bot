"""
完整测试"查看更多历史记录"功能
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
from api_routes import register_api_routes
from web_interface import create_web_interface

def test_full_load_more():
    print("=== 完整测试'查看更多历史记录'功能 ===")
    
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
    
    # 注册API路由和Web界面
    print("4. 注册API路由和Web界面...")
    register_api_routes(app, data_service, trading_engine)
    create_web_interface(app, data_service, trading_engine)
    
    # 测试Web界面
    print("\n5. 测试Web界面...")
    with app.test_client() as client:
        response = client.get('/')
        print(f"   Web界面响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            content = response.data.decode('utf-8')
            
            # 检查关键元素
            checks = [
                ('查看更多历史记录', '查看更多历史记录按钮'),
                (f'显示 20 / {len(trading_engine.trading_history)} 笔', '记录数量显示'),
                ('交易历史', '交易历史标题'),
                ('点击下方按钮可加载更多历史记录', '提示信息')
            ]
            
            for text, description in checks:
                if text in content:
                    print(f"   ✓ {description} - 找到")
                else:
                    print(f"   ✗ {description} - 未找到")
        else:
            print("   ✗ Web界面响应错误")
    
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
                print("   ✓ 第一页API接口工作正常")
            else:
                print("   ✗ 第一页API接口返回失败")
        else:
            print("   ✗ 第一页API接口响应错误")
            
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
                print("   ✓ 第二页API接口工作正常")
            else:
                print("   ✗ 第二页API接口返回失败")
        else:
            print("   ✗ 第二页API接口响应错误")
    
    # 测试边界情况
    print("\n7. 测试边界情况...")
    with app.test_client() as client:
        # 测试超出范围的页码
        response = client.get('/api/v1/trading/history?page=10&limit=20')
        print(f"   超出范围页码响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            data = json.loads(response.data)
            if data.get('success'):
                history_count = len(data['data']['history'])
                print(f"   超出范围页码记录数: {history_count}")
                print("   ✓ 超出范围页码处理正常")
            else:
                print("   ✗ 超出范围页码处理异常")
    
    print("\n=== 测试完成 ===")
    print("\n功能说明:")
    print("1. 主页'交易监控'标签页中包含'交易历史'部分")
    print("2. 默认显示最新的20条记录")
    print("3. 点击'查看更多历史记录'按钮可加载下一页")
    print("4. 显示总记录数和当前显示数量")
    print("5. 提供操作提示信息")

if __name__ == "__main__":
    test_full_load_more()