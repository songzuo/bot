import json
import os
import time
from datetime import datetime, timedelta
import threading
import ccxt
import logging
import sqlite3
import requests
import urllib3
from contextlib import contextmanager
from flask import Flask, jsonify, request, render_template_string, send_from_directory

# 资源优化配置参数 - 适配Web界面的轻量级设置
MAX_DB_CONNECTIONS = 1   # 最大数据库连接数
MAX_RETRY_ATTEMPTS = 1   # API请求最大重试次数
API_TIMEOUT = 5          # API请求超时时间（秒）
RETRY_DELAY = 5          # 重试延迟（秒）
MAX_WORKERS = 1          # 最大线程数
BATCH_SIZE = 2           # 每批处理的交易对数量
MAX_CONCURRENT_API_REQUESTS = 1  # 最大并发API请求数
API_REQUEST_INTERVAL = 3  # API请求间隔（秒）
DB_BATCH_SIZE = 20       # 数据库批量写入大小
MAX_MEMORY_USAGE_MB = 100  # 最大内存使用限制（MB）- 增加以支持Web界面
MAX_PAIRS_PER_RUN = 3    # 单次运行处理的最大交易对数量
HIGH_PRIORITY_PAIRS = 3  # 高优先级交易对数量
HISTORICAL_BATCH_SIZE = 2  # 历史数据批处理大小
MAX_DATA_POINTS_PER_PAIR = 300  # 每个交易对保留的最大数据点数量
MAX_CACHE_SIZE = 5       # 缓存的最大交易对数量
MAX_THREADS = 1          # 线程池大小
EXCHANGE_BATCH_SIZE = 2  # 交易所批量请求大小
REAL_TIME_INTERVAL = 1200  # 实时数据采集间隔（秒）- 20分钟
MIN_REAL_TIME_INTERVAL = 600  # 最小实时数据采集间隔 - 10分钟
MAX_REAL_TIME_INTERVAL = 1800  # 最大实时数据采集间隔 - 30分钟

# 数据库连接池类 - 极度简化
class DatabaseConnectionPool:
    def __init__(self, db_path, max_connections=MAX_DB_CONNECTIONS):
        self.db_path = db_path
        self.max_connections = max_connections
        self.connections = []
        self.lock = threading.RLock()
    
    def get_connection(self):
        with self.lock:
            if self.connections:
                return self.connections.pop()
            # 创建单个连接
            try:
                conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=5)
                conn.execute('PRAGMA journal_mode=WAL')
                conn.execute('PRAGMA synchronous=OFF')
                return conn
            except Exception as e:
                print(f"数据库连接失败: {e}")
                return None
    
    def return_connection(self, conn):
        if conn:
            with self.lock:
                try:
                    conn.rollback()
                    if len(self.connections) < self.max_connections:
                        self.connections.append(conn)
                except:
                    pass
    
    def close_all_connections(self):
        with self.lock:
            for conn in self.connections:
                try:
                    conn.close()
                except:
                    pass
            self.connections.clear()

db_pool = None

# 数据库连接上下文管理器
@contextmanager
def get_db_connection():
    conn = None
    try:
        conn = db_pool.get_connection() if db_pool else None
        if not conn:
            conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False, timeout=5)
        yield conn
    finally:
        if db_pool:
            db_pool.return_connection(conn)
        elif conn:
            try:
                conn.close()
            except:
                pass

# API请求函数 - 极度简化
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
def make_api_request_with_retry(url, method='GET', headers=None, params=None, data=None, 
                              timeout=API_TIMEOUT, max_retries=MAX_RETRY_ATTEMPTS):
    for attempt in range(max_retries):
        try:
            response = requests.request(method, url, headers=headers, params=params, 
                                      data=data, timeout=timeout, verify=True)
            if response.status_code == 200:
                return response.json()
            time.sleep(RETRY_DELAY)
        except:
            if attempt < max_retries - 1:
                time.sleep(RETRY_DELAY)
    return None

