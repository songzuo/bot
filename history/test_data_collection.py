#!/usr/bin/env python3
"""
测试数据采集功能 - 验证增量采集和批量采集API端点
"""

import requests
import json
import time
from datetime import datetime

BASE_URL = "http://localhost:8000"

def test_single_collection():
    """测试单次数据采集"""
    print("\n=== 测试单次数据采集 ===")
    
    payload = {
        "symbol": "BTC/USDT",
        "interval": "1h",
        "start_time": (datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).isoformat()),
        "end_time": datetime.now().isoformat(),
        "limit": 24  # 采集最近24小时数据
    }
    
    try:
        response = requests.post(f"{BASE_URL}/api/collect", json=payload)
        data = response.json()
        
        print(f"响应状态码: {response.status_code}")
        print(f"响应内容: {json.dumps(data, indent=2)}")
        
        if "task_id" in data:
            print(f"✅ 单次采集任务创建成功，任务ID: {data['task_id']}")
            return data['task_id']
        else:
            print("❌ 单次采集任务创建失败")
            return None
    except Exception as e:
        print(f"❌ 单次采集测试出错: {str(e)}")
        return None

def test_incremental_collection():
    """测试增量数据采集"""
    print("\n=== 测试增量数据采集 ===")
    
    payload = {
        "symbol": "BTC/USDT",
        "interval": "1h"
    }
    
    try:
        response = requests.post(f"{BASE_URL}/api/incremental_collect", json=payload)
        data = response.json()
        
        print(f"响应状态码: {response.status_code}")
        print(f"响应内容: {json.dumps(data, indent=2)}")
        
        if "task_id" in data:
            print(f"✅ 增量采集任务创建成功，任务ID: {data['task_id']}")
            return data['task_id']
        else:
            print("❌ 增量采集任务创建失败")
            return None
    except Exception as e:
        print(f"❌ 增量采集测试出错: {str(e)}")
        return None

def test_batch_collection():
    """测试批量数据采集"""
    print("\n=== 测试批量数据采集 ===")
    
    payload = {
        "symbols": ["BTC/USDT", "ETH/USDT", "BNB/USDT"],
        "interval": "1h",
        "start_time": (datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).isoformat()),
        "end_time": datetime.now().isoformat(),
        "limit": 12  # 每个交易对采集最近12小时数据
    }
    
    try:
        response = requests.post(f"{BASE_URL}/api/batch_collect", json=payload)
        data = response.json()
        
        print(f"响应状态码: {response.status_code}")
        print(f"响应内容: {json.dumps(data, indent=2)}")
        
        if "task_id" in data:
            print(f"✅ 批量采集任务创建成功，任务ID: {data['task_id']}")
            return data['task_id']
        else:
            print("❌ 批量采集任务创建失败")
            return None
    except Exception as e:
        print(f"❌ 批量采集测试出错: {str(e)}")
        return None

def test_historical_range():
    """测试历史数据范围查询"""
    print("\n=== 测试历史数据范围查询 ===")
    
    try:
        response = requests.get(f"{BASE_URL}/api/historical_range", 
                              params={"symbol": "BTC/USDT", "interval": "1h"})
        data = response.json()
        
        print(f"响应状态码: {response.status_code}")
        print(f"响应内容: {json.dumps(data, indent=2)}")
        
        if "data" in data:
            print(f"✅ 历史数据范围查询成功")
            if data["data"]:
                print(f"   - 最早数据时间: {data['data'].get('earliest_time')}")
                print(f"   - 最新数据时间: {data['data'].get('latest_time')}")
                print(f"   - 数据点数量: {data['data'].get('data_points')}")
        else:
            print("❌ 历史数据范围查询失败")
    except Exception as e:
        print(f"❌ 历史数据范围查询出错: {str(e)}")

def check_task_status(task_id):
    """检查任务状态"""
    if not task_id:
        return
    
    print(f"\n=== 检查任务状态 (ID: {task_id}) ===")
    
    try:
        response = requests.get(f"{BASE_URL}/api/tasks/{task_id}")
        data = response.json()
        
        print(f"响应状态码: {response.status_code}")
        print(f"任务状态: {data.get('status', 'unknown')}")
        print(f"任务进度: {data.get('progress', 0)}%")
        print(f"任务详情: {json.dumps(data, indent=2)}")
    except Exception as e:
        print(f"❌ 检查任务状态出错: {str(e)}")

def run_all_tests():
    """运行所有测试"""
    print("\n开始测试数据采集功能...")
    print(f"测试时间: {datetime.now().isoformat()}")
    print("==========================\n")
    
    # 测试单次采集
    task_id1 = test_single_collection()
    time.sleep(2)  # 给任务一些启动时间
    
    # 测试增量采集
    task_id2 = test_incremental_collection()
    time.sleep(2)  # 给任务一些启动时间
    
    # 测试批量采集
    task_id3 = test_batch_collection()
    time.sleep(2)  # 给任务一些启动时间
    
    # 测试历史数据范围
    test_historical_range()
    
    # 检查任务状态
    print("\n\n等待5秒后检查任务状态...")
    time.sleep(5)
    check_task_status(task_id1)
    check_task_status(task_id2)
    check_task_status(task_id3)
    
    print("\n==========================")
    print("数据采集功能测试完成！")
    print(f"请在浏览器中访问 {BASE_URL} 查看Web界面")
    print("==========================\n")

if __name__ == "__main__":
    run_all_tests()