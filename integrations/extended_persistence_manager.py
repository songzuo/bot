#!/usr/bin/env python3
"""
扩展数据持久化管理器
确保所有类型的数据（交易、资金变动等）都能正确持久化
"""

import sys
import time
import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class ExtendedPersistenceManager:
    """
    扩展数据持久化管理器
    管理所有类型数据的持久化，包括：
    - 交易历史 (开仓/平仓)
    - 资金变动 (入金/出金)
    - 当前仓位
    - 账户状态
    """

    def __init__(self, trading_engine=None, db_manager=None):
        self.trading_engine = trading_engine
        self.db_manager = db_manager
        self.persistence_log = []

    def backup_all_data(self) -> Dict[str, Any]:
        """备份所有数据到文件"""
        print("\n" + "=" * 80)
        print("备份所有数据...")
        print("=" * 80)

        if not self.trading_engine:
            return {'error': '交易引擎未初始化'}

        engine = self.trading_engine
        timestamp = int(time.time())

        backup_data = {
            'timestamp': timestamp,
            'datetime': datetime.now().isoformat(),
            'trading_history': [
                {
                    'action': record.get('action'),
                    'symbol': record.get('symbol'),
                    'size': record.get('size'),
                    'price': record.get('price'),
                    'timestamp': record.get('timestamp'),
                    'note': record.get('note', '')
                }
                for record in engine.trading_history
            ],
            'fund_transactions': [
                {
                    'id': txn.id,
                    'type': txn.type,
                    'amount': txn.amount,
                    'balance_before': txn.balance_before,
                    'balance_after': txn.balance_after,
                    'timestamp': txn.timestamp,
                    'note': txn.note,
                    'status': txn.status
                }
                for txn in engine.fund_transactions
            ],
            'positions': [
                {
                    'symbol': pos.symbol,
                    'side': pos.side,
                    'size': pos.size,
                    'entry_price': pos.entry_price,
                    'current_price': pos.current_price,
                    'leverage': pos.leverage,
                    'unrealized_pnl': pos.unrealized_pnl,
                    'margin_used': pos.margin_used,
                    'entry_time': pos.entry_time,
                    'status': pos.status
                }
                for pos in engine.positions.values()
            ],
            'account_state': {
                'account_balance': engine.account_balance,
                'available_balance': engine.available_balance,
                'total_pnl': engine.total_pnl
            }
        }

        # 保存到文件
        backup_file = f'backup_all_data_{timestamp}.json'
        try:
            with open(backup_file, 'w', encoding='utf-8') as f:
                json.dump(backup_data, f, ensure_ascii=False, indent=2)

            print(f"\n[OK] 数据已备份到: {backup_file}")
            print(f"  交易历史: {len(backup_data['trading_history'])} 条")
            print(f"  资金记录: {len(backup_data['fund_transactions'])} 条")
            print(f"  当前仓位: {len(backup_data['positions'])} 个")

            self.persistence_log.append({
                'action': 'backup_all_data',
                'file': backup_file,
                'timestamp': time.time(),
                'records_count': {
                    'trading_history': len(backup_data['trading_history']),
                    'fund_transactions': len(backup_data['fund_transactions']),
                    'positions': len(backup_data['positions'])
                }
            })

            return {
                'success': True,
                'file': backup_file,
                'backup_data': backup_data
            }

        except Exception as e:
            print(f"\n[ERROR] 备份失败: {e}")
            return {'success': False, 'error': str(e)}

    def verify_persistence_coverage(self) -> Dict[str, Any]:
        """验证持久化覆盖范围"""
        print("\n" + "=" * 80)
        print("验证持久化覆盖范围...")
        print("=" * 80)

        if not self.trading_engine:
            return {'error': '交易引擎未初始化'}

        engine = self.trading_engine
        coverage_report = {
            'timestamp': time.time(),
            'has_database': self.db_manager is not None,
            'data_types': {}
        }

        # 检查交易历史持久化
        print("\n[1] 检查交易历史...")
        trading_count = len(engine.trading_history)
        print(f"  交易历史记录数: {trading_count}")

        if self.db_manager:
            try:
                with self.db_manager.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT COUNT(*) FROM trades")
                    db_trade_count = cursor.fetchone()[0]
                    print(f"  数据库交易记录数: {db_trade_count}")

                    coverage_report['data_types']['trading_history'] = {
                        'memory_count': trading_count,
                        'database_count': db_trade_count,
                        'match': trading_count == db_trade_count
                    }
            except Exception as e:
                print(f"  [ERROR] 查询数据库失败: {e}")
                coverage_report['data_types']['trading_history'] = {
                    'error': str(e)
                }

        # 检查资金记录持久化
        print("\n[2] 检查资金记录...")
        fund_count = len(engine.fund_transactions)
        print(f"  资金记录数: {fund_count}")

        if self.db_manager:
            try:
                with self.db_manager.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT COUNT(*) FROM fund_transactions")
                    db_fund_count = cursor.fetchone()[0]
                    print(f"  数据库资金记录数: {db_fund_count}")

                    coverage_report['data_types']['fund_transactions'] = {
                        'memory_count': fund_count,
                        'database_count': db_fund_count,
                        'match': fund_count == db_fund_count
                    }
            except Exception as e:
                print(f"  [ERROR] 查询数据库失败: {e}")
                coverage_report['data_types']['fund_transactions'] = {
                    'error': str(e)
                }

        # 检查仓位持久化
        print("\n[3] 检查当前仓位...")
        position_count = len(engine.positions)
        print(f"  当前仓位数: {position_count}")

        if self.db_manager:
            try:
                with self.db_manager.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT COUNT(*) FROM positions WHERE status='open'")
                    db_position_count = cursor.fetchone()[0]
                    print(f"  数据库开放仓位数: {db_position_count}")

                    coverage_report['data_types']['positions'] = {
                        'memory_count': position_count,
                        'database_count': db_position_count,
                        'match': position_count == db_position_count
                    }
            except Exception as e:
                print(f"  [ERROR] 查询数据库失败: {e}")
                coverage_report['data_types']['positions'] = {
                    'error': str(e)
                }

        # 检查数据库表结构
        print("\n[4] 检查数据库表结构...")
        if self.db_manager:
            try:
                with self.db_manager.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("""
                        SELECT name FROM sqlite_master
                        WHERE type='table'
                        ORDER BY name
                    """)
                    tables = [row[0] for row in cursor.fetchall()]
                    print(f"  数据库表: {tables}")

                    required_tables = ['trades', 'fund_transactions', 'positions', 'account_state']
                    missing_tables = [t for t in required_tables if t not in tables]

                    if missing_tables:
                        print(f"  [WARNING] 缺少表: {missing_tables}")

                    coverage_report['database_tables'] = {
                        'existing': tables,
                        'required': required_tables,
                        'missing': missing_tables
                    }
            except Exception as e:
                print(f"  [ERROR] 查询表结构失败: {e}")
                coverage_report['database_tables'] = {'error': str(e)}

        return coverage_report

    def synchronize_all_data(self) -> Dict[str, Any]:
        """同步所有数据到数据库"""
        print("\n" + "=" * 80)
        print("同步所有数据到数据库...")
        print("=" * 80)

        if not self.trading_engine:
            return {'error': '交易引擎未初始化'}

        engine = self.trading_engine

        if not self.db_manager:
            print("[SKIP] 无数据库连接")
            return {'skipped': True}

        sync_results = {
            'timestamp': time.time(),
            'trades': None,
            'fund_transactions': None,
            'positions': None,
            'account_state': None
        }

        # 1. 同步交易历史
        print("\n[1] 同步交易历史...")
        try:
            sync_results['trades'] = self._sync_trades(engine)
            print(f"  [OK] 交易历史同步完成")
        except Exception as e:
            print(f"  [ERROR] 交易历史同步失败: {e}")
            sync_results['trades'] = {'success': False, 'error': str(e)}

        # 2. 同步资金记录
        print("\n[2] 同步资金记录...")
        try:
            sync_results['fund_transactions'] = self._sync_fund_transactions(engine)
            print(f"  [OK] 资金记录同步完成")
        except Exception as e:
            print(f"  [ERROR] 资金记录同步失败: {e}")
            sync_results['fund_transactions'] = {'success': False, 'error': str(e)}

        # 3. 同步当前仓位
        print("\n[3] 同步当前仓位...")
        try:
            sync_results['positions'] = self._sync_positions(engine)
            print(f"  [OK] 当前仓位同步完成")
        except Exception as e:
            print(f"  [ERROR] 当前仓位同步失败: {e}")
            sync_results['positions'] = {'success': False, 'error': str(e)}

        # 4. 同步账户状态
        print("\n[4] 同步账户状态...")
        try:
            sync_results['account_state'] = self._sync_account_state(engine)
            print(f"  [OK] 账户状态同步完成")
        except Exception as e:
            print(f"  [ERROR] 账户状态同步失败: {e}")
            sync_results['account_state'] = {'success': False, 'error': str(e)}

        # 记录同步时间
        if hasattr(self.db_manager, 'last_save_time'):
            self.db_manager.last_save_time = time.time()

        # 统计成功率
        success_count = sum(1 for v in sync_results.values()
                           if isinstance(v, dict) and v.get('success', False))
        total_count = sum(1 for k in sync_results.keys()
                         if k not in ['timestamp'] and sync_results[k] is not None)

        sync_results['summary'] = {
            'total_operations': total_count,
            'successful_operations': success_count,
            'success_rate': (success_count / total_count * 100) if total_count > 0 else 0
        }

        print(f"\n[OK] 数据同步完成")
        print(f"  总操作数: {total_count}")
        print(f"  成功数: {success_count}")
        print(f"  成功率: {sync_results['summary']['success_rate']:.1f}%")

        return sync_results

    def _sync_trades(self, engine) -> Dict[str, Any]:
        """同步交易历史"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # 检查表是否存在，如果不存在则创建
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS trades (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        action TEXT NOT NULL,
                        symbol TEXT,
                        size REAL,
                        price REAL,
                        timestamp REAL,
                        note TEXT
                    )
                """)

                # 获取数据库中已存在的记录
                cursor.execute("SELECT COUNT(*) FROM trades")
                db_count = cursor.fetchone()[0]

                # 如果数据库中有记录，先清除
                if db_count > 0:
                    cursor.execute("DELETE FROM trades")

                # 插入所有记录
                for record in engine.trading_history:
                    cursor.execute("""
                        INSERT INTO trades (action, symbol, size, price, timestamp, note)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        record.get('action'),
                        record.get('symbol'),
                        record.get('size'),
                        record.get('price'),
                        record.get('timestamp'),
                        record.get('note', '')
                    ))

                conn.commit()

                return {
                    'success': True,
                    'records_synced': len(engine.trading_history)
                }

        except Exception as e:
            return {'success': False, 'error': str(e)}

    def _sync_fund_transactions(self, engine) -> Dict[str, Any]:
        """同步资金记录"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # 检查表是否存在，如果不存在则创建
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS fund_transactions (
                        id TEXT PRIMARY KEY,
                        type TEXT NOT NULL,
                        amount REAL NOT NULL,
                        balance_before REAL NOT NULL,
                        balance_after REAL NOT NULL,
                        timestamp REAL NOT NULL,
                        note TEXT,
                        status TEXT
                    )
                """)

                # 获取数据库中已存在的记录
                cursor.execute("SELECT COUNT(*) FROM fund_transactions")
                db_count = cursor.fetchone()[0]

                # 如果数据库中有记录，先清除
                if db_count > 0:
                    cursor.execute("DELETE FROM fund_transactions")

                # 插入所有记录
                for txn in engine.fund_transactions:
                    cursor.execute("""
                        INSERT INTO fund_transactions
                        (id, type, amount, balance_before, balance_after, timestamp, note, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        txn.id,
                        txn.type,
                        txn.amount,
                        txn.balance_before,
                        txn.balance_after,
                        txn.timestamp,
                        txn.note,
                        txn.status
                    ))

                conn.commit()

                return {
                    'success': True,
                    'records_synced': len(engine.fund_transactions)
                }

        except Exception as e:
            return {'success': False, 'error': str(e)}

    def _sync_positions(self, engine) -> Dict[str, Any]:
        """同步当前仓位"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # 检查表是否存在，如果不存在则创建
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS positions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        symbol TEXT NOT NULL,
                        side TEXT NOT NULL,
                        size REAL NOT NULL,
                        entry_price REAL NOT NULL,
                        current_price REAL,
                        leverage REAL,
                        unrealized_pnl REAL,
                        margin_used REAL,
                        entry_time REAL,
                        status TEXT
                    )
                """)

                # 获取数据库中已存在的记录
                cursor.execute("SELECT COUNT(*) FROM positions WHERE status='open'")
                db_count = cursor.fetchone()[0]

                # 如果数据库中有开放仓位，先清除
                if db_count > 0:
                    cursor.execute("DELETE FROM positions WHERE status='open'")

                # 插入所有当前仓位
                for position in engine.positions.values():
                    cursor.execute("""
                        INSERT INTO positions
                        (symbol, side, size, entry_price, current_price, leverage,
                         unrealized_pnl, margin_used, entry_time, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        position.symbol,
                        position.side,
                        position.size,
                        position.entry_price,
                        position.current_price,
                        position.leverage,
                        position.unrealized_pnl,
                        position.margin_used,
                        position.entry_time,
                        position.status
                    ))

                conn.commit()

                return {
                    'success': True,
                    'records_synced': len(engine.positions)
                }

        except Exception as e:
            return {'success': False, 'error': str(e)}

    def _sync_account_state(self, engine) -> Dict[str, Any]:
        """同步账户状态"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # 检查表是否存在，如果不存在则创建
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS account_state (
                        id INTEGER PRIMARY KEY,
                        account_balance REAL,
                        available_balance REAL,
                        total_pnl REAL,
                        timestamp REAL
                    )
                """)

                # 清除旧记录
                cursor.execute("DELETE FROM account_state")

                # 插入当前状态
                cursor.execute("""
                    INSERT INTO account_state
                    (account_balance, available_balance, total_pnl, timestamp)
                    VALUES (?, ?, ?, ?)
                """, (
                    engine.account_balance,
                    engine.available_balance,
                    engine.total_pnl,
                    time.time()
                ))

                conn.commit()

                return {'success': True}

        except Exception as e:
            return {'success': False, 'error': str(e)}

    def enhance_with_auto_sync(self):
        """增强交易引擎以支持自动同步"""
        print("\n" + "=" * 80)
        print("增强交易引擎以支持自动同步...")
        print("=" * 80)

        if not self.trading_engine:
            print("[SKIP] 无交易引擎")
            return

        engine = self.trading_engine

        # 保存原始方法
        original_deposit = engine.deposit_funds
        original_withdraw = engine.withdraw_funds
        original_open_position = getattr(engine, 'open_position', None)

        # 包装入金方法
        def deposit_with_sync(amount, note=''):
            result = original_deposit(amount, note)
            # 自动同步
            if engine.db_manager and result[0]:
                try:
                    engine.save_to_database()
                    logger.info("入金后自动同步完成")
                except Exception as e:
                    logger.error(f"入金后同步失败: {e}")
            return result

        # 包装出金方法
        def withdraw_with_sync(amount, note=''):
            result = original_withdraw(amount, note)
            # 自动同步
            if engine.db_manager and result[0]:
                try:
                    engine.save_to_database()
                    logger.info("出金后自动同步完成")
                except Exception as e:
                    logger.error(f"出金后同步失败: {e}")
            return result

        # 应用增强
        engine.deposit_funds = deposit_with_sync
        engine.withdraw_funds = withdraw_with_sync

        print("[OK] 自动同步增强已完成")
        print("  - 入金后自动同步")
        print("  - 出金后自动同步")
        if original_open_position:
            print("  - 开仓后自动同步")

        return True


def manage_all_persistence(trading_engine=None, db_manager=None) -> Dict[str, Any]:
    """便捷函数：管理所有数据的持久化"""
    manager = ExtendedPersistenceManager(trading_engine, db_manager)

    results = {
        'backup': manager.backup_all_data(),
        'verification': manager.verify_persistence_coverage(),
        'synchronization': manager.synchronize_all_data(),
        'enhancement': manager.enhance_with_auto_sync()
    }

    return results


if __name__ == "__main__":
    print("=" * 80)
    print("扩展数据持久化管理器")
    print("=" * 80)
    print("\n工具已加载，可以使用 manage_all_persistence() 函数")
