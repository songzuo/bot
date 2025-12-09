import requests
import json
import time
import sys

# 重定向输出到文件和控制台
class Tee:
    def __init__(self, *files):
        self.files = files
    def write(self, obj):
        for f in self.files:
            f.write(obj)
            f.flush()
    def flush(self):
        for f in self.files:
            f.flush()

# 打开输出文件
output_file = open('test_results.txt', 'w')
sys.stdout = Tee(sys.stdout, output_file)

# 测试创建数据采集任务
def test_create_task():
    url = "http://localhost:8081/api/data/fetch"
    data = {
        "pairs": ["BTC/USDT"],
        "timeframe": "1h",
        "start_date": "2024-01-01T00:00:00Z",
        "end_date": "2024-01-02T00:00:00Z",
        "update_mode": "full"
    }
    
    try:
        response = requests.post(url, json=data)
        print(f"创建任务响应: {response.status_code}")
        print(f"响应内容: {response.json()}")
        return response.json()
    except Exception as e:
        print(f"创建任务出错: {str(e)}")
        return None

# 测试获取任务状态
def test_get_task_status(task_id):
    url = f"http://localhost:8081/api/data/status/{task_id}"
    try:
        response = requests.get(url)
        print(f"获取任务状态响应: {response.status_code}")
        print(f"响应内容: {response.json()}")
        return response.json()
    except Exception as e:
        print(f"获取任务状态出错: {str(e)}")
        return None

# 测试获取历史数据
def test_get_historical_data():
    url = "http://localhost:8081/api/data/history"
    params = {
        "pair": "BTC/USDT",
        "timeframe": "1h",
        "limit": 100
    }
    try:
        response = requests.get(url, params=params)
        print(f"获取历史数据响应: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"数据长度: {len(data) if isinstance(data, list) else 'N/A'}")
            if len(data) > 0:
                print(f"数据样例: {data[:2]}")
        else:
            print(f"响应内容: {response.json()}")
        return response.json()
    except Exception as e:
        print(f"获取历史数据出错: {str(e)}")
        return None

# 测试获取可用交易对
def test_get_available_pairs():
    url = "http://localhost:8081/api/data/pairs"
    try:
        response = requests.get(url)
        print(f"获取可用交易对响应: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"交易对数量: {len(data) if isinstance(data, list) else 'N/A'}")
            if len(data) > 0:
                print(f"交易对样例: {data[:5]}")
        else:
            print(f"响应内容: {response.json()}")
        return response.json()
    except Exception as e:
        print(f"获取可用交易对出错: {str(e)}")
        return None

if __name__ == "__main__":
    print("==== 测试API功能 ====")
    
    # 首先测试获取可用交易对
    print("\n1. 测试获取可用交易对:")
    test_get_available_pairs()
    
    # 创建数据采集任务
    print("\n2. 测试创建数据采集任务:")
    task_response = test_create_task()
    
    if task_response and "task_id" in task_response:
        task_id = task_response["task_id"]
        print(f"\n3. 测试获取任务状态 (任务ID: {task_id}):")
        import time
        time.sleep(2)  # 等待一会儿让任务开始运行
        test_get_task_status(task_id)
    
    # 等待一段时间让任务完成
    print("\n等待数据采集任务完成...")
    time.sleep(10)
    
    # 再次检查任务状态
    if task_response and "task_id" in task_response:
        print(f"\n4. 再次检查任务状态 (任务ID: {task_id}):")
        test_get_task_status(task_response["task_id"])
    
    # 测试获取历史数据
    print("\n5. 测试获取历史数据:")
    test_get_historical_data()
    
    print("\n==== API测试完成 ====")