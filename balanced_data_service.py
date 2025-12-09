import os
import time
import json
from datetime import datetime
import threading
import http.client
from contextlib import contextmanager
from flask import Flask, jsonify
import sqlite3

# 平衡配置 - 支持多个交易对但控制资源使用
MAX_MEMORY_USAGE_MB = 50        # 最大内存使用50MB
API_REQUEST_INTERVAL = 3        # API请求间隔3秒
BATCH_SIZE = 5                  # 每次处理5个交易对
REAL_TIME_INTERVAL = 300        # 基础更新间隔5分钟
HIGH_PRIORITY_UPDATE_INTERVAL = 300  # 高优先级交易对更新间隔5分钟
LOW_PRIORITY_UPDATE_INTERVAL = 1800   # 低优先级交易对更新间隔30分钟

# 支持的57个交易对列表
SUPPORTED_PAIRS = [
    'BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT', 'XRPUSDT',
    'ADAUSDT', 'AVAXUSDT', 'DOGEUSDT', 'DOTUSDT', 'LINKUSDT',
    'UNIUSDT', 'LTCUSDT', 'BCHUSDT', 'MATICUSDT', 'ALGOUSDT',
    'TRXUSDT', 'XMRUSDT', 'ETCUSDT', 'AAVEUSDT', 'VETUSDT',
    'FILUSDT', 'ICPUSDT', 'THETAUSDT', 'SUSHIUSDT', 'MKRUSDT',
    'COMPUSDT', 'ATOMUSDT', 'SNXUSDT', 'NEOUSDT', 'XTZUSDT',
    'HBARUSDT', 'KSMUSDT', 'CELRUSDT', 'KAVAUSDT', 'BATUSDT',
    'FTMUSDT', 'ZECUSDT', 'BANDUSDT', 'RENUSDT', 'RVNUSDT',
    'CHZUSDT', 'XEMUSDT', 'BTTUSDT', 'ONEUSDT', 'DCRUSDT',
    'ZRXUSDT', 'ENJUSDT', 'OMGUSDT', 'QTUMUSDT', 'CELOUSDT',
    'IOSTUSDT', 'NANOUSDT', 'ONTUSDT', 'ZENUSDT', 'SXPUSDT',
    'REPUSDT', 'SCUSDT'
]

# 高优先级交易对 - 前10个主流币种
HIGH_PRIORITY_PAIRS = SUPPORTED_PAIRS[:10]
LOW_PRIORITY_PAIRS = SUPPORTED_PAIRS[10:]

# 全局数据存储
market_data = {}
last_update_time = 0

# 数据库文件路径
DATABASE_FILE = os.path.join('user_data', 'balanced_market.db')

# 检查内存使用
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
        print(f"内存过高: {mem_usage:.2f}MB > {MAX_MEMORY_USAGE_MB}MB")
        return True
    return False

# 增强的HTTP请求函数 - 带重试机制
def get_binance_price(symbol):
    max_retries = 3
    retry_delay = 2
    
    for attempt in range(max_retries):
        try:
            # 使用更长的超时时间
            conn = http.client.HTTPSConnection('api.binance.com', timeout=10)
            conn.request('GET', f'/api/v3/ticker/price?symbol={symbol}')
            response = conn.getresponse()
            
            if response.status == 200:
                data = response.read().decode('utf-8')
                conn.close()
                return json.loads(data)
            elif response.status == 429:
                # 处理速率限制
                retry_after = int(response.getheader('Retry-After', 5))
                print(f"API速率限制({symbol}), 等待{retry_after}秒...")
                time.sleep(retry_after)
            else:
                print(f"HTTP错误({symbol}): {response.status}")
            
            conn.close()
        except Exception as e:
            print(f"获取价格失败({symbol}) 尝试{attempt+1}/{max_retries}: {e}")
        
        if attempt < max_retries - 1:
            print(f"重试({symbol})...")
            time.sleep(retry_delay)
    
    return None

