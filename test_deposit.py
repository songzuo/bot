from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService

ds = IntelligentRealDataService()
te = IntelligentTradingEngine(ds)

print('Before Deposit:')
print('Account Balance:', te.account_balance)

success, msg = te.deposit_funds(100000.0, 'Test')
print('Deposit Result:', success, msg)

print('After Deposit:')
print('Account Balance:', te.account_balance)
print('Fund Transactions:', len(te.fund_transactions))

if te.account_balance == 101000.0:
    print('SUCCESS: Deposit fix works!')
else:
    print('ERROR: Expected 101000, got', te.account_balance)
