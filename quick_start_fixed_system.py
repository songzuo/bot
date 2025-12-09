#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
快速启动脚本 - 启动修复后的智能交易系统
"""

import os
import sys
import time
import subprocess

print("="*80)
print("智能交易系统 - 修复版本启动")
print("="*80)
print()

print("[1] 验证修复文件...")
required_files = [
    'unified_data_manager.py',
    'complete_system_repair.py',
    'dashboard.html',
    'page_content.html'
]

all_exist = True
for file in required_files:
    if os.path.exists(file):
        print(f"  [OK] {file}")
    else:
        print(f"  [ERROR] {file} 不存在")
        all_exist = False

if not all_exist:
    print("\n[ERROR] 缺少必要文件，请确保修复完整")
    sys.exit(1)

print("\n[2] 运行验证测试...")
try:
    result = subprocess.run([sys.executable, 'verify_fixes.py'],
                          capture_output=True, text=True)
    if result.returncode == 0:
        print("  [OK] 验证测试通过")
        print(result.stdout)
    else:
        print("  [ERROR] 验证测试失败")
        print(result.stderr)
        sys.exit(1)
except Exception as e:
    print(f"  [ERROR] 运行验证失败: {e}")
    sys.exit(1)

print("\n[3] 启动web服务...")
print("  访问地址: http://127.0.0.1:8081")
print("  API接口: http://127.0.0.1:8081/api/v1/")
print()

# 询问是否立即启动
try:
    choice = input("是否立即启动web服务? (y/n): ").lower().strip()
    if choice in ['y', 'yes', '是']:
        print("\n启动中...")
        time.sleep(1)
        os.system("python main.py")
    else:
        print("\n请手动运行: python main.py")
except KeyboardInterrupt:
    print("\n\n已取消启动")
    sys.exit(0)
