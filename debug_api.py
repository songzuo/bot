import requests
import json

# 测试各种API端点
def test_api_endpoints():
    base_url = "http://127.0.0.1:8000"
    
    # 测试健康检查API
    print("\n测试健康检查API:")
    try:
        response = requests.get(f"{base_url}/health")
        print(f"状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        try:
            print(f"JSON数据: {json.dumps(response.json(), indent=2)}")
        except:
            print("无法解析为JSON")
    except Exception as e:
        print(f"请求失败: {e}")
    
    # 测试账户余额API
    print("\n测试账户余额API:")
    try:
        response = requests.get(f"{base_url}/api/v1/account/balance")
        print(f"状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        try:
            print(f"JSON数据: {json.dumps(response.json(), indent=2)}")
        except:
            print("无法解析为JSON")
    except Exception as e:
        print(f"请求失败: {e}")
    
    # 测试测试API
    print("\n测试测试API:")
    try:
        response = requests.get(f"{base_url}/api/v1/test")
        print(f"状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        try:
            print(f"JSON数据: {json.dumps(response.json(), indent=2)}")
        except:
            print("无法解析为JSON")
    except Exception as e:
        print(f"请求失败: {e}")
    
    # 测试入金API
    print("\n测试入金API:")
    try:
        payload = {
            "amount": 100,
            "note": "测试入金"
        }
        headers = {
            "Content-Type": "application/json"
        }
        response = requests.post(f"{base_url}/api/v1/account/deposit", json=payload, headers=headers)
        print(f"状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        try:
            print(f"JSON数据: {json.dumps(response.json(), indent=2)}")
        except:
            print("无法解析为JSON")
    except Exception as e:
        print(f"请求失败: {e}")
    
    # 测试路由列表API
    print("\n测试路由列表API:")
    try:
        response = requests.get(f"{base_url}/api/v1/routes")
        print(f"状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        try:
            print(f"JSON数据: {json.dumps(response.json(), indent=2)}")
        except:
            print("无法解析为JSON")
    except Exception as e:
        print(f"请求失败: {e}")

if __name__ == "__main__":
    print("开始测试API端点...")
    test_api_endpoints()
    print("\n测试完成。")