import requests
import json
import time

# 测试账户余额API
def test_balance_api():
    url = "http://127.0.0.1:8888/api/v1/account/balance"
    print(f"\n测试账户余额API: {url}")
    try:
        response = requests.get(url)
        print(f"状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        return response.status_code == 200
    except Exception as e:
        print(f"错误: {e}")
        return False

# 测试入金API
def test_deposit_api(amount=1000, note="测试入金"):
    url = "http://127.0.0.1:8888/api/v1/account/deposit"
    print(f"\n测试入金API: {url}")
    print(f"入金金额: {amount}, 备注: {note}")
    
    payload = {
        "amount": amount,
        "note": note
    }
    
    headers = {
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.post(url, json=payload, headers=headers)
        print(f"状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        
        # 检查响应是否为JSON
        try:
            data = response.json()
            print(f"JSON响应: {json.dumps(data, indent=2, ensure_ascii=False)}")
        except:
            print("响应不是有效的JSON")
            
        return response.status_code == 200
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()
        return False

# 测试健康检查API
def test_health_api():
    url = "http://127.0.0.1:8888/health"
    print(f"\n测试健康检查API: {url}")
    try:
        response = requests.get(url)
        print(f"状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        return response.status_code == 200
    except Exception as e:
        print(f"错误: {e}")
        return False

# 测试调试API（如果已添加）
def test_test_api():
    url = "http://127.0.0.1:8888/api/v1/test"
    print(f"\n测试调试API: {url}")
    try:
        response = requests.get(url)
        print(f"状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        return response.status_code == 200
    except Exception as e:
        print(f"错误: {e}")
        return False

if __name__ == "__main__":
    print("=" * 80)
    print("开始测试API端点")
    print("=" * 80)
    
    # 先测试基本API是否正常
    test_health_api()
    test_balance_api()
    
    # 测试调试API
    test_test_api()
    
    # 测试入金API
    test_deposit_api(amount=1000, note="Python脚本测试入金")
    
    print("\n" + "=" * 80)
    print("测试完成")
    print("=" * 80)