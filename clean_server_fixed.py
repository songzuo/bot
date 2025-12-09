import time
import logging
import os
import sqlite3
import threading
import random
from typing import Dict, List, Optional, Tuple
from flask import Flask, jsonify, request

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 创建简单的Flask应用
app = Flask(__name__)

# 仅保留必要的配置
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

# 定义基本的类结构
class DataService:
    def __init__(self):
        self.market_data = {}
        self._init_market_data()
        self.update_interval = 10  # 10秒更新一次
        self._start_auto_update()
    
    def _init_market_data(self):
        # 初始化一些市场数据
        pairs = ['BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'XRP/USDT']
        base_prices = {'BTC/USDT': 69500.0, 'ETH/USDT': 2550.0, 'BNB/USDT': 650.0, 'XRP/USDT': 0.55}
        
        for pair in pairs:
            price = base_prices.get(pair, 1000.0)
            self.market_data[pair] = {
                'price': price,
                'change': 0.0,
                'volume': random.randint(1000000, 10000000),
                'timestamp': time.time()
            }
    
    def _start_auto_update(self):
        """启动自动更新市场数据的后台线程"""
        def update_task():
            while True:
                try:
                    self.update_market_data()
                    time.sleep(self.update_interval)
                except Exception as e:
                    logger.error(f"自动更新市场数据时出错: {e}")
                    time.sleep(5)  # 出错后暂停5秒再试
        
        update_thread = threading.Thread(target=update_task, daemon=True)
        update_thread.start()
        logger.info(f"市场数据自动更新线程已启动，更新间隔: {self.update_interval}秒")
    
    def update_market_data(self):
        """更新市场数据"""
        current_time = time.time()
        logger.debug("更新市场数据...")
        
        for pair, data in self.market_data.items():
            # 添加随机波动
            volatility = {
                'BTC/USDT': 0.002,
                'ETH/USDT': 0.003,
                'BNB/USDT': 0.004,
                'XRP/USDT': 0.005
            }.get(pair, 0.003)
            
            # 生成正态分布的价格变化
            price_change = random.gauss(0, volatility)  # 均值为0，标准差为volatility
            new_price = max(0.01, data['price'] * (1 + price_change))
            
            # 计算涨跌幅
            prev_price = data['price']
            change_percent = (new_price - prev_price) / prev_price
            
            # 更新数据
            data['price'] = round(new_price, 2)  # 保留两位小数
            data['change'] = round(change_percent, 6)
            data['volume'] = round(data['volume'] * (1 + random.gauss(0, 0.05)), 2)  # 交易量也有小波动
            data['timestamp'] = current_time
        
        logger.debug(f"市场数据更新完成，共 {len(self.market_data)} 个交易对")
    
    def get_market_stats(self):
        return {'total_pairs': len(self.market_data)}
    
    def get_price(self, symbol):
        return self.market_data.get(symbol, {'price': 0})
    
    def get_all_market_data(self):
        """获取所有市场数据"""
        return self.market_data

class TradingEngine:
    def __init__(self):
        self.account_balance = 1000.0
        self.available_balance = 1000.0
        self.total_pnl = 0.0
    
    def deposit_funds(self, amount, note=''):
        try:
            self.account_balance += amount
            self.available_balance += amount
            return True, f"入金成功: {amount}"
        except Exception as e:
            return False, str(e)

# 初始化服务
logger.info("CLEAN SERVER FIXED: 开始初始化...")
data_service = DataService()
logger.info(f"CLEAN SERVER FIXED: 数据服务初始化完成，市场数据数量: {len(data_service.market_data)}")
trading_engine = TradingEngine()
logger.info(f"CLEAN SERVER FIXED: 交易引擎初始化完成，账户余额: {trading_engine.account_balance}")

# 首页路由
@app.route('/')
def index():
    return jsonify({
        'message': 'Freqtrade API Server (Fixed)',
        'version': '2025.10',
        'status': 'running'
    })

# 健康检查端点
@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'healthy',
        'timestamp': time.time(),
        'service': 'Clean Server Fixed',
        'supported_pairs': len(data_service.market_data)
    })

# 测试API端点
@app.route('/api/v1/test', methods=['GET'])
def test_api():
    logger.info("测试API被调用")
    return jsonify({
        'success': True,
        'message': '测试API正常工作',
        'timestamp': time.time()
    })

# 账户余额API
@app.route('/api/v1/account/balance', methods=['GET'])
def get_account_balance():
    logger.info("账户余额API被调用")
    return jsonify({
        'success': True,
        'data': {
            'account_balance': trading_engine.account_balance,
            'available_balance': trading_engine.available_balance,
            'total_pnl': trading_engine.total_pnl,
            'timestamp': time.time()
        }
    })

# 入金API
@app.route('/api/v1/account/deposit', methods=['POST'])
def deposit_funds():
    logger.info("入金API被调用")
    try:
        data = request.get_json() or {}
        amount = data.get('amount', 0)
        note = data.get('note', '')
        
        success, message = trading_engine.deposit_funds(amount, note)
        
        if success:
            return jsonify({
                'success': True,
                'message': message,
                'data': {
                    'amount': amount,
                    'timestamp': time.time(),
                    'new_balance': trading_engine.account_balance
                }
            })
        else:
            return jsonify({
                'success': False,
                'error': message
            }), 400
            
    except Exception as e:
        logger.error(f"入金API错误: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400

# 路由列表API
@app.route('/api/v1/routes', methods=['GET'])
def list_routes():
    logger.info("路由列表API被调用")
    routes = []
    for rule in app.url_map.iter_rules():
        routes.append({
            'rule': str(rule),
            'methods': list(rule.methods),
            'endpoint': rule.endpoint
        })
    return jsonify({'routes': routes})

# 市场数据API
@app.route('/api/v1/market/prices', methods=['GET'])
def get_all_market_prices():
    logger.info("获取所有市场价格API被调用")
    # 触发一次数据更新（确保返回最新数据）
    data_service.update_market_data()
    return jsonify({
        'success': True,
        'data': data_service.market_data,
        'timestamp': time.time(),
        'update_interval': f'{data_service.update_interval}_seconds',
        'note': '自动更新的实时市场数据'
    })

# 市场统计API
@app.route('/api/v1/market/stats', methods=['GET'])
def get_all_market_stats():
    logger.info("获取市场统计API被调用")
    try:
        stats = data_service.get_market_stats()
        return jsonify({
            'success': True,
            'data': stats,
            'timestamp': time.time()
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

if __name__ == '__main__':
    # 打印所有路由
    print("\n已注册的路由:")
    for rule in app.url_map.iter_rules():
        print(f"  {rule}")
    
    # 启动服务器在8000端口，避免8888端口的冲突
    print("\n启动修复后的服务器在 http://127.0.0.1:8000")
    print("注意：市场数据将每10秒自动更新一次")
    app.run(host='0.0.0.0', port=8000, debug=False)