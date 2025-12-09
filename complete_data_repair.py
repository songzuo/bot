#!/usr/bin/env python3
"""
完整数据修复系统
彻底解决余额不一致、数据混乱问题
"""

import sqlite3
import time
import logging
from typing import Dict, List, Any

logger = logging.getLogger(__name__)


class CompleteDataRepair:
    """完整数据修复系统"""

    def __init__(self, db_path='intelligent_trading_system.db'):
        self.db_path = db_path
        self.conn = None

    def connect(self) -> bool:
        """连接数据库"""
        try:
            self.conn = sqlite3.connect(self.db_path)
            self.conn.row_factory = sqlite3.Row
            logger.info("✅ 数据库连接成功")
            return True
        except Exception as e:
            logger.error(f"❌ 数据库连接失败: {e}")
            return False

    def analyze_current_issues(self) -> Dict[str, Any]:
        """分析当前数据问题"""
        print("\n" + "=" * 80)
        print("📊 数据问题分析")
        print("=" * 80)

        cursor = self.conn.cursor()
        issues = {}

        # 1. 检查资金变动记录
        print("\n[1] 资金变动记录检查:")
        cursor.execute("SELECT COUNT(*) FROM fund_transactions")
        fund_count = cursor.fetchone()[0]
        print(f"   资金变动记录: {fund_count} 条")

        cursor.execute("SELECT SUM(amount) FROM fund_transactions WHERE type = 'deposit'")
        total_deposits = cursor.fetchone()[0] or 0
        print(f"   总入金: ${total_deposits:,.2f}")

        cursor.execute("SELECT SUM(amount) FROM fund_transactions WHERE type = 'withdraw'")
        total_withdraws = cursor.fetchone()[0] or 0
        print(f"   总出金: ${total_withdraws:,.2f}")

        issues['fund_transactions'] = {
            'count': fund_count,
            'deposits': total_deposits,
            'withdraws': total_withdraws,
            'net': total_deposits - total_withdraws
        }

        # 2. 检查交易记录
        print("\n[2] 交易记录检查:")
        cursor.execute("SELECT COUNT(*), SUM(CASE WHEN status = 'open' THEN 1 ELSE 0 END), SUM(CASE WHEN status = 'closed' THEN 1 ELSE 0 END) FROM trades")
        stats = cursor.fetchone()
        print(f"   总交易记录: {stats[0]} 条")
        print(f"   开放交易: {stats[1]} 条")
        print(f"   已平仓: {stats[2]} 条")

        # 3. 检查盈亏数据
        print("\n[3] 盈亏数据检查:")
        cursor.execute("SELECT SUM(realized_pnl) FROM trades WHERE status = 'closed'")
        realized_pnl = cursor.fetchone()[0] or 0
        print(f"   已实现盈亏: ${realized_pnl:,.2f}")

        cursor.execute("SELECT SUM(unrealized_pnl) FROM trades WHERE status = 'open'")
        unrealized_pnl = cursor.fetchone()[0] or 0
        print(f"   未实现盈亏: ${unrealized_pnl:,.2f}")

        # 检查异常盈亏
        cursor.execute("SELECT COUNT(*) FROM trades WHERE ABS(realized_pnl) > 1000000")
        abnormal_pnl_count = cursor.fetchone()[0]
        if abnormal_pnl_count > 0:
            print(f"   ⚠️ 异常盈亏记录: {abnormal_pnl_count} 条 (超过100万)")

        issues['trades'] = {
            'total': stats[0],
            'open': stats[1],
            'closed': stats[2],
            'realized_pnl': realized_pnl,
            'unrealized_pnl': unrealized_pnl,
            'abnormal_pnl': abnormal_pnl_count
        }

        # 4. 检查系统状态
        print("\n[4] 系统状态检查:")
        cursor.execute("SELECT key, value FROM system_state")
        system_state = {row['key']: float(row['value']) for row in cursor.fetchall()}

        for key, value in system_state.items():
            print(f"   {key}: ${value:,.2f}")

        issues['system_state'] = system_state

        # 5. 计算正确余额
        print("\n[5] 正确余额计算:")
        correct_balance = total_deposits - total_withdraws + realized_pnl
        print(f"   正确余额 = 入金({total_deposits:,.2f}) - 出金({total_withdraws:,.2f}) + 已实现盈亏({realized_pnl:,.2f})")
        print(f"   正确余额: ${correct_balance:,.2f}")

        issues['correct_balance'] = correct_balance

        return issues

    def repair_abnormal_trades(self) -> bool:
        """修复异常交易记录"""
        print("\n" + "=" * 80)
        print("🔧 修复异常交易记录")
        print("=" * 80)

        cursor = self.conn.cursor()

        # 1. 查找异常盈亏记录（超过100万）
        cursor.execute("""
            SELECT id, symbol, realized_pnl, status FROM trades
            WHERE ABS(realized_pnl) > 1000000
        """)
        abnormal_trades = cursor.fetchall()

        if abnormal_trades:
            print(f"\n发现 {len(abnormal_trades)} 条异常盈亏记录:")

            for trade in abnormal_trades:
                print(f"   ID:{trade['id']} {trade['symbol']} PnL:${trade['realized_pnl']:,.2f} Status:{trade['status']}")

            # 2. 修复异常记录
            print("\n正在修复异常记录...")
            cursor.execute("""
                UPDATE trades SET realized_pnl = 0.0
                WHERE ABS(realized_pnl) > 1000000
            """)
            repaired_count = cursor.rowcount
            print(f"   已修复 {repaired_count} 条异常记录")

            self.conn.commit()
            return True
        else:
            print("   ✅ 未发现异常记录")
            return False

    def repair_system_balance(self, correct_balance: float) -> bool:
        """修复系统余额"""
        print("\n" + "=" * 80)
        print("🔧 修复系统余额")
        print("=" * 80)

        cursor = self.conn.cursor()

        # 更新系统状态表
        cursor.execute("""
            INSERT OR REPLACE INTO system_state (key, value, updated_at)
            VALUES ('account_balance', ?, ?)
        """, (str(correct_balance), time.time()))

        # 计算正确的可用余额
        cursor.execute("SELECT SUM(margin_used) FROM trades WHERE status = 'open'")
        total_margin = cursor.fetchone()[0] or 0
        available_balance = correct_balance - total_margin

        cursor.execute("""
            INSERT OR REPLACE INTO system_state (key, value, updated_at)
            VALUES ('available_balance', ?, ?)
        """, (str(available_balance), time.time()))

        cursor.execute("""
            INSERT OR REPLACE INTO system_state (key, value, updated_at)
            VALUES ('total_margin', ?, ?)
        """, (str(total_margin), time.time()))

        self.conn.commit()

        print(f"   账户余额: ${correct_balance:,.2f}")
        print(f"   总保证金: ${total_margin:,.2f}")
        print(f"   可用余额: ${available_balance:,.2f}")

        return True

    def create_fund_change_log(self) -> bool:
        """创建资金变动日志"""
        print("\n" + "=" * 80)
        print("📝 创建资金变动日志")
        print("=" * 80)

        cursor = self.conn.cursor()

        # 创建资金变动日志表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fund_change_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                change_type TEXT NOT NULL,
                amount REAL NOT NULL,
                balance_before REAL NOT NULL,
                balance_after REAL NOT NULL,
                timestamp REAL NOT NULL,
                source TEXT NOT NULL,
                description TEXT
            )
        """)

        # 获取当前余额
        cursor.execute("SELECT value FROM system_state WHERE key = 'account_balance'")
        row = cursor.fetchone()
        if not row:
            print("   ⚠️ 无法获取当前余额，跳过日志创建")
            return False

        current_balance = float(row['value'])

        # 记录当前状态
        cursor.execute("""
            INSERT INTO fund_change_log
            (change_type, amount, balance_before, balance_after, timestamp, source, description)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            'SYSTEM_REPAIR',
            0.0,
            0.0,
            current_balance,
            time.time(),
            'SYSTEM',
            '系统数据修复后的余额记录'
        ))

        self.conn.commit()
        print(f"   ✅ 已创建资金变动日志")
        print(f"   当前余额: ${current_balance:,.2f}")

        return True

    def verify_repair(self) -> bool:
        """验证修复结果"""
        print("\n" + "=" * 80)
        print("✅ 验证修复结果")
        print("=" * 80)

        cursor = self.conn.cursor()

        # 检查系统状态
        cursor.execute("SELECT key, value FROM system_state")
        system_state = {row['key']: float(row['value']) for row in cursor.fetchall()}

        print("\n修复后的系统状态:")
        for key, value in system_state.items():
            print(f"   {key}: ${value:,.2f}")

        # 检查交易记录
        cursor.execute("SELECT SUM(realized_pnl) FROM trades WHERE status = 'closed'")
        realized_pnl = cursor.fetchone()[0] or 0

        cursor.execute("SELECT COUNT(*) FROM trades WHERE ABS(realized_pnl) > 1000000")
        abnormal_count = cursor.fetchone()[0]

        print(f"\n交易记录检查:")
        print(f"   已实现盈亏: ${realized_pnl:,.2f}")
        print(f"   异常记录数: {abnormal_count} 条")

        if abnormal_count == 0:
            print("   ✅ 所有异常记录已修复")
            return True
        else:
            print("   ❌ 仍存在异常记录")
            return False

    def execute_complete_repair(self) -> bool:
        """执行完整修复"""
        print("\n" + "=" * 80)
        print("🚀 开始完整数据修复")
        print("=" * 80)

        try:
            if not self.connect():
                return False

            # 步骤1: 分析当前问题
            issues = self.analyze_current_issues()

            # 步骤2: 修复异常交易记录
            self.repair_abnormal_trades()

            # 步骤3: 修复系统余额
            self.repair_system_balance(issues['correct_balance'])

            # 步骤4: 创建资金变动日志
            self.create_fund_change_log()

            # 步骤5: 验证修复结果
            if self.verify_repair():
                print("\n" + "=" * 80)
                print("🎉 数据修复完成！")
                print("=" * 80)
                return True
            else:
                print("\n❌ 修复验证失败")
                return False

        except Exception as e:
            print(f"\n❌ 修复过程中出错: {e}")
            import traceback
            traceback.print_exc()
            return False

        finally:
            if self.conn:
                self.conn.close()

    def close(self):
        """关闭连接"""
        if self.conn:
            self.conn.close()


def main():
    """主函数"""
    repair = CompleteDataRepair()
    success = repair.execute_complete_repair()

    if success:
        print("\n💡 建议下一步:")
        print("1. 重启交易系统")
        print("2. 检查前端余额显示")
        print("3. 运行统一数据管理器测试")
    else:
        print("\n❌ 修复失败，请检查错误信息")

    return success


if __name__ == "__main__":
    try:
        success = main()
        exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ 程序执行失败: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
