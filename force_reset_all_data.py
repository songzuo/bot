#!/usr/bin/env python3
"""
彻底数据清理脚本 - 强制重置所有余额和历史数据
解决三处余额不一致问题
"""

import os
import sys
import sqlite3
import logging

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def reset_database(db_path):
    """重置数据库所有相关数据"""
    logger.info(f"🔧 开始重置数据库: {db_path}")

    try:
        # 如果数据库不存在，创建一个新的
        if not os.path.exists(db_path):
            logger.info(f"数据库不存在，创建新数据库: {db_path}")
            conn = sqlite3.connect(db_path)
            conn.close()

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # 删除所有相关表并重新创建
        tables_to_reset = [
            'trades',
            'system_state',
            'market_data',
            'strategies',
            'fund_transactions'
        ]

        for table in tables_to_reset:
            try:
                cursor.execute(f"DROP TABLE IF EXISTS {table}")
                logger.info(f"  ✅ 删除表: {table}")
            except Exception as e:
                logger.warning(f"  ⚠️ 删除表失败 {table}: {e}")

        # 重新创建system_state表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS system_state (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 插入正确的初始余额数据
        initial_state = {
            'account_balance': '1000.0',  # 账户余额固定为1000
            'available_balance': '1000.0',  # 可用余额初始1000
            'total_margin': '0.0',
            'total_pnl': '0.0',
            'unrealized_pnl': '0.0',
            'margin_used': '0.0',
            'active_positions': '0',
            'total_trades': '0'
        }

        for key, value in initial_state.items():
            cursor.execute(
                "INSERT OR REPLACE INTO system_state (key, value) VALUES (?, ?)",
                (key, value)
            )
            logger.info(f"  ✅ 设置 {key} = {value}")

        conn.commit()
        conn.close()
        logger.info(f"✅ 数据库重置完成: {db_path}")
        return True

    except Exception as e:
        logger.error(f"❌ 数据库重置失败 {db_path}: {e}")
        return False

def check_memory_data():
    """检查内存中的交易引擎数据"""
    logger.info("🔍 检查内存中的交易引擎数据")

    try:
        from trading_engine import IntelligentTradingEngine
        from data_service import IntelligentRealDataService

        # 创建实例（不启动）
        data_service = IntelligentRealDataService()
        trading_engine = IntelligentTradingEngine(data_service)

        logger.info(f"  📊 当前内存数据:")
        logger.info(f"    account_balance: {trading_engine.account_balance}")
        logger.info(f"    available_balance: {trading_engine.available_balance}")
        logger.info(f"    total_pnl: {trading_engine.total_pnl}")
        logger.info(f"    交易历史记录数: {len(trading_engine.trading_history)}")
        logger.info(f"    资金变动记录数: {len(trading_engine.fund_transactions)}")
        logger.info(f"    当前仓位数: {len(trading_engine.positions)}")

        return trading_engine

    except Exception as e:
        logger.error(f"❌ 检查内存数据失败: {e}")
        return None

def force_reset_trading_engine(trading_engine):
    """强制重置交易引擎所有数据"""
    if not trading_engine:
        logger.error("❌ 交易引擎实例不存在")
        return False

    logger.info("🔧 强制重置交易引擎所有数据")

    try:
        # 1. 清空所有历史数据
        trading_engine.trading_history.clear()
        logger.info("  ✅ 清空交易历史记录")

        trading_engine.fund_transactions.clear()
        logger.info("  ✅ 清空资金变动记录")

        # 2. 清空当前仓位
        trading_engine.positions.clear()
        logger.info("  ✅ 清空当前仓位")

        # 3. 重置所有余额变量
        trading_engine.account_balance = 1000.0
        logger.info(f"  ✅ 重置 account_balance = {trading_engine.account_balance}")

        trading_engine.available_balance = 1000.0
        logger.info(f"  ✅ 重置 available_balance = {trading_engine.available_balance}")

        trading_engine.total_pnl = 0.0
        logger.info(f"  ✅ 重置 total_pnl = {trading_engine.total_pnl}")

        # 4. 重置所有未实现盈亏
        for position in trading_engine.positions.values():
            position.unrealized_pnl = 0.0
            position.realized_pnl = 0.0

        logger.info("  ✅ 重置所有仓位盈亏")
        logger.info("✅ 交易引擎重置完成")
        return True

    except Exception as e:
        logger.error(f"❌ 交易引擎重置失败: {e}")
        return False

