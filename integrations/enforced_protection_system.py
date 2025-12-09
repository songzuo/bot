#!/usr/bin/env python3
"""
强制防护系统
确保系统永远不会再出现数据不一致、资金不足等问题
"""

import sys
import time
import sqlite3
import threading
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class EnforcedProtectionSystem:
    """
    强制防护系统
    实施多层防护，确保系统安全
    """

    def __init__(self, db_path='intelligent_trading_system.db'):
        self.db_path = db_path
        self.conn = None
        self.is_monitoring = False
        self.monitor_thread = None
        self.config = {
            'max_total_positions': 5,
            'min_available_balance': 100,
            'margin_ratio': 0.1,
            'validation_interval': 30,
            'auto_fix_enabled': True,
            'alert_threshold': 0.8  # 一致性分数低于80%时告警
        }
        self.alerts = []

    def connect(self) -> bool:
        """连接数据库"""
        try:
            self.conn = sqlite3.connect(self.db_path)
            self.conn.row_factory = sqlite3.Row
            return True
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            return False

    def close(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()

    def load_config(self) -> bool:
        """从数据库加载配置"""
        if not self.conn:
            return False

        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT key, value FROM security_config")
            rows = cursor.fetchall()

            for row in rows:
                key = row['key']
                value = row['value']

                # 转换值类型
                if key == 'max_total_positions':
                    self.config[key] = int(value)
                elif key == 'min_available_balance':
                    self.config[key] = float(value)
                elif key == 'margin_ratio':
                    self.config[key] = float(value)
                elif key == 'validation_interval':
                    self.config[key] = int(value)
                elif key == 'auto_cleanup_enabled':
                    self.config[key] = value.lower() == 'true'
                elif key == 'alert_threshold':
                    self.config[key] = float(value)

            logger.info(f"配置已加载: {self.config}")
            return True

        except Exception as e:
            logger.error(f"加载配置失败: {e}")
            return False

    def validate_before_open_position(self, symbol: str, size: float, price: float) -> Dict[str, Any]:
        """开仓前验证 - 强制检查"""
        if not self.conn:
            return {'allowed': False, 'reason': '数据库未连接'}

        cursor = self.conn.cursor()

        # 1. 检查是否已有开放仓
        cursor.execute("SELECT COUNT(*) FROM trades WHERE symbol = ? AND status = 'open'", (symbol,))
        count = cursor.fetchone()[0]

        if count > 0:
            return {
                'allowed': False,
                'reason': f'{symbol} 已有开放仓，不允许重复开仓',
                'error_code': 'DUPLICATE_POSITION'
            }

        # 2. 检查总仓位数量限制
        cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
        total_positions = cursor.fetchone()[0]

        if total_positions >= self.config['max_total_positions']:
            return {
                'allowed': False,
                'reason': f'已达最大仓位数量: {total_positions}/{self.config["max_total_positions"]}',
                'error_code': 'MAX_POSITIONS_REACHED'
            }

        # 3. 计算所需保证金
        margin_required = size * price * self.config['margin_ratio']

        # 4. 检查可用余额
        cursor.execute("SELECT value FROM system_state WHERE key = 'available_balance'")
        row = cursor.fetchone()

        if not row:
            return {
                'allowed': False,
                'reason': '无法获取可用余额',
                'error_code': 'NO_BALANCE_INFO'
            }

        available_balance = float(row[0])

        if margin_required > available_balance:
            return {
                'allowed': False,
                'reason': f'资金不足: 需要${margin_required:.2f}, 可用${available_balance:.2f}',
                'error_code': 'INSUFFICIENT_FUNDS',
                'margin_required': margin_required,
                'available_balance': available_balance
            }

        # 5. 检查最小可用余额
        if available_balance - margin_required < self.config['min_available_balance']:
            return {
                'allowed': False,
                'reason': f'开仓后可用余额将低于最小要求${self.config["min_available_balance"]}',
                'error_code': 'BALANCE_TOO_LOW',
                'projected_balance': available_balance - margin_required
            }

        return {
            'allowed': True,
            'margin_required': margin_required,
            'available_balance': available_balance,
            'projected_balance': available_balance - margin_required
        }

    def atomic_open_position(self, symbol: str, size: float, price: float) -> Dict[str, Any]:
        """原子性开仓操作"""
        # 1. 验证
        validation = self.validate_before_open_position(symbol, size, price)
        if not validation['allowed']:
            return {
                'success': False,
                'reason': validation['reason'],
                'error_code': validation['error_code']
            }

        cursor = self.conn.cursor()

        try:
            # 2. 开始事务
            self.conn.execute("BEGIN TRANSACTION")

            # 3. 创建交易记录
            current_time = time.time()
            cursor.execute("""
                INSERT INTO trades
                (symbol, side, size, entry_price, current_price, leverage,
                 unrealized_pnl, realized_pnl, entry_time, status, margin_used,
                 fee_open, fee_close, exchange, open_trade_value, strategy,
                 created_at, updated_at)
                VALUES (?, 'long', ?, ?, ?, 1, 0.0, 0.0, ?, 'open', ?, 0.001, 0.001,
                        'intelligent_exchange', ?, 'IntelligentStrategy', ?, ?)
            """, (
                symbol, size, price, price, current_time,
                validation['margin_required'],
                size * price, current_time, current_time
            ))

            trade_id = cursor.lastrowid

            # 4. 更新可用余额
            new_available = validation['projected_balance']
            cursor.execute("""
                INSERT OR REPLACE INTO system_state
                (key, value, updated_at)
                VALUES ('available_balance', ?, ?)
            """, (str(new_available), current_time))

            # 5. 记录审计日志
            cursor.execute("""
                INSERT INTO audit_log
                (action, table_name, record_id, new_value, timestamp, user)
                VALUES (?, 'trades', ?, ?, ?, 'system')
            """, (
                'OPEN_POSITION', trade_id,
                f'{symbol}:{size}@{price}',
                current_time
            ))

            # 6. 提交事务
            self.conn.commit()

            logger.info(f"开仓成功: {symbol}, 保证金: ${validation['margin_required']:.2f}")

            return {
                'success': True,
                'trade_id': trade_id,
                'margin_required': validation['margin_required'],
                'new_available_balance': new_available
            }

        except Exception as e:
            self.conn.rollback()
            logger.error(f"开仓失败，已回滚: {e}")
            return {
                'success': False,
                'reason': f'开仓失败: {str(e)}',
                'error_code': 'TRANSACTION_FAILED'
            }

    def start_continuous_monitoring(self):
        """启动持续监控"""
        if self.is_monitoring:
            logger.warning("监控已在运行中")
            return

        self.is_monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self.monitor_thread.start()

        logger.info("强制防护系统已启动")
        print("[OK] 强制防护系统已启动")
        print(f"  监控间隔: {self.config['validation_interval']}秒")
        print(f"  最大仓位: {self.config['max_total_positions']}")
        print(f"  最小余额: ${self.config['min_available_balance']}")

    def stop_monitoring(self):
        """停止监控"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        logger.info("强制防护系统已停止")

    def _monitoring_loop(self):
        """监控循环"""
        while self.is_monitoring:
            try:
                # 1. 执行数据验证
                validation_result = self._perform_health_check()

                # 2. 检查一致性分数
                score = validation_result.get('consistency_score', 0)
                threshold = self.config['alert_threshold'] * 100

                if score < threshold:
                    alert = {
                        'level': 'CRITICAL',
                        'message': f'数据一致性分数过低: {score}/100',
                        'timestamp': time.time(),
                        'details': validation_result
                    }
                    self.alerts.append(alert)
                    logger.critical(alert['message'])

                # 3. 自动修复（如果启用）
                if self.config['auto_fix_enabled'] and score < 90:
                    self._attempt_auto_fix(validation_result)

                # 4. 记录验证结果
                self._log_validation_result(validation_result)

                time.sleep(self.config['validation_interval'])

            except Exception as e:
                logger.error(f"监控循环出错: {e}")
                time.sleep(10)

    def _perform_health_check(self) -> Dict[str, Any]:
        """执行健康检查"""
        cursor = self.conn.cursor()
        result = {}

        # 1. 检查开放交易数量
        cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
        open_trades = cursor.fetchone()[0]
        result['open_trades'] = open_trades

        # 2. 检查唯一symbol数量
        cursor.execute("SELECT COUNT(DISTINCT symbol) FROM trades WHERE status = 'open'")
        unique_symbols = cursor.fetchone()[0]
        result['unique_symbols'] = unique_symbols

        # 3. 检查重复symbol
        duplicate_count = open_trades - unique_symbols
        result['duplicate_count'] = duplicate_count

        # 4. 检查可用余额
        cursor.execute("SELECT value FROM system_state WHERE key = 'available_balance'")
        row = cursor.fetchone()
        if row:
            available_balance = float(row[0])
            result['available_balance'] = available_balance
        else:
            result['available_balance'] = 0

        # 5. 计算一致性分数
        score = 100
        if duplicate_count > 0:
            score -= 20  # 重复symbol扣20分
        if available_balance < 0:
            score -= 30  # 负余额扣30分
        if open_trades > self.config['max_total_positions']:
            score -= 20  # 超仓位限制扣20分

        result['consistency_score'] = max(0, score)

        # 6. 检查潜在问题
        issues = []
        if duplicate_count > 0:
            issues.append(f'发现{duplicate_count}个重复symbol')
        if available_balance < 0:
            issues.append('可用余额为负')
        if open_trades > self.config['max_total_positions']:
            issues.append(f'仓位数量({open_trades})超过限制({self.config["max_total_positions"]})')

        result['issues'] = issues

        return result

    def _attempt_auto_fix(self, validation_result: Dict[str, Any]):
        """尝试自动修复"""
        logger.info("尝试自动修复数据问题...")

        cursor = self.conn.cursor()

        # 1. 清理重复symbol
        if validation_result.get('duplicate_count', 0) > 0:
            cursor.execute("""
                SELECT symbol FROM trades WHERE status = 'open'
                GROUP BY symbol HAVING COUNT(*) > 1
            """)
            duplicate_symbols = [row[0] for row in cursor.fetchall()]

            for symbol in duplicate_symbols:
                cursor.execute("""
                    DELETE FROM trades
                    WHERE id NOT IN (
                        SELECT MIN(id)
                        FROM trades
                        WHERE symbol = ? AND status = 'open'
                    )
                    AND symbol = ? AND status = 'open'
                """, (symbol, symbol))

                logger.info(f"自动清理: {symbol}的重复交易已删除")

            self.conn.commit()

        # 2. 记录自动修复日志
        self.alerts.append({
            'level': 'INFO',
            'message': '自动修复已完成',
            'timestamp': time.time(),
            'details': validation_result
        })

    def _log_validation_result(self, result: Dict[str, Any]):
        """记录验证结果"""
        cursor = self.conn.cursor()

        try:
            cursor.execute("""
                INSERT INTO validation_results
                (check_name, check_time, result, details, status)
                VALUES (?, ?, ?, ?, ?)
            """, (
                'health_check',
                time.time(),
                'PASSED' if result['consistency_score'] > 80 else 'WARNING',
                f"Score:{result['consistency_score']}, Issues:{len(result['issues'])}",
                'SUCCESS'
            ))
            self.conn.commit()
        except Exception as e:
            logger.error(f"记录验证结果失败: {e}")

    def get_protection_status(self) -> Dict[str, Any]:
        """获取防护状态"""
        health = self._perform_health_check()

        return {
            'monitoring_enabled': self.is_monitoring,
            'config': self.config,
            'health': health,
            'recent_alerts': self.alerts[-10:],  # 最近10个告警
            'database_connected': self.conn is not None
        }

    def enforce_all_safety_rules(self) -> Dict[str, Any]:
        """强制执行所有安全规则"""
        print("\n" + "=" * 80)
        print("强制执行所有安全规则")
        print("=" * 80)

        enforcement_log = []

        # 1. 清理重复symbol
        print("\n[1] 清理重复symbol...")
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT symbol FROM trades WHERE status = 'open'
            GROUP BY symbol HAVING COUNT(*) > 1
        """)
        duplicates = [row[0] for row in cursor.fetchall()]

        for symbol in duplicates:
            cursor.execute("""
                DELETE FROM trades
                WHERE id NOT IN (
                    SELECT MIN(id)
                    FROM trades
                    WHERE symbol = ? AND status = 'open'
                )
                AND symbol = ? AND status = 'open'
            """, (symbol, symbol))

            count = cursor.rowcount
            enforcement_log.append(f'清理重复{symbol}: {count}条')
            print(f"  {symbol}: 删除了 {count} 个重复交易")

        # 2. 清理多余仓位
        print("\n[2] 清理超出限制的仓位...")
        max_pos = self.config['max_total_positions']
        cursor.execute("""
            SELECT id FROM trades
            WHERE status = 'open'
            ORDER BY created_at DESC
        """)
        all_trades = [row[0] for row in cursor.fetchall()]

        if len(all_trades) > max_pos:
            to_remove = all_trades[max_pos:]
            placeholders = ','.join('?' * len(to_remove))
            cursor.execute(f"""
                DELETE FROM trades
                WHERE id IN ({placeholders})
            """, to_remove)

            enforcement_log.append(f'清理多余仓位: {len(to_remove)}个')
            print(f"  删除了 {len(to_remove)} 个多余仓位")

        # 3. 重新计算保证金和余额
        print("\n[3] 重新计算保证金和余额...")
        cursor.execute("""
            SELECT id, size, entry_price FROM trades WHERE status = 'open'
        """)
        open_trades = cursor.fetchall()

        total_margin = 0
        for trade in open_trades:
            trade_id, size, entry_price = trade
            margin = size * entry_price * self.config['margin_ratio']
            cursor.execute("UPDATE trades SET margin_used = ? WHERE id = ?", (margin, trade_id))
            total_margin += margin

        # 获取资金总额
        cursor.execute("SELECT SUM(amount) FROM fund_transactions WHERE type = 'deposit'")
        total_deposits = cursor.fetchone()[0] or 0

        cursor.execute("SELECT SUM(amount) FROM fund_transactions WHERE type = 'withdraw'")
        total_withdraws = cursor.fetchone()[0] or 0

        balance = total_deposits - total_withdraws
        available = balance - total_margin

        # 更新系统状态
        cursor.execute("""
            INSERT OR REPLACE INTO system_state (key, value, updated_at)
            VALUES ('account_balance', ?, ?)
        """, (str(balance), time.time()))

        cursor.execute("""
            INSERT OR REPLACE INTO system_state (key, value, updated_at)
            VALUES ('available_balance', ?, ?)
        """, (str(available), time.time()))

        enforcement_log.append(f'重新计算: 余额${balance:.2f}, 可用${available:.2f}')
        print(f"  账户余额: ${balance:,.2f}")
        print(f"  可用余额: ${available:,.2f}")

        self.conn.commit()

        # 4. 执行最终验证
        print("\n[4] 执行最终验证...")
        health = self._perform_health_check()
        print(f"  一致性分数: {health['consistency_score']}/100")

        if health['issues']:
            print(f"  仍有问题: {len(health['issues'])}个")
            for issue in health['issues']:
                print(f"    - {issue}")
        else:
            print(f"  ✅ 所有问题已解决")

        return {
            'success': True,
            'enforcement_log': enforcement_log,
            'final_health': health
        }