# 日志配置 - 最小化日志
logging.basicConfig(level=logging.ERROR, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Flask应用初始化
app = Flask(__name__)
app.jinja_env.auto_reload = False  # 禁用自动重载以减少资源使用

# 静态文件目录配置
@app.route('/static/<path:filename>')
def serve_static(filename):
    # 直接返回静态内容，不使用静态文件目录以减少磁盘访问
    return send_from_directory(os.path.join(os.path.dirname(__file__), 'static'), filename)
app.config['JSONIFY_MIMETYPE'] = 'application/json'
app.config['JSON_SORT_KEYS'] = False

# 全局数据存储
market_data = {}
historical_data = {}
data_lock = threading.RLock()
CACHE = {}

# 内存使用监控
def check_memory_usage():
    try:
        import psutil
        process = psutil.Process(os.getpid())
        mem_info = process.memory_info()
        return mem_info.rss / (1024 * 1024)
    except:
        return 0

def should_throttle():
    mem_usage = check_memory_usage()
    if mem_usage > MAX_MEMORY_USAGE_MB:
        print(f"内存使用过高: {mem_usage:.2f}MB，开始节流")
        return True
    return False

# 交易所连接 - 最小配置
exchange = ccxt.binance({
    'enableRateLimit': True,
    'timeout': 15000,
    'rateLimit': 2000,
})

# 仅保留最核心的3个交易对
SUPPORTED_PAIRS = [
    'BTC/USDT', 'ETH/USDT', 'BNB/USDT'
]

# 数据文件路径
DATA_DIR = os.path.join('user_data', 'data')
DATABASE_FILE = os.path.join(DATA_DIR, 'market_data.db')

# 数据库初始化 - 最小化
def initialize_database():
    os.makedirs(DATA_DIR, exist_ok=True)
    global db_pool
    try:
        db_pool = DatabaseConnectionPool(DATABASE_FILE, max_connections=MAX_DB_CONNECTIONS)
        with get_db_connection() as conn:
            if conn:
                cursor = conn.cursor()
                cursor.execute('''
                CREATE TABLE IF NOT EXISTS historical_data (
                    pair TEXT NOT NULL,
                    timestamp INTEGER NOT NULL,
                    open REAL,
                    high REAL,
                    low REAL,
                    close REAL,
                    volume REAL,
                    PRIMARY KEY (pair, timestamp)
                )
                ''')
                cursor.execute('''
                CREATE TABLE IF NOT EXISTS realtime_data (
                    pair TEXT PRIMARY KEY,
                    price REAL,
                    bid REAL,
                    ask REAL,
                    change REAL,
                    volume REAL,
                    timestamp INTEGER,
                    last_updated INTEGER
                )
                ''')
                conn.commit()
    except Exception as e:
        print(f"数据库初始化失败: {e}")

# 数据库操作 - 简化版
def load_realtime_data_from_db():
    data = {}
    try:
        with get_db_connection() as conn:
            if conn:
                cursor = conn.cursor()
                cursor.execute("SELECT pair, price, bid, ask, change, volume, timestamp FROM realtime_data")
                for row in cursor.fetchall():
                    pair, price, bid, ask, change, volume, timestamp = row
                    data[pair] = {
                        'price': price,
                        'bid': bid,
                        'ask': ask,
                        'change': change,
                        'volume': volume,
                        'timestamp': timestamp
                    }
    except:
        pass
    return data

def save_historical_data_to_db(data):
    if not data:
        return
    try:
        with get_db_connection() as conn:
            if conn:
                cursor = conn.cursor()
                for pair, ohlcv_data in data.items():
                    for i in range(0, len(ohlcv_data), DB_BATCH_SIZE):
                        batch = ohlcv_data[i:i+DB_BATCH_SIZE]
                        if not batch:
                            continue
                        values = []
                        for item in batch:
                            if isinstance(item.get('timestamp'), (int, float)):
                                values.append((pair, item['timestamp'], item.get('open'), 
                                             item.get('high'), item.get('low'), item.get('close'), 
                                             item.get('volume')))
                        if values:
                            cursor.executemany(
                                "INSERT OR REPLACE INTO historical_data VALUES (?, ?, ?, ?, ?, ?, ?)",
                                values
                            )
                conn.commit()
    except:
        pass

def load_historical_data_from_db(pair=None, limit=200):
    data = {}
    try:
        with get_db_connection() as conn:
            if conn:
                cursor = conn.cursor()
                if pair:
                    cursor.execute(
                        "SELECT timestamp, open, high, low, close, volume FROM historical_data "
                        "WHERE pair = ? ORDER BY timestamp DESC LIMIT ?", 
                        (pair, limit)
                    )
                    rows = cursor.fetchall()
                    rows.reverse()
                    data[pair] = [{
                        'timestamp': row[0], 'open': row[1], 'high': row[2],
                        'low': row[3], 'close': row[4], 'volume': row[5]
                    } for row in rows]
    except:
        pass
    return data

# 数据采集函数 - 极度简化
def fetch_real_time_data(pairs=None):
    if pairs is None:
        pairs = SUPPORTED_PAIRS[:HIGH_PRIORITY_PAIRS]
    result = {}
    for pair in pairs:
        if should_throttle():
            break
        try:
            ticker = exchange.fetch_ticker(pair)
            result[pair] = {
                'price': ticker.get('last'),
                'bid': ticker.get('bid'),
                'ask': ticker.get('ask'),
                'change': ticker.get('percentage', 0) / 100,
                'volume': ticker.get('quoteVolume'),
                'timestamp': ticker.get('timestamp')
            }
            try:
                with get_db_connection() as conn:
                    if conn:
                        cursor = conn.cursor()
                        cursor.execute(
                            "INSERT OR REPLACE INTO realtime_data VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (pair, result[pair]['price'], result[pair]['bid'], 
                             result[pair]['ask'], result[pair]['change'], 
                             result[pair]['volume'], result[pair]['timestamp'],
                             int(time.time()))
                        )
                        conn.commit()
            except:
                pass
            time.sleep(API_REQUEST_INTERVAL)
        except Exception as e:
            print(f"获取 {pair} 失败: {e}")
            time.sleep(API_REQUEST_INTERVAL * 2)
    return result

