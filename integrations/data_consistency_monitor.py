"""
数据一致性监控和优化工具
持续监控数据一致性，提供优化建议
"""

import logging
import time
import threading
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class ConsistencyLevel(Enum):
    """一致性等级"""
    HEALTHY = "HEALTHY"      # 完全一致
    WARNING = "WARNING"      # 有警告但不影响功能
    ERROR = "ERROR"          # 有错误需要修复
    CRITICAL = "CRITICAL"    # 严重错误需要立即处理


@dataclass
class ConsistencyReport:
    """一致性报告"""
    level: ConsistencyLevel
    score: float  # 0-100，100表示完全一致
    issues: List[Dict[str, Any]]
    recommendations: List[str]
    timestamp: float
    data_stats: Dict[str, Any]


class DataConsistencyMonitor:
    """
    数据一致性监控器
    持续监控交易系统的数据一致性
    """

    def __init__(self, trading_engine=None, db_manager=None, check_interval: int = 300):
        """
        初始化监控器

        Args:
            trading_engine: 交易引擎实例
            db_manager: 数据库管理器实例
            check_interval: 检查间隔（秒），默认5分钟
        """
        self.trading_engine = trading_engine
        self.db_manager = db_manager
        self.check_interval = check_interval
        self.is_monitoring = False
        self.monitor_thread = None
        self.reports: List[ConsistencyReport] = []
        self.callbacks: List[Callable[[ConsistencyReport], None]] = []
        self.last_issue_counts = {}
        self.auto_fix_enabled = False

        # 统计数据
        self.stats = {
            'total_checks': 0,
            'healthy_checks': 0,
            'warning_checks': 0,
            'error_checks': 0,
            'critical_checks': 0,
            'auto_fixes': 0,
            'uptime': 0
        }

    def add_callback(self, callback: Callable[[ConsistencyReport], None]):
        """添加监控回调函数"""
        self.callbacks.append(callback)

    def enable_auto_fix(self, enabled: bool = True):
        """启用/禁用自动修复"""
        self.auto_fix_enabled = enabled
        logger.info(f"自动修复已{'启用' if enabled else '禁用'}")

    def start_monitoring(self):
        """开始监控"""
        if self.is_monitoring:
            logger.warning("监控已在运行中")
            return

        self.is_monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        logger.info(f"数据一致性监控已启动，检查间隔: {self.check_interval}秒")

    def stop_monitoring(self):
        """停止监控"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        logger.info("数据一致性监控已停止")

    def _monitor_loop(self):
        """监控循环"""
        start_time = time.time()

        while self.is_monitoring:
            try:
                # 执行检查
                report = self.check_consistency()

                # 存储报告
                self.reports.append(report)

                # 保持最近100个报告
                if len(self.reports) > 100:
                    self.reports = self.reports[-100:]

                # 更新统计数据
                self._update_stats(report)

                # 检查是否有新问题
                self._check_new_issues(report)

                # 执行回调
                self._execute_callbacks(report)

                # 自动修复
                if self.auto_fix_enabled and report.level in [ConsistencyLevel.ERROR, ConsistencyLevel.CRITICAL]:
                    self._auto_fix_issues(report)

                # 等待下次检查
                time.sleep(self.check_interval)

            except Exception as e:
                logger.error(f"监控循环出错: {e}")
                time.sleep(60)  # 出错后等待1分钟再试

        self.stats['uptime'] = time.time() - start_time

    def check_consistency(self) -> ConsistencyReport:
        """执行一致性检查"""
        from integrations.data_consistency_checker import DataConsistencyChecker

        checker = DataConsistencyChecker(self.trading_engine, self.db_manager)
        result = checker.check_all()

        # 分析问题并计算分数
        issues = result.get('issues', [])
        score = self._calculate_consistency_score(issues)

        # 确定一致性等级
        if score >= 95:
            level = ConsistencyLevel.HEALTHY
        elif score >= 80:
            level = ConsistencyLevel.WARNING
        elif score >= 60:
            level = ConsistencyLevel.ERROR
        else:
            level = ConsistencyLevel.CRITICAL

        # 生成建议
        recommendations = self._generate_recommendations(issues, level)

        report = ConsistencyReport(
            level=level,
            score=score,
            issues=issues,
            recommendations=recommendations,
            timestamp=time.time(),
            data_stats=result.get('statistics', {})
        )

        self.stats['total_checks'] += 1

        return report

    def _calculate_consistency_score(self, issues: List[Dict]) -> float:
        """计算一致性分数 (0-100)"""
        if not issues:
            return 100.0

        # 不同严重程度的问题扣分
        severity_weights = {
            'CRITICAL': 20,
            'ERROR': 10,
            'WARNING': 5,
            'INFO': 1
        }

        total_deduction = 0
        for issue in issues:
            severity = issue.get('severity', 'INFO')
            deduction = severity_weights.get(severity, 1)
            total_deduction += deduction

        # 计算分数
        score = max(0, 100 - total_deduction)

        return score

    def _generate_recommendations(self, issues: List[Dict], level: ConsistencyLevel) -> List[str]:
        """生成优化建议"""
        recommendations = []

        # 根据问题类型生成建议
        issue_types = [issue.get('type') for issue in issues]

        if 'POSITION_COUNT_MISMATCH' in issue_types:
            recommendations.append("检查开仓和平仓逻辑，确保删除positions时同步更新交易历史")
            recommendations.append("增加数据同步验证机制，防止内存和数据库不同步")

        if 'ORPHANED_OPEN_TRADES' in issue_types:
            recommendations.append("实现定期数据备份，防止系统重启后丢失仓位数据")
            recommendations.append("在开仓成功后立即同步到数据库")

        if 'DUPLICATE_OPENS' in issue_types:
            recommendations.append("检查是否允许同一交易对多次开仓，如不需要请添加限制")

        if 'DATABASE_CHECK_ERROR' in issue_types:
            recommendations.append("检查数据库连接和权限，确保数据库操作正常")

        if 'STALE_SAVE' in issue_types:
            recommendations.append("增加数据库同步频率，特别是交易频繁时")

        # 根据一致性等级添加通用建议
        if level == ConsistencyLevel.CRITICAL:
            recommendations.append("立即执行数据修复，防止影响交易功能")
            recommendations.append("考虑重启系统并从数据库恢复数据")
        elif level == ConsistencyLevel.ERROR:
            recommendations.append("尽快修复发现的问题，避免数据进一步恶化")
            recommendations.append("增加数据一致性检查频率")
        elif level == ConsistencyLevel.WARNING:
            recommendations.append("关注警告级别的问题，适时进行修复")
            recommendations.append("优化数据同步机制")

        # 添加通用最佳实践
        recommendations.extend([
            "定期检查数据一致性（建议每5-10分钟）",
            "在系统重启前确保数据已同步到数据库",
            "实现自动数据备份机制",
            "添加数据修复工具到运维流程",
            "监控数据不一致的频率和类型"
        ])

        # 去重并限制数量
        unique_recommendations = list(dict.fromkeys(recommendations))
        return unique_recommendations[:10]

    def _update_stats(self, report: ConsistencyReport):
        """更新统计数据"""
        if report.level == ConsistencyLevel.HEALTHY:
            self.stats['healthy_checks'] += 1
        elif report.level == ConsistencyLevel.WARNING:
            self.stats['warning_checks'] += 1
        elif report.level == ConsistencyLevel.ERROR:
            self.stats['error_checks'] += 1
        elif report.level == ConsistencyLevel.CRITICAL:
            self.stats['critical_checks'] += 1

    def _check_new_issues(self, report: ConsistencyReport):
        """检查是否有新问题出现"""
        current_issue_counts = {}
        for issue in report.issues:
            issue_type = issue.get('type')
            current_issue_counts[issue_type] = current_issue_counts.get(issue_type, 0) + 1

        # 检查新增问题
        for issue_type, count in current_issue_counts.items():
            prev_count = self.last_issue_counts.get(issue_type, 0)
            if count > prev_count:
                logger.warning(f"新问题增加: {issue_type} 从 {prev_count} 增加到 {count}")

        # 检查消失的问题
        for issue_type, prev_count in self.last_issue_counts.items():
            if issue_type not in current_issue_counts:
                logger.info(f"问题已解决: {issue_type} (之前 {prev_count} 个)")

        self.last_issue_counts = current_issue_counts

    def _execute_callbacks(self, report: ConsistencyReport):
        """执行回调函数"""
        for callback in self.callbacks:
            try:
                callback(report)
            except Exception as e:
                logger.error(f"执行回调函数失败: {e}")

    def _auto_fix_issues(self, report: ConsistencyReport):
        """自动修复问题"""
        try:
            from integrations.fix_data_issue import DataIssueFixer

            fixer = DataIssueFixer(self.trading_engine, self.db_manager)
            fix_result = fixer.comprehensive_fix()

            if fix_result.get('success'):
                self.stats['auto_fixes'] += 1
                logger.info("自动修复成功")
            else:
                logger.warning("自动修复失败")

        except Exception as e:
            logger.error(f"自动修复出错: {e}")

    def get_latest_report(self) -> Optional[ConsistencyReport]:
        """获取最新报告"""
        if self.reports:
            return self.reports[-1]
        return None

    def get_recent_reports(self, hours: int = 24) -> List[ConsistencyReport]:
        """获取最近的报告"""
        cutoff_time = time.time() - hours * 3600
        return [report for report in self.reports if report.timestamp > cutoff_time]

    def get_statistics(self) -> Dict[str, Any]:
        """获取监控统计"""
        recent_reports = self.get_recent_reports(24)

        # 计算最近24小时的趋势
        recent_scores = [report.score for report in recent_reports]
        avg_score = sum(recent_scores) / len(recent_scores) if recent_scores else 0

        # 统计问题类型
        issue_types = {}
        for report in recent_reports:
            for issue in report.issues:
                issue_type = issue.get('type', 'UNKNOWN')
                issue_types[issue_type] = issue_types.get(issue_type, 0) + 1

        stats = self.stats.copy()
        stats.update({
            'recent_reports': len(recent_reports),
            'average_score_24h': round(avg_score, 2),
            'issue_types': issue_types,
            'health_percentage': round((self.stats['healthy_checks'] / max(1, self.stats['total_checks'])) * 100, 2),
            'monitoring_enabled': self.is_monitoring,
            'auto_fix_enabled': self.auto_fix_enabled
        })

        return stats

    def generate_report(self, report: ConsistencyReport) -> str:
        """生成监控报告"""
        lines = []
        lines.append("="*80)
        lines.append("数据一致性监控报告")
        lines.append("="*80)
        lines.append(f"检查时间: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(report.timestamp))}")
        lines.append(f"一致性等级: {report.level.value}")
        lines.append(f"一致性分数: {report.score:.1f}/100")
        lines.append("")

        # 数据统计
        lines.append("📊 数据统计:")
        for key, value in report.data_stats.items():
            lines.append(f"  {key}: {value}")
        lines.append("")

        # 问题列表
        if report.issues:
            lines.append("⚠️ 发现的问题:")
            for i, issue in enumerate(report.issues, 1):
                severity = issue.get('severity', 'UNKNOWN')
                description = issue.get('description', '未知问题')
                lines.append(f"  {i}. [{severity}] {description}")
            lines.append("")
        else:
            lines.append("✅ 未发现问题")
            lines.append("")

        # 建议
        if report.recommendations:
            lines.append("💡 优化建议:")
            for i, rec in enumerate(report.recommendations, 1):
                lines.append(f"  {i}. {rec}")
            lines.append("")

        # 监控统计
        stats = self.get_statistics()
        lines.append("📈 监控统计:")
        lines.append(f"  总检查次数: {stats['total_checks']}")
        lines.append(f"  健康检查: {stats['healthy_checks']}")
        lines.append(f"  警告检查: {stats['warning_checks']}")
        lines.append(f"  错误检查: {stats['error_checks']}")
        lines.append(f"  严重检查: {stats['critical_checks']}")
        lines.append(f"  自动修复: {stats['auto_fixes']}")
        lines.append(f"  健康率: {stats['health_percentage']:.1f}%")
        lines.append("")

        lines.append("="*80)

        return "\n".join(lines)


def create_monitoring_callback(email_enabled: bool = False, webhook_url: str = None):
    """创建监控回调函数"""
    def callback(report: ConsistencyReport):
        # 记录日志
        if report.level == ConsistencyLevel.CRITICAL:
            logger.critical(f"数据一致性严重问题: {report.score:.1f}分")
        elif report.level == ConsistencyLevel.ERROR:
            logger.error(f"数据一致性错误: {report.score:.1f}分")
        elif report.level == ConsistencyLevel.WARNING:
            logger.warning(f"数据一致性警告: {report.score:.1f}分")
        else:
            logger.info(f"数据一致性健康: {report.score:.1f}分")

        # 发送通知（如果配置了）
        if report.level in [ConsistencyLevel.ERROR, ConsistencyLevel.CRITICAL]:
            # 这里可以添加邮件、微信、钉钉等通知
            pass

    return callback


if __name__ == "__main__":
    # 测试监控器
    print("数据一致性监控器测试")

    # 创建监控器
    monitor = DataConsistencyMonitor(check_interval=60)  # 1分钟检查一次

    # 添加回调
    monitor.add_callback(create_monitoring_callback())

    # 启用自动修复
    monitor.enable_auto_fix(True)

    # 启动监控（测试）
    # monitor.start_monitoring()

    print("监控器已创建，可以调用 monitor.start_monitoring() 启动监控")
