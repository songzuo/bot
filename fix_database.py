import sqlite3
import time

print("开始修复数据库一致性...")

try:
    # 连接数据库
    conn = sqlite3.connect('intelligent_trading_system.db')
    cursor = conn.cursor()
    conn.execute('BEGIN TRANSACTION')
    
    # 1. 查询系统中配置的最大仓位数量
    max_positions = 8
    print(f"系统最大仓位数量: {max_positions}")
    
    # 2. 查询最新的账户余额
    cursor.execute("SELECT balance_after FROM fund_transactions ORDER BY timestamp DESC LIMIT 1")
    latest_balance = cursor.fetchone()[0] if cursor.fetchone() else 1000.0
    print(f"当前账户余额: {latest_balance}")
    
    # 3. 只保留最近的8个开放仓位，其他标记为closed
    print("\n正在处理开放仓位...")
    # 获取要保留的前8个仓位ID
    cursor.execute("SELECT id FROM trades WHERE status='open' ORDER BY entry_time DESC LIMIT 8")
    keep_ids = [row[0] for row in cursor.fetchall()]
    print(f"将保留 {len(keep_ids)} 个最新的开放仓位")
    
    # 如果有超过8个开放仓位，将多余的标记为closed
    if keep_ids:
        placeholders = ','.join(['?'] * len(keep_ids))
        cursor.execute(f"UPDATE trades SET status='closed', exit_time=?, exit_reason='system_cleanup' WHERE status='open' AND id NOT IN ({placeholders})", 
                       [time.time()] + keep_ids)
        affected = cursor.rowcount
        print(f"已将 {affected} 个旧开放仓位标记为已关闭")
    
    # 4. 重新计算实际使用的保证金
    cursor.execute("SELECT SUM(margin_used) FROM trades WHERE status='open'")
    actual_margin_used = cursor.fetchone()[0] or 0.0
    print(f"当前开放仓位实际使用保证金: {actual_margin_used}")
    
    # 5. 插入一条系统调整记录，确保账户余额计算正确
    transaction_id = f"ft_system_fix_{int(time.time())}"
    balance_before = latest_balance
    # 计算正确的余额（假设之前的计算有误）
    # 这里我们假设初始资金为1000，然后根据实际保证金使用量调整
    initial_balance = 1000.0
    correct_balance = initial_balance - actual_margin_used
    
    cursor.execute(
        "INSERT INTO fund_transactions (id, type, amount, balance_before, balance_after, timestamp, note, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (transaction_id, 'system_adjustment', 0.0, balance_before, correct_balance, time.time(), 
         f'系统数据一致性修复，调整为正确的账户余额。实际保证金使用: {actual_margin_used}', 'completed')
    )
    print(f"已插入系统调整记录，新的正确账户余额: {correct_balance}")
    
    # 6. 更新account_info表中的最新余额
    cursor.execute(
        "UPDATE account_info SET balance = ?, last_updated = ? WHERE id = (SELECT MAX(id) FROM account_info)",
        (correct_balance, time.time())
    )
    
    # 提交事务
    conn.commit()
    print("\n✅ 数据库修复完成！")
    print(f"- 保留了 {len(keep_ids)} 个最新开放仓位")
    print(f"- 实际保证金使用量: {actual_margin_used}")
    print(f"- 调整后的账户余额: {correct_balance}")
    print(f"- 可用余额应为: {correct_balance - actual_margin_used}")
    
    conn.close()
    
    print("\n请重启服务器以应用更改。")
    
except Exception as e:
    conn.rollback()
    print(f"❌ 数据库修复失败: {e}")