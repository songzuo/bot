#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试交易引擎初始化
模拟 trading_engine.py 的初始化过程
"""

import sys
import os
import logging

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# 数据库集成
DATABASE_AVAILABLE = False
try:
    from database_manager import get_database_manager
    DATABASE_AVAILABLE = True
    print(f"[OK] DATABASE_AVAILABLE: {DATABASE_AVAILABLE}")
except ImportError as e:
    print(f"[FAIL] 导入失败: {e}")
    DATABASE_AVAILABLE = False

logger = logging.getLogger(__name__)

def simulate_engine_init():
    """模拟交易引擎初始化"""
    print("\n" + "=" * 80)
    print("[模拟] 交易引擎初始化过程")
    print("=" * 80)

    # 模拟数据库集成 - 只用于保存状态，禁用加载历史数据
    db_manager = None

    if DATABASE_AVAILABLE:
        try:
            print("\n[1] 调用 get_database_manager()")
            db_manager = get_database_manager()
            print(f"  [OK] 数据库管理器创建成功: {db_manager}")
            print(f"  数据库路径: {db_manager.db_path}")

            # 模拟从数据库加载状态
            try:
                print("\n[2] 从数据库加载系统状态")
                with db_manager.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT key, value FROM system_state WHERE key IN ('account_balance', 'available_balance', 'total_margin')")
                    rows = cursor.fetchall()
                    print(f"  从数据库获取到 {len(rows)} 条状态记录")

                    for key, value in rows:
                        print(f"    {key} = {value}")

            except Exception as e:
                print(f"  [FAIL] 从数据库加载状态失败: {e}")
                import traceback
                traceback.print_exc()
                # 即使加载失败，也要清理内存数据
                print("  [WARN] 即使数据库加载失败，仍执行内存数据清理...")

        except Exception as e:
            print(f"[FAIL] 数据库集成失败: {e}")
            db_manager = None
            # 即使数据库初始化失败，也要清理内存数据
            print("[WARN] 即使数据库初始化失败，仍执行内存数据清理...")

    else:
        print("[FAIL] DATABASE_AVAILABLE 为 False，跳过数据库初始化")

    print("\n[3] 检查最终 db_manager 状态")
    print(f"  db_manager: {db_manager}")
    print(f"  是否为 None: {db_manager is None}")

    print("\n" + "=" * 80)
    print("[模拟完成]")
    print("=" * 80)

if __name__ == "__main__":
    simulate_engine_init()
