#!/usr/bin/env python
import sys
sys.path.insert(0, '.')

from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine

# 创建实例（模拟Flask应用）
data_service = IntelligentRealDataService()
trading_engine = IntelligentTradingEngine(data_service)

print(f"实例创建完成:")
print(f"  trading_engine ID: {id(trading_engine)}")
print(f"  db_manager: {trading_engine.db_manager}")
print(f"  fund_transactions数量: {len(trading_engine.fund_transactions)}")

# 直接调用get_fund_transactions方法（模拟API内部调用）
print("\n调用 trading_engine.get_fund_transactions(10)...")
transactions = trading_engine.get_fund_transactions(10)
print(f"返回结果: {len(transactions)} 条记录")
for i, tx in enumerate(transactions):
    print(f"  [{i+1}] {tx.get('type_text', tx.get('type', ''))} - ${tx.get('amount', 0):.2f}")
