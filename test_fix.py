from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService

ds = IntelligentRealDataService()
te = IntelligentTradingEngine(ds)

print('After Fix:')
print('Trading Engine Memory:')
print('  Account Balance:', te.account_balance)
print('  Available Balance:', te.available_balance)

summary = te.get_account_summary()
print('\nAPI Summary (should use memory data):')
print('  account_balance:', summary['account_balance'])
print('  available_balance:', summary['available_balance'])
print('  margin_used:', summary['margin_used'])
print('  source:', summary.get('source', 'unknown'))

if summary['account_balance'] == 1000.0:
    print('\n✅ SUCCESS: API now returns correct balance from memory!')
else:
    print('\n❌ FAILED: API still returns wrong balance')
