from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService

print("="*70)
print("彻底重置所有资金数据")
print("="*70)

ds = IntelligentRealDataService()
te = IntelligentTradingEngine(ds)

print(f"\n重置前:")
print(f"  账户余额: ${te.account_balance:.2f}")
print(f"  可用余额: ${te.available_balance:.2f}")
print(f"  资金变动记录数: {len(te.fund_transactions)}")

# 清空所有资金变动记录
te.fund_transactions.clear()
print(f"\n✅ 已清空所有资金变动记录")

# 重置账户余额为1000
te.account_balance = 1000.0
te.total_pnl = 0.0
print(f"\n✅ 已重置账户余额为 $1,000.00")

print(f"\n重置后:")
print(f"  账户余额: ${te.account_balance:.2f}")
print(f"  可用余额: ${te.available_balance:.2f}")
print(f"  资金变动记录数: {len(te.fund_transactions)}")

print("\n" + "="*70)
print("✅ 所有资金数据已重置！现在请:")
print("1. 重启服务")
print("2. 测试入金/出金功能")
print("="*70)
