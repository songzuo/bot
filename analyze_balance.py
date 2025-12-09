import sqlite3

conn = sqlite3.connect('intelligent_trading_system.db')
cursor = conn.cursor()

print('=== 资金变动记录分析 ===')
cursor.execute('SELECT * FROM fund_transactions ORDER BY timestamp')
all_transactions = cursor.fetchall()

total_deposits = 0
total_withdraws = 0

print('\n所有资金变动记录:')
for i, row in enumerate(all_transactions):
    print(f'{i+1}. {row[1]} ${row[2]:,.2f} - {row[4] if len(row) > 4 else "无备注"}')
    if row[1] == 'deposit':
        total_deposits += row[2]
    else:
        total_withdraws += row[2]

print(f'\n=== 资金统计 ===')
print(f'总入金: ${total_deposits:,.2f}')
print(f'总出金: ${total_withdraws:,.2f}')
print(f'净流入: ${total_deposits - total_withdraws:,.2f}')

print('\n=== 交易价值分析 ===')
cursor.execute('SELECT SUM(size * entry_price) FROM trades WHERE status = "open"')
open_trade_value = cursor.fetchone()[0] or 0
print(f'开放交易总价值: ${open_trade_value:,.2f}')

cursor.execute('SELECT SUM(margin_used) FROM trades WHERE status = "open"')
total_margin = cursor.fetchone()[0] or 0
print(f'总保证金: ${total_margin:,.2f}')

cursor.execute('SELECT SUM(realized_pnl) FROM trades WHERE status = "closed"')
realized_pnl = cursor.fetchone()[0] or 0
print(f'已实现盈亏: ${realized_pnl:,.2f}')

cursor.execute('SELECT SUM(unrealized_pnl) FROM trades WHERE status = "open"')
unrealized_pnl = cursor.fetchone()[0] or 0
print(f'未实现盈亏: ${unrealized_pnl:,.2f}')

print('\n=== 正确的余额计算 ===')
# 正确的余额计算逻辑
correct_balance = total_deposits - total_withdraws + realized_pnl
print(f'总资产 = 入金(${total_deposits:,.2f}) - 出金(${total_withdraws:,.2f}) + 已实现盈亏(${realized_pnl:,.2f})')
print(f'总资产: ${correct_balance:,.2f}')

print('\n=== 各页面余额对比 ===')
print(f'数据库system_state余额: 1000.00')
print(f'交易流水显示余额: 可能包含交易价值')
print(f'首页余额: 1000.00')
print(f'资金管理余额: 8000多')

conn.close()
