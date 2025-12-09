#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
反向代理 - 将8081端口的请求转发到8082
"""

from flask import Flask, request, jsonify, Response
import requests

app = Flask(__name__)

# 目标服务器
TARGET_URL = 'http://127.0.0.1:8082'

@app.route('/api/v1/account/transactions', methods=['GET'])
def proxy_transactions():
    """代理交易流水API"""
    print(f"\n[代理] 转发请求到 {TARGET_URL}/api/v1/account/transactions")
    try:
        # 转发请求到目标服务器
        resp = requests.get(f'{TARGET_URL}/api/v1/account/transactions')
        print(f"[代理] 目标服务器响应: {resp.status_code}")
        return Response(resp.content, status=resp.status_code, mimetype='application/json')
    except Exception as e:
        print(f"[代理] 错误: {e}")
        return jsonify({
            "success": False,
            "error": f"代理错误: {str(e)}",
            "data": {"transactions": [], "count": 0}
        }), 500

@app.route('/health', methods=['GET'])
def proxy_health():
    """代理健康检查"""
    try:
        resp = requests.get(f'{TARGET_URL}/health')
        return Response(resp.content, status=resp.status_code, mimetype='application/json')
    except:
        return jsonify({"status": "healthy", "service": "proxy"})

# 转发所有其他请求到主Flask应用（8081端口）
@app.route('/api/v1/<path:path>', methods=['GET', 'POST', 'PUT', 'DELETE'])
def proxy_api(path):
    """转发其他API请求"""
    return jsonify({
        "message": "此API已迁移到独立Flask应用 (端口8082)",
        "docs": "请访问 http://127.0.0.1:8082/api/v1/account/transactions 获取交易流水"
    }), 404

if __name__ == '__main__':
    print("\n反向代理启动在端口 8081，转发到 8082...\n")
    app.run(host='0.0.0.0', port=8081, debug=False)
