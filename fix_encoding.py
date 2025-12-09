#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Fix encoding issues in trading_engine.py
Replace problematic Chinese docstrings with English
"""

import re

def fix_trading_engine():
    """Fix encoding issues in trading_engine.py"""
    file_path = 'trading_engine.py'

    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        content = f.read()

    # List of problematic Chinese docstrings to replace
    replacements = [
        # Line 1681
        ('        """入金 - 增加账户资金，直接写入交易流水表"""',
         '        """Deposit funds - Increase account balance and write to transaction log"""'),

        # Line 1727
        ('    def withdraw_funds(self, amount: float, note: str = \'\') -> tuple:',
         '    def withdraw_funds(self, amount: float, note: str = \'\') -> tuple:'),
        ('        """出金 - 从账户提取资金"""',
         '        """Withdraw funds - Extract funds from account"""'),

        # Line 1774
        ('    def get_fund_transactions(self, limit: int = 100) -> List[Dict]:',
         '    def get_fund_transactions(self, limit: int = 100) -> List[Dict]:'),
        ('        """获取资金变动记录 - 从数据库获取"""',
         '        """Get fund transaction records - Retrieved from database"""'),

        # Line 1807
        ('    def clear_all_data(self) -> bool:',
         '    def clear_all_data(self) -> bool:'),
        ('        """\n        彻底清空所有数据 - 用于修复数据错误\n        注意：此操作不可逆，请谨慎使用\n        """',
         '        """\n        Clear all data completely - Used to fix data errors\n        Note: This operation is irreversible, use with caution\n        """'),

        # Line 1864
        ('    def clear_trading_history(self) -> bool:',
         '    def clear_trading_history(self) -> bool:'),
        ('        """\n        清理交易历史记录 - 用于修复数据错误\n        注意：此操作不可逆，请谨慎使用\n        """',
         '"""Clear trading history - Used to fix data errors\n        Note: This operation is irreversible, use with caution\n        """'),

        # Line 1874
        ('    def save_to_database(self) -> bool:',
         '    def save_to_database(self) -> bool:'),
        ('        """\n        保存当前交易引擎状态到数据库 - 统一原子性保存机制\n\n        确保所有数据同步成功：\n        - 开仓交易 (trades表)\n        - 历史交易 (trades表)\n        - 资金变动 (fund_transactions表)\n        - 系统状态 (system_state表)\n\n        如果任何环节失败，所有操作都会回滚，保证数据一致性\n        """',
         '        """\n        Save current trading engine state to database - Unified atomic save mechanism\n\n        Ensure all data synchronized successfully:\n        - Open positions (trades table)\n        - Historical trades (trades table)\n        - Fund transactions (fund_transactions table)\n        - System state (system_state table)\n\n        If any operation fails, all operations will rollback to ensure data consistency\n        """'),

        # Line 1918
        ('    def load_from_database(self) -> bool:',
         '    def load_from_database(self) -> bool:'),
        ('        """从数据库加载交易引擎状态"""',
         '        """Load trading engine state from database"""'),

        # Line 1932
        ('    def get_database_statistics(self) -> Optional[Dict]:',
         '    def get_database_statistics(self) -> Optional[Dict]:'),
        ('        """获取数据库统计信息"""',
         '        """Get database statistics"""'),

        # Line 1943
        ('    def backup_to_database(self) -> bool:',
         '    def backup_to_database(self) -> bool:'),
        ('        """备份当前状态到数据库（后台自动调用）"""',
         '        """Backup current state to database (auto-called in background)"""'),

        # Line 1947
        ('    def periodic_backup(self):',
         '    def periodic_backup(self):'),
        ('        """定期备份（每10分钟）"""',
         '        """Periodic backup (every 10 minutes)"""'),

        # Line 1955
        ('    def start_periodic_backup(self):',
         '    def start_periodic_backup(self):'),
        ('        """启动定期备份线程"""',
         '        """Start periodic backup thread"""'),

        # Line 1962
        ('    def _atomic_position_check_and_limit(self, signal, max_positions: int) -> bool:',
         '    def _atomic_position_check_and_limit(self, signal, max_positions: int) -> bool:'),
        ('        """\n        🔥 多实例并发控制：使用数据库原子操作检查并限制仓位数量\n        使用BEGIN IMMEDIATE事务确保多实例之间的仓位限制正确\n        增强版：增加了更严格的检查和锁机制\n        """',
         '        """\n        🔥 Multi-instance concurrency control: Use database atomic operations to check and limit position count\n        Use BEGIN IMMEDIATE transaction to ensure correct position limits between multiple instances\n        Enhanced version: Added stricter checks and lock mechanisms\n        """'),
    ]

    # Apply replacements
    for old, new in replacements:
        if old in content:
            content = content.replace(old, new)
            print(f"Replaced: {old[:50]}...")

    # Write back
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)

    print("\nAll encoding issues fixed!")

if __name__ == '__main__':
    fix_trading_engine()
