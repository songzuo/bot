import os
import time
import json
from datetime import datetime
import threading
import http.client
from contextlib import contextmanager
from flask import Flask, jsonify

# 极致轻量级配置 - 最小到极致
REAL_TIME_INTERVAL = 3600  # 数据更新间隔60分钟
MAX_MEMORY_USAGE_MB = 20   # 最大内存使用20MB
API_TIMEOUT = 10           # API超时10秒

# 仅支持1个交易对
BTC_USDT = 'BTCUSDT'

# 全局数据存储 - 最小化
market_data = {}
last_update_time = 0

# 检查内存使用 - 极简版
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

# 极简HTTP请求函数 - 不使用requests库
def get_binance_price(symbol):
    try:
        conn = http.client.HTTPSConnection('api.binance.com', timeout=API_TIMEOUT)
        conn.request('GET', f'/api/v3/ticker/price?symbol={symbol}')
        response = conn.getresponse()
        data = response.read().decode('utf-8')
        conn.close()
        return json.loads(data)
    except Exception as e:
        print(f"获取价格失败: {e}")
        return None

def get_binance_ticker(symbol):
    try:
        conn = http.client.HTTPSConnection('api.binance.com', timeout=API_TIMEOUT)
        conn.request('GET', f'/api/v3/ticker/bookTicker?symbol={symbol}')
        response = conn.getresponse()
        data = response.read().decode('utf-8')
        conn.close()
        return json.loads(data)
    except Exception as e:
        print(f"获取订单簿失败: {e}")
        return None

# 极简数据采集函数
def fetch_data():
    if should_throttle():
        return None
    
    try:
        price_data = get_binance_price(BTC_USDT)
        ticker_data = get_binance_ticker(BTC_USDT)
        
        if price_data and ticker_data:
            result = {
                'price': float(price_data.get('price', 0)),
                'bid': float(ticker_data.get('bidPrice', 0)),
                'ask': float(ticker_data.get('askPrice', 0)),
                'timestamp': int(time.time() * 1000)
            }
            print(f"更新数据: ${result['price']:.2f}")
            return result
    except Exception as e:
        print(f"处理数据失败: {e}")
    
    return None

# 极简数据更新线程
def data_updater_thread():
    print("启动极致轻量级数据更新线程")
    
    while True:
        if should_throttle():
            time.sleep(120)  # 内存过高时暂停2分钟
            continue
        
        data = fetch_data()
        if data:
            global market_data, last_update_time
            market_data = data  # 直接替换整个字典
            last_update_time = int(time.time())
        
        # 强制垃圾回收
        import gc
        gc.collect()
        
        # 极长时间休眠以最小化CPU使用
        time.sleep(REAL_TIME_INTERVAL)

# 创建极致轻量级Flask应用
app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False

# 禁用所有不必要的Flask功能
app.jinja_env.auto_reload = False
app.config['TEMPLATES_AUTO_RELOAD'] = False

# 极简API端点
@app.route('/', methods=['GET'])
def index():
    return jsonify({
        'status': 'extreme-lightweight-service-running',
        'pair': BTC_USDT,
        'update_interval_minutes': REAL_TIME_INTERVAL / 60,
        'last_update': datetime.fromtimestamp(last_update_time).strftime('%Y-%m-%d %H:%M:%S') if last_update_time else 'never'
    })

@app.route('/api/v1/market/price', methods=['GET'])
def get_price():
    if market_data:
        return jsonify(market_data)
    return jsonify({'error': '暂无数据'}), 404

@app.route('/api/v1/market/status', methods=['GET'])
def get_status():
    mem_usage = check_memory_usage()
    return jsonify({
        'status': 'running',
        'memory_mb': f"{mem_usage:.2f}",
        'pair': BTC_USDT,
        'is_throttled': should_throttle()
    })

# 完全禁用Flask日志以减少I/O
import logging
log = logging.getLogger('werkzeug')
log.setLevel(logging.CRITICAL)

if __name__ == '__main__':
    print("启动极致轻量级数据服务...")
    print(f"服务地址: http://127.0.0.1:8081")
    print(f"仅支持交易对: {BTC_USDT}")
    print(f"数据更新间隔: {REAL_TIME_INTERVAL/60:.0f}分钟")
    print(f"内存限制: {MAX_MEMORY_USAGE_MB}MB")
    
    # 立即获取一次初始数据
    print("获取初始数据...")
    initial_data = fetch_data()
    if initial_data:
        market_data = initial_data
        last_update_time = int(time.time())
        print(f"初始数据获取成功: ${initial_data['price']:.2f}")
    
    # 启动数据更新线程
    thread = threading.Thread(target=data_updater_thread, daemon=True)
    thread.start()
    
    # 启动Flask服务器，使用绝对最小配置
    app.run(
        host='127.0.0.1',
        port=8081,
        debug=False,
        threaded=False,  # 强制单线程
        processes=1,     # 强制单进程
        use_reloader=False,
        load_dotenv=False,
        static_folder=None,  # 禁用静态文件
        template_folder=None  # 禁用模板
    )