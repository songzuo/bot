import json
import os
import time
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from flask import Flask, jsonify
import threading
import ccxt
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 创建Flask应用
app = Flask(__name__)

# 全局变量存储市场数据
market_data = {}
historical_data = {}

# 初始化CCXT交易所实例
exchange = ccxt.binance({
    'enableRateLimit': True,
    'timeout': 30000,
})

# 支持的交易对
SUPPORTED_PAIRS = ['BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'ADA/USDT', 'XRP/USDT']

def fetch_real_time_data():
    """获取实时市场数据"""
    global market_data
    try:
        # 获取所有交易对的ticker数据
        tickers = exchange.fetch_tickers(SUPPORTED_PAIRS)
        
        for pair in SUPPORTED_PAIRS:
            if pair in tickers:
                ticker = tickers[pair]
                market_data[pair] = {
                    'price': ticker['last'],
                    'bid': ticker['bid'],
                    'ask': ticker['ask'],
                    'change': ticker['percentage'] / 100,
                    'volume': ticker['quoteVolume'],
                    'timestamp': ticker['timestamp']
                }
            else:
                # 如果无法获取数据，使用默认值
                market_data[pair] = {
                    'price': 0.0,
                    'bid': 0.0,
                    'ask': 0.0,
                    'change': 0.0,
                    'volume': 0.0,
                    'timestamp': int(datetime.now().timestamp() * 1000)
                }
        
        logger.info(f"成功获取实时市场数据: {len(market_data)} 个交易对")
    except Exception as e:
        logger.error(f"获取实时市场数据时出错: {e}")
        # 如果无法获取实时数据，使用历史数据中的最新数据
        load_historical_data()

def load_historical_data():
    """加载历史数据"""
    global historical_data
    try:
        # 读取历史数据文件
        data_file_path = os.path.join('user_data', 'data', 'historical_data.json')
        if os.path.exists(data_file_path):
            with open(data_file_path, 'r', encoding='utf-8') as f:
                historical_data = json.load(f)
            logger.info(f"成功加载历史数据: {len(historical_data)} 个交易对")
        else:
            logger.warning("历史数据文件不存在，将创建模拟数据")
            create_mock_historical_data()
    except Exception as e:
        logger.error(f"加载历史数据时出错: {e}")
        create_mock_historical_data()

def create_mock_historical_data():
    """创建模拟历史数据"""
    global historical_data
    try:
        # 为每个支持的交易对创建模拟历史数据
        for pair in SUPPORTED_PAIRS:
            data = []
            # 设置基础价格
            if 'BTC' in pair:
                base_price = 40000
            elif 'ETH' in pair:
                base_price = 2000
            elif 'BNB' in pair:
                base_price = 300
            elif 'ADA' in pair:
                base_price = 0.5
            elif 'XRP' in pair:
                base_price = 0.8
            else:
                base_price = 100
            
            # 生成过去24小时的数据（每小时一个数据点）
            for i in range(24, 0, -1):
                timestamp = (datetime.now() - timedelta(hours=i)).isoformat()
                # 生成价格波动
                price_change = np.random.normal(0, 0.02)
                close_price = base_price * (1 + price_change)
                open_price = close_price * (1 + np.random.normal(0, 0.01))
                high_price = max(open_price, close_price) * (1 + np.random.uniform(0, 0.01))
                low_price = min(open_price, close_price) * (1 - np.random.uniform(0, 0.01))
                volume = np.random.uniform(1000000, 10000000) * (1 + np.random.normal(0, 0.2))
                
                data.append({
                    "timestamp": timestamp,
                    "open": open_price,
                    "high": high_price,
                    "low": low_price,
                    "close": close_price,
                    "volume": volume
                })
            
            historical_data[pair] = data
        
        logger.info("成功创建模拟历史数据")
    except Exception as e:
        logger.error(f"创建模拟历史数据时出错: {e}")

def update_data_continuously():
    """持续更新数据"""
    while True:
        try:
            fetch_real_time_data()
            time.sleep(30)  # 每30秒更新一次实时数据
        except Exception as e:
            logger.error(f"持续更新数据时出错: {e}")
            time.sleep(30)

@app.route('/api/v1/market/prices', methods=['GET'])
def get_all_prices():
    """获取所有交易对的当前价格"""
    if not market_data:
        fetch_real_time_data()
    
    return jsonify(market_data)

@app.route('/api/v1/market/history', methods=['GET'])
def get_historical_data():
    """获取历史数据"""
    if not historical_data:
        load_historical_data()
    
    return jsonify(historical_data)

@app.route('/api/v1/market/ticker/<pair>', methods=['GET'])
def get_ticker(pair):
    """获取特定交易对的ticker数据"""
    if pair in market_data:
        return jsonify(market_data[pair])
    else:
        # 如果数据不存在，尝试获取实时数据
        try:
            ticker = exchange.fetch_ticker(pair)
            return jsonify({
                'price': ticker['last'],
                'bid': ticker['bid'],
                'ask': ticker['ask'],
                'change': ticker['percentage'] / 100,
                'volume': ticker['quoteVolume'],
                'timestamp': ticker['timestamp']
            })
        except Exception as e:
            logger.error(f"获取 {pair} ticker数据时出错: {e}")
            return jsonify({'error': f'无法获取 {pair} 的数据'}), 404

@app.route('/api/v1/market/ohlcv/<pair>', methods=['GET'])
def get_ohlcv(pair):
    """获取特定交易对的OHLCV数据"""
    try:
        # 获取最近的100根K线数据
        ohlcv = exchange.fetch_ohlcv(pair, '1h', limit=100)
        
        # 转换为易于使用的格式
        data = []
        for item in ohlcv:
            timestamp, open_price, high_price, low_price, close_price, volume = item
            data.append({
                'timestamp': datetime.fromtimestamp(timestamp/1000).isoformat(),
                'open': open_price,
                'high': high_price,
                'low': low_price,
                'close': close_price,
                'volume': volume
            })
        
        return jsonify(data)
    except Exception as e:
        logger.error(f"获取 {pair} OHLCV数据时出错: {e}")
        # 如果无法获取实时数据，返回历史数据
        if pair in historical_data:
            return jsonify(historical_data[pair][-100:])  # 返回最近100条数据
        else:
            return jsonify({'error': f'无法获取 {pair} 的OHLCV数据'}), 404

if __name__ == '__main__':
    print("启动外部数据服务...")
    print("服务将在 http://127.0.0.1:8081 上运行")
    
    # 加载历史数据
    load_historical_data()
    
    # 获取初始实时数据
    fetch_real_time_data()
    
    # 启动数据更新线程
    data_thread = threading.Thread(target=update_data_continuously, daemon=True)
    data_thread.start()
    
    # 启动Flask应用
    app.run(host='127.0.0.1', port=8081, debug=False)