"""
外部数据服务入口文件
此文件已简化，所有功能已迁移到模块化架构中
"""

import sys
import os

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("🔄 外部数据服务启动中...")
print("📁 注意: 此文件已简化，所有功能已迁移到模块化架构")
print("📋 正在导入主程序...")

# 导入并运行主程序
from main import main

def run_external_data_service():
    """启动外部数据服务 - 兼容旧版接口"""
    print("🚀 正在启动智能真实数据服务 (通过main.py入口)...")
    print("🔗 模块化架构: main.py 数据服务 交易引擎 API路由 Web界面")
    print("💡 建议直接运行: python main.py")
    print()
    
    # 调用主程序
    main()

if __name__ == '__main__':
    run_external_data_service()