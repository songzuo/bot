#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
精简版API服务器 - 端口8082
专注于核心API功能，特别是交易流水
"""

import time
import sqlite3
import json
import logging
from flask import Flask, jsonify

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

class SimpleTradingEngine:
    def __init__(self):
        self.account_balance = 980.0
        self.available_balance = 980.0
        self.total_pnl = 0.0
        self.positions = {}
        self.load_from_database()

    def load_from_database(self):
        try:
            conn = sqlite3.connect('intelligent_trading_system.db')
            cursor = conn.cursor()
            cursor.execute("SELECT key, value FROM system_state")
            for row in cursor.fetchall():
                key, value = row
                if key in ['account_balance', 'available_balance', 'total_pnl']:
                    setattr(self, key, float(value))
            conn.close()
            logger.info(f"加载数据库: 账户余额={self.account_balance}")
        except Exception as e:
            logger.error(f"加载数据库失败: {e}")

    def get_account_summary(self):
        return {
            'account_balance': self.account_balance,
            'available_balance': self.available_balance,
            'margin_used': self.account_balance - self.available_balance,
            'total_pnl': self.total_pnl,
            'source': 'api_only_server'
        }

# 初始化
trading_engine = SimpleTradingEngine()

# ==================== API路由 ====================

@app.route('/api/v1/account/transactions', methods=['GET'])
def get_fund_transactions():
    """获取资金变动记录 - 核心功能"""
    try:
        conn = sqlite3.connect('intelligent_trading_system.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id, type, amount, balance_before, balance_after, timestamp, note, status FROM fund_transactions ORDER BY timestamp ASC LIMIT 100")
        rows = cursor.fetchall()
        conn.close()

        transactions = []
        for row in rows:
            transactions.append({
                'id': row[0],
                'type': row[1],
                'type_text': '入金' if row[1] == 'deposit' else ('出金' if row[1] == 'withdraw' else row[1]),
                'amount': row[2],
                'balance_before': row[3],
                'balance_after': row[4],
                'timestamp': row[5],
                'note': row[6] or '',
                'status': row[7]
            })

        result = {
            "success": True,
            "data": {
                "transactions": transactions,
                "count": len(transactions)
            },
            "timestamp": time.time(),
            "source": "api_only_8082"
        }

        logger.info(f"返回 {len(transactions)} 条交易流水记录")
        return jsonify(result)

    except Exception as e:
        logger.error(f"获取交易流水失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "success": False,
            "error": str(e),
            "data": {"transactions": [], "count": 0}
        }), 500

@app.route('/api/v1/account/balance', methods=['GET'])
def get_account_balance():
    """获取账户余额"""
    try:
        account_data = trading_engine.get_account_summary()
        return jsonify({
            "success": True,
            "data": account_data,
            "timestamp": time.time(),
            "source": "api_only_8082"
        })
    except Exception as e:
        logger.error(f"获取账户余额失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/v1/positions', methods=['GET'])
def get_positions():
    """获取仓位信息"""
    try:
        return jsonify({
            "success": True,
            "data": {
                'total_positions': len(trading_engine.positions),
                'open_positions': len(trading_engine.positions),
                'positions': [],
                'total_unrealized_pnl': 0.0
            },
            "timestamp": time.time(),
            "source": "api_only_8082"
        })
    except Exception as e:
        logger.error(f"获取仓位信息失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/v1/market/prices', methods=['GET'])
def get_all_prices():
    """获取市场数据"""
    try:
        market_data = {
            'BTC/USDT': {'price': 69500, 'change': 2.5},
            'ETH/USDT': {'price': 2550, 'change': -1.2},
            'BNB/USDT': {'price': 650, 'change': 0.8},
        }
        return jsonify({
            "success": True,
            "data": market_data,
            "timestamp": time.time(),
            "source": "api_only_8082"
        })
    except Exception as e:
        logger.error(f"获取市场数据失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/v1/trading/history', methods=['GET'])
def get_trading_history():
    """获取交易历史"""
    try:
        return jsonify({
            "success": True,
            "data": {
                "history": [],
                "pagination": {"limit": 200, "total_trades": 0},
                "current_positions": len(trading_engine.positions),
                "total_pnl": trading_engine.total_pnl
            },
            "timestamp": time.time(),
            "source": "api_only_8082"
        })
    except Exception as e:
        logger.error(f"获取交易历史失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/health', methods=['GET'])
def health_check():
    """健康检查"""
    return jsonify({
        'status': 'healthy',
        'service': 'API Only Server 8082',
        'timestamp': time.time(),
        'port': 8082,
        'note': '专注于核心API功能'
    })

@app.route('/')
def index():
    """首页 - 显示API列表"""
    return """
    <h1>API Only Server - 端口8082</h1>
    <h2>可用API端点:</h2>
    <ul>
        <li><a href="/api/v1/account/transactions">/api/v1/account/transactions</a> - 交易流水（核心功能）</li>
        <li><a href="/api/v1/account/balance">/api/v1/account/balance</a> - 账户余额</li>
        <li><a href="/api/v1/positions">/api/v1/positions</a> - 仓位信息</li>
        <li><a href="/api/v1/market/prices">/api/v1/market/prices</a> - 市场数据</li>
        <li><a href="/api/v1/trading/history">/api/v1/trading/history</a> - 交易历史</li>
        <li><a href="/health">/health</a> - 健康检查</li>
    </ul>
    <p>时间: """ + time.strftime('%Y-%m-%d %H:%M:%S') + """</p>
    """

if __name__ == '__main__':
    print("\n" + "="*80)
    print("API Only Server - 端口8082")
    print("专注于核心API功能，特别是交易流水管理")
    print("="*80)
    print("\n访问地址:")
    print("  API文档: http://127.0.0.1:8082/")
    print("  交易流水: http://127.0.0.1:8082/api/v1/account/transactions")
    print("  账户余额: http://127.0.0.1:8082/api/v1/account/balance")
    print("  健康检查: http://127.0.0.1:8082/health")
    print("\n" + "="*80 + "\n")

    app.run(host='0.0.0.0', port=8082, debug=False, threaded=True)