def fetch_all_historical_data(incremental=False, pairs=None):
    if pairs is None:
        pairs = SUPPORTED_PAIRS[:MAX_PAIRS_PER_RUN]
    results = {}
    for pair in pairs:
        if should_throttle():
            break
        try:
            ohlcv = exchange.fetch_ohlcv(pair, '1h', limit=300)
            data = []
            for item in ohlcv:
                timestamp, open_price, high_price, low_price, close_price, volume = item
                data.append({
                    'timestamp': timestamp,
                    'open': open_price,
                    'high': high_price,
                    'low': low_price,
                    'close': close_price,
                    'volume': volume
                })
            results[pair] = data
            time.sleep(API_REQUEST_INTERVAL)
        except:
            time.sleep(API_REQUEST_INTERVAL * 2)
    if results:
        save_historical_data_to_db(results)
    # 强制垃圾回收
    import gc
    gc.collect()
    return results

# 增量数据采集 - 最小资源版
def incremental_data_collection():
    print("启动轻量级数据采集线程")
    REAL_TIME_INTERVAL = 1800  # 30分钟
    HISTORICAL_UPDATE_INTERVAL = 28800  # 8小时
    last_historical_update = time.time()
    
    try:
        while True:
            if should_throttle():
                time.sleep(120)  # 暂停2分钟
                continue
            
            # 只获取1个交易对的实时数据
            fetch_real_time_data([SUPPORTED_PAIRS[0]])
            
            # 极低频率更新历史数据
            current_time = time.time()
            if current_time - last_historical_update >= HISTORICAL_UPDATE_INTERVAL:
                if not should_throttle():
                    print("更新历史数据")
                    fetch_all_historical_data()
                    last_historical_update = current_time
            
            gc.collect()
            time.sleep(REAL_TIME_INTERVAL)
    except KeyboardInterrupt:
        print("数据采集已停止")
    except:
        pass
    finally:
        CACHE.clear()
        if db_pool:
            db_pool.close_all_connections()

# Flask API - 极度简化版
@app.route('/api/v1/market/prices', methods=['GET'])
def get_all_prices():
    with data_lock:
        return jsonify(market_data.copy())

@app.route('/api/v1/market/history', methods=['GET'])
def get_historical_data():
    with data_lock:
        overview = {}
        for pair, data in historical_data.items():
            overview[pair] = {'data_points': len(data)}
        return jsonify(overview)

@app.route('/api/v1/market/ticker/<pair>', methods=['GET'])
def get_ticker(pair):
    with data_lock:
        if pair in market_data:
            return jsonify(market_data[pair])
    return jsonify({'error': '数据不可用'}), 404

