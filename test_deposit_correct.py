from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService

print("Test Deposit Function...")

ds = IntelligentRealDataService()
te = IntelligentTradingEngine(ds)

print(f"\n=== Initial State ===")
print(f"Account Balance: {te.account_balance}")
print(f"Available Balance: {te.available_balance}")
print(f"Fund Transactions: {len(te.fund_transactions)}")

print(f"\n=== Deposit $1000 ===")
success, message = te.deposit_funds(1000.0, "First deposit")
print(f"Success: {success}")
print(f"Message: {message}")

if te.fund_transactions:
    tx = te.fund_transactions[0]
    print(f"\nTransaction Record:")
    print(f"  Type: {tx.type}")
    print(f"  Amount: {tx.amount}")
    print(f"  Balance Before: {tx.balance_before}")
    print(f"  Balance After: {tx.balance_after}")
    print(f"  Expected After: {tx.balance_before + tx.amount}")

print(f"\n=== Check Account ===")
print(f"Account Balance: {te.account_balance}")
print(f"Available Balance: {te.available_balance}")

print(f"\n=== Deposit Another $1000 ===")
success2, message2 = te.deposit_funds(1000.0, "Second deposit")
print(f"Success: {success2}")
print(f"Message: {message2}")

if len(te.fund_transactions) >= 2:
    tx2 = te.fund_transactions[1]
    print(f"\nSecond Transaction Record:")
    print(f"  Type: {tx2.type}")
    print(f"  Amount: {tx2.amount}")
    print(f"  Balance Before: {tx2.balance_before}")
    print(f"  Balance After: {tx2.balance_after}")
    print(f"  Expected After: {tx2.balance_before + tx2.amount}")

print(f"\n=== Final Check ===")
print(f"Account Balance: {te.account_balance}")
print(f"Total Fund Transactions: {len(te.fund_transactions)}")

print(f"\n=== Verify Consistency ===")
expected_balance = 3000.0
if te.account_balance == expected_balance:
    print(f"✅ SUCCESS: Account balance is correct: ${expected_balance}")
else:
    print(f"❌ ERROR: Expected ${expected_balance}, got ${te.account_balance}")
