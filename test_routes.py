import sys
sys.path.insert(0, '.')

from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine
from web_server import setup_web_server

# 创建实例
data_service = IntelligentRealDataService()
trading_engine = IntelligentTradingEngine(data_service)

# 设置Web服务器
app = setup_web_server(data_service, trading_engine)

# 打印所有注册的路由
print("\n已注册的路由:")
for rule in app.url_map.iter_rules():
    if 'transactions' in str(rule):
        print(f"  {rule.methods} {rule} -> {rule.endpoint}")

# 直接调用函数
print("\n直接调用get_fund_transactions函数:")
with app.test_request_context('/api/v1/account/transactions'):
    result = app.view_functions['get_fund_transactions']()
    print(f"返回结果: {result.get_json()}")
