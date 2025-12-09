"""
数据一致性检查和修复工具
用于检查和修复交易系统中的数据不一致问题
"""

import logging
import time
from typing import Dict, List, Tuple, Optional, Any
from collections import defaultdict

logger = logging.getLogger(__name__)


class DataConsistencyChecker:
    """
    数据一致性检查器
    检查交易记录、仓位状态、数据库同步等问题
    """

    def __init__(self, trading_engine=None, db_manager=None):
        self.trading_engine = trading_engine
        self.db_manager = db_manager
        self.issues = []
        self.statistics = {}

    def check_all(self) -> Dict[str, Any]:
        """
        执行完整的数据一致性检查

        Returns:
            包含检查结果的字典
        """
        logger.info("🔍 开始数据一致性检查...")

        self.issues = []
        self.statistics = {}

        # 1. 检查内存数据一致性
        self._check_memory_consistency()

        # 2. 检查数据库一致性
        self._check_database_consistency()

        # 3. 检查交易历史完整性
        self._check_trading_history()

        # 4. 检查数据同步状态
        self._check_sync_status()

        # 5. 统计汇总
        self._generate_statistics()

        logger.info(f"✅ 数据一致性检查完成，发现 {len(self.issues)} 个问题")

        return {
            'statistics': self.statistics,
            'issues': self.issues,
            'timestamp': time.time()
        }

    def _check_memory_consistency(self):
        """检查内存数据一致性"""
        logger.debug("检查内存数据一致性...")

        if not self.trading_engine:
            self.issues.append({
                'type': 'NO_TRADING_ENGINE',
                'severity': 'ERROR',
                'description': '交易引擎未初始化，无法检查内存数据'
            })
            return

        positions = self.trading_engine.positions
        trading_history = self.trading_engine.trading_history

        # 统计开仓和平仓
        open_trades = [t for t in trading_history if t.get('action') == 'open_position']
        close_trades = [t for t in trading_history if t.get('action') == 'close_position']

        # 检查逻辑一致性
        expected_positions = len(open_trades) - len(close_trades)
        actual_positions = len(positions)

        if expected_positions != actual_positions:
            self.issues.append({
                'type': 'POSITION_COUNT_MISMATCH',
                'severity': 'CRITICAL',
                'description': f'仓位数量不一致: 预期 {expected_positions}, 实际 {actual_positions}',
                'details': {
                    'open_trades': len(open_trades),
                    'close_trades': len(close_trades),
                    'expected_positions': expected_positions,
                    'actual_positions': actual_positions,
                    'difference': actual_positions - expected_positions
                }
            })

        # 检查孤立的开仓记录
        open_symbols = set(t.get('symbol') for t in open_trades)
        close_symbols = set(t.get('symbol') for t in close_trades)
        position_symbols = set(positions.keys())

        # 开仓未平仓的交易对（应该等于当前positions）
        opened_not_closed = open_symbols - close_symbols

        # 当前positions中有但没有开仓记录的（可能是问题）
        positions_without_open = position_symbols - open_symbols

        # 有开仓记录但当前positions中没有的（可能是未同步或已删除）
        open_without_position = opened_not_closed - position_symbols

        if open_without_position:
            self.issues.append({
                'type': 'ORPHANED_OPEN_TRADES',
                'severity': 'WARNING',
                'description': f'发现 {len(open_without_position)} 个未同步的开仓记录',
                'details': {
                    'symbols': list(open_without_position),
                    'count': len(open_without_position)
                }
            })

        if positions_without_open:
            self.issues.append({
                'type': 'POSITIONS_WITHOUT_OPEN',
                'severity': 'ERROR',
                'description': f'发现 {len(positions_without_open)} 个没有开仓记录的仓位',
                'details': {
                    'symbols': list(positions_without_open),
                    'count': len(positions_without_open)
                }
            })

        # 检查重复开仓（同一交易对多次开仓）
        symbol_counts = defaultdict(int)
        for trade in open_trades:
            symbol_counts[trade.get('symbol', '')] += 1

        duplicate_opens = {symbol: count for symbol, count in symbol_counts.items() if count > 1}
        if duplicate_opens:
            self.issues.append({
                'type': 'DUPLICATE_OPENS',
                'severity': 'WARNING',
                'description': f'发现 {len(duplicate_opens)} 个交易对存在重复开仓',
                'details': duplicate_opens
            })

        self.statistics['memory'] = {
            'positions': len(positions),
            'open_trades': len(open_trades),
            'close_trades': len(close_trades),
            'opened_not_closed': len(opened_not_closed),
            'open_without_position': len(open_without_position),
            'positions_without_open': len(positions_without_open),
            'duplicate_opens': len(duplicate_opens)
        }

    def _check_database_consistency(self):
        """检查数据库一致性"""
        logger.debug("检查数据库一致性...")

        if not self.db_manager:
            self.issues.append({
                'type': 'NO_DATABASE',
                'severity': 'WARNING',
                'description': '数据库管理器不可用，跳过数据库检查'
            })
            return

        try:
            # 获取数据库中的交易统计
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # 统计数据库中的交易
                cursor.execute("""
                    SELECT status, COUNT(*) as count
                    FROM trades
                    GROUP BY status
                """)
                db_stats = {row[0]: row[1] for row in cursor.fetchall()}

                db_open = db_stats.get('open', 0)
                db_closed = db_stats.get('closed', 0)
                db_total = db_open + db_closed

                # 与内存数据对比
                if self.trading_engine:
                    memory_open = len([t for t in self.trading_engine.trading_history
                                     if t.get('action') == 'open_position'])
                    memory_closed = len([t for t in self.trading_engine.trading_history
                                        if t.get('action') == 'close_position'])
                    memory_positions = len(self.trading_engine.positions)

                    # 检查开仓记录同步
                    if abs(memory_open - db_open) > 0:
                        self.issues.append({
                            'type': 'OPEN_TRADES_SYNC_MISMATCH',
                            'severity': 'WARNING',
                            'description': f'开仓记录不同步: 内存 {memory_open}, 数据库 {db_open}',
                            'details': {
                                'memory': memory_open,
                                'database': db_open,
                                'difference': memory_open - db_open
                            }
                        })

                    # 检查平仓记录同步
                    if abs(memory_closed - db_closed) > 0:
                        self.issues.append({
                            'type': 'CLOSE_TRADES_SYNC_MISMATCH',
                            'severity': 'WARNING',
                            'description': f'平仓记录不同步: 内存 {memory_closed}, 数据库 {db_closed}',
                            'details': {
                                'memory': memory_closed,
                                'database': db_closed,
                                'difference': memory_closed - db_closed
                            }
                        })

                    # 检查当前仓位同步
                    if abs(memory_positions - db_open) > 0:
                        self.issues.append({
                            'type': 'POSITION_SYNC_MISMATCH',
                            'severity': 'ERROR',
                            'description': f'当前仓位不同步: 内存 {memory_positions}, 数据库开仓 {db_open}',
                            'details': {
                                'memory_positions': memory_positions,
                                'database_open': db_open,
                                'difference': memory_positions - db_open
                            }
                        })

                self.statistics['database'] = {
                    'total_trades': db_total,
                    'open_trades': db_open,
                    'closed_trades': db_closed
                }

        except Exception as e:
            self.issues.append({
                'type': 'DATABASE_CHECK_ERROR',
                'severity': 'ERROR',
                'description': f'数据库检查失败: {str(e)}',
                'details': {'error': str(e)}
            })

    def _check_trading_history(self):
        """检查交易历史完整性"""
        logger.debug("检查交易历史完整性...")

        if not self.trading_engine:
            return

        history = self.trading_engine.trading_history

        # 检查交易历史的顺序
        timestamp_issues = []
        for i in range(1, len(history)):
            if history[i].get('timestamp', 0) < history[i-1].get('timestamp', 0):
                timestamp_issues.append(i)

        if timestamp_issues:
            self.issues.append({
                'type': 'TIMESTAMP_ORDER_ISSUE',
                'severity': 'WARNING',
                'description': f'发现 {len(timestamp_issues)} 个时间戳顺序问题',
                'details': {'indices': timestamp_issues}
            })

        # 检查开仓和平仓的匹配
        open_symbols = []
        close_symbols = []

        for trade in history:
            if trade.get('action') == 'open_position':
                open_symbols.append(trade.get('symbol'))
            elif trade.get('action') == 'close_position':
                close_symbols.append(trade.get('symbol'))

        # 检查是否有平仓没有对应开仓
        unmatched_closes = []
        for symbol in close_symbols:
            if symbol not in open_symbols:
                unmatched_closes.append(symbol)

        if unmatched_closes:
            self.issues.append({
                'type': 'UNMATCHED_CLOSES',
                'severity': 'ERROR',
                'description': f'发现 {len(unmatched_closes)} 个没有对应开仓的平仓记录',
                'details': {'symbols': unmatched_closes}
            })

        self.statistics['trading_history'] = {
            'total_records': len(history),
            'open_records': len(open_symbols),
            'close_records': len(close_symbols),
            'unmatched_closes': len(unmatched_closes),
            'timestamp_issues': len(timestamp_issues)
        }

    def _check_sync_status(self):
        """检查数据同步状态"""
        logger.debug("检查数据同步状态...")

        if not self.trading_engine or not self.trading_engine.db_manager:
            return

        # 检查最后一次保存时间
        if hasattr(self.trading_engine.db_manager, 'last_save_time'):
            last_save = self.trading_engine.db_manager.last_save_time
            time_since_save = time.time() - last_save

            if time_since_save > 3600:  # 超过1小时未保存
                self.issues.append({
                    'type': 'STALE_SAVE',
                    'severity': 'WARNING',
                    'description': f'数据超过 {time_since_save/3600:.1f} 小时未同步到数据库',
                    'details': {
                        'last_save': last_save,
                        'time_since_save': time_since_save
                    }
                })

        self.statistics['sync'] = {
            'has_db_manager': self.trading_engine.db_manager is not None,
            'last_save_time': getattr(self.trading_engine.db_manager, 'last_save_time', None)
        }

    def _generate_statistics(self):
        """生成统计信息"""
        total_issues = len(self.issues)
        critical_issues = len([i for i in self.issues if i.get('severity') == 'CRITICAL'])
        error_issues = len([i for i in self.issues if i.get('severity') == 'ERROR'])
        warning_issues = len([i for i in self.issues if i.get('severity') == 'WARNING'])

        self.statistics['summary'] = {
            'total_issues': total_issues,
            'critical_issues': critical_issues,
            'error_issues': error_issues,
            'warning_issues': warning_issues,
            'healthy': total_issues == 0
        }

    def auto_fix(self) -> Dict[str, Any]:
        """
        自动修复发现的问题

        Returns:
            包含修复结果的字典
        """
        logger.info("🔧 开始自动修复数据不一致问题...")

        if not self.trading_engine:
            return {'success': False, 'error': '交易引擎未初始化'}

        fixed_count = 0
        errors = []

        # 只修复非严重问题
        for issue in self.issues:
            try:
                if issue['type'] == 'ORPHANED_OPEN_TRADES':
                    # 修复：添加缺失的仓位到positions
                    fixed_count += self._fix_orphaned_opens(issue['details'])
                elif issue['type'] == 'TIMESTAMP_ORDER_ISSUE':
                    # 修复：重新排序交易历史
                    fixed_count += self._fix_timestamp_order()
                # 可以添加更多修复逻辑

            except Exception as e:
                errors.append(f"修复 {issue['type']} 时出错: {str(e)}")

        # 强制同步到数据库
        if self.trading_engine.db_manager and fixed_count > 0:
            try:
                self.trading_engine.save_to_database()
                logger.info("修复后的数据已同步到数据库")
            except Exception as e:
                errors.append(f"同步数据库失败: {str(e)}")

        result = {
            'success': len(errors) == 0,
            'fixed_count': fixed_count,
            'errors': errors,
            'remaining_issues': len(self.issues) - fixed_count
        }

        logger.info(f"自动修复完成: 修复了 {fixed_count} 个问题")

        return result

    def _fix_orphaned_opens(self, details: Dict) -> int:
        """修复孤立的开仓记录"""
        # 这里可以实现从trading_history恢复缺失positions的逻辑
        # 由于涉及到复杂的交易逻辑，这里仅作为示例
        logger.info("尝试修复孤立的开仓记录...")
        return 0

    def _fix_timestamp_order(self) -> int:
        """修复时间戳顺序问题"""
        if not self.trading_engine:
            return 0

        # 重新排序交易历史
        self.trading_engine.trading_history.sort(key=lambda x: x.get('timestamp', 0))
        logger.info("交易历史已重新排序")
        return 1

    def generate_report(self) -> str:
        """
        生成详细的检查报告

        Returns:
            格式化的报告字符串
        """
        report = []
        report.append("="*80)
        report.append("数据一致性检查报告")
        report.append("="*80)
        report.append(f"检查时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")

        # 统计摘要
        if 'summary' in self.statistics:
            summary = self.statistics['summary']
            report.append("📊 问题摘要:")
            report.append(f"  总问题数: {summary['total_issues']}")
            report.append(f"  严重问题: {summary['critical_issues']}")
            report.append(f"  错误: {summary['error_issues']}")
            report.append(f"  警告: {summary['warning_issues']}")
            report.append(f"  状态: {'✅ 健康' if summary['healthy'] else '❌ 有问题'}")
            report.append("")

        # 详细统计
        report.append("📈 详细统计:")
        for category, stats in self.statistics.items():
            if category == 'summary':
                continue
            report.append(f"\n  {category}:")
            for key, value in stats.items():
                report.append(f"    {key}: {value}")
        report.append("")

        # 问题详情
        if self.issues:
            report.append("🔍 问题详情:")
            for i, issue in enumerate(self.issues, 1):
                severity_icon = {
                    'CRITICAL': '🔴',
                    'ERROR': '❌',
                    'WARNING': '⚠️',
                    'INFO': 'ℹ️'
                }.get(issue['severity'], '❓')

                report.append(f"\n  {i}. {severity_icon} {issue['description']}")
                report.append(f"     类型: {issue['type']}")
                if 'details' in issue and issue['details']:
                    report.append(f"     详情: {issue['details']}")
        else:
            report.append("✅ 未发现任何问题！")

        report.append("")
        report.append("="*80)

        return "\n".join(report)

    def export_issues(self, file_path: str) -> bool:
        """
        导出问题到文件

        Args:
            file_path: 输出文件路径

        Returns:
            是否成功
        """
        try:
            import json

            report_data = {
                'timestamp': time.time(),
                'statistics': self.statistics,
                'issues': self.issues
            }

            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(report_data, f, ensure_ascii=False, indent=2)

            logger.info(f"问题报告已导出到: {file_path}")
            return True

        except Exception as e:
            logger.error(f"导出问题失败: {e}")
            return False


def check_data_consistency(trading_engine=None, db_manager=None, auto_fix=False) -> Tuple[bool, str]:
    """
    便捷函数：检查数据一致性

    Args:
        trading_engine: 交易引擎实例
        db_manager: 数据库管理器实例
        auto_fix: 是否自动修复

    Returns:
        (是否健康, 报告字符串)
    """
    checker = DataConsistencyChecker(trading_engine, db_manager)

    # 执行检查
    result = checker.check_all()

    # 生成报告
    report = checker.generate_report()

    # 自动修复（可选）
    fix_result = None
    if auto_fix and not checker.statistics.get('summary', {}).get('healthy', True):
        fix_result = checker.auto_fix()

    # 输出结果
    healthy = checker.statistics.get('summary', {}).get('healthy', False)
    return healthy, report


if __name__ == "__main__":
    # 测试数据一致性检查
    print("数据一致性检查工具测试")

    # 这里可以添加测试逻辑
    print("工具已加载，可以使用 check_data_consistency() 函数")