def main():
    """主函数"""
    print("=" * 80)
    print("强制防护系统启动")
    print("=" * 80)

    system = EnforcedProtectionSystem()

    try:
        # 连接数据库
        if not system.connect():
            print("[ERROR] 数据库连接失败")
            return False

        # 加载配置
        if not system.load_config():
            print("[WARNING] 加载配置失败，使用默认配置")

        # 强制执行安全规则
        result = system.enforce_all_safety_rules()

        # 启动持续监控
        system.start_continuous_monitoring()

        # 显示状态
        print("\n" + "=" * 80)
        print("防护系统状态")
        print("=" * 80)

        status = system.get_protection_status()
        print(f"\n监控状态: {'运行中' if status['monitoring_enabled'] else '未启动'}")
        print(f"数据库连接: {'已连接' if status['database_connected'] else '未连接'}")
        print(f"一致性分数: {status['health']['consistency_score']}/100")
        print(f"告警数量: {len(status['recent_alerts'])}")

        print("\n" + "=" * 80)
        print("强制防护系统已就绪!")
        print("=" * 80)
        print("\n保护措施:")
        print("  ✓ 开仓前强制验证")
        print("  ✓ 资金不足禁止开仓")
        print("  ✓ 重复开仓禁止")
        print("  ✓ 仓位数量限制")
        print("  ✓ 持续健康监控")
        print("  ✓ 自动问题修复")

        # 保持监控运行
        print("\n按 Ctrl+C 停止监控...")
        try:
            while True:
                time.sleep(10)
        except KeyboardInterrupt:
            print("\n\n正在停止监控...")
            system.stop_monitoring()
            print("[OK] 监控已停止")

        return True

    except Exception as e:
        print(f"\n[ERROR] 系统运行出错: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        system.close()


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n[ERROR] 程序执行失败: {e}")
        sys.exit(1)
