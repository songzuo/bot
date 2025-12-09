from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService

print("="*70)
print("快速验证所有修复")
print("="*70)

ds = IntelligentRealDataService()
te = IntelligentTradingEngine(ds)

print("\n1. 初始状态:")
print(f"   账户余额: ${te.account_balance:.2f}")

print("\n2. 测试入金 $50,000:")
success, msg = te.deposit_funds(50000.0, "快速测试")
print(f"   结果: {success}")
print(f"   消息: {msg}")
print(f"   入金后余额: ${te.account_balance:.2f}")

print("\n3. 验证数据:")
print(f"   资金变动记录: {len(te.fund_transactions)}条")
print(f"   最新记录金额: ${te.fund_transactions[-1].amount:.2f}")

print("\n4. API数据验证:")
summary = te.get_account_summary()
print(f"   API返回account_balance: ${summary['account_balance']:.2f}")

print("\n" + "="*70)
expected = 51000.0
if te.account_balance == expected:
    print(f"✅ 所有修复成功！余额正确: ${expected:.2f}")
else:
    print(f"❌ 验证失败，期望 ${expected:.2f}，实际 ${te.account_balance:.2f}")
print("="*70)
