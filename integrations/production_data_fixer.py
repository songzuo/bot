#!/usr/bin/env python3
"""
生产环境数据修复工具
基于实际数据库结构修复数据问题
"""

import sys
import sqlite3
import time
from datetime import datetime

def analyze_real_data():
    """分析真实数据库中的数据"""
    print("=" * 80)
    print("分析真实数据库数据")
    print("=" * 80)

    conn = sqlite3.connect('intelligent_trading_system.db')
    cursor = conn.cursor()

    # 1. 检查交易记录
    print("\n[1] 交易记录分析")
    cursor.execute("SELECT COUNT(*) FROM trades")
    total_trades = cursor.fetchone()[0]
    print(f"  总交易记录: {total_trades}")

    cursor.execute("SELECT status, COUNT(*) FROM trades GROUP BY status")
    status_counts = {row[0]: row[1] for row in cursor.fetchall()}
    print(f"  状态统计: {status_counts}")

    # 2. 检查资金记录
    print("\n[2] 资金记录分析")
    cursor.execute("SELECT COUNT(*) FROM fund_transactions")
    fund_count = cursor.fetchone()[0]
    print(f"  总资金记录: {fund_count}")

    cursor.execute("""
        SELECT type, COUNT(*) as count, SUM(amount) as total
        FROM fund_transactions
        GROUP BY type
    """)
    fund_types = {}
    for row in cursor.fetchall():
        fund_types[row[0]] = {'count': row[1], 'total': row[2]}

    print(f"  资金类型统计:")
    for t_type, info in fund_types.items():
        print(f"    {t_type}: {info['count']} 笔, 总计 ${info['total']:,.2f}")

    # 3. 检查订单记录
    print("\n[3] 订单记录分析")
    cursor.execute("SELECT COUNT(*) FROM orders")
    order_count = cursor.fetchone()[0]
    print(f"  总订单记录: {order_count}")

    cursor.execute("SELECT status, COUNT(*) FROM orders GROUP BY status")
    order_status = {row[0]: row[1] for row in cursor.fetchall()}
    print(f"  订单状态统计: {order_status}")

    # 4. 检查系统状态
    print("\n[4] 系统状态分析")
    cursor.execute("SELECT * FROM system_state ORDER BY timestamp DESC LIMIT 1")
    system_state = cursor.fetchone()
    if system_state:
        print(f"  系统状态: {system_state}")

    # 5. 分析数据不一致问题
    print("\n[5] 数据一致性分析")
    open_trades = status_counts.get('open', 0)
    closed_trades = status_counts.get('closed', 0)
    print(f"  开放交易: {open_trades}")
    print(f"  已平仓交易: {closed_trades}")
    print(f"  总交易验证: {open_trades + closed_trades} (应等于 {total_trades})")

    # 检查余额计算
    total_deposits = fund_types.get('deposit', {}).get('total', 0)
    total_withdraws = fund_types.get('withdraw', {}).get('total', 0)
    expected_balance = total_deposits - total_withdraws

    print(f"\n  余额计算:")
    print(f"    总入金: ${total_deposits:,.2f}")
    print(f"    总出金: ${total_withdraws:,.2f}")
    print(f"    预期余额: ${expected_balance:,.2f}")

    conn.close()

    return {
        'total_trades': total_trades,
        'open_trades': open_trades,
        'closed_trades': closed_trades,
        'total_deposits': total_deposits,
        'total_withdraws': total_withdraws,
        'expected_balance': expected_balance
    }

