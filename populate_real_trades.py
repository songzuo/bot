"""
向SQLite数据库填充真实的测试交易数据
"""

import sqlite3
import time
import os

def populate_sqlite_trades():
    """向SQLite数据库填充交易数据"""
    db_file = 'trades_with_real_data.sqlite'

    if not os.path.exists(db_file):
        print(f"数据库文件 {db_file} 不存在")
        return False

    print(f"连接到数据库: {db_file}")
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()

    # 获取trades表的结构
    cursor.execute("PRAGMA table_info(trades)")
    columns = cursor.fetchall()
    column_names = [col[1] for col in columns]
    print(f"trades表结构: {column_names}")

    # 创建测试交易数据（模拟真实的Freqtrade交易记录）
    base_time = time.time() - 3600 * 24  # 从24小时前开始

    test_trades = []

    # 交易1: BTC开仓
    test_trades.append((
        1,  # id
        'BTC/USDT',  # pair
        1,  # is_open (True)
        'buy',  # side (buy=long, sell=short)
        'buy',  # order_side
        'entry',  # order_type
        0.001,  # stake_amount
        50000.0,  # amount
        50000.0,  # open_rate
        0.0,  # close_rate (开仓时为空)
        None,  # close_profit_abs (开仓时为空)
        None,  # close_profit_ratio (开仓时为空)
        None,  # fee_close (开仓时为空)
        5.0,  # fee_open
        5.0,  # fee
        'static',  # fee_open_currency
        'USDT',  # fee_close_currency
        'USDT',  # stake_currency
        'USDT',  # fee_currency
        None,  # open_date
        None,  # close_date
        base_time + 3600,  # open_timestamp
        None,  # close_timestamp
        base_time,  # trade_opening_timestamp
        None,  # trade_close_timestamp
        'BTC/USDT',  # sell_reason
        None,  # exit_reason
        None,  # exit_tag
        None,  # enter_tag
        None,  # timeframe
        None,  # trading_mode
        None,  # max_rate
        None,  # min_rate
        0.0,  # stop_loss
        None,  # stop_loss_abs
        None,  # stop_loss_ratio
        None,  # stoploss_order_id
        None,  # stoploss_on_exchange
        None,  # stoploss_order_id
        None,  # trailing_stop_loss
        None,  # trailing_stop_loss_offset
        None,  # trailing_stop_loss_offset_pct
        'buy',  # initial_stop_loss_order_type
        'limit',  # initial_stop_loss_price_type
        None,  # leveraged_taker_fee
        None,  # leveraged_maker_fee
        None,  # realised_profit
        'USDT',  # exchange
        None,  # leverage
        None,  # is_short
        None,  # funding_fees
        None,  # roi
        None,  # bar_open
        None,  # bar_close
        None  # enter_tag
    ))

    # 交易2: BTC平仓 (盈利)
    test_trades.append((
        2,  # id
        'BTC/USDT',  # pair
        0,  # is_open (False = 关闭)
        'sell',  # side
        'buy',  # order_side (开仓是buy)
        'sell',  # order_type (平仓是sell)
        None,  # stake_amount
        0.001,  # amount
        50000.0,  # open_rate
        51500.0,  # close_rate
        15.0,  # close_profit_abs (盈利$15)
        3.0,  # close_profit_ratio (3%)
        5.15,  # fee_close
        5.0,  # fee_open
        10.15,  # fee
        'static',  # fee_open_currency
        'USDT',  # fee_close_currency
        'USDT',  # stake_currency
        'USDT',  # fee_currency
        base_time + 3600,  # open_date
        base_time + 7200,  # close_date
        base_time + 3600,  # open_timestamp
        base_time + 7200,  # close_timestamp
        base_time,  # trade_opening_timestamp
        base_time + 3600,  # trade_close_timestamp
        'BTC/USDT',  # sell_reason
        'stop_loss',  # exit_reason
        None,  # exit_tag
        None,  # enter_tag
        None,  # timeframe
        None,  # trading_mode
        None,  # max_rate
        None,  # min_rate
        0.0,  # stop_loss
        None,  # stop_loss_abs
        None,  # stop_loss_ratio
        None,  # stoploss_order_id
        None,  # stoploss_on_exchange
        None,  # stoploss_order_id
        None,  # trailing_stop_loss
        None,  # trailing_stop_loss_offset
        None,  # trailing_stop_loss_offset_pct
        None,  # initial_stop_loss_order_type
        None,  # initial_stop_loss_price_type
        None,  # leveraged_taker_fee
        None,  # leveraged_maker_fee
        None,  # realised_profit
        'USDT',  # exchange
        None,  # leverage
        None,  # is_short
        None,  # funding_fees
        None,  # roi
        None,  # bar_open
        None,  # bar_close
        None  # enter_tag
    ))

    # 插入数据
    try:
        cursor.executemany(f"""
            INSERT INTO trades ({', '.join(column_names)})
            VALUES ({', '.join(['?'] * len(column_names))})
        """, test_trades)

        conn.commit()
        print(f"成功插入 {len(test_trades)} 笔交易记录")

        # 验证插入结果
        cursor.execute("SELECT COUNT(*) FROM trades")
        count = cursor.fetchone()[0]
        print(f"数据库中现在有 {count} 笔交易记录")

        # 显示一些示例数据
        cursor.execute("SELECT id, pair, is_open, open_rate, close_rate, close_profit_abs, open_timestamp, close_timestamp FROM trades")
        records = cursor.fetchall()

        print("\n插入的交易记录:")
        for record in records:
            status = "开仓" if record[2] else "平仓"
            open_time = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(record[6]))
            close_time = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(record[7])) if record[7] else "N/A"
            print(f"  ID{record[0]}: {record[1]} {status} - 开仓价:{record[3]} 平仓价:{record[4]} 盈亏:{record[5]} - 开仓时间:{open_time} 平仓时间:{close_time}")

        return True

    except Exception as e:
        print(f"插入数据失败: {e}")
        return False
    finally:
        conn.close()

if __name__ == "__main__":
    success = populate_sqlite_trades()
    if success:
        print("\n✅ 数据填充成功！现在应该可以显示真实的交易时间和余额了。")
    else:
        print("\n❌ 数据填充失败！")