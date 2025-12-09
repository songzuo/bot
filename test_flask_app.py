import sys
import os

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# 从clean_server_9999.py导入app
from clean_server_9999 import app

# 使用Flask的测试客户端进行测试
def test_app_routes():
    with app.test_client() as client:
        print("=== 使用Flask测试客户端直接测试路由 ===")
        
        # 测试所有路由
        routes_to_test = [
            ('GET', '/health'),
            ('GET', '/api/v1/account/balance'),
            ('GET', '/api/v1/test'),
            ('POST', '/api/v1/account/deposit', {'amount': 100}),
            ('GET', '/api/v1/routes')
        ]
        
        for method, route, *data in routes_to_test:
            print(f"\n测试 {method} {route}")
            if method == 'GET':
                response = client.get(route)
            elif method == 'POST' and data:
                response = client.post(route, json=data[0])
            else:
                response = getattr(client, method.lower())(route)
            
            print(f"状态码: {response.status_code}")
            try:
                json_data = response.get_json()
                if json_data:
                    print(f"JSON响应: {json_data}")
                else:
                    print(f"非JSON响应: {response.data[:200]}...")
            except Exception as e:
                print(f"解析JSON失败: {e}")
                print(f"响应内容: {response.data[:200]}...")
        
        # 打印所有注册的路由
        print("\n=== 所有注册的路由 ===")
        for rule in app.url_map.iter_rules():
            print(f"  {rule} -> {rule.endpoint}")

if __name__ == '__main__':
    test_app_routes()