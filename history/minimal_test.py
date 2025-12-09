#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
极简测试脚本 - 直接在终端打印输出
"""

import sys
import os

# 添加项目根目录到Python路径
sys.path.append('.')

print("开始测试加密货币历史价格获取功能...")
print("="*50)

# 首先检查目录结构
print("\n1. 检查项目结构:")
print(f"当前目录: {os.getcwd()}")
print(f"src目录存在: {os.path.exists('src')}")
print(f"src/core目录存在: {os.path.exists('src/core')}")
print(f"src/utils目录存在: {os.path.exists('src/utils')}")

# 检查核心文件是否存在
core_files = ['advanced_price_fetcher.py', 'price_validator.py', 'failover_strategy.py']
utils_files = ['exceptions.py']

print("\n2. 检查核心文件:")
for file in core_files:
    print(f"src/core/{file} 存在: {os.path.exists(f'src/core/{file}')}")

print("\n3. 检查工具文件:")
for file in utils_files:
    print(f"src/utils/{file} 存在: {os.path.exists(f'src/utils/{file}')}")

# 尝试导入基本模块
print("\n4. 测试模块导入:")
try:
    from src.utils.exceptions import DataSourceError
    print("✅ 成功导入 DataSourceError")
except Exception as e:
    print(f"❌ DataSourceError 导入失败: {str(e)}")

try:
    from src.core.advanced_price_fetcher import AdvancedPriceFetcher
    print("✅ 成功导入 AdvancedPriceFetcher")
except Exception as e:
    print(f"❌ AdvancedPriceFetcher 导入失败: {str(e)}")

try:
    from src.core.price_validator import PriceValidator
    print("✅ 成功导入 PriceValidator")
except Exception as e:
    print(f"❌ PriceValidator 导入失败: {str(e)}")

try:
    from src.core.failover_strategy import FailoverStrategy
    print("✅ 成功导入 FailoverStrategy")
except Exception as e:
    print(f"❌ FailoverStrategy 导入失败: {str(e)}")

print("\n" + "="*50)
print("测试完成！")