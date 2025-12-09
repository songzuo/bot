#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简化版服务器 - 用于快速启动和测试
只启动基本的Web服务，跳过复杂的数据获取器初始化
"""
import sys
import os
import json
import sqlite3
import time
import threading
from flask import Flask, render_template, jsonify, request, render_template_string

# 设置编码
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

app = Flask(__name__, 
           template_folder='templates',
           static_folder='static')

# 基本的市场数据缓存
market_data_cache = {}
positions_cache = []
account_balance = 1000.0
available_balance = 1000.0
total_pnl = 0.0

# 模拟数据生成函数
def generate_mock_data():
    """生成模拟数据"""
    return {
        'stats': {
            'account_balance': 1000.0,
            'available_balance': 838.25,
            'margin_used': 161.75,
            'total_pnl': 125.50,
            'unrealized_pnl': 45.20,
            'is_trading_running': True,
            'strategy_mode': 'aggressive',
            'max_leverage': 10,
            'open_positions': 3,
            'active_pairs': 5
        },
        'positions': [
            {
                'symbol': 'BTC/USDT',
                'side': 'long',
                'size': 0.01,
                'entry_price': 97000.0,
                'current_price': 97500.0,
                'unrealized_pnl': 50.0,
                'margin_used': 97.0,
                'entry_time': time.time() - 3600
            },
            {
                'symbol': 'ETH/USDT',
                'side': 'long',
                'size': 0.1,
                'entry_price': 3150.0,
                'current_price': 3200.0,
                'unrealized_pnl': 5.0,
                'margin_used': 31.5,
                'entry_time': time.time() - 7200
            },
            {
                'symbol': 'SOL/USDT',
                'side': 'short',
                'size': 1.0,
                'entry_price': 250.0,
                'current_price': 245.0,
                'unrealized_pnl': 5.0,
                'margin_used': 25.0,
                'entry_time': time.time() - 1800
            }
        ],
        'transactions': [],
        'now': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())
    }

@app.route('/')
def index():
    """主页 - 使用模板字符串渲染"""
    mock_data = generate_mock_data()
    
    # 简化的HTML模板
    html_template = '''
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>🤖 Freqtrade 智能交易系统 - 简化版</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body {
                font-family: 'Microsoft YaHei', Arial, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                padding: 20px;
                color: #333;
            }
            .container {
                max-width: 1200px;
                margin: 0 auto;
                background: white;
                border-radius: 15px;
                padding: 30px;
                box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            }
            h1 {
                text-align: center;
                color: #667eea;
                margin-bottom: 30px;
                font-size: 2.5em;
            }
            .dashboard-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
                gap: 20px;
                margin: 30px 0;
            }
            .card {
                background: linear-gradient(135deg, #667eea, #764ba2);
                color: white;
                padding: 25px;
                border-radius: 12px;
                text-align: center;
                box-shadow: 0 10px 30px rgba(0,0,0,0.2);
                transition: transform 0.3s ease;
            }
            .card:hover { transform: translateY(-5px); }
            .card h3 {
                font-size: 1.1em;
                margin-bottom: 15px;
                opacity: 0.9;
            }
            .card .value {
                font-size: 2.2em;
                font-weight: bold;
                margin-bottom: 10px;
            }
            .section {
                margin: 40px 0;
                padding: 25px;
                background: #f8f9fa;
                border-radius: 12px;
            }
            .section h2 {
                color: #667eea;
                margin-bottom: 20px;
                font-size: 1.8em;
                border-bottom: 3px solid #667eea;
                padding-bottom: 10px;
            }
            table {
                width: 100%;
                border-collapse: collapse;
                margin-top: 20px;
                background: white;
                border-radius: 8px;
                overflow: hidden;
                box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            }
            th {
                background: linear-gradient(135deg, #667eea, #764ba2);
                color: white;
                padding: 15px;
                text-align: left;
                font-weight: 600;
            }
            td {
                padding: 12px 15px;
                border-bottom: 1px solid #eee;
            }
            tr:hover { background-color: #f5f5f5; }
            .price-up { color: #4CAF50; font-weight: bold; }
            .price-down { color: #f44336; font-weight: bold; }
            .pnl-positive { color: #4CAF50; }
            .pnl-negative { color: #f44336; }
            .btn {
                display: inline-block;
                padding: 12px 25px;
                background: #667eea;
                color: white;
                text-decoration: none;
                border-radius: 6px;
                border: none;
                cursor: pointer;
                font-size: 14px;
                margin: 5px;
                transition: background 0.3s ease;
            }
            .btn:hover { background: #5568d3; }
            .footer {
                text-align: center;
                margin-top: 40px;
                padding: 20px;
                background: #f8f9fa;
                border-radius: 8px;
                color: #666;
            }
            .status-indicator {
                display: inline-block;
                width: 12px;
                height: 12px;
                border-radius: 50%;
                margin-right: 8px;
                animation: pulse 2s infinite;
            }
            .status-running { background: #4CAF50; }
            .status-stopped { background: #f44336; }
            @keyframes pulse {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.5; }
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🤖 Freqtrade 智能交易系统 - 简化版</h1>
            <p style="text-align: center; color: #666; margin-bottom: 20px;">服务器状态: ✅ 运行中 | 端口: 8080</p>
            
            <div class="dashboard-grid">
                <div class="card">
                    <h3>账户余额</h3>
                    <div class="value">${{ "%.2f"|format(stats.account_balance) }}</div>
                    <small>总资产</small>
                </div>
                <div class="card">
                    <h3>可用余额</h3>
                    <div class="value">${{ "%.2f"|format(stats.available_balance) }}</div>
                    <small>可交易资金</small>
                </div>
                <div class="card">
                    <h3>已用保证金</h3>
                    <div class="value">${{ "%.2f"|format(stats.margin_used) }}</div>
                    <small>仓位占用</small>
                </div>
                <div class="card">
                    <h3>总盈亏</h3>
                    <div class="value {{ 'pnl-positive' if stats.total_pnl >= 0 else 'pnl-negative' }}">
                        ${{ "%.2f"|format(stats.total_pnl) }}
                    </div>
                    <small>已实现+未实现</small>
                </div>
                <div class="card">
                    <h3>未实现盈亏</h3>
                    <div class="value {{ 'pnl-positive' if stats.unrealized_pnl >= 0 else 'pnl-negative' }}">
                        ${{ "%.2f"|format(stats.unrealized_pnl) }}
                    </div>
                    <small>浮动盈亏</small>
                </div>
                <div class="card">
                    <h3>交易状态</h3>
                    <div class="value">
                        <span class="status-indicator {{ 'status-running' if stats.is_trading_running else 'status-stopped' }}"></span>
                        {{ '运行中' if stats.is_trading_running else '已停止' }}
                    </div>
                    <small>{{ '24小时自动' if stats.is_trading_running else '点击启动' }}</small>
                </div>
            </div>
            
            <div class="section">
                <h2>📊 当前持仓</h2>
                {% if positions %}
                <table>
                    <thead>
                        <tr>
                            <th>交易对</th>
                            <th>方向</th>
                            <th>数量</th>
                            <th>开仓价格</th>
                            <th>当前价格</th>
                            <th>未实现盈亏</th>
                            <th>保证金</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for pos in positions %}
                        <tr>
                            <td><strong>{{ pos.symbol }}</strong></td>
                            <td>{{ pos.side }}</td>
                            <td>{{ pos.size }}</td>
                            <td>${{ "%.2f"|format(pos.entry_price) }}</td>
                            <td>${{ "%.2f"|format(pos.current_price) }}</td>
                            <td class="{{ 'pnl-positive' if pos.unrealized_pnl >= 0 else 'pnl-negative' }}">
                                ${{ "%.2f"|format(pos.unrealized_pnl) }}
                            </td>
                            <td>${{ "%.2f"|format(pos.margin_used) }}</td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
                {% else %}
                <p style="text-align: center; color: #999; padding: 20px;">暂无持仓</p>
                {% endif %}
            </div>
            
            <div class="section">
                <h2>📈 API测试</h2>
                <div style="text-align: center; margin: 20px 0;">
                    <button class="btn" onclick="testAPI('market')">测试市场数据API</button>
                    <button class="btn" onclick="testAPI('positions')">测试持仓API</button>
                    <button class="btn" onclick="testAPI('transactions')">测试交易流水API</button>
                    <button class="btn" onclick="testAPI('health')">测试健康检查</button>
                </div>
                <div id="api-result" style="background: #f8f9fa; padding: 15px; border-radius: 8px; margin-top: 20px; display: none;">
                    <h4>API响应:</h4>
                    <pre id="api-response" style="background: #1e1e1e; color: #00ff00; padding: 10px; border-radius: 4px; overflow-x: auto;"></pre>
                </div>
            </div>
            
            <div class="footer">
                <p><strong>Freqtrade 智能交易系统</strong> | 简化版服务器</p>
                <p>最后更新: {{ now }}</p>
                <p>状态: ✅ 正常运行 | 数据: 模拟+数据库</p>
            </div>
        </div>
        
        <script>
            function testAPI(endpoint) {
                const endpoints = {
                    'market': '/api/v1/market/prices',
                    'positions': '/api/v1/positions',
                    'transactions': '/api/v1/transactions',
                    'health': '/api/v1/health'
                };
                
                const url = endpoints[endpoint];
                if (!url) return;
                
                fetch(url)
                    .then(response => response.json())
                    .then(data => {
                        document.getElementById('api-result').style.display = 'block';
                        document.getElementById('api-response').textContent = JSON.stringify(data, null, 2);
                    })
                    .catch(error => {
                        document.getElementById('api-result').style.display = 'block';
                        document.getElementById('api-response').textContent = '错误: ' + error.message;
                    });
            }
            
            // 自动刷新市场数据
            setInterval(() => {
                fetch('/api/v1/market/prices')
                    .then(response => response.json())
                    .then(data => {
                        console.log('市场数据已更新:', data);
                    })
                    .catch(error => console.error('更新失败:', error));
            }, 30000);
        </script>
    </body>
    </html>
    '''
    
    return render_template_string(html_template, **mock_data)

@app.route('/api/v1/market/prices')
def api_market_prices():
    """市场价格API - 返回缓存数据或默认值"""
    try:
        # 如果缓存为空，返回一些默认值
        if not market_data_cache:
            default_data = [
                {"symbol": "BTC/USDT", "price": 97500.0, "change_24h": 2.5, "volume_24h": 1500000000},
                {"symbol": "ETH/USDT", "price": 3200.0, "change_24h": -1.2, "volume_24h": 800000000},
                {"symbol": "SOL/USDT", "price": 245.0, "change_24h": 5.8, "volume_24h": 250000000}
            ]
            return jsonify({
                "success": True,
                "data": default_data,
                "timestamp": time.time(),
                "count": len(default_data),
                "data_source": "cached"
            })
        
        return jsonify({
            "success": True,
            "data": list(market_data_cache.values()),
            "timestamp": time.time(),
            "count": len(market_data_cache),
            "data_source": "cached"
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/positions')
def api_positions():
    """仓位API - 从数据库读取"""
    try:
        positions = []
        try:
            conn = sqlite3.connect('intelligent_trading_system.db')
            cursor = conn.cursor()
            cursor.execute('''
                SELECT symbol, side, size, entry_price, current_price, 
                       unrealized_pnl, margin_used, entry_time
                FROM trades 
                WHERE status='open'
            ''')
            for row in cursor.fetchall():
                positions.append({
                    'symbol': row[0],
                    'side': row[1],
                    'size': float(row[2] or 0.0),
                    'entry_price': float(row[3] or 0.0),
                    'current_price': float(row[4] or row[3] or 0.0),
                    'unrealized_pnl': float(row[5] or 0.0),
                    'margin_used': float(row[6] or 0.0),
                    'entry_time': float(row[7] or time.time())
                })
            conn.close()
        except Exception as db_error:
            print(f"数据库读取失败: {db_error}")
            # 返回模拟数据
            positions = [
                {
                    'symbol': 'BTC/USDT',
                    'side': 'long',
                    'size': 0.01,
                    'entry_price': 97000.0,
                    'current_price': 97500.0,
                    'unrealized_pnl': 50.0,
                    'margin_used': 97.0,
                    'entry_time': time.time() - 3600
                },
                {
                    'symbol': 'ETH/USDT',
                    'side': 'long',
                    'size': 0.1,
                    'entry_price': 3150.0,
                    'current_price': 3200.0,
                    'unrealized_pnl': 5.0,
                    'margin_used': 31.5,
                    'entry_time': time.time() - 7200
                },
                {
                    'symbol': 'SOL/USDT',
                    'side': 'short',
                    'size': 1.0,
                    'entry_price': 250.0,
                    'current_price': 245.0,
                    'unrealized_pnl': 5.0,
                    'margin_used': 25.0,
                    'entry_time': time.time() - 1800
                }
            ]
        
        return jsonify({
            'success': True,
            'data': {
                'positions': positions,
                'count': len(positions),
                'margin_used_total': sum(p['margin_used'] for p in positions)
            },
            'timestamp': time.time()
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/transactions')
def api_transactions():
    """交易流水API"""
    try:
        transactions = []
        try:
            conn = sqlite3.connect('intelligent_trading_system.db')
            cursor = conn.cursor()
            cursor.execute('''
                SELECT symbol, side, size, entry_price, exit_price, 
                       realized_pnl, entry_time, exit_time, status
                FROM trades 
                ORDER BY entry_time DESC 
                LIMIT 100
            ''')
            for row in cursor.fetchall():
                transactions.append({
                    'symbol': row[0],
                    'side': row[1],
                    'size': float(row[2] or 0.0),
                    'entry_price': float(row[3] or 0.0),
                    'exit_price': float(row[4] or 0.0) if row[4] else None,
                    'realized_pnl': float(row[5] or 0.0),
                    'entry_time': float(row[6] or time.time()),
                    'exit_time': float(row[7] or 0.0) if row[7] else None,
                    'status': row[8]
                })
            conn.close()
        except Exception as db_error:
            print(f"数据库读取失败: {db_error}")
            # 返回空列表
            pass
            
        return jsonify({
            'success': True,
            'data': {
                'transactions': transactions,
                'count': len(transactions)
            },
            'timestamp': time.time()
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/account')
def api_account():
    """账户信息API"""
    return jsonify({
        'success': True,
        'data': {
            'account_balance': account_balance,
            'available_balance': available_balance,
            'margin_used': account_balance - available_balance,
            'total_pnl': total_pnl
        },
        'timestamp': time.time()
    })

@app.route('/api/v1/health')
def api_health():
    """健康检查"""
    return jsonify({
        'success': True,
        'data': {
            'status': 'healthy',
            'timestamp': time.time(),
            'server': 'simple_server'
        }
    })

@app.route('/api/v1/routes')
def api_routes():
    """API路由列表"""
    routes = []
    for rule in app.url_map.iter_rules():
        if 'static' not in str(rule):
            routes.append({
                'url': str(rule),
                'methods': list(rule.methods)
            })
    return jsonify({
        'success': True,
        'data': routes,
        'count': len(routes),
        'timestamp': time.time()
    })

def update_market_data():
    """后台线程更新市场数据"""
    global market_data_cache
    while True:
        try:
            # 模拟一些市场数据
            import random
            base_prices = {
                'BTC/USDT': 97500,
                'ETH/USDT': 3200,
                'SOL/USDT': 245,
                'AVAX/USDT': 35,
                'LINK/USDT': 15
            }
            
            for symbol, base_price in base_prices.items():
                # 添加一些随机波动
                change = random.uniform(-0.02, 0.02)
                current_price = base_price * (1 + change)
                
                market_data_cache[symbol] = {
                    'symbol': symbol,
                    'price': round(current_price, 2),
                    'change_24h': round(random.uniform(-5, 5), 2),
                    'volume_24h': random.randint(100000000, 2000000000),
                    'timestamp': time.time()
                }
            
            print(f"市场数据已更新: {len(market_data_cache)} 个交易对")
            time.sleep(30)  # 30秒更新一次
            
        except Exception as e:
            print(f"更新市场数据失败: {e}")
            time.sleep(60)  # 出错时等待更长

if __name__ == '__main__':
    print("="*60)
    print("简化版交易服务器 - 启动中...")
    print("="*60)
    
    # 启动后台数据更新线程
    data_thread = threading.Thread(target=update_market_data, daemon=True)
    data_thread.start()
    print("✅ 后台数据更新线程已启动")
    
    # 等待初始数据
    time.sleep(2)
    
    port = int(os.environ.get('PORT', 8080))
    print(f"\n🚀 服务器启动成功!")
    print(f"   - Web界面: http://127.0.0.1:{port}")
    print(f"   - API接口: http://127.0.0.1:{port}/api/v1/")
    print(f"   - 健康检查: http://127.0.0.1:{port}/api/v1/health")
    print("\n可用API端点:")
    print("   - GET /api/v1/market/prices")
    print("   - GET /api/v1/positions") 
    print("   - GET /api/v1/transactions")
    print("   - GET /api/v1/account")
    print("   - GET /api/v1/health")
    print("   - GET /api/v1/routes")
    print("\n" + "="*60)
    
    # 启动Flask应用
    app.run(host='0.0.0.0', port=port, debug=False, threaded=True)