from flask import Flask, jsonify, request
import time
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 创建Flask应用
app = Flask(__name__)

# 健康检查端点
@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'healthy',
        'timestamp': time.time()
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
            'account_balance': 1000.0,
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
        return jsonify({
            'success': True,
            'message': '入金成功',
            'data': {
                'amount': amount,
                'timestamp': time.time()
            }
        })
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

if __name__ == '__main__':
    # 打印所有路由
    print("已注册的路由:")
    for rule in app.url_map.iter_rules():
        print(f"  {rule}")
    
    # 启动服务器在不同端口
    print("\n启动最小化服务器在 http://127.0.0.1:8000")
    app.run(host='0.0.0.0', port=8000, debug=False)