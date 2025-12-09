"""
History Blueprint Adapter
把 history/src/services/web_service.py 的所有路由封装成 Blueprint，
挂载到 integrated_server 的 9000 端口，避免双端口/双进程
"""

import os
import logging
from flask import Blueprint, render_template, jsonify, send_from_directory, request, current_app
from history.src.services.web_service import WebService  # 复用原有业务逻辑

logger = logging.getLogger(__name__)

history_bp = Blueprint(
    'history',
    __name__,
    template_folder=os.path.join(os.path.dirname(__file__), 'templates_history'),
    static_folder=os.path.join(os.path.dirname(__file__), 'static_history'),
    url_prefix='/history'
)

# 全局 WebService 实例（懒加载）
_ws = None

def _get_ws():
    global _ws
    if _ws is None:
        _ws = WebService(app=current_app)
        _ws.register_routes()  # 原有注册逻辑，但会检测到 app 已存在，直接挂载蓝图
    return _ws

# ---------- 页面路由 ----------
@history_bp.route('/')
def index():
    return render_template('index.html')

@history_bp.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@history_bp.route('/data')
def data_view():
    return render_template('data.html')

@history_bp.route('/historyv2')
def history_v2_view():
    symbols_param = request.args.get('symbols')
    symbol = request.args.get('symbol', '')
    interval = request.args.get('interval', '1h')
    return render_template('history_v2.html', symbols=symbols_param or '', current_symbol=symbol, current_interval=interval)

@history_bp.route('/sources')
def sources_view():
    return render_template('sources.html')

@history_bp.route('/tasks')
def tasks_view():
    return render_template('task_management.html')

@history_bp.route('/stats')
def stats_view():
    return render_template('stats.html')

@history_bp.route('/settings')
def settings_view():
    return render_template('settings.html')

# ---------- API 路由（统一 /history/api/*） ----------
@history_bp.route('/api/status')
def api_status():
    ws = _get_ws()
    return jsonify(ws.get_system_status())

@history_bp.route('/api/v2/symbols')
def api_v2_symbols():
    ws = _get_ws()
    symbols = ws.get_available_symbols()
    return jsonify({"symbols": symbols})

@history_bp.route('/api/v2/history')
def api_v2_history():
    symbol = request.args.get('symbol')
    interval = request.args.get('interval', '1h')
    limit = int(request.args.get('limit', 500))
    if not symbol:
        return jsonify({"error": "symbol required"}), 400
    ws = _get_ws()
    df = ws.get_historical_data(symbol, interval, limit)
    return jsonify(df.to_dict(orient='records'))

@history_bp.route('/api/v2/collect', methods=['POST'])
def api_v2_collect():
    data = request.get_json(force=True, silent=True) or {}
    symbols = data.get('symbols', [])
    interval = data.get('interval', '1h')
    ws = _get_ws()
    task_id = ws.start_collection(symbols, interval)
    return jsonify({"task_id": task_id})

@history_bp.route('/api/v2/task/<task_id>')
def api_v2_task(task_id):
    ws = _get_ws()
    return jsonify(ws.get_task_status(task_id))

@history_bp.route('/api/v2/stats')
def api_v2_stats():
    ws = _get_ws()
    return jsonify(ws.get_stats())

# 静态文件
@history_bp.route('/static/<path:filename>')
def serve_static(filename):
    return send_from_directory(history_bp.static_folder, filename)

def register_history_blueprint(app):
    """供 integrated_server 调用，挂载蓝图"""
    app.register_blueprint(history_bp)
    logger.info("History Blueprint 已挂载到 /history*")