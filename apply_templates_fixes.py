#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
验证 templates/dashboard.html 修复
"""

import os

print("="*80)
print("验证 templates/dashboard.html 修复")
print("="*80)
print()

template_file = "templates/dashboard.html"

if not os.path.exists(template_file):
    print(f"[ERROR] {template_file} 不存在")
    exit(1)

with open(template_file, 'r', encoding='utf-8') as f:
    content = f.read()

# 检查修复项目
checks = {
    "updateAccountBalance": "动态余额获取函数",
    "updateHomepageBalance": "首页余额更新函数",
    "homepage-account-balance": "首页账户余额ID",
    "homepage-available-balance": "首页可用余额ID",
    "homepage-margin-used": "首页保证金ID",
    "homepage-total-pnl": "首页总盈亏ID",
    "homepage-unrealized-pnl": "首页未实现盈亏ID",
    "async function loadTransactionsPage": "异步加载交易流水",
    "await updateAccountBalance()": "异步获取余额",
    "trade.entry_price || trade.exit_price": "价格字段修复",
}

print("[修复检查]")
print("-" * 80)
all_ok = True
for check, desc in checks.items():
    if check in content:
        print(f"[OK] {desc}")
    else:
        print(f"[ERROR] {desc} - 未找到")
        all_ok = False

print()
if all_ok:
    print("="*80)
    print("[OK] 所有修复已成功应用到 templates/dashboard.html")
    print("="*80)
    print()
    print("下一步:")
    print("  1. 重启服务: python main.py")
    print("  2. 清除浏览器缓存 (Ctrl+F5)")
    print("  3. 访问 http://127.0.0.1:8081")
    print()
    print("预期效果:")
    print("  ✅ 首页余额显示 $1,000.00")
    print("  ✅ 资金管理余额显示 $1,000.00")
    print("  ✅ 交易流水余额显示 $1,000.00")
    print("  ✅ 保证金显示 $96,240.00")
    print("  ✅ 交易历史价格不显示NaN")
    print("  ✅ 数据完全一致！")
else:
    print("="*80)
    print("[ERROR] 部分修复未应用，请检查文件")
    print("="*80)
