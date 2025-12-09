import os
import time
from datetime import datetime
import threading
import sqlite3
from contextlib import contextmanager
from flask import Flask, jsonify, request
import ccxt

# 超轻量级配置 - 最小化资源使用
MAX_DB_CONNECTIONS = 1          # 仅1个数据库连接
API_REQUEST_INTERVAL = 10       # API请求间隔10秒
REAL_TIME_INTERVAL = 3000       # 实时数据更新间隔50分钟
HISTORICAL_UPDATE_INTERVAL = 43200  # 历史数据更新间隔12小时
MINIMUM_DATA_POINTS = 50        # 最小数据点数
MAX_MEMORY_USAGE_MB = 30        # 最大内存使用30MB

# 仅保留1个交易对以最大限度减少资源消耗
SUPPORTED_PAIRS = ['BTC/USDT']

# 全局数据存储 - 最小化
market_data = {}
last_update_time = 0

# 数据库文件路径
DATABASE_FILE = os.path.join('user_data', 'minimal_market.db')

# 简化的数据库连接管理
@contextmanager
def get_db_connection():
    conn = None
    try:
        conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False, timeout=3)
        conn.execute('PRAGMA journal_mode=WAL')
        conn.execute('PRAGMA synchronous=OFF')
        yield conn
    except Exception as e:
        print(f"数据库连接错误: {e}")
        if conn:
            conn.rollback()
        yield None
    finally:
        if conn:
            try:
                conn.close()
            except:
                pass

# 初始化最小化数据库
def initialize_database():
    try:
        os.makedirs('user_data', exist_ok=True)
        with get_db_connection() as conn:
            if conn:
                cursor = conn.cursor()
                cursor.execute('''
                CREATE TABLE IF NOT EXISTS minimal_realtime_data (
                    pair TEXT PRIMARY KEY,
                    price REAL,
                    bid REAL,
                    ask REAL,
                    timestamp INTEGER
                )
                ''')
                conn.commit()
    except Exception as e:
        print(f"数据库初始化错误: {e}")

# 加载数据 - 最小化

def load_minimal_data():
    try:
        with get_db_connection() as conn:
            if conn:
                cursor = conn.cursor()
                cursor.execute("SELECT pair, price, bid, ask, timestamp FROM minimal_realtime_data WHERE pair = ?", 
                             (SUPPORTED_PAIRS[0],))
                row = cursor.fetchone()
                if row:
                    return {
                        'price': row[1],
                        'bid': row[2],
                        'ask': row[3],
                        'timestamp': row[4]
                    }
    except:
        pass
    return None

# 保存数据 - 最小化
def save_minimal_data(data):
    try:
        with get_db_connection() as conn:
            if conn and conn is not None:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT OR REPLACE INTO minimal_realtime_data VALUES (?, ?, ?, ?, ?)",
                    (SUPPORTED_PAIRS[0], data['price'], data['bid'], data['ask'], data['timestamp'])
                )
                conn.commit()
    except Exception as e:
        print(f"保存数据错误: {e}")

# 检查内存使用 - 简化版
def check_memory_usage():
    try:
        import psutil
        process = psutil.Process(os.getpid())
        return process.memory_info().rss / (1024 * 1024)
    except:
        return 0

# 资源限制检查
def should_throttle():
    mem_usage = check_memory_usage()
    if mem_usage > MAX_MEMORY_USAGE_MB:
        print(f"内存使用过高: {mem_usage:.2f}MB")
        return True
    return False

# 最小化的交易所连接
exchange = None
def initialize_exchange():
    global exchange
    try:
        exchange = ccxt.binance({
            'enableRateLimit': True,
            'timeout': 30000,
            'rateLimit': 1000,
        })
    except Exception as e:
        print(f"交易所初始化错误: {e}")

# 最小化的数据采集函数
def fetch_real_time_data():
    if exchange is None or should_throttle():
        return None
    
    try:
        pair = SUPPORTED_PAIRS[0]
        ticker = exchange.fetch_ticker(pair)
        
        result = {
            'price': ticker.get('last'),
            'bid': ticker.get('bid'),
            'ask': ticker.get('ask'),
            'timestamp': ticker.get('timestamp', int(time.time() * 1000))
        }
        
        # 保存到数据库
        save_minimal_data(result)
        return result
    except Exception as e:
        print(f"获取数据错误: {e}")
        time.sleep(API_REQUEST_INTERVAL * 2)
        return None

# 最小化的数据更新线程
def data_updater_thread():
    print("启动超轻量级数据更新线程")
    initialize_exchange()
    
    while True:
        if should_throttle():
            time.sleep(60)  # 内存过高时暂停1分钟
            continue
        
        data = fetch_real_time_data()
        if data:
            global market_data, last_update_time
            market_data[SUPPORTED_PAIRS[0]] = data
            last_update_time = int(time.time())
            print(f"更新数据时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # 强制垃圾回收
        import gc
        gc.collect()
        
        # 长时间休眠以减少CPU使用
        time.sleep(REAL_TIME_INTERVAL)

# 创建超轻量级Flask应用
app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False
app.config['JSONIFY_MIMETYPE'] = 'application/json'

# 最小化的API端点
@app.route('/', methods=['GET'])
def index():
    return jsonify({
        'status': 'ultra-lightweight-service-running',
        'supported_pair': SUPPORTED_PAIRS[0],
        'last_update': datetime.fromtimestamp(last_update_time).strftime('%Y-%m-%d %H:%M:%S') if last_update_time else 'never'
    })

@app.route('/api/v1/market/price', methods=['GET'])
def get_price():
    if SUPPORTED_PAIRS[0] in market_data:
        return jsonify(market_data[SUPPORTED_PAIRS[0]])
    
    # 如果内存中没有数据，尝试从数据库加载
    saved_data = load_minimal_data()
    if saved_data:
        market_data[SUPPORTED_PAIRS[0]] = saved_data
        return jsonify(saved_data)
    
    return jsonify({'error': '暂无数据'}), 404

@app.route('/api/v1/market/status', methods=['GET'])
def get_status():
    mem_usage = check_memory_usage()
    return jsonify({
        'service_status': 'running',
        'memory_usage_mb': f"{mem_usage:.2f}",
        'supported_pairs': SUPPORTED_PAIRS,
        'update_interval_seconds': REAL_TIME_INTERVAL
    })

# 禁用Flask的详细日志，减少I/O
import logging
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)

if __name__ == '__main__':
    print("启动超轻量级数据服务...")
    print(f"服务地址: http://127.0.0.1:8081")
    print(f"仅支持交易对: {SUPPORTED_PAIRS[0]}")
    print(f"数据更新间隔: {REAL_TIME_INTERVAL/60:.0f}分钟")
    
    # 初始化数据库
    initialize_database()
    
    # 尝试加载已保存的数据
    saved_data = load_minimal_data()
    if saved_data:
        market_data[SUPPORTED_PAIRS[0]] = saved_data
        print("已加载保存的数据")
    
    # 启动数据更新线程
    thread = threading.Thread(target=data_updater_thread, daemon=True)
    thread.start()
    
    # 启动Flask服务器，使用最小配置
    app.run(
        host='127.0.0.1',
        port=8081,
        debug=False,
        threaded=False,  # 单线程模式
        processes=1,     # 单进程模式
        use_reloader=False
    )