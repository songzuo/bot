import requests
import time
import logging

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# API基础URL
BASE_URL = "http://127.0.0.1:8080/api"

def test_incremental_collection():
    """测试增量采集功能"""
    try:
        symbol = "BTC/USDT"
        interval = "1h"
        
        logger.info(f"开始测试增量采集 {symbol} 的 {interval} 数据")
        
        # 调用增量采集API
        response = requests.post(
            f"{BASE_URL}/incremental_collect", 
            json={"symbol": symbol, "interval": interval}
        )
        
        logger.info(f"增量采集API响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            task_id = result.get("task_id")
            logger.info(f"增量采集任务已创建，任务ID: {task_id}")
            
            # 检查任务状态
            if task_id:
                return check_task_status(task_id)
        else:
            logger.error(f"增量采集API失败: {response.text}")
            return False
    except Exception as e:
        logger.error(f"增量采集测试失败: {str(e)}")
        return False

def check_task_status(task_id, wait_seconds=3):
    """检查任务状态"""
    try:
        url = f"{BASE_URL}/task/{task_id}"
        logger.info(f"检查任务状态: {url}")
        
        # 等待任务完成
        max_retries = 5
        for i in range(max_retries):
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                task = response.json()
                status = task.get("status")
                progress = task.get("progress", 0)
                
                logger.info(f"任务状态: {status}, 进度: {progress}%")
                
                if status == "completed":
                    logger.info("任务执行成功！")
                    return True
                elif status == "failed":
                    logger.error(f"任务执行失败: {task.get('error')}")
                    return False
            else:
                logger.warning(f"获取任务状态失败，状态码: {response.status_code}")
            
            if i < max_retries - 1:
                logger.info(f"等待 {wait_seconds} 秒后再次检查...")
                time.sleep(wait_seconds)
        
        logger.error("任务超时")
        return False
    except Exception as e:
        logger.error(f"检查任务状态失败: {str(e)}")
        return False

def test_batch_collection():
    """测试批量采集功能"""
    try:
        symbols = ["ETH/USDT", "BNB/USDT", "SOL/USDT"]
        interval = "1h"
        
        logger.info(f"开始测试批量采集 {len(symbols)} 个交易对的数据")
        logger.info(f"交易对列表: {symbols}")
        
        # 调用批量采集API
        response = requests.post(
            f"{BASE_URL}/batch_collect", 
            json={"symbols": symbols, "interval": interval}
        )
        
        logger.info(f"批量采集API响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            task_id = result.get("task_id")
            logger.info(f"批量采集任务已创建，任务ID: {task_id}")
            
            # 检查任务状态
            if task_id:
                return check_task_status(task_id, wait_seconds=5)
        else:
            logger.error(f"批量采集API失败: {response.text}")
            return False
    except Exception as e:
        logger.error(f"批量采集测试失败: {str(e)}")
        return False

if __name__ == "__main__":
    logger.info("=== 开始测试增量采集和批量采集功能 ===")
    
    # 测试增量采集
    logger.info("\n--- 测试增量采集 ---")
    incremental_success = test_incremental_collection()
    
    # 短暂延迟
    time.sleep(2)
    
    # 测试批量采集
    logger.info("\n--- 测试批量采集 ---")
    batch_success = test_batch_collection()
    
    # 总结
    logger.info("\n=== 测试结果总结 ===")
    logger.info(f"增量采集: {'成功' if incremental_success else '失败'}")
    logger.info(f"批量采集: {'成功' if batch_success else '失败'}")
    
    if incremental_success and batch_success:
        logger.info("所有功能测试通过！")
    else:
        logger.warning("部分功能测试失败，请检查服务日志。")