@app.route('/api/v1/market/ohlcv/<pair>', methods=['GET'])
def get_ohlcv(pair):
    try:
        limit = int(request.args.get('limit', 30))
        # 直接从数据库获取，不加载到内存
        db_data = load_historical_data_from_db(pair, limit)
        if pair in db_data and db_data[pair]:
            return jsonify(db_data[pair])
        return jsonify([])
    except:
        return jsonify([]), 404

@app.route('/', methods=['GET'])
def index():
    # 轻量级HTML界面
    with data_lock:
        market_data_copy = market_data.copy()
        status = {
            'realtime_data_pairs': len(market_data),
            'historical_data_pairs': len(historical_data),
            'supported_pairs': SUPPORTED_PAIRS
        }
    
    # 简单美观的HTML模板
    html_template = '''
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>轻量级市场数据服务</title>
        <style>
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif;
                margin: 0;
                padding: 20px;
                background-color: #f0f2f5;
                color: #333;
            }}
            .container {{
                max-width: 1200px;
                margin: 0 auto;
                background: white;
                border-radius: 8px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
                overflow: hidden;
            }}
            .header {{
                background: linear-gradient(135deg, #1890ff 0%, #722ed1 100%);
                color: white;
                padding: 20px;
                text-align: center;
            }}
            .header h1 {{
                margin: 0;
                font-size: 24px;
                font-weight: 600;
            }}
            .content {{
                padding: 20px;
            }}
            .section {{
                margin-bottom: 30px;
            }}
            .section h2 {{
                color: #1890ff;
                font-size: 18px;
                margin-bottom: 15px;
                border-bottom: 2px solid #f0f0f0;
                padding-bottom: 10px;
            }}
            .market-table {{
                width: 100%;
                border-collapse: collapse;
                margin-bottom: 20px;
            }}
            .market-table th,
            .market-table td {{
                padding: 12px;
                text-align: left;
                border-bottom: 1px solid #f0f0f0;
            }}
            .market-table th {{
                background-color: #fafafa;
                font-weight: 600;
                color: #666;
            }}
            .market-table tr:hover {{
                background-color: #fafafa;
            }}
            .price {{ font-weight: 600; }}
            .positive {{ color: #52c41a; }}
            .negative {{ color: #ff4d4f; }}
            .status-card {{
                background-color: #f6ffed;
                border: 1px solid #b7eb8f;
                border-radius: 6px;
                padding: 15px;
                margin-bottom: 20px;
            }}
            .status-item {{
                display: flex;
                justify-content: space-between;
                padding: 5px 0;
                border-bottom: 1px solid #f0f0f0;
            }}
            .status-item:last-child {{
                border-bottom: none;
            }}
            .footer {{
                text-align: center;
                padding: 15px;
                background-color: #fafafa;
                color: #666;
                font-size: 14px;
                border-top: 1px solid #f0f0f0;
            }}
            .refresh-btn {{
                background-color: #1890ff;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                cursor: pointer;
                font-size: 14px;
                margin-bottom: 15px;
            }}
            .refresh-btn:hover {{
                background-color: #40a9ff;
            }}
            .empty-data {{
                text-align: center;
                color: #999;
                padding: 30px;
                font-style: italic;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>轻量级市场数据服务</h1>
            </div>
            
            <div class="content">
                <div class="section">
                    <h2>服务状态</h2>
                    <div class="status-card">
                        <div class="status-item">
                            <span>实时数据交易对数量:</span>
                            <span>{{ status.realtime_data_pairs }}</span>
                        </div>
                        <div class="status-item">
                            <span>历史数据交易对数量:</span>
                            <span>{{ status.historical_data_pairs }}</span>
                        </div>
                        <div class="status-item">
                            <span>支持的交易对总数:</span>
                            <span>{{ len(status.supported_pairs) }}</span>
                        </div>
                        <div class="status-item">
                            <span>最后更新时间:</span>
                            <span>{{ last_update }}</span>
                        </div>
                    </div>
                </div>
                
                <div class="section">
                    <h2>市场数据</h2>
                    <button class="refresh-btn" onclick="location.reload()">🔄 刷新数据</button>
                    
                    {% if market_data %}
                    <table class="market-table">
                        <thead>
                            <tr>
                                <th>交易对</th>
                                <th>当前价格</th>
                                <th>最高价</th>
                                <th>最低价</th>
                                <th>24h变化</th>
                                <th>24h交易量</th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for pair, data in market_data.items() %}
                            <tr>
                                <td>{{ pair }}</td>
                                <td class="price">${{ "%.2f" % data.price }}</td>
                                <td>${{ "%.2f" % data.bid if data.bid else '-' }}</td>
                                <td>${{ "%.2f" % data.ask if data.ask else '-' }}</td>
                                <td class="{{ 'positive' if data.change > 0 else 'negative' }}">
                                    {{ "+%.2f%%" % (data.change * 100) if data.change > 0 else "%.2f%%" % (data.change * 100) }}
                                </td>
                                <td>{{ "%.0f" % data.volume if data.volume else '-' }}</td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                    {% else %}
                    <div class="empty-data">暂无市场数据，请稍后刷新...</div>
                    {% endif %}
                </div>
                
                <div class="section">
                    <h2>历史数据查询</h2>
                    <div>
                        <p>支持的交易对: {{ ', '.join(status.supported_pairs) }}</p>
                        <p>使用API端点: <code>/api/v1/market/ohlcv/[交易对]</code> 获取历史K线数据</p>
                    </div>
                </div>
            </div>
            
            <div class="footer">
                轻量级市场数据服务 - 资源优化版
            </div>
        </div>
    </body>
    </html>
    '''
    
    # 生成最后更新时间
    last_update = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # 渲染模板
    return render_template_string(html_template, 
                                 market_data=market_data_copy, 
                                 status=status,
                                 last_update=last_update,
                                 len=len,
                                 join=', '.join)

