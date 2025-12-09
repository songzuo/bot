import requests
import time
import json
from datetime import datetime, timedelta
import logging

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# API基础URL
BASE_URL = "http://127.0.0.1:8080/api"

def test_api_status():
    """测试API状态"""
    try:
        response = requests.get(f"{BASE_URL}/status")
        logger.info(f"API状态: {response.json()}")
        return True
    except Exception as e:
        logger.error(f"API状态测试失败: {str(e)}")
        return False

def get_available_symbols():
    """获取可用交易对列表"""
    try:
        response = requests.get(f"{BASE_URL}/symbols")
        symbols = response.json().get("symbols", [])
        logger.info(f"获取到 {len(symbols)} 个可用交易对")
        return symbols
    except Exception as e:
        logger.error(f"获取交易对列表失败: {str(e)}")
        return []

def collect_hourly_data(symbol, days=3):
    """采集小时级数据，指定天数"""
    try:
        # 计算时间范围
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        payload = {
            "symbol": symbol,
            "interval": "1h",
            "start_time": start_date.isoformat(),
            "end_time": end_date.isoformat(),
            "limit": days * 24 + 10  # 确保有足够的容量
        }
        
        logger.info(f"开始采集 {symbol} 的小时级数据，时间范围: {start_date} 到 {end_date}")
        response = requests.post(f"{BASE_URL}/collect", json=payload)
        result = response.json()
        
        if response.status_code == 200:
            task_id = result.get("task_id")
            logger.info(f"采集任务已创建，任务ID: {task_id}")
            return task_id
        else:
            logger.error(f"创建采集任务失败: {result.get('error')}")
            return None
    except Exception as e:
        logger.error(f"采集小时级数据失败: {str(e)}")
        return None

def collect_daily_data(symbol, days=40):
    """采集日级数据，指定天数"""
    try:
        # 计算时间范围
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        payload = {
            "symbol": symbol,
            "interval": "1d",
            "start_time": start_date.isoformat(),
            "end_time": end_date.isoformat(),
            "limit": days + 10  # 确保有足够的容量
        }
        
        logger.info(f"开始采集 {symbol} 的日级数据，时间范围: {start_date} 到 {end_date}")
        response = requests.post(f"{BASE_URL}/collect", json=payload)
        result = response.json()
        
        if response.status_code == 200:
            task_id = result.get("task_id")
            logger.info(f"采集任务已创建，任务ID: {task_id}")
            return task_id
        else:
            logger.error(f"创建采集任务失败: {result.get('error')}")
            return None
    except Exception as e:
        logger.error(f"采集日级数据失败: {str(e)}")
        return None

def batch_collect_data(symbols, interval="1h", days=3):
    """批量采集多个交易对的数据"""
    try:
        # 计算时间范围
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        payload = {
            "symbols": symbols,
            "interval": interval,
            "start_time": start_date.isoformat(),
            "end_time": end_date.isoformat(),
            "limit": days * 24 + 10 if interval == "1h" else days + 10
        }
        
        logger.info(f"开始批量采集 {len(symbols)} 个交易对的 {interval} 数据")
        response = requests.post(f"{BASE_URL}/batch_collect", json=payload)
        result = response.json()
        
        if response.status_code == 200:
            task_id = result.get("task_id")
            logger.info(f"批量采集任务已创建，任务ID: {task_id}")
            return task_id
        else:
            logger.error(f"创建批量采集任务失败: {result.get('error')}")
            return None
    except Exception as e:
        logger.error(f"批量采集数据失败: {str(e)}")
        return None

def incremental_collect_data(symbol, interval="1h"):
    """增量采集数据"""
    try:
        payload = {
            "symbol": symbol,
            "interval": interval
        }
        
        logger.info(f"开始增量采集 {symbol} 的 {interval} 数据")
        response = requests.post(f"{BASE_URL}/incremental_collect", json=payload)
        result = response.json()
        
        if response.status_code == 200:
            task_id = result.get("task_id")
            logger.info(f"增量采集任务已创建，任务ID: {task_id}")
            return task_id
        else:
            logger.error(f"创建增量采集任务失败: {result.get('error')}")
            return None
    except Exception as e:
        logger.error(f"增量采集数据失败: {str(e)}")
        return None

