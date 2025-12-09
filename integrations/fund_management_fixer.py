#!/usr/bin/env python3
"""
资金管理修复工具
修复资金管理、出金逻辑、余额计算等问题
"""

import sys
import time
import logging
from typing import Dict, List, Any, Tuple

logger = logging.getLogger(__name__)


class FundManagementFixer:
    """
    资金管理修复器
    修复资金管理相关的所有问题
    """

    def __init__(self, trading_engine=None, db_manager=None):
        self.trading_engine = trading_engine
        self.db_manager = db_manager
        self.fix_log = []

    def diagnose_fund_issues(self) -> Dict[str, Any]:
        """诊断资金管理问题"""
        print("\n" + "=" * 80)
        print("诊断资金管理问题...")
        print("=" * 80)

        if not self.trading_engine:
            return {'error': '交易引擎未初始化'}

        engine = self.trading_engine

        # 1. 检查余额计算
        print("\n[1] 检查余额计算...")
        diagnosis = self._check_balance_calculation(engine)

        # 2. 检查出金逻辑
        print("\n[2] 检查出金逻辑...")
        diagnosis.update(self._check_withdraw_logic(engine))

        # 3. 检查资金记录
        print("\n[3] 检查资金记录...")
        diagnosis.update(self._check_fund_records(engine))

        # 4. 检查保证金计算
        print("\n[4] 检查保证金计算...")
        diagnosis.update(self._check_margin_calculation(engine))

        # 5. 检查数据持久化
        print("\n[5] 检查数据持久化...")
        diagnosis.update(self._check_persistence(engine))

        return diagnosis

    def _check_balance_calculation(self, engine) -> Dict[str, Any]:
        """检查余额计算逻辑"""
        # 手动计算
        total_unrealized_pnl = sum(pos.unrealized_pnl for pos in engine.positions.values())
        margin_used = sum(pos.margin_used for pos in engine.positions.values())

        # 正确的余额计算
        # 账户总价值 = 账户余额 + 未实现盈亏
        total_value = engine.account_balance + total_unrealized_pnl

        # 可用余额 = 账户总价值 - 已用保证金
        # 或者简化为：账户余额 - 已用保证金
        correct_available = engine.account_balance - margin_used

        print(f"\n  当前余额状态:")
        print(f"    账户余额: ${engine.account_balance:,.2f}")
        print(f"    未实现盈亏: ${total_unrealized_pnl:,.2f}")
        print(f"    已用保证金: ${margin_used:,.2f}")
        print(f"    总资产价值: ${total_value:,.2f}")
        print(f"    实际可用余额: ${engine.available_balance:,.2f}")
        print(f"    计算可用余额: ${correct_available:,.2f}")

        # 检查是否正确
        balance_correct = abs(engine.available_balance - correct_available) < 0.01

        if not balance_correct:
            print(f"\n  ❌ 发现问题: 可用余额计算错误!")
            print(f"     差异: ${engine.available_balance - correct_available:,.2f}")

        issues = []
        if not balance_correct:
            issues.append({
                'type': 'AVAILABLE_BALANCE_ERROR',
                'description': f'可用余额计算错误，差异: ${engine.available_balance - correct_available:,.2f}',
                'severity': 'CRITICAL'
            })

        return {
            'balance_check': {
                'is_correct': balance_correct,
                'account_balance': engine.account_balance,
                'available_balance': engine.available_balance,
                'calculated_available': correct_available,
                'total_unrealized_pnl': total_unrealized_pnl,
                'margin_used': margin_used,
                'total_value': total_value,
                'difference': engine.available_balance - correct_available
            },
            'issues': issues
        }

    def _check_withdraw_logic(self, engine) -> Dict[str, Any]:
        """检查出金逻辑"""
        # 查看 withdraw_funds 方法
        print("\n  出金逻辑检查:")

        # 检查当前余额状态
        margin_used = sum(pos.margin_used for pos in engine.positions.values())
        available_for_withdraw = engine.account_balance - margin_used

        print(f"    账户余额: ${engine.account_balance:,.2f}")
        print(f"    已用保证金: ${margin_used:,.2f}")
        print(f"    可用于出金的余额: ${available_for_withdraw:,.2f}")
        print(f"    当前可用余额显示: ${engine.available_balance:,.2f}")

        # 检查是否有余额计算错误
        if abs(engine.available_balance - available_for_withdraw) > 0.01:
            print(f"\n  ❌ 发现问题: 出金时可用的余额计算错误!")
            print(f"     实际可用: ${available_for_withdraw:,.2f}")
            print(f"     显示可用: ${engine.available_balance:,.2f}")

            issues = [{
                'type': 'WITHDRAW_BALANCE_ERROR',
                'description': '出金时可用余额计算错误',
                'severity': 'CRITICAL',
                'actual_available': available_for_withdraw,
                'displayed_available': engine.available_balance
            }]

            return {'withdraw_check': {'issues': issues}}

        return {'withdraw_check': {'is_correct': True, 'available_for_withdraw': available_for_withdraw}}

    def _check_fund_records(self, engine) -> Dict[str, Any]:
        """检查资金记录"""
        fund_txns = engine.fund_transactions

        print(f"\n  资金记录统计:")
        print(f"    总记录数: {len(fund_txns)}")

        # 统计
        total_deposits = sum(t.amount for t in fund_txns if t.type == 'deposit')
        total_withdraws = sum(t.amount for t in fund_txns if t.type == 'withdraw')

        print(f"    总入金: ${total_deposits:,.2f}")
        print(f"    总出金: ${total_withdraws:,.2f}")
        print(f"    净流入: ${total_deposits - total_withdraws:,.2f}")

        # 计算预期余额
        expected_balance = 100000 + total_deposits - total_withdraws
        actual_balance = engine.account_balance

        print(f"\n  余额验证:")
        print(f"    预期余额 (初始+入金-出金): ${expected_balance:,.2f}")
        print(f"    实际余额: ${actual_balance:,.2f}")

        balance_match = abs(expected_balance - actual_balance) < 0.01

        if not balance_match:
            print(f"\n  ❌ 发现问题: 余额与资金记录不匹配!")
            print(f"     差异: ${actual_balance - expected_balance:,.2f}")

            issues = [{
                'type': 'FUND_BALANCE_MISMATCH',
                'description': f'余额与资金记录不匹配，差异: ${actual_balance - expected_balance:,.2f}',
                'severity': 'CRITICAL',
                'expected': expected_balance,
                'actual': actual_balance
            }]

            return {
                'fund_records_check': {
                    'is_correct': False,
                    'expected_balance': expected_balance,
                    'actual_balance': actual_balance,
                    'difference': actual_balance - expected_balance,
                    'total_deposits': total_deposits,
                    'total_withdraws': total_withdraws
                },
                'issues': issues
            }

        return {
            'fund_records_check': {
                'is_correct': True,
                'expected_balance': expected_balance,
                'actual_balance': actual_balance,
                'total_deposits': total_deposits,
                'total_withdraws': total_withdraws
            }
        }

    def _check_margin_calculation(self, engine) -> Dict[str, Any]:
        """检查保证金计算"""
        print(f"\n  仓位保证金明细:")
        total_margin = 0

        for symbol, position in engine.positions.items():
            print(f"    {symbol}:")
            print(f"      仓位大小: {position.size}")
            print(f"      开仓价格: ${position.entry_price:,.4f}")
            print(f"      保证金: ${position.margin_used:,.2f}")
            total_margin += position.margin_used

        print(f"\n  保证金汇总: ${total_margin:,.2f}")

        return {
            'margin_check': {
                'total_margin': total_margin,
                'positions_count': len(engine.positions)
            }
        }

    def _check_persistence(self, engine) -> Dict[str, Any]:
        """检查数据持久化"""
        print(f"\n  持久化状态:")
        print(f"    交易引擎状态已保存: {'是' if engine.db_manager else '否'}")
        print(f"    数据库连接: {'是' if engine.db_manager else '否'}")

        if engine.db_manager:
            last_save = getattr(engine.db_manager, 'last_save_time', None)
            if last_save:
                time_since = (time.time() - last_save) / 60
                print(f"    上次保存: {time_since:.1f} 分钟前")
            else:
                print(f"    上次保存: 未知")

        return {
            'persistence_check': {
                'has_db_manager': engine.db_manager is not None
            }
        }

    def fix_fund_management_issues(self, diagnosis: Dict[str, Any]) -> Dict[str, Any]:
        """修复资金管理问题"""
        print("\n" + "=" * 80)
        print("修复资金管理问题...")
        print("=" * 80)

        if not self.trading_engine:
            return {'error': '交易引擎未初始化'}

        engine = self.trading_engine
        fix_results = {}
        all_issues = diagnosis.get('issues', [])

        # 1. 修复可用余额计算
        print("\n[1] 修复可用余额计算...")
        fix_results['balance_fix'] = self._fix_available_balance(engine)

        # 2. 修复余额匹配问题
        if 'fund_records_check' in diagnosis and not diagnosis['fund_records_check'].get('is_correct', True):
            print("\n[2] 修复余额匹配问题...")
            fix_results['balance_match_fix'] = self._fix_balance_match(engine)

        # 3. 确保数据同步
        print("\n[3] 同步数据到数据库...")
        if engine.db_manager:
            try:
                engine.save_to_database()
                print("  [OK] 数据已同步到数据库")
                fix_results['sync'] = {'success': True}
            except Exception as e:
                print(f"  [ERROR] 同步失败: {e}")
                fix_results['sync'] = {'success': False, 'error': str(e)}
        else:
            print("  [SKIP] 无数据库连接")
            fix_results['sync'] = {'skipped': True}

        # 4. 验证修复结果
        print("\n[4] 验证修复结果...")
        verification = self._verify_fixes(engine)

        return {
            'fix_results': fix_results,
            'verification': verification,
            'success': verification.get('is_healthy', False)
        }

    def _fix_available_balance(self, engine) -> Dict[str, Any]:
        """修复可用余额计算"""
        # 重新计算保证金
        margin_used = sum(pos.margin_used for pos in engine.positions.values())

        # 正确的可用余额 = 账户余额 - 已用保证金
        correct_available = engine.account_balance - margin_used

        # 记录修复前的状态
        old_available = engine.available_balance

        # 应用修复
        engine.available_balance = correct_available

        # 记录修复日志
        self.fix_log.append({
            'action': 'fix_available_balance',
            'old_value': old_available,
            'new_value': correct_available,
            'margin_used': margin_used,
            'timestamp': time.time()
        })

        print(f"  可用余额已修复:")
        print(f"    修复前: ${old_available:,.2f}")
        print(f"    修复后: ${correct_available:,.2f}")
        print(f"    差异: ${correct_available - old_available:,.2f}")

        return {
            'success': True,
            'old_value': old_available,
            'new_value': correct_available,
            'corrected_amount': correct_available - old_available
        }

    def _fix_balance_match(self, engine) -> Dict[str, Any]:
        """修复余额匹配问题"""
        # 这里需要根据具体情况来决定如何修复
        # 通常需要重新计算余额或调整资金记录

        print("  余额匹配问题需要手动检查:")
        print("    - 检查资金记录是否完整")
        print("    - 检查是否有重复或错误的记录")
        print("    - 考虑重新计算余额")

        return {
            'success': False,
            'message': '需要手动检查和修复余额匹配问题'
        }

    def _verify_fixes(self, engine) -> Dict[str, Any]:
        """验证修复结果"""
        print("\n验证修复结果...")

        # 重新计算各项指标
        total_unrealized_pnl = sum(pos.unrealized_pnl for pos in engine.positions.values())
        margin_used = sum(pos.margin_used for pos in engine.positions.values())
        calculated_available = engine.account_balance - margin_used

        is_healthy = abs(engine.available_balance - calculated_available) < 0.01

        print(f"\n  修复后状态:")
        print(f"    账户余额: ${engine.account_balance:,.2f}")
        print(f"    可用余额: ${engine.available_balance:,.2f}")
        print(f"    计算可用: ${calculated_available:,.2f}")
        print(f"    匹配状态: {'[OK]' if is_healthy else '[ERROR]'}")

        return {
            'is_healthy': is_healthy,
            'account_balance': engine.account_balance,
            'available_balance': engine.available_balance,
            'calculated_available': calculated_available,
            'margin_used': margin_used
        }

    def test_withdraw(self, amount: float) -> Dict[str, Any]:
        """测试出金功能"""
        print("\n" + "=" * 80)
        print(f"测试出金功能 (金额: ${amount:,.2f})")
        print("=" * 80)

        if not self.trading_engine:
            return {'error': '交易引擎未初始化'}

        engine = self.trading_engine

        print(f"\n出金前状态:")
        print(f"    账户余额: ${engine.account_balance:,.2f}")
        print(f"    可用余额: ${engine.available_balance:,.2f}")
        print(f"    已用保证金: ${sum(pos.margin_used for pos in engine.positions.values()):,.2f}")

        # 执行出金
        success, message = engine.withdraw_funds(amount, note='Test withdrawal')

        print(f"\n出金结果:")
        print(f"    成功: {success}")
        print(f"    消息: {message}")

        if success:
            print(f"\n出金后状态:")
            print(f"    账户余额: ${engine.account_balance:,.2f}")
            print(f"    可用余额: ${engine.available_balance:,.2f}")

        return {
            'success': success,
            'message': message,
            'balance_before': engine.account_balance + amount,
            'balance_after': engine.account_balance
        }


def fix_current_fund_issues(trading_engine=None, db_manager=None) -> Dict[str, Any]:
    """便捷函数：修复当前资金管理问题"""
    fixer = FundManagementFixer(trading_engine, db_manager)

    # 诊断问题
    diagnosis = fixer.diagnose_fund_issues()

    # 执行修复
    fix_result = fixer.fix_fund_management_issues(diagnosis)

    return {
        'diagnosis': diagnosis,
        'fix_result': fix_result,
        'success': fix_result.get('success', False)
    }


if __name__ == "__main__":
    print("=" * 80)
    print("资金管理修复工具")
    print("=" * 80)

    # 这里可以添加测试逻辑
    print("\n工具已加载，可以使用 fix_current_fund_issues() 函数")