# 初始化数据库
def initialize_database():
    try:
        os.makedirs('user_data', exist_ok=True)
        with sqlite3.connect(DATABASE_FILE, check_same_thread=False) as conn:
            cursor = conn.cursor()
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS market_prices (
                symbol TEXT PRIMARY KEY,
                price REAL,
                timestamp INTEGER
            )
            ''')
            conn.commit()
    except Exception as e:
        print(f"数据库初始化错误: {e}")

# 保存数据到数据库
def save_price_data(symbol, price):
    try:
        with sqlite3.connect(DATABASE_FILE, check_same_thread=False) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO market_prices VALUES (?, ?, ?)",
                (symbol, price, int(time.time()))
            )
            conn.commit()
    except Exception as e:
        print(f"保存数据失败({symbol}): {e}")

# 从数据库加载所有数据
def load_all_prices_from_db():
    data = {}
    try:
        with sqlite3.connect(DATABASE_FILE, check_same_thread=False) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT symbol, price, timestamp FROM market_prices")
            for row in cursor.fetchall():
                data[row[0]] = {
                    'price': row[1],
                    'timestamp': row[2]
                }
    except Exception as e:
        print(f"从数据库加载失败: {e}")
    return data

# 批量获取价格数据 - 优化版
def fetch_batch_prices(pairs):
    results = {}
    
    # 如果已经资源紧张，只处理前几个高优先级的
    if should_throttle():
        pairs = pairs[:2]  # 只处理2个
    
    for pair in pairs:
        data = get_binance_price(pair)
        if data and 'price' in data:
            try:
                price = float(data['price'])
                results[pair] = {
                    'price': price,
                    'timestamp': int(time.time())
                }
                # 减轻数据库压力，只保存关键价格
                if pair in HIGH_PRIORITY_PAIRS:
                    save_price_data(pair, price)
            except Exception as e:
                print(f"处理数据失败({pair}): {e}")
        
        # 动态调整请求间隔
        actual_interval = API_REQUEST_INTERVAL
        if should_throttle():
            actual_interval = API_REQUEST_INTERVAL * 2  # 资源紧张时减慢速度
        time.sleep(actual_interval)
    
    return results

# 数据更新线程 - 增强版轮询机制
def data_updater_thread():
    print("启动平衡版数据更新线程")
    high_priority_last_update = 0
    low_priority_last_update = 0
    
    # 动态调整的更新间隔
    current_high_interval = HIGH_PRIORITY_UPDATE_INTERVAL
    current_low_interval = LOW_PRIORITY_UPDATE_INTERVAL
    
    while True:
        current_time = time.time()
        is_throttled = should_throttle()
        
        # 根据资源使用动态调整更新间隔
        if is_throttled:
            current_high_interval = HIGH_PRIORITY_UPDATE_INTERVAL * 2
            current_low_interval = LOW_PRIORITY_UPDATE_INTERVAL * 2
            print("资源紧张，降低更新频率")
        else:
            current_high_interval = HIGH_PRIORITY_UPDATE_INTERVAL
            current_low_interval = LOW_PRIORITY_UPDATE_INTERVAL
        
        # 更新高优先级交易对（更频繁）
        if current_time - high_priority_last_update >= current_high_interval:
            print(f"更新高优先级交易对 ({len(HIGH_PRIORITY_PAIRS)}个)")
            # 分批处理，但减少每批数量
            reduced_batch_size = max(1, BATCH_SIZE // (2 if is_throttled else 1))
            
            for i in range(0, len(HIGH_PRIORITY_PAIRS), reduced_batch_size):
                # 资源紧张时，只处理部分高优先级
                if is_throttled and i >= 6:
                    break
                    
                batch = HIGH_PRIORITY_PAIRS[i:i+reduced_batch_size]
                batch_results = fetch_batch_prices(batch)
                if batch_results:
                    market_data.update(batch_results)
                if should_throttle():
                    break
                time.sleep(5)
            high_priority_last_update = current_time
        
        # 更新低优先级交易对（较低频率）
        if current_time - low_priority_last_update >= current_low_interval and not is_throttled:
            print(f"更新低优先级交易对 (部分处理)")
            # 资源充足时才更新低优先级，并且只更新一小部分
            batch_size = 1  # 一次只更新1个
            start_index = (int(current_time) // 3600) % len(LOW_PRIORITY_PAIRS)  # 循环更新
            
            # 每次只更新5个低优先级交易对
            for i in range(start_index, min(start_index + 5, len(LOW_PRIORITY_PAIRS)), batch_size):
                batch = [LOW_PRIORITY_PAIRS[i]]  # 一次一个
                batch_results = fetch_batch_prices(batch)
                if batch_results:
                    market_data.update(batch_results)
                if should_throttle():
                    break
                time.sleep(10)
            low_priority_last_update = current_time
        
        # 全局更新时间
        global last_update_time
        last_update_time = int(time.time())
        
        # 强制垃圾回收
        import gc
        gc.collect()
        
        # 动态休眠时间
        sleep_time = 120 if is_throttled else 60
        time.sleep(sleep_time)

# 创建Flask应用
app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False

# 禁用Flask日志
import logging
log = logging.getLogger('werkzeug')
log.setLevel(logging.CRITICAL)

# API端点
@app.route('/', methods=['GET'])
def index():
    return jsonify({
        'status': 'balanced-service-running',
        'supported_pairs_count': len(SUPPORTED_PAIRS),
        'active_pairs_count': len(market_data),
        'last_update': datetime.fromtimestamp(last_update_time).strftime('%Y-%m-%d %H:%M:%S') if last_update_time else 'never'
    })

@app.route('/api/v1/market/prices', methods=['GET'])
def get_all_prices():
    # 返回当前内存中的所有价格数据
    return jsonify(market_data)

@app.route('/api/v1/market/price/<pair>', methods=['GET'])
def get_pair_price(pair):
    # 自动转换格式（如果输入BTC/USDT则转换为BTCUSDT）
    if '/' in pair:
        pair = pair.replace('/', '')
    
    if pair in market_data:
        return jsonify(market_data[pair])
    
    # 如果内存中没有，尝试从数据库获取单个交易对
    try:
        with sqlite3.connect(DATABASE_FILE, check_same_thread=False) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT price, timestamp FROM market_prices WHERE symbol = ?", (pair,))
            row = cursor.fetchone()
            if row:
                return jsonify({'price': row[0], 'timestamp': row[1]})
    except:
        pass
    
    return jsonify({'error': '暂无数据'}), 404

@app.route('/api/v1/market/supported-pairs', methods=['GET'])
def get_supported_pairs():
    # 返回支持的所有交易对列表
    return jsonify({'pairs': SUPPORTED_PAIRS})

@app.route('/api/v1/market/status', methods=['GET'])
def get_status():
    mem_usage = check_memory_usage()
    return jsonify({
        'status': 'running',
        'memory_mb': f"{mem_usage:.2f}",
        'supported_pairs_count': len(SUPPORTED_PAIRS),
        'active_pairs_count': len(market_data),
        'is_throttled': should_throttle()
    })

if __name__ == '__main__':
    print("启动平衡版数据服务...")
    print(f"服务地址: http://127.0.0.1:8081")
    print(f"支持交易对数量: {len(SUPPORTED_PAIRS)}")
    print(f"高优先级交易对: {len(HIGH_PRIORITY_PAIRS)}个")
    print(f"低优先级交易对: {len(LOW_PRIORITY_PAIRS)}个")
    print(f"内存限制: {MAX_MEMORY_USAGE_MB}MB")
    
    # 初始化数据库
    initialize_database()
    
    # 加载已保存的数据
    print("加载已保存的数据...")
    saved_data = load_all_prices_from_db()
    if saved_data:
        market_data.update(saved_data)
        print(f"成功加载{len(saved_data)}个交易对的历史数据")
    
    # 先获取几个高优先级交易对的实时数据
    print("获取初始数据...")
    initial_data = fetch_batch_prices(HIGH_PRIORITY_PAIRS[:3])
    if initial_data:
        market_data.update(initial_data)
        last_update_time = int(time.time())
    
    # 启动数据更新线程
    thread = threading.Thread(target=data_updater_thread, daemon=True)
    thread.start()
    
    # 启动Flask服务器
    app.run(
        host='127.0.0.1',
        port=8081,
        debug=False,
        threaded=False,
        processes=1,
        use_reloader=False
    )