from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService

print("Reset Trading Engine...")

ds = IntelligentRealDataService()
te = IntelligentTradingEngine(ds)

print(f"Before Reset:")
print(f"  Account Balance: {te.account_balance}")
print(f"  Fund Transactions: {len(te.fund_transactions)}")
print(f"  Positions: {len(te.positions)}")

# Clear all fund transactions
te.fund_transactions.clear()

# Reset account balance
te.account_balance = 1000.0
te.available_balance = 1000.0
te.total_pnl = 0.0

# Clear all positions
te.positions.clear()

print(f"\nAfter Reset:")
print(f"  Account Balance: {te.account_balance}")
print(f"  Available Balance: {te.available_balance}")
print(f"  Fund Transactions: {len(te.fund_transactions)}")
print(f"  Positions: {len(te.positions)}")

print("\nSUCCESS: All data reset!")
