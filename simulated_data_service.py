import os
import time
import json
from datetime import datetime
import threading
import random
from flask import Flask, jsonify
import sqlite3

# 模拟数据服务配置
MAX_MEMORY_USAGE_MB = 30        # 最大内存使用30MB
UPDATE_INTERVAL = 600          # 数据更新间隔10分钟
INITIAL_DELAY = 5              # 初始延迟5秒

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

# 基准价格字典 - 用于生成模拟数据
BASE_PRICES = {
    'BTCUSDT': 60000, 'ETHUSDT': 3000, 'BNBUSDT': 500,
    'SOLUSDT': 100, 'XRPUSDT': 0.5, 'ADAUSDT': 0.8,
    'AVAXUSDT': 40, 'DOGEUSDT': 0.1, 'DOTUSDT': 7,
    'LINKUSDT': 15, 'UNIUSDT': 6, 'LTCUSDT': 70,
    'BCHUSDT': 300, 'MATICUSDT': 1, 'ALGOUSDT': 0.2,
    'TRXUSDT': 0.05, 'XMRUSDT': 150, 'ETCUSDT': 30,
    'AAVEUSDT': 100, 'VETUSDT': 0.05, 'FILUSDT': 5,
    'ICPUSDT': 10, 'THETAUSDT': 1, 'SUSHIUSDT': 0.8,
    'MKRUSDT': 2000, 'COMPUSDT': 50, 'ATOMUSDT': 8,
    'SNXUSDT': 3, 'NEOUSDT': 10, 'XTZUSDT': 0.9,
    'HBARUSDT': 0.05, 'KSMUSDT': 20, 'CELRUSDT': 0.01,
    'KAVAUSDT': 1, 'BATUSDT': 0.05, 'FTMUSDT': 0.3,
    'ZECUSDT': 70, 'BANDUSDT': 2, 'RENUSDT': 0.1,
    'RVNUSDT': 0.05, 'CHZUSDT': 0.05, 'XEMUSDT': 0.05,
    'BTTUSDT': 0.0001, 'ONEUSDT': 0.02, 'DCRUSDT': 15,
    'ZRXUSDT': 0.2, 'ENJUSDT': 0.4, 'OMGUSDT': 1,
    'QTUMUSDT': 2, 'CELOUSDT': 0.2, 'IOSTUSDT': 0.01,
    'NANOUSDT': 1, 'ONTUSDT': 0.2, 'ZENUSDT': 5,
    'SXPUSDT': 0.4, 'REPUSDT': 10, 'SCUSDT': 0.0002
}

# 全局数据存储
market_data = {}
last_update_time = 0

# 数据库文件路径
DATABASE_FILE = os.path.join('user_data', 'simulated_market.db')

# 检查内存使用
def check_memory_usage():
    try:
        import psutil
        process = psutil.Process(os.getpid())
        return process.memory_info().rss / (1024 * 1024)
    except:
        return 0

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

# 生成模拟价格数据
def generate_simulated_price(symbol):
    base_price = BASE_PRICES.get(symbol, 100)
    # 添加一个小的随机波动，模拟市场变化
    volatility = 0.02  # 2%的波动范围
    change_percent = random.uniform(-volatility, volatility)
    new_price = base_price * (1 + change_percent)
    
    # 更新基准价格，使价格有连续性
    BASE_PRICES[symbol] = new_price
    
    return round(new_price, 8)  # 根据需要调整精度

# 初始化所有交易对的模拟数据
def initialize_all_prices():
    results = {}
    
    # 从数据库加载已保存的数据（如果有）
    try:
        with sqlite3.connect(DATABASE_FILE, check_same_thread=False) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT symbol, price FROM market_prices")
            for row in cursor.fetchall():
                symbol, price = row
                results[symbol] = {
                    'price': price,
                    'timestamp': int(time.time())
                }
                # 更新基准价格
                BASE_PRICES[symbol] = price
    except Exception as e:
        print(f"从数据库加载失败: {e}")
    
    # 为没有数据的交易对生成初始价格
    for symbol in SUPPORTED_PAIRS:
        if symbol not in results:
            price = generate_simulated_price(symbol)
            results[symbol] = {
                'price': price,
                'timestamp': int(time.time())
            }
    
    return results