# API路由保持不变，添加历史数据可视化页面
@app.route('/api/v1/market/pair/<pair>', methods=['GET'])
def get_pair_details(pair):
    # 提供单个交易对的详细信息
    try:
        # 自动转换格式（如果输入BTCUSDT则转换为BTC/USDT）
        if '/' not in pair and len(pair) > 6:
            pair = pair[:-4] + '/' + pair[-4:]
        
        with data_lock:
            if pair in market_data:
                # 获取历史数据
                historical = load_historical_data_from_db(pair, limit=50)
                
                return jsonify({
                    'pair': pair,
                    'current': market_data[pair],
                    'historical': historical.get(pair, [])
                })
        return jsonify({'error': '交易对数据不可用'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v1/market/status', methods=['GET'])
def get_market_status():
    with data_lock:
        status = {
            'realtime_data_pairs': len(market_data),
            'historical_data_pairs': len(historical_data),
            'supported_pairs': SUPPORTED_PAIRS,
            'service_status': 'running'
        }
        return jsonify(status)

# 初始数据获取 - 最小化
def fetch_initial_data():
    try:
        # 只获取BTC/USDT的数据
        print("获取初始数据...")
        realtime_data = fetch_real_time_data([SUPPORTED_PAIRS[0]])
        with data_lock:
            market_data.update(realtime_data)
        
        # 获取少量历史数据
        historical = fetch_all_historical_data(pairs=[SUPPORTED_PAIRS[0]])
        with data_lock:
            historical_data.update(historical)
        
        # 延迟启动数据采集
        time.sleep(5)
        data_thread = threading.Thread(target=incremental_data_collection, daemon=True)
        data_thread.start()
    except Exception as e:
        print(f"初始数据获取失败: {e}")

if __name__ == '__main__':
    print("启动超轻量级数据服务...")
    print(f"服务地址: http://127.0.0.1:8081")
    print(f"支持交易对: {SUPPORTED_PAIRS}")
    
    initialize_database()
    
    # 加载缓存数据
    cached_realtime_data = load_realtime_data_from_db()
    with data_lock:
        if cached_realtime_data:
            market_data.update(cached_realtime_data)
    
    # 启动初始数据获取
    initial_data_thread = threading.Thread(target=fetch_initial_data, daemon=True)
    initial_data_thread.start()
    
    # 启动Flask应用（单线程、最小配置）
    app.run(
        host='127.0.0.1', 
        port=8081, 
        debug=False,
        threaded=False,
        processes=1
    )