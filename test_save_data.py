#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试保存数据到交易流水表
模拟开仓和入金操作
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database_manager import IntelligentDatabaseManager
from models import FundTransaction

def test_save_data():
    """测试保存数据"""
    print("\n" + "=" * 80)
    print("[测试] 模拟开仓和入金操作")
    print("=" * 80)

    # 查找数据库
    db_files = [f for f in os.listdir('.') if f.endswith('.db')]
    if not db_files:
        print("❌ 未找到数据库文件")
        return

    db_file = db_files[0]
    print(f"\n[数据库] {db_file}")

    db = IntelligentDatabaseManager(db_file)

    print("\n[测试1] 模拟开仓操作")
    # 模拟开仓1：BTC/USDT
    open_tx1 = FundTransaction(
        id=f"open_{int(1000)}",
        type='withdraw',
        amount=-1000.0,  # 占用保证金1000
        balance_before=1000.0,
        balance_after=0.0,
        timestamp=1000,
        note="BTC/USDT 开仓占用保证金",
        status='completed'
    )
    success1 = db.save_fund_transaction(open_tx1)
    print(f"  开仓1结果: {'成功' if success1 else '失败'}")

    # 模拟开仓2：ETH/USDT
    open_tx2 = FundTransaction(
        id=f"open_{int(2000)}",
        type='withdraw',
        amount=-500.0,
        balance_before=0.0,
        balance_after=-500.0,
        timestamp=2000,
        note="ETH/USDT 开仓占用保证金",
        status='completed'
    )
    success2 = db.save_fund_transaction(open_tx2)
    print(f"  开仓2结果: {'成功' if success2 else '失败'}")

    print("\n[测试2] 模拟入金操作")
    # 模拟入金
    deposit_tx = FundTransaction(
        id=f"dep_{int(3000)}",
        type='deposit',
        amount=500.0,
        balance_before=-500.0,
        balance_after=0.0,
        timestamp=3000,
        note="手动入金",
        status='completed'
    )
    success3 = db.save_fund_transaction(deposit_tx)
    print(f"  入金结果: {'成功' if success3 else '失败'}")

    print("\n[测试3] 模拟平仓操作")
    # 模拟平仓（盈利）
    close_tx = FundTransaction(
        id=f"close_{int(4000)}",
        type='deposit',
        amount=100.0,  # 盈利100
        balance_before=0.0,
        balance_after=100.0,
        timestamp=4000,
        note="BTC/USDT 平仓盈利",
        status='completed'
    )
    success4 = db.save_fund_transaction(close_tx)
    print(f"  平仓结果: {'成功' if success4 else '失败'}")

    print("\n[测试4] 查询所有数据")
    transactions = db.get_fund_transactions(limit=10)
    print(f"  查询到 {len(transactions)} 条记录")

    for i, tx in enumerate(transactions):
        print(f"    [{i+1}] ID:{tx.get('id')} type:{tx.get('type')} type_text:{tx.get('type_text')} amount:{tx.get('amount')} before:{tx.get('balance_before')} after:{tx.get('balance_after')} note:{tx.get('note')}")

    print("\n" + "=" * 80)
    print("[测试完成]")
    print("=" * 80)

if __name__ == "__main__":
    test_save_data()
