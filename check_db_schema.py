#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查数据库表结构
"""

import sqlite3

DB_FILE = 'intelligent_trading_system.db'

def check_schema():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # 检查system_state表结构
    print("system_state表结构:")
    cursor.execute("PRAGMA table_info(system_state)")
    for row in cursor.fetchall():
        print("  {}".format(row))

    # 检查fund_transactions表结构
    print("\nfund_transactions表结构:")
    cursor.execute("PRAGMA table_info(fund_transactions)")
    for row in cursor.fetchall():
        print("  {}".format(row))

    # 检查trades表结构
    print("\ntrades表结构:")
    cursor.execute("PRAGMA table_info(trades)")
    for row in cursor.fetchall():
        print("  {}".format(row))

    conn.close()

if __name__ == "__main__":
    check_schema()
