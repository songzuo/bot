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

# 打印所有路由和对应的函数
print("\n所有注册的路由和处理器:")
for rule in app.url_map.iter_rules():
    if 'transactions' in str(rule):
        endpoint = rule.endpoint
        handler = app.view_functions.get(endpoint)
        print(f"\n路由: {rule}")
        print(f"  端点: {endpoint}")
        print(f"  处理器: {handler}")
        print(f"  处理器文件: {getattr(handler, '__code__', {}).co_filename if handler else 'N/A'}")
        if handler:
            import inspect
            print(f"  源码位置: {inspect.getsourcelines(handler)[1]}")
