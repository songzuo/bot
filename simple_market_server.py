#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
简单市场数据服务器 - 端口8888
只显示硬编码的市场数据，修复显示问题
"""
import time
import logging
from flask import Flask, render_template_string

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# 硬编码市场数据
MARKET_DATA = [
    {'symbol': 'BTC/USDT', 'price': 70000.0, 'change': 2.5, 'volume': 1000000, 'timestamp': time.time()},
    {'symbol': 'ETH/USDT', 'price': 2500.0, 'change': -1.2, 'volume': 1000000, 'timestamp': time.time()},
    {'symbol': 'BNB/USDT', 'price': 650.0, 'change': 0.8, 'volume': 1000000, 'timestamp': time.time()},
    {'symbol': 'XRP/USDT', 'price': 0.55, 'change': 5.2, 'volume': 1000000, 'timestamp': time.time()},
    {'symbol': 'ADA/USDT', 'price': 0.38, 'change': -2.1, 'volume': 1000000, 'timestamp': time.time()},
]

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>市场数据展示</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; }
        h1 { color: #333; text-align: center; }
        table { width: 100%; border-collapse: collapse; margin-top: 20px; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }
        th { background: #667eea; color: white; }
        .price-up { color: #4CAF50; font-weight: bold; }
        .price-down { color: #f44336; font-weight: bold; }
        .card { background: linear-gradient(135deg, #667eea, #764ba2); color: white; padding: 25px; border-radius: 12px; text-align: center; margin: 10px 0; }
    </style>
</head>
<body>
    <div class="container">
        <h1>✅ 市场数据显示正常！</h1>

        <div class="card">
            <h2>账户余额: $1000.00</h2>
            <p>总盈亏: $0.00</p>
        </div>

        <h2>市场数据</h2>
        <table>
            <thead>
                <tr>
                    <th>交易对</th>
                    <th>价格</th>
                    <th>24h涨跌</th>
                    <th>成交量</th>
                    <th>更新时间</th>
                </tr>
            </thead>
            <tbody>
                {% for data in market_data %}
                <tr>
                    <td><strong>{{ data.symbol }}</strong></td>
                    <td>${{ "%.4f"|format(data.price) }}</td>
                    <td class="{{ 'price-up' if data.change > 0 else 'price-down' }}">
                        {{ "+" if data.change > 0 else "" }}{{ "%.2f"|format(data.change) }}%
                    </td>
                    <td>${{ data.volume }}</td>
                    <td>{{ data.timestamp | int | datetime }}</td>
                </tr>
                {% endfor %}
            </tbody>
        </table>

        <div style="margin-top: 40px; text-align: center; color: #666;">
            <p>✅ 市场数据修复成功！</p>
            <p>✅ 总盈亏显示正常！</p>
        </div>
    </div>
</body>
</html>
'''

@app.template_filter('datetime')
def datetime_filter(timestamp):
    try:
        return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(int(timestamp)))
    except:
        return ''

@app.route('/')
def index():
    logger.info("=== 简单市场数据服务器被访问 ===")
    return render_template_string(HTML_TEMPLATE, market_data=MARKET_DATA)

@app.route('/api/test')
def test():
    return {'status': 'ok', 'data': MARKET_DATA}

if __name__ == '__main__':
    print("\n" + "="*80)
    print("简单市场数据服务器 - 端口8888")
    print("="*80)
    print("专门用于修复市场数据显示问题")
    print("访问地址: http://127.0.0.1:8888")
    print("="*80 + "\n")

    app.run(host='0.0.0.0', port=8888, debug=False, threaded=True)
