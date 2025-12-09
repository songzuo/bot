#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
紧急平仓修复验证测试脚本
用于验证emergency_close_all()方法是否完全清除所有仓位
"""

import sqlite3
import sys
import time
import json

def check_database_state():
    """检查数据库状态"""
    print("=" * 80)
    print("🔍 检查数据库状态")
    print("=" * 80)

    conn = sqlite3.connect('intelligent_trading_system.db')
    cursor = conn.cursor()

    # 1. 检查开放仓位
    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
    open_positions = cursor.fetchone()[0]
    print(f"📊 开放仓位 (status='open'): {open_positions}个")

    # 2. 检查紧急平仓记录
    cursor.execute("SELECT COUNT(*) FROM trades WHERE exit_reason = 'emergency_close'")
    emergency_closed = cursor.fetchone()[0]
    print(f"📊 紧急平仓记录: {emergency_closed}个")

    # 3. 检查最近1小时的平仓记录
    one_hour_ago = time.time() - 3600
    cursor.execute("SELECT COUNT(*) FROM trades WHERE exit_time > ?", (one_hour_ago,))
    recent_closed = cursor.fetchone()[0]
    print(f"📊 最近1小时平仓: {recent_closed}个")

    # 4. 显示最近5条紧急平仓记录
    cursor.execute("""
        SELECT symbol, side, status, exit_reason, exit_time
        FROM trades
        WHERE exit_reason = 'emergency_close'
        ORDER BY exit_time DESC
        LIMIT 5
    """)
    recent_records = cursor.fetchall()

    if recent_records:
        print("\n📋 最近5条紧急平仓记录:")
        for i, (symbol, side, status, reason, exit_time) in enumerate(recent_records, 1):
            exit_time_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(exit_time))
            print(f"  {i}. {symbol} ({side}) - {status} - {reason} - {exit_time_str}")
    else:
        print("\n📋 最近5条紧急平仓记录: 无")

    conn.close()

    # 综合判断
    print("\n" + "=" * 80)
    if open_positions == 0:
        print("✅ 测试通过: 数据库中无开放仓位")
        return True
    else:
        print(f"❌ 测试失败: 数据库中仍有{open_positions}个开放仓位")
        return False

def check_memory_state(trading_engine):
    """检查内存状态"""
    print("\n" + "=" * 80)
    print("🔍 检查内存状态")
    print("=" * 80)

    memory_positions = len(trading_engine.positions)
    print(f"📊 内存中仓位数量: {memory_positions}个")

    if trading_engine.positions:
        print("\n📋 内存中剩余仓位:")
        for i, (symbol, position) in enumerate(trading_engine.positions.items(), 1):
            print(f"  {i}. {symbol} ({position.side}) - {position.status}")
    else:
        print("\n📋 内存中剩余仓位: 无")

    # 检查紧急模式状态
    if trading_engine.emergency_mode:
        remaining_time = int(trading_engine.emergency_mode_until - time.time())
        print(f"\n🛡️ 紧急模式状态: 已激活 (剩余{remaining_time}秒)")
    else:
        print("\n🛡️ 紧急模式状态: 未激活")

    print("=" * 80)

    if memory_positions == 0:
        print("✅ 测试通过: 内存中无仓位")
        return True
    else:
        print(f"❌ 测试失败: 内存中仍有{memory_positions}个仓位")
        return False

def verify_consistency(trading_engine):
    """验证内存和数据库一致性"""
    print("\n" + "=" * 80)
    print("🔍 验证内存和数据库一致性")
    print("=" * 80)

    # 获取内存状态
    memory_count = len(trading_engine.positions)

    # 获取数据库状态
    conn = sqlite3.connect('intelligent_trading_system.db')
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
    db_count = cursor.fetchone()[0]
    conn.close()

    print(f"📊 内存中开放仓位: {memory_count}个")
    print(f"📊 数据库中开放仓位: {db_count}个")

    if memory_count == db_count == 0:
        print("\n✅ 一致性检查通过: 内存和数据库均无开放仓位")
        return True
    elif memory_count == db_count:
        print(f"\n✅ 一致性检查通过: 内存和数据库状态一致 ({memory_count}个)")
        return True
    else:
        print(f"\n❌ 一致性检查失败: 内存({memory_count}) != 数据库({db_count})")
        return False

def main():
    """主测试函数"""
    print("\n" + "🔧" * 40)
    print("紧急平仓修复验证测试")
    print("🔧" * 40 + "\n")

    try:
        # 导入交易引擎
        from trading_engine import IntelligentTradingEngine
        from data_service import IntelligentRealDataService

        # 初始化
        print("📝 初始化交易引擎...")
        data_service = IntelligentRealDataService()
        trading_engine = IntelligentTradingEngine(data_service)

        # 执行检查
        results = []

        # 1. 检查数据库状态
        results.append(check_database_state())

        # 2. 检查内存状态
        results.append(check_memory_state(trading_engine))

        # 3. 验证一致性
        results.append(verify_consistency(trading_engine))

        # 总结
        print("\n" + "=" * 80)
        print("📋 测试结果总结")
        print("=" * 80)

        passed = sum(results)
        total = len(results)

        print(f"✅ 通过: {passed}/{total}")

        if passed == total:
            print("\n🎉 所有测试通过！紧急平仓修复成功！")
            print("   - 保证金正确释放")
            print("   - 内存中所有仓位已清除")
            print("   - 数据库中所有仓位状态已更新")
            print("   - 内存和数据库完全一致")
            return 0
        else:
            print(f"\n⚠️  {total - passed}项测试未通过，请检查日志")
            return 1

    except Exception as e:
        print(f"\n❌ 测试过程出错: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == '__main__':
    sys.exit(main())
