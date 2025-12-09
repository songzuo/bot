from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService

ds = IntelligentRealDataService()
te = IntelligentTradingEngine(ds)

print('Before Reset:')
print('Account Balance:', te.account_balance)
print('Fund Transactions:', len(te.fund_transactions))

# Clear all fund transactions
te.fund_transactions.clear()
te.account_balance = 1000.0
te.total_pnl = 0.0

print('\nAfter Reset:')
print('Account Balance:', te.account_balance)
print('Fund Transactions:', len(te.fund_transactions))
print('\nSUCCESS: All fund data reset!')
