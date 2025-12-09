#!/usr/bin/env python3
"""
全面数据分析工具
分析交易记录、资金记录、数据持久化等问题
"""

import sys
import time
import json
from typing import Dict, List, Any, Tuple
from collections import defaultdict, Counter
import logging

logger = logging.getLogger(__name__)


class ComprehensiveDataAnalyzer:
    """
    综合数据分析师
    分析所有类型的数据记录，找出矛盾和问题
    """

    def __init__(self, trading_engine=None, db_manager=None):
        self.trading_engine = trading_engine
        self.db_manager = db_manager
        self.analysis_results = {}
        self.issues = []
        self.recommendations = []

    def analyze_all_data(self) -> Dict[str, Any]:
        """执行全面的数据分析"""
        print("\n" + "=" * 80)
        print("开始全面数据分析...")
        print("=" * 80)

        # 1. 分析交易历史记录
        self._analyze_trading_history()

        # 2. 分析资金变动记录
        self._analyze_fund_transactions()

        # 3. 分析当前仓位状态
        self._analyze_positions()

        # 4. 分析余额计算逻辑
        self._analyze_balance_calculation()

        # 5. 分析数据持久化状态
        self._analyze_persistence_status()

        # 6. 分析数据一致性
        self._analyze_data_consistency()

        # 7. 生成综合报告
        return self._generate_comprehensive_report()

    def _analyze_trading_history(self):
        """分析交易历史记录"""
        print("\n[1] 分析交易历史记录...")

        if not self.trading_engine:
            print("  [SKIP] 交易引擎未初始化")
            return

        history = self.trading_engine.trading_history
        print(f"  总记录数: {len(history)}")

        # 统计操作类型
        action_counts = Counter()
        for record in history:
            action = record.get('action', 'UNKNOWN')
            action_counts[action] += 1

        print("\n  操作类型统计:")
        for action, count in action_counts.most_common():
            print(f"    {action}: {count} 笔")

        # 检查是否有异常操作
        unknown_actions = [a for a in action_counts.keys() if a not in
                          ['open_position', 'close_position', 'deposit', 'withdraw']]
        if unknown_actions:
            self.issues.append({
                'type': 'UNKNOWN_ACTIONS',
                'description': f'发现未知的操作类型: {unknown_actions}',
                'severity': 'WARNING',
                'count': len(unknown_actions)
            })

        self.analysis_results['trading_history'] = {
            'total_records': len(history),
            'action_counts': dict(action_counts),
            'known_actions': ['open_position', 'close_position', 'deposit', 'withdraw'],
            'unknown_actions': unknown_actions
        }

    def _analyze_fund_transactions(self):
        """分析资金变动记录"""
        print("\n[2] 分析资金变动记录...")

        if not self.trading_engine:
            print("  [SKIP] 交易引擎未初始化")
            return

        fund_txns = self.trading_engine.fund_transactions
        print(f"  总记录数: {len(fund_txns)}")

        # 统计资金变动类型
        type_counts = Counter()
        total_deposits = 0
        total_withdraws = 0

        for txn in fund_txns:
            type_counts[txn.type] += 1
            if txn.type == 'deposit':
                total_deposits += txn.amount
            elif txn.type == 'withdraw':
                total_withdraws += txn.amount

        print("\n  资金变动统计:")
        for txn_type, count in type_counts.items():
            print(f"    {txn_type}: {count} 笔")

        print(f"\n  资金汇总:")
        print(f"    总入金: ${total_deposits:,.2f}")
        print(f"    总出金: ${total_withdraws:,.2f}")
        print(f"    净流入: ${total_deposits - total_withdraws:,.2f}")

        # 检查数据一致性
        expected_balance = 100000 + total_deposits - total_withdraws
        actual_balance = self.trading_engine.account_balance

        if abs(expected_balance - actual_balance) > 0.01:
            self.issues.append({
                'type': 'BALANCE_MISMATCH',
                'description': f'余额不匹配: 预期 ${expected_balance:,.2f}, 实际 ${actual_balance:,.2f}',
                'severity': 'CRITICAL',
                'difference': actual_balance - expected_balance
            })

        self.analysis_results['fund_transactions'] = {
            'total_records': len(fund_txns),
            'type_counts': dict(type_counts),
            'total_deposits': total_deposits,
            'total_withdraws': total_withdraws,
            'net_flow': total_deposits - total_withdraws,
            'expected_balance': expected_balance,
            'actual_balance': actual_balance
        }

    def _analyze_positions(self):
        """分析当前仓位状态"""
        print("\n[3] 分析当前仓位状态...")

        if not self.trading_engine:
            print("  [SKIP] 交易引擎未初始化")
            return

        positions = self.trading_engine.positions
        print(f"  当前仓位数量: {len(positions)}")

        # 分析仓位分布
        if positions:
            print("\n  仓位详情:")
            total_margin = 0
            total_unrealized_pnl = 0

            for symbol, position in positions.items():
                print(f"    {symbol}: {position.size} @ ${position.entry_price:.4f}")
                total_margin += position.margin_used
                total_unrealized_pnl += position.unrealized_pnl

            print(f"\n  汇总:")
            print(f"    总保证金: ${total_margin:,.2f}")
            print(f"    总未实现盈亏: ${total_unrealized_pnl:,.2f}")

        # 检查仓位数量一致性
        open_count = len([r for r in self.trading_engine.trading_history
                         if r.get('action') == 'open_position'])
        close_count = len([r for r in self.trading_engine.trading_history
                          if r.get('action') == 'close_position'])
        expected_positions = open_count - close_count
        actual_positions = len(positions)

        if expected_positions != actual_positions:
            self.issues.append({
                'type': 'POSITION_COUNT_MISMATCH',
                'description': f'仓位数量不匹配: 预期 {expected_positions}, 实际 {actual_positions}',
                'severity': 'CRITICAL',
                'difference': actual_positions - expected_positions
            })

        self.analysis_results['positions'] = {
            'current_count': len(positions),
            'expected_count': expected_positions,
            'open_count': open_count,
            'close_count': close_count,
            'total_margin': total_margin if positions else 0,
            'total_unrealized_pnl': total_unrealized_pnl if positions else 0
        }

    def _analyze_balance_calculation(self):
        """分析余额计算逻辑"""
        print("\n[4] 分析余额计算逻辑...")

        if not self.trading_engine:
            print("  [SKIP] 交易引擎未初始化")
            return

        engine = self.trading_engine

        # 手动计算各项余额
        total_unrealized_pnl = sum(pos.unrealized_pnl for pos in engine.positions.values())
        margin_used = sum(pos.margin_used for pos in engine.positions.values())

        # 账户总价值 = 账户余额 + 未实现盈亏
        total_value = engine.account_balance + total_unrealized_pnl

        # 可用余额 = 账户余额 - 已用保证金
        calculated_available = engine.account_balance - margin_used

        print(f"\n  余额计算详情:")
        print(f"    账户余额: ${engine.account_balance:,.2f}")
        print(f"    未实现盈亏: ${total_unrealized_pnl:,.2f}")
        print(f"    已用保证金: ${margin_used:,.2f}")
        print(f"    总资产价值: ${total_value:,.2f}")
        print(f"    计算可用余额: ${calculated_available:,.2f}")
        print(f"    实际可用余额: ${engine.available_balance:,.2f}")

        # 检查可用余额计算
        if abs(engine.available_balance - calculated_available) > 0.01:
            self.issues.append({
                'type': 'AVAILABLE_BALANCE_MISMATCH',
                'description': f'可用余额计算错误: 计算值 ${calculated_available:,.2f}, 实际 ${engine.available_balance:,.2f}',
                'severity': 'CRITICAL',
                'difference': engine.available_balance - calculated_available
            })

        self.analysis_results['balance'] = {
            'account_balance': engine.account_balance,
            'available_balance': engine.available_balance,
            'total_unrealized_pnl': total_unrealized_pnl,
            'margin_used': margin_used,
            'total_value': total_value,
            'calculated_available': calculated_available,
            'balance_mismatch': abs(engine.available_balance - calculated_available) > 0.01
        }

    def _analyze_persistence_status(self):
        """分析数据持久化状态"""
        print("\n[5] 分析数据持久化状态...")

        if not self.trading_engine:
            print("  [SKIP] 交易引擎未初始化")
            return

        engine = self.trading_engine

        print(f"\n  数据存储状态:")
        print(f"    交易历史: {len(engine.trading_history)} 条记录")
        print(f"    资金记录: {len(engine.fund_transactions)} 条记录")
        print(f"    当前仓位: {len(engine.positions)} 个仓位")
        print(f"    数据库连接: {'是' if engine.db_manager else '否'}")

        # 检查数据同步状态
        if engine.db_manager:
            last_save = getattr(engine.db_manager, 'last_save_time', None)
            if last_save:
                time_since_save = time.time() - last_save
                print(f"    上次同步: {time_since_save / 60:.1f} 分钟前")
            else:
                print(f"    上次同步: 未知")

        # 检查数据完整性
        missing_persistence = []
        if not engine.trading_history:
            missing_persistence.append('交易历史')
        if not engine.fund_transactions:
            missing_persistence.append('资金记录')
        if engine.db_manager is None:
            missing_persistence.append('数据库')

        if missing_persistence:
            self.issues.append({
                'type': 'MISSING_PERSISTENCE',
                'description': f'缺少持久化: {", ".join(missing_persistence)}',
                'severity': 'WARNING',
                'items': missing_persistence
            })

        self.analysis_results['persistence'] = {
            'trading_history_count': len(engine.trading_history),
            'fund_transactions_count': len(engine.fund_transactions),
            'positions_count': len(engine.positions),
            'has_database': engine.db_manager is not None,
            'missing_items': missing_persistence
        }

    def _analyze_data_consistency(self):
        """分析数据一致性"""
        print("\n[6] 分析数据一致性...")

        total_records = (
            self.analysis_results.get('trading_history', {}).get('total_records', 0) +
            self.analysis_results.get('fund_transactions', {}).get('total_records', 0)
        )

        print(f"  总记录数: {total_records}")

        # 计算一致性分数
        issue_counts = Counter([i['severity'] for i in self.issues])
        total_issues = len(self.issues)

        # 基础分数100分，每个CRITICAL扣20分，ERROR扣10分，WARNING扣5分
        score = 100
        score -= issue_counts.get('CRITICAL', 0) * 20
        score -= issue_counts.get('ERROR', 0) * 10
        score -= issue_counts.get('WARNING', 0) * 5
        score = max(0, score)

        print(f"\n  数据一致性分数: {score}/100")
        print(f"  问题统计:")
        print(f"    CRITICAL: {issue_counts.get('CRITICAL', 0)}")
        print(f"    ERROR: {issue_counts.get('ERROR', 0)}")
        print(f"    WARNING: {issue_counts.get('WARNING', 0)}")
        print(f"    总计: {total_issues}")

        # 生成建议
        self._generate_recommendations()

        self.analysis_results['consistency'] = {
            'total_records': total_records,
            'total_issues': total_issues,
            'issue_counts': dict(issue_counts),
            'consistency_score': score
        }

    def _generate_recommendations(self):
        """生成修复建议"""
        print("\n[7] 生成修复建议...")

        # 基于发现的问题生成建议
        for issue in self.issues:
            if issue['type'] == 'POSITION_COUNT_MISMATCH':
                self.recommendations.append(
                    "修复仓位数量不匹配问题，检查开仓/平仓逻辑"
                )
            elif issue['type'] == 'AVAILABLE_BALANCE_MISMATCH':
                self.recommendations.append(
                    "修复可用余额计算逻辑，确保余额计算正确"
                )
            elif issue['type'] == 'BALANCE_MISMATCH':
                self.recommendations.append(
                    "检查资金变动记录与余额的对应关系"
                )
            elif issue['type'] == 'UNKNOWN_ACTIONS':
                self.recommendations.append(
                    "检查未知的操作类型，确保所有操作都有明确定义"
                )
            elif issue['type'] == 'MISSING_PERSISTENCE':
                self.recommendations.append(
                    "启用数据持久化，确保所有数据都能保存到数据库"
                )

        print(f"  生成了 {len(self.recommendations)} 条建议")
        for i, rec in enumerate(self.recommendations, 1):
            print(f"    {i}. {rec}")

    def _generate_comprehensive_report(self) -> Dict[str, Any]:
        """生成综合分析报告"""
        report = {
            'timestamp': time.time(),
            'analysis_results': self.analysis_results,
            'issues': self.issues,
            'recommendations': self.recommendations,
            'summary': {
                'total_issues': len(self.issues),
                'critical_issues': len([i for i in self.issues if i['severity'] == 'CRITICAL']),
                'consistency_score': self.analysis_results.get('consistency', {}).get('consistency_score', 0),
                'recommendations_count': len(self.recommendations)
            }
        }

        return report


def analyze_current_data():
    """便捷函数：分析当前数据状态"""
    try:
        # 尝试导入交易引擎
        from trading_engine import IntelligentTradingEngine
        from database_manager import get_database_manager

        # 初始化交易引擎
        engine = IntelligentTradingEngine()
        db_manager = get_database_manager()
        engine.db_manager = db_manager

        # 从数据库加载数据
        db_manager.load_to_trading_engine(engine)

        # 执行分析
        analyzer = ComprehensiveDataAnalyzer(engine, db_manager)
        report = analyzer.analyze_all_data()

        return report

    except ImportError as e:
        print(f"导入错误: {e}")
        print("需要先初始化交易引擎")
        return None


if __name__ == "__main__":
    print("=" * 80)
    print("综合数据分析工具")
    print("=" * 80)

    report = analyze_current_data()

    if report:
        print("\n" + "=" * 80)
        print("分析完成!")
        print("=" * 80)
    else:
        print("分析失败")
