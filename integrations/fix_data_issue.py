"""
数据不一致问题修复脚本
专门修复用户报告的数据问题：
开仓96笔, 平仓45笔, 当前45仓位
预期：96 - 45 = 51个仓位，但显示45个，缺少6个仓位
"""

import logging
import time
from typing import Dict, List, Optional, Any
from collections import defaultdict

logger = logging.getLogger(__name__)


class DataIssueFixer:
    """
    数据问题修复器
    专门处理数据不一致问题
    """

    def __init__(self, trading_engine=None, db_manager=None):
        self.trading_engine = trading_engine
        self.db_manager = db_manager
        self.fix_log = []

    def diagnose_current_issue(self) -> Dict[str, Any]:
        """
        诊断当前的数据问题

        Returns:
            诊断结果
        """
        logger.info("🔍 诊断当前数据问题...")

        if not self.trading_engine:
            return {
                'error': '交易引擎未初始化',
                'recommendation': '请先初始化交易引擎'
            }

        positions = self.trading_engine.positions
        trading_history = self.trading_engine.trading_history

        # 统计交易数据
        open_trades = [t for t in trading_history if t.get('action') == 'open_position']
        close_trades = [t for t in trading_history if t.get('action') == 'close_position']

        # 分析数据
        expected_positions = len(open_trades) - len(close_trades)
        actual_positions = len(positions)
        difference = expected_positions - actual_positions

        # 找出问题交易对
        open_symbols = [t.get('symbol') for t in open_trades]
        close_symbols = [t.get('symbol') for t in close_trades]
        position_symbols = list(positions.keys())

        # 开仓未平仓的交易对
        opened_not_closed = []
        for symbol in set(open_symbols):
            open_count = open_symbols.count(symbol)
            close_count = close_symbols.count(symbol)
            if open_count > close_count:
                opened_not_closed.append({
                    'symbol': symbol,
                    'open_count': open_count,
                    'close_count': close_count,
                    'net_positions': open_count - close_count
                })

        # 诊断结果
        diagnosis = {
            'statistics': {
                'open_trades': len(open_trades),
                'close_trades': len(close_trades),
                'expected_positions': expected_positions,
                'actual_positions': actual_positions,
                'difference': difference,
                'position_symbols': len(position_symbols)
            },
            'analysis': {
                'is_consistent': expected_positions == actual_positions,
                'missing_positions': max(0, difference),
                'extra_positions': max(0, -difference),
                'opened_not_closed': opened_not_closed
            },
            'issues': [],
            'recommendations': []
        }

        # 分析问题类型
        if difference > 0:
            diagnosis['issues'].append({
                'type': 'MISSING_POSITIONS',
                'description': f'缺少 {difference} 个仓位',
                'severity': 'CRITICAL',
                'details': '开仓记录存在但当前positions中没有对应记录'
            })
            diagnosis['recommendations'].append(
                '检查系统重启后是否丢失了仓位数据'
            )
            diagnosis['recommendations'].append(
                '检查数据库同步是否正常'
            )
        elif difference < 0:
            diagnosis['issues'].append({
                'type': 'EXTRA_POSITIONS',
                'description': f'多了 {-difference} 个仓位',
                'severity': 'WARNING',
                'details': '当前positions中有未记录的开仓或重复记录'
            })
            diagnosis['recommendations'].append(
                '检查是否有重复开仓或僵尸仓位'
            )

        # 分析具体问题
        position_symbols_set = set(position_symbols)
        for item in opened_not_closed:
            symbol = item['symbol']
            if symbol not in position_symbols_set:
                diagnosis['issues'].append({
                    'type': 'ORPHANED_POSITION',
                    'description': f'交易对 {symbol} 有 {item["net_positions"]} 个未同步的仓位',
                    'severity': 'HIGH',
                    'details': item
                })

        # 检查重复开仓
        symbol_counts = defaultdict(int)
        for trade in open_trades:
            symbol_counts[trade.get('symbol', '')] += 1

        duplicates = {symbol: count for symbol, count in symbol_counts.items() if count > 1}
        if duplicates:
            diagnosis['issues'].append({
                'type': 'DUPLICATE_OPENS',
                'description': f'发现 {len(duplicates)} 个交易对存在重复开仓',
                'severity': 'MEDIUM',
                'details': duplicates
            })
            diagnosis['recommendations'].append(
                '检查是否允许同一交易对多次开仓'
            )

        logger.info(f"诊断完成: 发现 {len(diagnosis['issues'])} 个问题")

        return diagnosis

    def fix_missing_positions(self) -> Dict[str, Any]:
        """
        修复缺失的仓位

        Returns:
            修复结果
        """
        logger.info("🔧 开始修复缺失的仓位...")

        if not self.trading_engine:
            return {'success': False, 'error': '交易引擎未初始化'}

        positions = self.trading_engine.positions
        trading_history = self.trading_engine.trading_history

        # 获取应该存在但实际缺失的仓位
        open_trades = [t for t in trading_history if t.get('action') == 'open_position']
        close_trades = [t for t in trading_history if t.get('action') == 'close_position']

        open_symbols = [t.get('symbol') for t in open_trades]
        close_symbols = [t.get('symbol') for t in close_trades]
        position_symbols = set(positions.keys())

        # 找到应该存在但缺失的仓位
        missing_symbols = []
        for symbol in set(open_symbols):
            open_count = open_symbols.count(symbol)
            close_count = close_symbols.count(symbol)
            net_positions = open_count - close_count

            if net_positions > 0:
                current_count = sum(1 for p in positions.values() if p.symbol == symbol)
                if current_count < net_positions:
                    missing_count = net_positions - current_count
                    missing_symbols.append({
                        'symbol': symbol,
                        'missing_count': missing_count,
                        'open_count': open_count,
                        'close_count': close_count,
                        'net_positions': net_positions
                    })

        if not missing_symbols:
            return {'success': True, 'message': '没有发现缺失的仓位'}

        # 尝试恢复缺失的仓位
        restored_count = 0
        restore_errors = []

        for item in missing_symbols:
            symbol = item['symbol']
            missing_count = item['missing_count']

            try:
                # 查找最近的开仓记录作为模板
                recent_open = None
                for trade in reversed(open_trades):
                    if trade.get('symbol') == symbol:
                        recent_open = trade
                        break

                if recent_open:
                    # 创建一个虚拟仓位（基于开仓记录）
                    from models import TradingPosition

                    # 计算当前价格（使用开仓价格作为近似）
                    current_price = recent_open.get('price', 0)

                    position = TradingPosition(
                        symbol=symbol,
                        side=recent_open.get('side', 'long'),
                        size=recent_open.get('size', 0),
                        entry_price=current_price,
                        current_price=current_price,
                        leverage=recent_open.get('leverage', 1),
                        unrealized_pnl=0.0,
                        entry_time=recent_open.get('timestamp', time.time()),
                        margin_used=recent_open.get('margin', 0),
                        status="open"
                    )

                    # 添加到positions
                    unique_key = f"{symbol}_{restored_count + 1}"
                    positions[unique_key] = position

                    restored_count += 1
                    self.fix_log.append({
                        'action': 'restore_position',
                        'symbol': symbol,
                        'key': unique_key,
                        'timestamp': time.time()
                    })

                    logger.info(f"恢复仓位: {symbol} (键: {unique_key})")

            except Exception as e:
                error_msg = f"恢复 {symbol} 仓位失败: {str(e)}"
                restore_errors.append(error_msg)
                logger.error(error_msg)

        # 同步到数据库
        sync_success = False
        if restored_count > 0 and self.trading_engine.db_manager:
            try:
                self.trading_engine.save_to_database()
                sync_success = True
                logger.info(f"成功同步 {restored_count} 个恢复的仓位到数据库")
            except Exception as e:
                logger.error(f"同步数据库失败: {e}")

        result = {
            'success': restored_count > 0 and len(restore_errors) == 0,
            'restored_count': restored_count,
            'missing_symbols': missing_symbols,
            'errors': restore_errors,
            'database_synced': sync_success
        }

        logger.info(f"修复完成: 恢复了 {restored_count} 个仓位")

        return result

    def fix_duplicate_positions(self) -> Dict[str, Any]:
        """
        修复重复仓位

        Returns:
            修复结果
        """
        logger.info("🔧 开始修复重复仓位...")

        if not self.trading_engine:
            return {'success': False, 'error': '交易引擎未初始化'}

        positions = self.trading_engine.positions

        # 查找重复的symbol
        symbol_counts = defaultdict(list)
        for key, position in positions.items():
            symbol_counts[position.symbol].append((key, position))

        duplicates = {symbol: items for symbol, items in symbol_counts.items() if len(items) > 1}

        if not duplicates:
            return {'success': True, 'message': '没有发现重复仓位'}

        # 合并重复仓位
        merged_count = 0
        remove_keys = []

        for symbol, items in duplicates.items():
            # 保留第一个，合并其余的
            main_key, main_position = items[0]

            for key, position in items[1:]:
                # 合并仓位大小
                main_position.size += position.size

                # 重新计算保证金
                main_position.margin_used += position.margin_used

                # 记录合并信息
                self.fix_log.append({
                    'action': 'merge_position',
                    'main_key': main_key,
                    'removed_key': key,
                    'symbol': symbol,
                    'timestamp': time.time()
                })

                remove_keys.append(key)
                merged_count += 1

        # 删除重复的仓位
        for key in remove_keys:
            del positions[key]

        # 同步到数据库
        sync_success = False
        if merged_count > 0 and self.trading_engine.db_manager:
            try:
                self.trading_engine.save_to_database()
                sync_success = True
            except Exception as e:
                logger.error(f"同步数据库失败: {e}")

        result = {
            'success': True,
            'merged_count': merged_count,
            'duplicates': {symbol: len(items) for symbol, items in duplicates.items()},
            'database_synced': sync_success
        }

        logger.info(f"修复完成: 合并了 {merged_count} 个重复仓位")

        return result

    def cleanup_orphaned_records(self) -> Dict[str, Any]:
        """
        清理孤立记录

        Returns:
            清理结果
        """
        logger.info("🧹 开始清理孤立记录...")

        if not self.trading_engine:
            return {'success': False, 'error': '交易引擎未初始化'}

        trading_history = self.trading_engine.trading_history

        # 查找孤立的开仓记录（没有对应平仓且没有当前仓位）
        positions_symbols = set(self.trading_engine.positions.keys())
        open_symbols = [t.get('symbol') for t in trading_history if t.get('action') == 'open_position']
        close_symbols = [t.get('symbol') for t in trading_history if t.get('action') == 'close_position']

        orphaned_opens = []
        for symbol in set(open_symbols):
            if symbol not in close_symbols and symbol not in positions_symbols:
                orphaned_opens.append(symbol)

        # 查找孤立的平仓记录（没有对应开仓）
        orphaned_closes = []
        for symbol in set(close_symbols):
            if symbol not in open_symbols:
                orphaned_closes.append(symbol)

        # 清理孤立记录（可选，不建议直接删除）
        # 这里只是标记，不实际删除
        result = {
            'success': True,
            'orphaned_opens': orphaned_opens,
            'orphaned_closes': orphaned_closes,
            'message': '发现孤立记录，建议手动检查'
        }

        logger.info(f"清理完成: 发现 {len(orphaned_opens)} 个孤立开仓, {len(orphaned_closes)} 个孤立平仓")

        return result

    def comprehensive_fix(self) -> Dict[str, Any]:
        """
        综合修复所有数据问题

        Returns:
            修复结果汇总
        """
        logger.info("🚀 开始综合修复数据问题...")

        fix_results = {}
        total_fixed = 0
        all_errors = []

        # 1. 修复缺失仓位
        logger.info("步骤 1: 修复缺失仓位")
        fix_results['missing_positions'] = self.fix_missing_positions()
        if fix_results['missing_positions'].get('success'):
            total_fixed += fix_results['missing_positions'].get('restored_count', 0)
        all_errors.extend(fix_results['missing_positions'].get('errors', []))

        # 2. 修复重复仓位
        logger.info("步骤 2: 修复重复仓位")
        fix_results['duplicate_positions'] = self.fix_duplicate_positions()
        if fix_results['duplicate_positions'].get('success'):
            total_fixed += fix_results['duplicate_positions'].get('merged_count', 0)

        # 3. 清理孤立记录
        logger.info("步骤 3: 清理孤立记录")
        fix_results['orphaned_records'] = self.cleanup_orphaned_records()

        # 4. 重新验证
        logger.info("步骤 4: 重新验证数据")
        final_diagnosis = self.diagnose_current_issue()

        # 生成修复报告
        report = {
            'success': final_diagnosis['analysis']['is_consistent'],
            'total_fixed': total_fixed,
            'fix_results': fix_results,
            'final_diagnosis': final_diagnosis,
            'errors': all_errors,
            'fix_log': self.fix_log,
            'timestamp': time.time()
        }

        logger.info(f"综合修复完成: {'✅ 成功' if report['success'] else '❌ 仍有问题'}")

        return report

    def generate_fix_report(self, diagnosis: Dict, fix_result: Dict = None) -> str:
        """
        生成修复报告

        Returns:
            格式化的报告字符串
        """
        report = []
        report.append("="*80)
        report.append("数据问题修复报告")
        report.append("="*80)
        report.append(f"修复时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")

        # 诊断结果
        report.append("🔍 诊断结果:")
        stats = diagnosis.get('statistics', {})
        report.append(f"  开仓记录: {stats.get('open_trades', 0)} 笔")
        report.append(f"  平仓记录: {stats.get('close_trades', 0)} 笔")
        report.append(f"  预期仓位: {stats.get('expected_positions', 0)} 个")
        report.append(f"  实际仓位: {stats.get('actual_positions', 0)} 个")
        report.append(f"  差异: {stats.get('difference', 0)} 个")
        report.append("")

        # 问题列表
        issues = diagnosis.get('issues', [])
        if issues:
            report.append("⚠️ 发现的问题:")
            for i, issue in enumerate(issues, 1):
                severity_icon = {
                    'CRITICAL': '🔴',
                    'HIGH': '🟠',
                    'MEDIUM': '🟡',
                    'LOW': '🔵'
                }.get(issue.get('severity', 'UNKNOWN'), '❓')

                report.append(f"  {i}. {severity_icon} {issue['description']}")
            report.append("")

        # 修复结果
        if fix_result:
            report.append("🔧 修复结果:")
            if fix_result.get('success'):
                report.append("  ✅ 数据已修复")
                report.append(f"  修复项: {fix_result.get('total_fixed', 0)} 个")
            else:
                report.append("  ❌ 修复失败")
                if fix_result.get('errors'):
                    report.append("  错误:")
                    for error in fix_result['errors']:
                        report.append(f"    - {error}")
            report.append("")

        # 建议
        recommendations = diagnosis.get('recommendations', [])
        if recommendations:
            report.append("💡 建议:")
            for i, rec in enumerate(recommendations, 1):
                report.append(f"  {i}. {rec}")
            report.append("")

        # 最终状态
        final_diagnosis = fix_result.get('final_diagnosis') if fix_result else diagnosis
        if final_diagnosis.get('analysis', {}).get('is_consistent', False):
            report.append("✅ 状态: 数据一致")
        else:
            report.append("❌ 状态: 仍需修复")
            if final_diagnosis.get('analysis', {}).get('missing_positions', 0) > 0:
                report.append(f"   仍缺少 {final_diagnosis['analysis']['missing_positions']} 个仓位")

        report.append("")
        report.append("="*80)

        return "\n".join(report)


def fix_current_data_issue(trading_engine=None, db_manager=None) -> Dict[str, Any]:
    """
    便捷函数：修复当前数据问题

    Args:
        trading_engine: 交易引擎实例
        db_manager: 数据库管理器实例

    Returns:
        修复结果
    """
    fixer = DataIssueFixer(trading_engine, db_manager)

    # 诊断问题
    diagnosis = fixer.diagnose_current_issue()

    # 如果没有问题，返回成功
    if not diagnosis.get('issues'):
        return {
            'success': True,
            'message': '数据一致，无需修复',
            'diagnosis': diagnosis
        }

    # 执行综合修复
    fix_result = fixer.comprehensive_fix()

    # 生成报告
    report = fixer.generate_fix_report(diagnosis, fix_result)

    # 输出报告
    print(report)

    return {
        'success': fix_result.get('success', False),
        'diagnosis': diagnosis,
        'fix_result': fix_result,
        'report': report
    }


if __name__ == "__main__":
    # 测试修复工具
    print("数据问题修复工具测试")

    # 这里可以添加测试逻辑
    print("工具已加载，可以使用 fix_current_data_issue() 函数")
