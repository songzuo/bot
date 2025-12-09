#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
重启并验证修复脚本
"""

import os
import sys
import time
import subprocess

print("="*80)
print("智能交易系统 - 重启并验证修复")
print("="*80)
print()

print("[1] 检查修复文件...")
files_to_check = {
    'dashboard.html': ['funds-account-balance', 'funds-available-balance', 'funds-margin-used'],
    'page_content.html': ['page-account-balance', 'page-total-pnl', 'page-unrealized-pnl'],
}

for filename, ids in files_to_check.items():
    if os.path.exists(filename):
        with open(filename, 'r', encoding='utf-8') as f:
            content = f.read()
            all_found = True
            for id_name in ids:
                if f'id="{id_name}"' in content:
                    print(f"  [OK] {filename} 包含 {id_name}")
                else:
                    print(f"  [ERROR] {filename} 缺少 {id_name}")
                    all_found = False

            if all_found:
                print(f"  [OK] {filename} 修复完成")
    else:
        print(f"  [ERROR] {filename} 不存在")

print("\n[2] 运行数据库验证...")
try:
    result = subprocess.run([sys.executable, 'verify_fixes.py'],
                          capture_output=True, text=True)
    print(result.stdout)
    if result.returncode != 0:
        print("ERROR:", result.stderr)
        sys.exit(1)
except Exception as e:
    print(f"  [ERROR] 验证失败: {e}")
    sys.exit(1)

print("\n[3] 启动服务...")
print("  访问地址: http://127.0.0.1:8081")
print("  API地址: http://127.0.0.1:8081/api/v1/")
print()
print("="*80)
print("重要提示:")
print("  1. 启动后请清除浏览器缓存 (Ctrl+F5)")
print("  2. 检查所有页面余额是否显示 $1,000.00")
print("  3. 检查保证金是否显示 $96,240.00")
print("  4. 检查交易历史价格是否不再显示NaN")
print("  5. 检查Freqtrade功能是否可见")
print("="*80)
print()

try:
    input("按 Enter 键启动服务，或 Ctrl+C 取消...")
    print("\n启动中...\n")
    time.sleep(1)
    os.system("python main.py")
except KeyboardInterrupt:
    print("\n\n已取消启动")
    sys.exit(0)
