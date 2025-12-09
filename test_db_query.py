#!/usr/bin/env python
import sys
sys.path.insert(0, '.')

from database_manager import get_database_manager

db_manager = get_database_manager()
print(f"数据库管理器: {db_manager}")
print(f"数据库路径: {db_manager.db_path}")

# 测试查询
transactions = db_manager.get_fund_transactions(limit=10)
print(f"\n查询到 {len(transactions)} 条记录:")
for i, tx in enumerate(transactions):
    print(f"[{i+1}] {tx.get('type_text', tx.get('type', ''))} - ${tx.get('amount', 0):.2f} - {tx.get('note', '')[:50]}")