def verify_all_data():
    """验证所有数据已正确重置"""
    logger.info("🔍 验证所有数据重置结果")

    try:
        from trading_engine import IntelligentTradingEngine
        from data_service import IntelligentRealDataService

        data_service = IntelligentRealDataService()
        trading_engine = IntelligentTradingEngine(data_service)

        logger.info("=" * 60)
        logger.info("📊 最终数据状态验证")
        logger.info("=" * 60)

        # 检查内存数据
        logger.info(f"✅ 账户余额 (account_balance): ${trading_engine.account_balance:.2f}")
        logger.info(f"✅ 可用余额 (available_balance): ${trading_engine.available_balance:.2f}")
        logger.info(f"✅ 总盈亏 (total_pnl): ${trading_engine.total_pnl:.2f}")
        logger.info(f"✅ 交易历史记录数: {len(trading_engine.trading_history)}")
        logger.info(f"✅ 资金变动记录数: {len(trading_engine.fund_transactions)}")
        logger.info(f"✅ 当前仓位数: {len(trading_engine.positions)}")

        # 检查数据库
        db_path = './intelligent_trading_system.db'
        if os.path.exists(db_path):
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT key, value FROM system_state WHERE key LIKE '%balance%' OR key LIKE '%pnl%'")
            rows = cursor.fetchall()
            logger.info("✅ 数据库system_state表:")
            for key, value in rows:
                logger.info(f"  {key}: {value}")
            conn.close()
        else:
            logger.info("⚠️ 数据库文件不存在")

        logger.info("=" * 60)

        # 检查三处余额预期值
        expected_balance = 1000.0
        if trading_engine.account_balance == expected_balance:
            logger.info(f"✅ 账户余额正确: ${expected_balance:.2f}")
        else:
            logger.error(f"❌ 账户余额错误: 期望${expected_balance:.2f}, 实际${trading_engine.account_balance:.2f}")

        if len(trading_engine.trading_history) == 0:
            logger.info("✅ 交易历史已清空")
        else:
            logger.error(f"❌ 交易历史未清空: 仍有{len(trading_engine.trading_history)}条记录")

        if len(trading_engine.fund_transactions) == 0:
            logger.info("✅ 资金变动记录已清空")
        else:
            logger.error(f"❌ 资金变动记录未清空: 仍有{len(trading_engine.fund_transactions)}条记录")

        logger.info("=" * 60)
        logger.info("🎯 预期显示效果:")
        logger.info("  首页余额: $1,000.00")
        logger.info("  资金管理余额: $1,000.00")
        logger.info("  交易流水余额: $1,000.00 (最新记录)")
        logger.info("=" * 60)

        return True

    except Exception as e:
        logger.error(f"❌ 验证失败: {e}")
        return False

def main():
    """主函数"""
    logger.info("🚀 开始彻底数据清理")
    logger.info("目标: 解决三处余额不一致问题")
    logger.info("=" * 60)

    # 1. 重置数据库
    db_path = './intelligent_trading_system.db'
    if reset_database(db_path):
        logger.info("✅ 数据库重置成功")
    else:
        logger.error("❌ 数据库重置失败")

    # 2. 检查内存数据
    trading_engine = check_memory_data()

    # 3. 强制重置交易引擎
    if trading_engine and force_reset_trading_engine(trading_engine):
        logger.info("✅ 交易引擎重置成功")
    else:
        logger.error("❌ 交易引擎重置失败")

    # 4. 验证最终结果
    if verify_all_data():
        logger.info("🎉 数据清理完成！")
        logger.info("")
        logger.info("⚠️ 重要提醒:")
        logger.info("1. 请重启服务: python main.py")
        logger.info("2. 请清除浏览器缓存: Ctrl + F5")
        logger.info("3. 验证三处余额是否一致: $1,000.00")
    else:
        logger.error("⚠️ 数据清理可能未完全成功，请检查错误信息")

if __name__ == "__main__":
    main()
