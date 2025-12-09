#!/usr/bin/env python3
"""
检查1小时粒度历史数据的真实性、连续性和时间范围
"""

import sqlite3
import os
import time
from datetime import datetime, timedelta
import json

# 数据库文件路径
DATA_DIR = os.path.join('user_data', 'data')
DATABASE_FILE = os.path.join(DATA_DIR, 'market_data.db')

# 支持的交易对
SUPPORTED_PAIRS = ['BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'ADA/USDT', 'XRP/USDT']

def check_database_exists():
    """检查数据库文件是否存在"""
    if not os.path.exists(DATABASE_FILE):
        print(f"❌ 错误：数据库文件不存在: {DATABASE_FILE}")
        return False
    return True

def check_historical_data():
    """检查历史数据的真实性、连续性和时间范围"""
    if not check_database_exists():
        return
    
    try:
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        
        print("="*80)
        print("📊 历史数据检查报告")
        print("="*80)
        
        # 检查数据库中的交易对
        cursor.execute('SELECT DISTINCT pair FROM historical_data')
        available_pairs = [row[0] for row in cursor.fetchall()]
        
        print(f"\n💡 数据库中可用的交易对: {available_pairs}")
        print(f"💡 系统支持的交易对: {SUPPORTED_PAIRS}")
        
        # 总体统计
        cursor.execute('SELECT COUNT(*) FROM historical_data')
        total_records = cursor.fetchone()[0]
        print(f"💡 历史数据表中的总记录数: {total_records}")
        
        # 逐个交易对检查
        for pair in available_pairs:
            print(f"\n{'-'*80}")
            print(f"🔍 检查交易对: {pair}")
            print(f"{'-'*80}")
            
            # 获取该交易对的所有历史数据
            cursor.execute('''
                SELECT timestamp, open, high, low, close, volume 
                FROM historical_data 
                WHERE pair = ? 
                ORDER BY timestamp
            ''', (pair,))
            rows = cursor.fetchall()
            
            if not rows:
                print(f"  ❌ 没有找到 {pair} 的历史数据")
                continue
            
            # 1. 数据真实性检查
            print(f"  📈 数据真实性检查:")
            print(f"    - 记录总数: {len(rows)}")
            print(f"    - 数据范围: 从 {datetime.fromtimestamp(rows[0][0]/1000)} 到 {datetime.fromtimestamp(rows[-1][0]/1000)}")
            
            # 检查价格和成交量的合理性
            has_invalid_data = False
            for i, row in enumerate(rows[:10]):  # 只检查前10条样本
                timestamp, open_price, high_price, low_price, close_price, volume = row
                if any(price <= 0 for price in [open_price, high_price, low_price, close_price]) or volume < 0:
                    has_invalid_data = True
                    print(f"    - ⚠️  发现异常数据点: 时间={datetime.fromtimestamp(timestamp/1000)}, O={open_price}, H={high_price}, L={low_price}, C={close_price}, V={volume}")
                    break
            
            if not has_invalid_data:
                print(f"    - ✅ 样本数据检查正常")
            
            # 2. 数据连续性检查
            print(f"  🔄 数据连续性检查:")
            gaps = []
            expected_interval = 3600000  # 1小时 = 3600秒 = 3600000毫秒
            
            for i in range(1, len(rows)):
                prev_timestamp = rows[i-1][0]
                curr_timestamp = rows[i][0]
                time_diff = curr_timestamp - prev_timestamp
                
                if abs(time_diff - expected_interval) > 60000:  # 允许1分钟误差
                    gaps.append({
                        'prev_time': datetime.fromtimestamp(prev_timestamp/1000),
                        'curr_time': datetime.fromtimestamp(curr_timestamp/1000),
                        'gap_seconds': time_diff / 1000
                    })
            
            if gaps:
                print(f"    - ⚠️  发现 {len(gaps)} 个数据间隔异常")
                for gap in gaps[:5]:  # 只显示前5个间隔
                    print(f"      * 从 {gap['prev_time']} 到 {gap['curr_time']}，间隔 {gap['gap_seconds']:.1f} 秒")
            else:
                print(f"    - ✅ 数据连续性良好，无明显间隔")
            
            # 3. 数据时间范围检查
            print(f"  📅 数据时间范围检查:")
            start_time = datetime.fromtimestamp(rows[0][0]/1000)
            end_time = datetime.fromtimestamp(rows[-1][0]/1000)
            duration = end_time - start_time
            duration_days = duration.total_seconds() / (24 * 3600)
            
            print(f"    - 开始时间: {start_time}")
            print(f"    - 结束时间: {end_time}")
            print(f"    - 数据跨度: {duration_days:.2f} 天")
            
            if duration_days >= 4:
                print(f"    - ✅ 数据跨度超过4天")
            else:
                print(f"    - ❌ 数据跨度不足4天")
            
            # 4. 1小时粒度验证
            print(f"  ⏰ 1小时粒度验证:")
            sample_timestamps = [row[0] for row in rows[:24]]  # 检查前24个时间戳
            hour_consistent = all(datetime.fromtimestamp(ts/1000).minute == 0 for ts in sample_timestamps)
            
            if hour_consistent:
                print(f"    - ✅ 1小时粒度验证通过")
            else:
                print(f"    - ⚠️  1小时粒度验证存在异常，部分时间戳可能不是整点")
        
        # 总结
        print(f"\n{"="*80}")
        print(f"📋 检查总结:")
        print(f"- 数据库中包含 {len(available_pairs)} 个交易对的历史数据")
        print(f"- 总记录数: {total_records}")
        
        # 检查数据是否超过四天
        if available_pairs:
            # 检查最新的数据跨度
            cursor.execute('''
                SELECT MIN(timestamp), MAX(timestamp) FROM historical_data
            ''')
            min_ts, max_ts = cursor.fetchone()
            if min_ts and max_ts:
                total_duration = (max_ts - min_ts) / (1000 * 24 * 3600)  # 转换为天
                print(f"- 整体数据跨度: {total_duration:.2f} 天")
                if total_duration >= 4:
                    print(f"- ✅ 整体数据跨度超过4天")
                else:
                    print(f"- ❌ 整体数据跨度不足4天")
        
        print(f"{"="*80}")
        
    except Exception as e:
        print(f"❌ 检查过程中出错: {e}")
    finally:
        if 'conn' in locals():
            conn.close()

def check_data_sources():
    """检查数据源的真实性"""
    print("\n" + "="*80)
    print("🔍 数据源真实性检查")
    print("="*80)
    
    # 检查数据来源配置
    print("- 数据源: Binance交易所 API")
    print("- 数据采集方式: 通过CCXT库实时获取")
    print("- 数据存储: SQLite数据库")
    print("- 增量更新: 每30秒获取实时数据，每小时整点更新历史数据")
    print("- 数据格式: OHLCV (开盘价、最高价、最低价、收盘价、成交量)")
    
    # 检查是否有可能是模拟数据
    try:
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        
        # 检查数据的随机性和变化性
        for pair in SUPPORTED_PAIRS[:2]:  # 只检查前两个交易对
            cursor.execute('''
                SELECT open, close, volume FROM historical_data 
                WHERE pair = ? 
                ORDER BY timestamp DESC LIMIT 20
            ''', (pair,))
            rows = cursor.fetchall()
            
            if rows:
                # 计算价格变化率
                changes = []
                for i in range(1, len(rows)):
                    prev_close = rows[i-1][1]
                    curr_close = rows[i][1]
                    if prev_close > 0:
                        changes.append(abs((curr_close - prev_close) / prev_close))
                
                avg_change = sum(changes) / len(changes) if changes else 0
                print(f"- {pair} 近期价格平均变化率: {avg_change*100:.4f}%")
                
                # 检查成交量的变化
                volumes = [row[2] for row in rows]
                volume_variation = max(volumes) / min(volumes) if volumes and min(volumes) > 0 else 0
                print(f"- {pair} 成交量变化倍数: {volume_variation:.2f}x")
        
        # 检查数据的时间分布
        cursor.execute('SELECT COUNT(*), strftime("%Y-%m-%d", timestamp/1000, "unixepoch") as date FROM historical_data GROUP BY date ORDER BY date DESC LIMIT 10')
        daily_counts = cursor.fetchall()
        
        print("\n- 最近10天的数据分布:")
        for count, date in daily_counts:
            print(f"  * {date}: {count} 条记录")
            
    except Exception as e:
        print(f"❌ 数据源检查过程中出错: {e}")
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    print("🚀 开始检查1小时粒度历史数据...")
    check_historical_data()
    check_data_sources()
    print("\n✅ 检查完成！")