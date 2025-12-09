from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService

ds = IntelligentRealDataService()
te = IntelligentTradingEngine(ds)

print('Current Real Status:')
print('Account Balance:', te.account_balance)
print('Available Balance:', te.available_balance)
print('Positions:', len(te.positions))

summary = te.get_account_summary()
print('\nAPI Summary:')
print('account_balance:', summary['account_balance'])
print('available_balance:', summary['available_balance'])
print('margin_used:', summary['margin_used'])
print('open_positions:', summary['open_positions'])
