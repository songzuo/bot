import sys
sys.path.insert(0, '.')

# 模拟Flask应用启动
import os
print("当前工作目录:", os.getcwd())
print("Python路径:", sys.path[:3])

from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine
from web_server import setup_web_server

# 创建实例
data_service = IntelligentRealDataService()
trading_engine = IntelligentTradingEngine(data_service)

# 设置Web服务器
app = setup_web_server(data_service, trading_engine)

# 在Flask应用上下文中测试
with app.app_context():
    import api_routes
    print("api_routes模块路径:", api_routes.__file__)

    # 直接调用函数
    print("\n在Flask上下文中直接调用函数:")
    with app.test_request_context('/api/v1/account/transactions'):
        result = app.view_functions['get_fund_transactions']()
        print(f"返回结果: {result.get_json()}")
