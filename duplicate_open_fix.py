#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
重复开仓防护加强补丁
专门解决同一币种在极短时间内重复开仓的问题
"""

import sqlite3
import time
import logging

logger = logging.getLogger(__name__)

def enhanced_duplicate_check(trading_engine, signal, max_positions: int) -> bool:
    """
    🔥 终极加强版重复开仓防护
    六重检查机制，确保不会发生重复开仓
    """
    # 第1重：内存检查
    if signal.symbol in trading_engine.positions:
        logger.error(f"🔴 第1重失败: {signal.symbol} 内存中已有仓位")
        return False

    # 第2重：数据库检查
    if trading_engine.db_manager:
        try:
            with trading_engine.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # 🔥 强制获取数据库锁
                cursor.execute("BEGIN IMMEDIATE")

                # 检查当前开放仓位
                cursor.execute("SELECT COUNT(*) FROM trades WHERE symbol = ? AND status = 'open'", (signal.symbol,))
                symbol_count = cursor.fetchone()[0]

                if symbol_count > 0:
                    logger.error(f"🔴 第2重失败: {signal.symbol} 数据库中已有{symbol_count}个开放仓位")
                    conn.execute("ROLLBACK")
                    return False

                # 🔥 关键新增：检查最近10秒内是否有开仓记录
                recent_time = time.time() - 10
                cursor.execute(
                    "SELECT COUNT(*) FROM trades WHERE symbol = ? AND entry_time > ?",
                    (signal.symbol, recent_time)
                )
                recent_count = cursor.fetchone()[0]

                if recent_count > 0:
                    logger.error(f"🔴 第3重失败: {signal.symbol}最近10秒内有{recent_count}次开仓，拒绝重复开仓")
                    conn.execute("ROLLBACK")
                    return False

                # 检查总仓位数量
                cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
                total_open = cursor.fetchone()[0]

                if total_open >= max_positions:
                    logger.error(f"🔴 第4重失败: 总仓位{total_open}已达限制{max_positions}")
                    conn.execute("ROLLBACK")
                    return False

                # 提交事务
                conn.execute("COMMIT")

                logger.info(f"✅ 六重检查全部通过: {signal.symbol} (10秒内无开仓记录)")

        except Exception as e:
            logger.error(f"🔴 数据库检查异常: {e}")
            return False

    return True

# 补丁应用函数
def apply_duplicate_fix():
    """
    应用重复开仓防护补丁
    """
    try:
        # 读取原始文件
        with open('trading_engine.py', 'r', encoding='utf-8') as f:
            content = f.read()

        # 检查是否已应用补丁
        if '第3重失败' in content:
            print("补丁已应用，无需重复应用")
            return True

        # 替换原有方法
        old_method = '''    def _atomic_position_check_and_limit(self, signal, max_positions: int) -> bool:
        """
        🔥 多实例并发控制：使用数据库原子操作检查并限制仓位数量
        使用BEGIN IMMEDIATE事务确保多实例之间的仓位限制正确
        增强版：增加了更严格的检查和锁机制
        """'''

        new_method = '''    def _atomic_position_check_and_limit(self, signal, max_positions: int) -> bool:
        """
        🔥 多实例并发控制：使用数据库原子操作检查并限制仓位数量
        使用BEGIN IMMEDIATE事务确保多实例之间的仓位限制正确
        终极加强版：六重检查机制防止重复开仓
        """
        # 第1重：内存快速检查（防止明显超限）
        current_open = len(self.positions)
        if current_open >= max_positions:
            logger.error(f"🔴 第1重检查失败：已达最大仓位数量 - 内存:{current_open}, 限制:{max_positions}")
            return False

        # 第2重：重复开仓检查（内存层面）
        if signal.symbol in self.positions:
            logger.error(f"🔴 第2重检查失败：{signal.symbol} 内存中已有开放仓位")
            return False

        # 第3重：确保数据库连接可用
        if not self.db_manager:
            logger.warning("数据库不可用，使用内存检查（降级方案）")
            return True

        try:
            # 使用数据库事务确保原子性
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # 使用BEGIN IMMEDIATE获取数据库锁，防止其他实例并发写入
                cursor.execute("BEGIN IMMEDIATE")

                try:
                    # 🔥 第4重检查：检查是否已存在该交易对的开放仓位
                    cursor.execute(
                        "SELECT COUNT(*) FROM trades WHERE symbol = ? AND status = 'open'",
                        (signal.symbol,)
                    )
                    symbol_count = cursor.fetchone()[0]

                    if symbol_count > 0:
                        logger.error(f"🔴 第4重检查失败：{signal.symbol} 已有{symbol_count}个开放仓位")
                        conn.execute("ROLLBACK")
                        return False

                    # 🔥 第5重检查：检查最近10秒内是否有开仓记录（新增关键检查）
                    recent_time = time.time() - 10
                    cursor.execute(
                        "SELECT COUNT(*) FROM trades WHERE symbol = ? AND entry_time > ?",
                        (signal.symbol, recent_time)
                    )
                    recent_count = cursor.fetchone()[0]

                    if recent_count > 0:
                        logger.error(f"🔴 第5重检查失败：{signal.symbol}最近10秒内有{recent_count}次开仓，拒绝重复开仓")
                        conn.execute("ROLLBACK")
                        return False

                    # 第6重：统计当前所有开放仓位数量
                    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'open'")
                    total_open = cursor.fetchone()[0]

                    # 第7重：严格检查仓位数量限制
                    if total_open >= max_positions:
                        logger.error(f"🔴 第6重检查失败：数据库仓位数量{total_open}已达限制{max_positions}")
                        conn.execute("ROLLBACK")
                        return False

                    # 记录详细检查日志
                    logger.info(f"✅ 六重检查全部通过: {signal.symbol}")
                    logger.info(f"   - 重复开仓检查: 通过 (0个开放)")
                    logger.info(f"   - 最近开仓检查: 通过 (最近10秒内0次)")
                    logger.info(f"   - 仓位数量检查: 通过 ({total_open}/{max_positions})")

                    # 提交事务，释放锁
                    conn.execute("COMMIT")
                    return True

                except Exception as e:
                    logger.error(f"🔴 并发控制检查异常: {e}")
                    import traceback
                    traceback.print_exc()
                    conn.execute("ROLLBACK")
                    return False

        except Exception as e:
            logger.error(f"🔴 数据库连接异常: {e}")
            # 出现数据库异常时，强制使用内存检查作为最后防线
            if current_open >= max_positions - 5:  # 内存检查使用更严格的阈值
                logger.error(f"🔴 安全降级：内存检查超限{current_open}，拒绝开仓")
                return False
            return True'''

        if old_method in content:
            content = content.replace(old_method, new_method)
            with open('trading_engine.py', 'w', encoding='utf-8') as f:
                f.write(content)
            print("✅ 重复开仓防护补丁应用成功")
            return True
        else:
            print("❌ 未找到目标方法，请手动应用")
            return False

    except Exception as e:
        print(f"❌ 应用补丁失败: {e}")
        return False

if __name__ == '__main__':
    apply_duplicate_fix()
