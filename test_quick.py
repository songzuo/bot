import sys
import os
sys.path.insert(0, os.getcwd())

print('Testing unified data manager...')

try:
    from unified_data_manager import get_unified_data_manager

    print('Creating manager...')
    manager = get_unified_data_manager()

    print('Getting account summary...')
    summary = manager.get_account_summary()

    print(f'Account balance: ${summary["account_balance"]:,.2f}')
    print(f'Available balance: ${summary["available_balance"]:,.2f}')
    print(f'Open positions: {summary["open_positions"]}')
    print(f'Unrealized PnL: ${summary["total_unrealized_pnl"]:,.2f}')
    print(f'Is synced: {summary["is_synced"]}')

    print('Getting trading history...')
    history = manager.get_trading_history(page=1, limit=10)

    print(f'Total trades: {history["pagination"]["total_trades"]}')
    print(f'Current page records: {len(history["history"])}')

    print('Getting statistics...')
    stats = manager.get_statistics()

    print(f'Total open positions: {stats["total_open_positions"]}')
    print(f'Open count: {stats["open_positions_count"]}')
    print(f'Closed count: {stats["closed_positions_count"]}')
    print(f'Total trades: {stats["total_trades"]}')

    print('')
    print('SUCCESS: Unified data manager is working perfectly!')

    manager.close()

except Exception as e:
    print(f'ERROR: {e}')
    import traceback
    traceback.print_exc()