# 保存价格数据到数据库
def save_prices_to_db(prices_data):
    try:
        with sqlite3.connect(DATABASE_FILE, check_same_thread=False) as conn:
            cursor = conn.cursor()
            for symbol, data in prices_data.items():
                cursor.execute(
                    "INSERT OR REPLACE INTO market_prices VALUES (?, ?, ?)",
                    (symbol, data['price'], data['timestamp'])
                )
            conn.commit()
    except Exception as e:
        print(f"保存数据失败: {e}")

# 更新模拟数据
def update_simulated_prices():
    updated_data = {}
    
    # 更新所有交易对的价格
    for symbol in SUPPORTED_PAIRS:
        price = generate_simulated_price(symbol)
        updated_data[symbol] = {
            'price': price,
            'timestamp': int(time.time())
        }
    
    return updated_data

# 数据更新线程
def data_updater_thread():
    print("启动模拟数据更新线程")
    
    # 初始化所有价格
    initial_prices = initialize_all_prices()
    market_data.update(initial_prices)
    
    # 保存初始数据到数据库
    save_prices_to_db(initial_prices)
    
    global last_update_time
    last_update_time = int(time.time())
    
    while True:
        # 定期更新价格
        time.sleep(UPDATE_INTERVAL)
        
        try:
            # 更新价格数据
            updated_prices = update_simulated_prices()
            market_data.update(updated_prices)
            last_update_time = int(time.time())
            
            # 保存更新后的数据
            save_prices_to_db(updated_prices)
            
            print(f"更新模拟数据: {datetime.fromtimestamp(last_update_time).strftime('%Y-%m-%d %H:%M:%S')}")
            
            # 检查内存使用
            mem_usage = check_memory_usage()
            print(f"内存使用: {mem_usage:.2f}MB")
            
            # 强制垃圾回收
            import gc
            gc.collect()
            
        except Exception as e:
            print(f"更新数据时出错: {e}")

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
        'status': 'simulated-service-running',
        'mode': 'local-simulation',
        'supported_pairs_count': len(SUPPORTED_PAIRS),
        'last_update': datetime.fromtimestamp(last_update_time).strftime('%Y-%m-%d %H:%M:%S') if last_update_time else 'never'
    })

@app.route('/api/v1/market/prices', methods=['GET'])
def get_all_prices():
    # 返回所有交易对的价格数据
    return jsonify(market_data)

@app.route('/api/v1/market/price/<pair>', methods=['GET'])
def get_pair_price(pair):
    # 自动转换格式（如果输入BTC/USDT则转换为BTCUSDT）
    if '/' in pair:
        pair = pair.replace('/', '')
    
    if pair in market_data:
        return jsonify(market_data[pair])
    
    return jsonify({'error': '交易对不支持'}), 404

@app.route('/api/v1/market/supported-pairs', methods=['GET'])
def get_supported_pairs():
    # 返回支持的所有交易对列表
    return jsonify({'pairs': SUPPORTED_PAIRS})

@app.route('/api/v1/market/status', methods=['GET'])
def get_status():
    mem_usage = check_memory_usage()
    return jsonify({
        'status': 'running',
        'mode': 'simulated-data',
        'memory_mb': f"{mem_usage:.2f}",
        'supported_pairs_count': len(SUPPORTED_PAIRS),
        'update_interval_seconds': UPDATE_INTERVAL
    })

if __name__ == '__main__':
    print("启动模拟数据服务...")
    print(f"服务地址: http://127.0.0.1:8081")
    print(f"支持交易对数量: {len(SUPPORTED_PAIRS)}")
    print(f"数据更新间隔: {UPDATE_INTERVAL/60:.0f}分钟")
    print(f"内存限制: {MAX_MEMORY_USAGE_MB}MB")
    print("注意: 此服务使用模拟数据，无需互联网连接")
    
    # 初始化数据库
    initialize_database()
    
    # 启动数据更新线程
    thread = threading.Thread(target=data_updater_thread, daemon=True)
    thread.start()
    
    # 等待初始数据
    time.sleep(INITIAL_DELAY)
    
    # 启动Flask服务器
    app.run(
        host='127.0.0.1',
        port=8081,
        debug=False,
        threaded=False,
        processes=1,
        use_reloader=False
    )