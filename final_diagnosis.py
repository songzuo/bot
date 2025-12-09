#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
最终诊断脚本 - 检查所有问题
"""

import os
import sys
import sqlite3

print("="*80)
print("智能交易系统 - 最终诊断")
print("="*80)
print()

print("[1] 检查文件修复状态...")
print("-" * 80)

# 检查dashboard.html
if os.path.exists('dashboard.html'):
    with open('dashboard.html', 'r', encoding='utf-8') as f:
        content = f.read()

    checks = {
        'funds-account-balance': '资金管理-总资产ID',
        'funds-available-balance': '资金管理-可用余额ID',
        'funds-margin-used': '资金管理-保证金ID',
        'loadAccountBalance': '余额加载函数',
        '保护机制': 'Freqtrade-保护机制',
        '数据指标': 'Freqtrade-数据指标',
        '工具模块': 'Freqtrade-工具模块',
    }

    print("dashboard.html 检查:")
    for check, desc in checks.items():
        if check in content:
            print(f"  [OK] {desc}: 存在")
        else:
            print(f"  [ERROR] {desc}: 缺失")
else:
    print("[ERROR] dashboard.html 不存在")

print()

# 检查page_content.html
if os.path.exists('page_content.html'):
    with open('page_content.html', 'r', encoding='utf-8') as f:
        content = f.read()

    checks = {
        'page-account-balance': '账户余额ID',
        'page-total-pnl': '总盈亏ID',
        'page-unrealized-pnl': '未实现盈亏ID',
        '市场数据 (全部)': '市场数据标题',
        'trade.entry_price': '价格字段修复',
        'loadPageAccountData': '页面数据加载函数',
    }

    print("page_content.html 检查:")
    for check, desc in checks.items():
        if check in content:
            print(f"  [OK] {desc}: 存在")
        else:
            print(f"  [ERROR] {desc}: 缺失")
else:
    print("[ERROR] page_content.html 不存在")

print()
print("-" * 80)

print("[2] 检查数据库状态...")
print("-" * 80)

try:
    conn = sqlite3.connect('intelligent_trading_system.db')
    cursor = conn.cursor()

    # 检查system_state
    cursor.execute('SELECT key, value FROM system_state WHERE key IN ("account_balance", "available_balance", "total_margin")')
    state = {row[0]: float(row[1]) for row in cursor.fetchall()}

    print(f"  账户余额: ${state.get('account_balance', 0):,.2f}")
    print(f"  可用余额: ${state.get('available_balance', 0):,.2f}")
    print(f"  已用保证金: ${state.get('total_margin', 0):,.2f}")

    if state.get('total_margin', 0) > 0:
        print("  [OK] 保证金计算正确")
    else:
        print("  [ERROR] 保证金仍为0")

    # 检查交易数据
    cursor.execute('SELECT COUNT(*) FROM trades WHERE status="open"')
    open_count = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM trades WHERE status="closed"')
    closed_count = cursor.fetchone()[0]

    print(f"  开放仓位: {open_count}")
    print(f"  平仓记录: {closed_count}")

    # 检查异常数据
    cursor.execute('SELECT SUM(realized_pnl) FROM trades WHERE ABS(realized_pnl) > 100000')
    abnormal_pnl = cursor.fetchone()[0] or 0

    if abnormal_pnl == 0:
        print("  [OK] 无异常大额数据")
    else:
        print(f"  [WARNING] 发现异常数据: ${abnormal_pnl:,.2f}")

    conn.close()

except Exception as e:
    print(f"  [ERROR] 数据库检查失败: {e}")

print()
print("-" * 80)

print("[3] 检查统一数据管理器...")
print("-" * 80)

try:
    from unified_data_manager import get_unified_data_manager
    manager = get_unified_data_manager()
    account = manager.get_account_summary()

    print(f"  统一管理器-账户余额: ${account['account_balance']:,.2f}")
    print(f"  统一管理器-保证金: ${account['margin_used']:,.2f}")
    print(f"  统一管理器-未实现盈亏: ${account['total_unrealized_pnl']:,.2f}")
    print(f"  统一管理器-活跃仓位: {account['open_positions']}")

    if account['margin_used'] > 0:
        print("  [OK] 统一数据管理器正常工作")
    else:
        print("  [ERROR] 统一数据管理器保证金为0")

except Exception as e:
    print(f"  [ERROR] 统一数据管理器失败: {e}")

print()
print("-" * 80)

print("[4] 生成修复建议...")
print("="*80)

print()
print("如果检查显示 [ERROR]，请执行以下步骤:")
print()
print("步骤1: 运行修复脚本")
print("  python complete_system_repair.py")
print()
print("步骤2: 重启服务")
print("  python main.py")
print()
print("步骤3: 清除浏览器缓存 (Ctrl+F5)")
print()
print("步骤4: 访问 http://127.0.0.1:8081")
print()
print("预期结果:")
print("  ✅ 首页余额显示 $1,000.00")
print("  ✅ 资金管理显示 $1,000.00 (总资产)")
print("  ✅ 保证金显示 $96,240.00")
print("  ✅ 交易历史价格不显示NaN")
print("  ✅ Freqtrade功能可见")
print()
print("="*80)
