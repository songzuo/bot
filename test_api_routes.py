"""
测试API路由注册
"""

import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine
from api_routes import register_api_routes

def test_api_routes():
    print("=== 测试API路由注册 ===")
    
    # 初始化服务
    print("1. 初始化服务...")
    data_service = IntelligentRealDataService()
    trading_engine = IntelligentTradingEngine(data_service)
    
    # 创建Flask应用
    print("2. 创建Flask应用...")
    app = Flask(__name__)
    
    # 注册API路由
    print("3. 注册API路由...")
    register_api_routes(app, data_service, trading_engine)
    
    # 检查路由注册
    print("\n4. 检查路由注册...")
    routes = []
    for rule in app.url_map.iter_rules():
        routes.append({
            'endpoint': rule.endpoint,
            'methods': list(rule.methods),
            'rule': str(rule)
        })
    
    # 按规则排序
    routes.sort(key=lambda x: x['rule'])
    
    print("   已注册的路由:")
    for route in routes:
        print(f"     {route['rule']} -> {route['endpoint']} {route['methods']}")
    
    # 检查特定路由是否存在
    trading_history_route = [r for r in routes if r['rule'] == '/api/v1/trading/history']
    if trading_history_route:
        print("\n   ✓ 交易历史API路由已注册")
        print(f"     路径: {trading_history_route[0]['rule']}")
        print(f"     方法: {trading_history_route[0]['methods']}")
    else:
        print("\n   ✗ 交易历史API路由未注册")
    
    print("\n=== 测试完成 ===")

if __name__ == "__main__":
    test_api_routes()