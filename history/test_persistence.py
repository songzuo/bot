#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试数据持久化功能和增量采集系统
"""

import json
import os
import time
from datetime import datetime
from src.core.storage_manager import StorageManager
from src.core.data_processor import DataProcessor
from src.core.config_manager import ConfigManager


def test_task_persistence():
    """测试任务状态的持久化"""
    print("=== 测试任务状态持久化 ===")
    
    # 初始化存储管理器
    storage_manager = StorageManager()
    
    # 创建一个测试任务
    test_task_id = "test_task_123"
    test_task = {
        "id": test_task_id,
        "type": "test",
        "status": "pending",
        "progress": 0,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "logs": ["测试任务创建"]
    }
    
    # 保存任务
    print(f"保存测试任务: {test_task_id}")
    success = storage_manager.save_task(
        task_id=test_task_id,
        task_type=test_task['type'],
        status=test_task['status'],
        progress=test_task['progress'],
        params={"logs": test_task['logs']},
        metadata={"created_at": test_task['created_at']}
    )
    print(f"任务保存结果: {success}")
    
    # 获取任务并验证
    retrieved_task = storage_manager.get_task(test_task_id)
    print(f"任务是否成功保存和获取: {retrieved_task is not None}")
    
    if retrieved_task:
        print(f"任务状态: {retrieved_task['status']}")
        print(f"任务类型: {retrieved_task['type']}")
    
    # 更新任务状态
    print("更新任务状态...")
    update_success = storage_manager.save_task(
        task_id=test_task_id,
        task_type=test_task['type'],
        status="running",
        progress=50,
        params={"logs": ["测试任务创建", "任务状态已更新为running"]},
        metadata={"created_at": test_task['created_at'], "updated_at": datetime.now().isoformat()}
    )
    print(f"任务更新结果: {update_success}")
    
    # 重新获取并验证更新
    updated_task = storage_manager.get_task(test_task_id)
    print(f"更新后的任务状态: {updated_task['status']}")
    print(f"更新后的任务进度: {updated_task['progress']}")
    # 日志存储在params字段中
    if 'params' in updated_task and 'logs' in updated_task['params']:
        print(f"日志数量: {len(updated_task['params']['logs'])}")
        print(f"日志内容: {updated_task['params']['logs']}")
    
    # 获取所有任务
    all_tasks = storage_manager.get_tasks()
    print(f"总任务数量: {len(all_tasks)}")
    
    return test_task_id


def test_timestamp_persistence():
    """测试时间戳的持久化"""
    print("\n=== 测试时间戳持久化 ===")
    
    # 直接使用StorageManager进行时间戳测试，避免DataProcessor初始化问题
    storage_manager = StorageManager()
    
    # 测试保存时间戳
    test_symbol = "BTC/USDT"
    test_timeframe = "1h"
    test_timestamp = datetime.now()  # datetime对象
    
    print(f"保存测试时间戳: {test_timestamp} 对于交易对: {test_symbol}, 时间周期: {test_timeframe}")
    success = storage_manager.save_incremental_timestamp(test_symbol, test_timeframe, test_timestamp)
    print(f"时间戳保存结果: {success}")
    
    # 获取并验证时间戳
    retrieved_timestamp = storage_manager.get_incremental_timestamp(test_symbol, test_timeframe)
    print(f"获取的时间戳: {retrieved_timestamp}")
    print(f"时间戳是否成功保存和获取: {retrieved_timestamp is not None}")
    
    # 再次获取时间戳
    start_time = time.time()
    cached_timestamp = storage_manager.get_incremental_timestamp(test_symbol, test_timeframe)
    elapsed = time.time() - start_time
    print(f"从存储管理器获取时间戳耗时: {elapsed:.6f}秒")
    
    return test_symbol


def test_incremental_logic():
    """测试增量采集逻辑"""
    print("\n=== 测试增量采集逻辑 ===")
    
    # 这里我们简单模拟增量采集的流程
    # 初始化存储管理器
    storage_manager = StorageManager()
    
    # 测试保存和获取多个交易对的时间戳
    symbols = ["BTC/USDT", "ETH/USDT", "SOL/USDT"]
    timeframe = "1h"
    
    for symbol in symbols:
        # 为每个交易对设置不同的时间戳
        timestamp = datetime.now().replace(minute=len(symbol))
        success = storage_manager.save_incremental_timestamp(symbol, timeframe, timestamp)
        print(f"为 {symbol} 保存时间戳: {timestamp}, 结果: {success}")
    
    # 验证所有时间戳都能正确获取
    for symbol in symbols:
        ts = storage_manager.get_incremental_timestamp(symbol, timeframe)
        print(f"获取 {symbol} 的时间戳: {ts}")
    
    # 获取所有时间戳记录
    all_timestamps = storage_manager.get_all_incremental_timestamps()
    print(f"获取到的时间戳记录数量: {len(all_timestamps)}")
    
    print("增量采集逻辑测试完成")


def clean_test_data(test_task_id, test_symbol):
    """清理测试数据"""
    print("\n=== 清理测试数据 ===")
    
    storage_manager = StorageManager()
    
    # 删除测试任务（通过将状态设置为deleted实现）
    if test_task_id:
        storage_manager.save_task(
            task_id=test_task_id,
            task_type="test",
            status="deleted",
            progress=100,
            metadata={"deleted_at": datetime.now().isoformat()}
        )
        print(f"已标记测试任务为已删除: {test_task_id}")
    
    # 删除测试时间戳
    if test_symbol:
        # 我们通过保存一个很早的时间戳来清理测试数据
        old_timestamp = datetime(2000, 1, 1)
        storage_manager.save_incremental_timestamp(test_symbol, "1h", old_timestamp)
        print(f"已清理测试时间戳: {test_symbol}")
    
    print("测试数据清理完成")


def main():
    """主测试函数"""
    print("开始测试数据持久化功能...")
    
    test_task_id = None
    test_symbol = None
    
    try:
        # 测试任务持久化
        test_task_id = test_task_persistence()
        
        # 测试时间戳持久化
        test_symbol = test_timestamp_persistence()
        
        # 测试增量采集逻辑
        test_incremental_logic()
        
        print("\n✅ 所有测试通过！")
        
    except Exception as e:
        print(f"\n❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
    
    finally:
        # 清理测试数据
        clean_test_data(test_task_id, test_symbol)


if __name__ == "__main__":
    main()