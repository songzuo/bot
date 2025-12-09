#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
一键应用余额修复 - 彻底解决三处余额不一致问题
"""

import os
import sys
import time

def apply_balance_fix():
    """应用余额修复"""
    print("=" * 70)
    print("一键应用余额修复 - 彻底解决三处余额不一致问题")
    print("=" * 70)

    try:
        # 导入交易引擎
        from trading_engine import IntelligentTradingEngine
        from data_service import IntelligentRealDataService

        print("\n[1/4] 正在创建交易引擎实例...")
        data_service = IntelligentRealDataService()
        trading_engine = IntelligentTradingEngine(data_service)

        print("\n[2/4] 检查当前状态...")
        print("  trading_history: {} 条".format(len(trading_engine.trading_history)))
        print("  fund_transactions: {} 条".format(len(trading_engine.fund_transactions)))
        print("  positions: {} 个".format(len(trading_engine.positions)))
        print("  account_balance: ${:.2f}".format(trading_engine.account_balance))

        print("\n[3/4] 执行彻底数据清理...")
        success = trading_engine.clear_all_data()

        if success:
            print("  [OK] 数据清理成功！")
        else:
            print("  [ERROR] 数据清理失败！")
            return False

        print("\n[4/4] 验证修复效果...")
        print("  trading_history: {} 条".format(len(trading_engine.trading_history)))
        print("  fund_transactions: {} 条".format(len(trading_engine.fund_transactions)))
        print("  positions: {} 个".format(len(trading_engine.positions)))
        print("  account_balance: ${:.2f}".format(trading_engine.account_balance))

        # 测试API返回
        summary = trading_engine.get_account_summary()
        print("\nAPI测试结果:")
        print("  account_balance: ${:.2f}".format(summary['account_balance']))
        print("  available_balance: ${:.2f}".format(summary['available_balance']))
        print("  total_pnl: ${:.2f}".format(summary['total_pnl']))

        # 验证修复效果
        if (len(trading_engine.trading_history) == 0 and
            len(trading_engine.fund_transactions) == 0 and
            len(trading_engine.positions) == 0 and
            trading_engine.account_balance == 1000.0 and
            summary['account_balance'] == 1000.0):

            print("\n" + "=" * 70)
            print("[SUCCESS] 余额修复应用成功！")
            print("=" * 70)
            print("\n修复内容:")
            print("  [OK] 已清空错误交易记录")
            print("  [OK] 已清空错误资金记录")
            print("  [OK] 已清空错误仓位")
            print("  [OK] 已重置账户余额为 $1,000.00")
            print("  [OK] API返回正确数据")
            print("\n下一步操作:")
            print("  1. 重启服务: python main.py")
            print("  2. 清除浏览器缓存: Ctrl + F5")
            print("  3. 验证三处余额一致: $1,000")
            print("  4. 测试入金/出金功能")

            return True
        else:
            print("\n[ERROR] 修复验证失败！")
            return False

    except Exception as e:
        print("\n[ERROR] 修复过程中发生错误: {}".format(e))
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = apply_balance_fix()

    if success:
        print("\n" + "=" * 70)
        print("修复完成！现在请重启服务并验证效果！")
        print("=" * 70)
        sys.exit(0)
    else:
        print("\n" + "=" * 70)
        print("修复失败！请检查错误信息并重试！")
        print("=" * 70)
        sys.exit(1)