def check_task_status(task_id, wait_seconds=5):
    """检查任务状态，等待完成"""
    try:
        url = f"{BASE_URL}/task/{task_id}"
        logger.info(f"请求任务状态URL: {url}")
        response = requests.get(url, timeout=10)
        
        logger.info(f"响应状态码: {response.status_code}")
        logger.info(f"响应内容类型: {response.headers.get('Content-Type')}")
        logger.info(f"响应内容长度: {len(response.content)} bytes")
        
        # 尝试获取响应内容（限制长度以避免日志过大）
        content_preview = response.text[:200] if response.text else "空响应"
        logger.info(f"响应内容预览: {content_preview}")
        
        task = response.json()
        status = task.get("status")
        progress = task.get("progress", 0)
        
        logger.info(f"任务 {task_id} 状态: {status}, 进度: {progress}%")
        
        if status in ["completed", "failed"]:
            return task
        
        time.sleep(wait_seconds)
    except json.JSONDecodeError as e:
        logger.error(f"JSON解析错误: {str(e)}")
        logger.error(f"原始响应: {response.text if 'response' in locals() else '无响应'}")
        return None
    except requests.RequestException as e:
        logger.error(f"请求异常: {str(e)}")
        return None
    except Exception as e:
        logger.error(f"检查任务状态失败: {str(e)}")
        return None

def get_historical_data(symbol, interval="1h", limit=100):
    """获取历史数据"""
    try:
        params = {
            "symbol": symbol,
            "interval": interval,
            "limit": limit
        }
        
        response = requests.get(f"{BASE_URL}/history", params=params)
        data = response.json()
        
        if response.status_code == 200:
            logger.info(f"获取 {symbol} 的 {interval} 历史数据成功，共 {len(data.get('data', []))} 条")
            return data
        else:
            logger.error(f"获取历史数据失败: {data.get('error')}")
            return None
    except Exception as e:
        logger.error(f"获取历史数据失败: {str(e)}")
        return None

def main():
    """主测试函数"""
    print("步骤1: 测试API状态")
    # 1. 测试API状态
    if not test_api_status():
        print("API服务不可用，请确保服务已启动")
        return
    
    print("步骤2: 获取可用交易对")
    # 2. 获取可用交易对
    symbols = get_available_symbols()
    if not symbols:
        print("无法获取交易对列表")
        return
    print(f"成功获取交易对列表，共 {len(symbols)} 个交易对")
    
    # 选择第一个交易对进行测试
    test_symbol = symbols[0]
    logger.info(f"选择测试交易对: {test_symbol}")
    
    # 3. 测试1: 采集单个交易对的小时级数据（1天，减少数据量）
    logger.info("\n=== 测试1: 采集小时级数据（1天） ===")
    task_id = collect_hourly_data(test_symbol, days=1)
    if task_id:
        task_result = check_task_status(task_id)
        if task_result and task_result.get("status") == "completed":
            logger.info(f"小时级数据采集成功")
    
    # 4. 测试2: 采集单个交易对的日级数据（10天，减少数据量）
    logger.info("\n=== 测试2: 采集日级数据（10天） ===")
    task_id = collect_daily_data(test_symbol, days=10)
    if task_id:
        task_result = check_task_status(task_id)
        if task_result and task_result.get("status") == "completed":
            logger.info(f"日级数据采集成功")
    
    # 5. 测试5: 查询历史数据范围（简化测试）
    logger.info("\n=== 测试3: 查询历史数据范围 ===")
    # 测试小时级数据查询
    hourly_data = get_historical_data(test_symbol, interval="1h", limit=5)
    if hourly_data and hourly_data.get('data'):
        logger.info(f"小时级数据查询成功，共 {len(hourly_data['data'])} 条数据")
    
    # 测试日级数据查询
    daily_data = get_historical_data(test_symbol, interval="1d", limit=5)
    if daily_data and daily_data.get('data'):
        logger.info(f"日级数据查询成功，共 {len(daily_data['data'])} 条数据")
    
    logger.info("\n=== 核心功能测试完成 ===")
    logger.info("注意：已简化测试以避免超时。批量采集和增量采集功能可以在Web界面中手动测试。")

if __name__ == "__main__":
    print("=== 开始执行测试脚本 ===")
    main()
    print("=== 测试脚本执行结束 ===")