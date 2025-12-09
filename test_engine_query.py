#!/usr/bin/env python
import sys
sys.path.insert(0, '.')

from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService

# 初始化数据服务和交易引擎
data_service = IntelligentRealDataService()
engine = IntelligentTradingEngine(data_service)

print(f"交易引擎db_manager: {engine.db_manager}")

if engine.db_manager:
    print("OK: db_manager 存在")
    transactions = engine.get_fund_transactions(limit=5)
    print(f"返回 {len(transactions)} 条记录:")
    for i, tx in enumerate(transactions):
        print(f"  [{i+1}] {tx.get('type_text', tx.get('type', ''))} - ${tx.get('amount', 0):.2f}")
else:
    print("ERROR: db_manager 为 None！")