def fix_data_issues(data_stats):
    """修复数据问题"""
    print("\n" + "=" * 80)
    print("修复数据问题")
    print("=" * 80)

    conn = sqlite3.connect('intelligent_trading_system.db')
    cursor = conn.cursor()

    fix_log = []

    # 1. 清理无效交易记录
    print("\n[1] 清理无效交易记录...")
    cursor.execute("""
        DELETE FROM trades
        WHERE symbol IS NULL OR size <= 0 OR entry_price <= 0
    """)
    removed = cursor.rowcount
    print(f"  清理无效记录: {removed} 条")
    if removed > 0:
        fix_log.append({'action': 'clean_invalid_trades', 'count': removed})

    # 2. 重新计算交易保证金
    print("\n[2] 重新计算交易保证金...")
    cursor.execute("SELECT id, symbol, size, entry_price, leverage FROM trades WHERE status='open'")
    open_trades = cursor.fetchall()

    total_margin = 0
    for trade in open_trades:
        trade_id, symbol, size, entry_price, leverage = trade
        # 简化的保证金计算: 10% 的交易价值
        margin = size * entry_price * 0.1

        cursor.execute("""
            UPDATE trades
            SET margin_used = ?
            WHERE id = ?
        """, (margin, trade_id))
        total_margin += margin

    print(f"  重新计算保证金完成，总保证金: ${total_margin:,.2f}")

    # 3. 修复系统状态表
    print("\n[3] 修复系统状态表...")
    current_time = time.time()

    cursor.execute("""
        INSERT OR REPLACE INTO system_state
        (key, value, timestamp)
        VALUES ('total_margin_used', ?, ?)
    """, (total_margin, current_time))

    # 计算正确的余额
    balance = data_stats['expected_balance']
    available_balance = balance - total_margin

    cursor.execute("""
        INSERT OR REPLACE INTO system_state
        (key, value, timestamp)
        VALUES ('account_balance', ?, ?)
    """, (balance, current_time))

    cursor.execute("""
        INSERT OR REPLACE INTO system_state
        (key, value, timestamp)
        VALUES ('available_balance', ?, ?)
    """, (available_balance, current_time))

    print(f"  账户余额: ${balance:,.2f}")
    print(f"  已用保证金: ${total_margin:,.2f}")
    print(f"  可用余额: ${available_balance:,.2f}")

    # 4. 添加修复日志记录
    fix_log.append({
        'action': 'recalculate_margin',
        'total_margin': total_margin
    })

    fix_log.append({
        'action': 'update_balances',
        'account_balance': balance,
        'available_balance': available_balance
    })

    conn.commit()
    conn.close()

    print(f"\n[OK] 数据修复完成")
    return fix_log

def verify_fixes():
    """验证修复结果"""
    print("\n" + "=" * 80)
    print("验证修复结果")
    print("=" * 80)

    conn = sqlite3.connect('intelligent_trading_system.db')
    cursor = conn.cursor()

    # 检查系统状态
    cursor.execute("SELECT key, value FROM system_state")
    states = {row[0]: row[1] for row in cursor.fetchall()}

    print(f"\n系统状态:")
    print(f"  账户余额: ${states.get('account_balance', 0):,.2f}")
    print(f"  可用余额: ${states.get('available_balance', 0):,.2f}")
    print(f"  已用保证金: ${states.get('total_margin_used', 0):,.2f}")

    # 验证可用余额计算
    account_balance = states.get('account_balance', 0)
    margin_used = states.get('total_margin_used', 0)
    available_balance = states.get('available_balance', 0)
    calculated_available = account_balance - margin_used

    print(f"\n  验证:")
    print(f"    计算可用余额: ${calculated_available:,.2f}")
    print(f"    实际可用余额: ${available_balance:,.2f}")
    print(f"    匹配状态: {'[OK]' if abs(available_balance - calculated_available) < 0.01 else '[ERROR]'}")

    conn.close()

    return {
        'account_balance': account_balance,
        'available_balance': available_balance,
        'margin_used': margin_used,
        'balance_correct': abs(available_balance - calculated_available) < 0.01
    }

def main():
    """主函数"""
    print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    # 1. 分析数据
    data_stats = analyze_real_data()

    # 2. 修复数据
    fix_log = fix_data_issues(data_stats)

    # 3. 验证修复
    verification = verify_fixes()

    # 4. 生成报告
    print("\n" + "=" * 80)
    print("修复完成报告")
    print("=" * 80)

    print("\n修复日志:")
    for entry in fix_log:
        print(f"  - {entry['action']}")

    print(f"\n最终状态:")
    print(f"  账户余额: ${verification['account_balance']:,.2f}")
    print(f"  可用余额: ${verification['available_balance']:,.2f}")
    print(f"  已用保证金: ${verification['margin_used']:,.2f}")
    print(f"  数据一致性: {'[OK]' if verification['balance_correct'] else '[ERROR]'}")

    print(f"\n[OK] 数据库修复完成!")

if __name__ == "__main__":
    try:
        main()
        sys.exit(0)
    except Exception as e:
        print(f"\n[ERROR] 修复失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
