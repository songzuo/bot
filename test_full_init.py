#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
模拟完整的系统初始化过程
检查 trading_engine 初始化时的数据库管理器状态
"""

import sys
import os
import logging

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine

def test_full_initialization():
    """测试完整的系统初始化"""
    print("\n" + "=" * 80)
    print("[测试] 完整系统初始化")
    print("=" * 80)

    # 1. 初始化数据服务
    print("\n[1] 初始化数据服务")
    data_service = IntelligentRealDataService()
    print(f"  数据服务: {data_service}")

    # 2. 初始化交易引擎
    print("\n[2] 初始化交易引擎")
    trading_engine = IntelligentTradingEngine(data_service)
    print(f"  交易引擎: {trading_engine}")
    print(f"  交易引擎ID: {id(trading_engine)}")
    print(f"  account_balance: {trading_engine.account_balance}")
    print(f"  is_running: {trading_engine.is_running}")

    # 3. 检查数据库管理器状态
    print("\n[3] 检查数据库管理器状态")
    print(f"  db_manager: {trading_engine.db_manager}")
    print(f"  db_manager是否为None: {trading_engine.db_manager is None}")

    if trading_engine.db_manager:
        print(f"  db_manager类型: {type(trading_engine.db_manager)}")
        print(f"  db_manager ID: {id(trading_engine.db_manager)}")
        print(f"  数据库路径: {trading_engine.db_manager.db_path}")

        # 测试保存交易记录
        print("\n[4] 测试保存交易记录")
        from models import FundTransaction
        import time

        transaction = FundTransaction(
            id=f"test_full_init_{int(time.time() * 1000)}",
            type='deposit',
            amount=200.0,
            balance_before=1000.0,
            balance_after=1200.0,
            timestamp=time.time(),
            note="完整初始化测试",
            status='completed'
        )
        success = trading_engine.db_manager.save_fund_transaction(transaction)
        print(f"  保存结果: {'成功' if success else '失败'}")

        # 测试查询交易记录
        print("\n[5] 测试查询交易记录")
        transactions = trading_engine.db_manager.get_fund_transactions(limit=5)
        print(f"  查询结果: {len(transactions)} 条记录")
        for i, tx in enumerate(transactions):
            print(f"    [{i+1}] {tx.get('id')} - {tx.get('type')} - ${tx.get('amount')} - {tx.get('note')}")

    else:
        print("  [ERROR] 数据库管理器为None！")
        print("  [检查] trading_engine.py中的DATABASE_AVAILABLE变量")
        print("  [检查] get_database_manager()函数是否正确调用")
        print("  [检查] 是否有异常导致初始化失败")

    print("\n" + "=" * 80)
    print("[测试完成]")
    print("=" * 80)

if __name__ == "__main__":
    test_full_initialization()
