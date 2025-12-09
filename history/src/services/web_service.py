import os
import logging
import json
import uuid
import pandas as pd
from datetime import datetime, timedelta
from flask import Flask, render_template, jsonify, send_from_directory, request, redirect, url_for
from typing import Dict, Any, List, Optional

from ..core.data_processor import DataProcessor
from ..core.data_source import DataSourceManager
from ..core.config_manager import get_config_manager
from ..core.enhanced_validator import EnhancedDataValidator
from ..core.storage_manager import get_storage_manager

logger = logging.getLogger(__name__)


class WebService:
    """
    Web服务类 - 提供数据采集进度和历史数据的可视化界面
    """
    
    def __init__(self, app: Optional[Flask] = None):
        """
        初始化Web服务
        
        Args:
            app: Flask应用实例，如果不提供则创建新实例
        """
        self.config_manager = get_config_manager()
        self.app = app or Flask(
            __name__,
            template_folder=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'templates'),
            static_folder=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'static')
        )
        # 初始化tasks字典，用于存储任务信息
        self.tasks = {}
        
        # 获取配置
        self.api_config = self.config_manager.get_section("API")
        self.data_config = self.config_manager.get_section("DATA_COLLECTION")
        
        # 初始化服务组件
        # 从config_manager获取实际的配置对象
        config = self.config_manager.get_config()
        logger.info(f"配置对象类型: {type(config)}")
        logger.info(f"配置对象属性: {dir(config)}")
        # 检查是否有数据源配置
        if hasattr(config, 'EXCHANGE_SOURCES'):
            logger.info(f"交易所数据源配置: {len(config.EXCHANGE_SOURCES)}")
        else:
            logger.info("没有找到交易所数据源配置")
        
        self.data_source_manager = DataSourceManager(config)
        
        # 创建一个包装对象，满足DataProcessor的接口，但使用真实数据源获取
        class ExchangeManagerWrapper:
            def __init__(self, data_source_manager, config_manager):
                self._data_source_manager = data_source_manager
                self.config = config_manager
                if not hasattr(self.config, 'MAX_WORKERS'):
                    self.config.MAX_WORKERS = 4
                if not hasattr(self.config, 'BATCH_SIZE'):
                    self.config.BATCH_SIZE = 10
            
            def fetch_ohlcv(self, pair, timeframe, start_date=None, end_date=None):
                return self._data_source_manager.fetch_ohlcv(pair, timeframe, start_date, end_date)
            
            def fetch_ohlcv_fallback(self, pair, timeframe, start_date=None, end_date=None):
                return self._data_source_manager.fetch_ohlcv(pair, timeframe, start_date, end_date)

        exchange_manager_wrapper = ExchangeManagerWrapper(self.data_source_manager, self.config_manager)
        self.data_processor = DataProcessor(exchange_manager_wrapper)
        self.data_validator = EnhancedDataValidator(self.config_manager)
        
        # 初始化存储管理器，用于任务状态持久化
        self.storage_manager = get_storage_manager()

        # 交易对缓存
        self._symbols_cache = None
        self._symbols_cache_time = None
        self._symbols_cache_ttl = 600
        
        # 注册路由
        self._register_routes()
        
        logger.info("Web服务初始化完成")
    
    def _register_routes(self):
        """
        注册所有Web路由
        """
        @self.app.route('/')
        def index():
            """首页路由"""
            return render_template('index.html')
        
        @self.app.route('/dashboard')
        def dashboard():
            """仪表盘页面"""
            return render_template('dashboard.html')
        
        @self.app.route('/data')
        def data_view():
            """历史数据查看页面"""
            return render_template('data.html')

        @self.app.route('/historyv2')
        @self.app.route('/historyv2/')
        def history_v2_view():
            symbols_param = request.args.get('symbols')
            symbol = request.args.get('symbol', 'BTC/USDT')
            interval = request.args.get('interval', '1h')
            start_time = request.args.get('start_time')
            end_time = request.args.get('end_time')
            page = int(request.args.get('page', 1))
            page_size = int(request.args.get('page_size', 50))
            # 预加载交易对与数据
            try:
                symbols_resp = self.app.test_client().get('/api/symbols')
                symbols_data = symbols_resp.get_json() or {}
                symbols = symbols_data.get('symbols', [])
            except Exception:
                symbols = []
            # 预取历史数据
            try:
                params = {
                    'symbol': symbol,
                    'interval': interval,
                    'start_time': start_time or '',
                    'end_time': end_time or '',
                    'page': page,
                    'page_size': page_size,
                }
                if symbols_param:
                    params.pop('symbol', None)
                    params['symbols'] = symbols_param
                hist_resp = self.app.test_client().get('/api/v2/history', query_string=params)
                hist = hist_resp.get_json() or { 'data': [], 'count': 0 }
            except Exception:
                hist = { 'data': [], 'count': 0 }
            return render_template('history_v2.html', symbols=symbols, current_symbol=symbol, current_symbols=symbols_param or '', current_interval=interval, history=hist)
        
        @self.app.route('/sources')
        def sources_view():
            """数据源管理页面"""
            return render_template('sources.html')
        
        @self.app.route('/tasks')
        def tasks_view():
            """任务管理页面"""
            return render_template('task_management.html')

        @self.app.route('/task')
        @self.app.route('/task/')
        def task_view_alias():
            return render_template('task_management.html')

        @self.app.route('/stats')
        @self.app.route('/stats/')
        def stats_view():
            return render_template('stats.html')
        
        @self.app.route('/settings')
        def settings_view():
            """设置页面"""
            return render_template('settings.html')
        
        @self.app.route('/api/status', methods=['GET'])
        def api_status():
            """API状态接口 - 返回系统状态信息（包含系统资源与线程信息）"""
            try:
                import os, shutil, threading
                cpu_usage = 0.0
                mem_percent = 0.0
                disk_percent = 0.0
                try:
                    import psutil  # 可选依赖
                    cpu_usage = float(psutil.cpu_percent(interval=0.1))
                    mem_percent = float(psutil.virtual_memory().percent)
                except Exception:
                    cpu_usage = 0.0
                    mem_percent = 0.0
                try:
                    du = shutil.disk_usage(self.app.static_folder or os.getcwd())
                    disk_percent = round((du.used / du.total) * 100.0, 2) if du.total > 0 else 0.0
                except Exception:
                    disk_percent = 0.0
                # 线程信息
                threads_list = []
                try:
                    for t in threading.enumerate():
                        threads_list.append({
                            'name': t.name,
                            'ident': t.ident,
                            'daemon': t.daemon,
                            'alive': t.is_alive()
                        })
                except Exception:
                    threads_list = []
                threads_info = {
                    'total': threading.active_count(),
                    'details': threads_list
                }
                # 运行中任务数量（基于存储管理器）
                active_tasks = 0
                try:
                    all_tasks = self.storage_manager.get_all_tasks()
                    if isinstance(all_tasks, dict):
                        active_tasks = sum(1 for _, t in all_tasks.items() if isinstance(t, dict) and t.get('status') == 'running')
                    elif isinstance(all_tasks, list):
                        active_tasks = sum(1 for t in all_tasks if isinstance(t, dict) and t.get('status') == 'running')
                except Exception:
                    active_tasks = 0
                response_data = {
                    'status': 'ok',
                    'timestamp': datetime.utcnow().isoformat(),
                    'version': '1.0.0',
                    'cpu_usage': cpu_usage,
                    'memory_usage': {'percent': mem_percent},
                    'disk_usage': {'percent': disk_percent},
                    'process_info': {'pid': os.getpid()},
                    'threads': threads_info,
                    'collection_threads': [],
                    'active_tasks': active_tasks,
                }
                return jsonify(response_data), 200, {'Content-Type': 'application/json'}
            except Exception as e:
                logger.error(f"API状态接口错误: {str(e)}")
                return jsonify({'status': 'error', 'error': str(e)}), 500, {'Content-Type': 'application/json'}

        @self.app.route('/api/v2/symbols')
        def api_v2_symbols():
            try:
                return self.api_symbols()
            except Exception as e:
                logger.error(str(e))
                return jsonify({"error": str(e), "code": "symbols_fetch_failed"}), 500

        @self.app.route('/api/v2/history')
        def api_v2_history():
            try:
                pairs_param = request.args.get('symbols')
                pair = request.args.get('symbol')
                timeframe = request.args.get('interval', '1h')
                start_date_str = request.args.get('start_time')
                end_date_str = request.args.get('end_time')
                page = int(request.args.get('page', 1) or 1)
                page_size = int(request.args.get('page_size', 50) or 50)
                import os, pandas as pd
                data_dir = getattr(self.config_manager, 'DATA_DIR', os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data'))
                default_exchange = getattr(self.config_manager, 'DEFAULT_EXCHANGE', 'binance')
                start_date = None
                end_date = None
                if start_date_str:
                    try:
                        if isinstance(start_date_str, str) and len(start_date_str) > 10:
                            start_date = datetime.fromisoformat(start_date_str.replace('Z', '+00:00'))
                        else:
                            start_date = datetime.fromtimestamp(int(float(start_date_str)))
                        if start_date.tzinfo is not None:
                            start_date = datetime.fromtimestamp(start_date.timestamp())
                    except (ValueError, TypeError):
                        return jsonify({"error": "start_time格式无效", "code": "invalid_param"}), 400
                if end_date_str:
                    try:
                        if isinstance(end_date_str, str) and len(end_date_str) > 10:
                            end_date = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
                        else:
                            end_date = datetime.fromtimestamp(int(float(end_date_str)))
                        if end_date.tzinfo is not None:
                            end_date = datetime.fromtimestamp(end_date.timestamp())
                    except (ValueError, TypeError):
                        return jsonify({"error": "end_time格式无效", "code": "invalid_param"}), 400
                # 组装多币种
                pairs_list = []
                if pairs_param:
                    pairs_list = [p.strip() for p in pairs_param.split(',') if p.strip()]
                elif pair:
                    pairs_list = [pair]
                else:
                    return jsonify({"data": [], "count": 0, "interval": timeframe, "message": "未指定交易对", "code": "invalid_param"}), 400

                combined = []
                total_count = 0
                for pr in pairs_list:
                    formatted_pair = pr.replace('/', '_')
                    file_path = os.path.join(data_dir, default_exchange, f"{formatted_pair}_{timeframe}.csv")
                    if not os.path.exists(file_path):
                        # 跳过不存在的文件，但记录提示
                        continue
                    df = pd.read_csv(file_path)
                    if 'timestamp' in df.columns:
                        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True).dt.tz_localize(None)
                    if start_date:
                        df = df[df['timestamp'] >= start_date]
                    if end_date:
                        df = df[df['timestamp'] <= end_date]
                    total_count += len(df)
                    for _, r in df.iterrows():
                        ts = r['timestamp']
                        if isinstance(ts, pd.Timestamp):
                            ts = int(ts.timestamp())
                        elif isinstance(ts, datetime):
                            ts = int(ts.timestamp())
                        else:
                            try:
                                ts = int(ts)
                            except Exception:
                                ts = 0
                        combined.append({
                            "timestamp": ts,
                            "open": float(r.get('open', 0)),
                            "high": float(r.get('high', 0)),
                            "low": float(r.get('low', 0)),
                            "close": float(r.get('close', 0)),
                            "volume": float(r.get('volume', 0)),
                            "symbol": pr,
                        })
                # 排序
                combined.sort(key=lambda x: (x.get('symbol',''), x.get('timestamp',0)))
                # 分页：page_size<=0 表示不分页返回全部
                if page_size > 0:
                    start_idx = max(0, (page - 1) * page_size)
                    end_idx = start_idx + page_size
                    page_data = combined[start_idx:end_idx]
                else:
                    page_data = combined
                result = {"data": page_data, "count": total_count, "page": page, "page_size": page_size, "symbols": pairs_list, "interval": timeframe}
                if not page_data:
                    result["message"] = "未在当前日期范围内找到数据"
                    result["reason"] = "filtered_empty"
                return jsonify(result)
            except Exception as e:
                logger.error(f"v2历史数据失败: {str(e)}")
                return jsonify({"error": str(e), "code": "history_failed"}), 500

        @self.app.route('/api/v2/collect', methods=['POST'])
        def api_v2_collect():
            try:
                data = request.get_json() or {}
                symbol = data.get('symbol')
                interval = data.get('interval', '1h')
                start_date = data.get('start_time')
                end_date = data.get('end_time')
                if not symbol:
                    return jsonify({"error": "交易对不能为空", "code": "invalid_param"}), 400
                ports = [self.api_config.get('port', 8081), 8081]
                last_error = None
                for p in ports:
                    try:
                        import requests
                        url = f"http://127.0.0.1:{p}/api/data/fetch"
                        payload = {"pairs": [symbol], "timeframe": interval}
                        if start_date:
                            payload["start_date"] = start_date
                        if end_date:
                            payload["end_date"] = end_date
                        r = requests.post(url, json=payload, timeout=10)
                        if r.status_code in (200, 202):
                            return jsonify(r.json()), r.status_code
                        last_error = r.text
                    except Exception as e:
                        last_error = str(e)
                return jsonify({"error": last_error or "无法入队采集", "code": "collect_queued_failed"}), 500
            except Exception as e:
                logger.error(f"创建v2采集任务失败: {str(e)}")
                return jsonify({"error": str(e), "code": "collect_failed"}), 500

        @self.app.route('/api/v2/task/<task_id>')
        def api_v2_task(task_id: str):
            try:
                task = self.storage_manager.get_task(task_id)
                if not task:
                    return jsonify({"error": "任务不存在", "code": "task_not_found"}), 404
                # 保证序列化
                t = task.copy()
                if 'result' in t:
                    try:
                        json.dumps(t['result'])
                    except Exception:
                        t['result'] = str(t['result'])
                # 统一字段与派生信息
                if 'task_type' not in t:
                    t['task_type'] = t.get('type')
                if 'current_pair' not in t:
                    params_sym = None
                    try:
                        params_sym = (t.get('params') or {}).get('symbol')
                    except Exception:
                        params_sym = None
                    t['current_pair'] = t.get('current_pair') or params_sym or '未知'
                if 'progress' not in t:
                    t['progress'] = t.get('progress', 0)
                # 派生时长
                try:
                    meta = t.get('metadata') or {}
                    started = t.get('started_at') or meta.get('created_at') or t.get('created_at')
                    completed = t.get('completed_at') or t.get('updated_at') or meta.get('updated_at')
                    if started and completed:
                        sd = datetime.fromisoformat(started)
                        ed = datetime.fromisoformat(completed)
                        t['duration_secs'] = (ed - sd).total_seconds()
                except Exception:
                    pass
                # 统一日志
                try:
                    meta = t.get('metadata') or {}
                    logs = meta.get('logs')
                    if logs is None:
                        logs = t.get('logs') or []
                    t['logs'] = logs
                except Exception:
                    t['logs'] = []
                # 批量任务概要
                try:
                    subtasks = t.get('subtasks') or []
                    if isinstance(subtasks, list) and subtasks:
                        succ = sum(1 for s in subtasks if s.get('status') == 'completed')
                        fail = sum(1 for s in subtasks if s.get('status') == 'failed')
                        total = len(subtasks)
                        t['summary'] = {**(t.get('summary') or {}), 'total': total, 'success': succ, 'failed': fail}
                except Exception:
                    pass
                return jsonify(t)
            except Exception as e:
                return jsonify({"error": str(e), "code": "task_failed"}), 500

        @self.app.route('/api/task/<task_id>')
        def api_task_legacy(task_id: str):
            # 兼容旧路径，返回与v2一致的详情格式
            return api_v2_task(task_id)

        @self.app.route('/api/v2/stats')
        def api_v2_stats():
            try:
                interval = request.args.get('interval', '1h')
                rows = self.storage_manager.get_ohlcv_stats_by_timeframe(interval)
                total_points = sum(r.get('row_count', 0) for r in rows)
                stats = []
                for r in rows:
                    latest_ts = 0
                    try:
                        if r.get('latest_ts'):
                            latest_ts = int(datetime.fromisoformat(r.get('latest_ts')).timestamp())
                    except Exception:
                        latest_ts = 0
                    stats.append({
                        'symbol': r.get('symbol'),
                        'count': r.get('row_count', 0),
                        'latest_ts': latest_ts,
                        'file_size_kb': round(float(r.get('file_size_kb', 0.0)), 2)
                    })
                # 如数据库无记录，进行一次回填扫描
                if not stats:
                    import os, pandas as pd
                    data_dir = getattr(self.config_manager, 'DATA_DIR', os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data'))
                    exchange = getattr(self.config_manager, 'DEFAULT_EXCHANGE', 'binance')
                    exchange_dir = os.path.join(data_dir, exchange)
                    if os.path.exists(exchange_dir):
                        for fname in os.listdir(exchange_dir):
                            if not fname.endswith(f'_{interval}.csv'):
                                continue
                            symbol_slug = fname.replace(f'_{interval}.csv', '')
                            symbol = symbol_slug.replace('_', '/')
                            fpath = os.path.join(exchange_dir, fname)
                            try:
                                df = pd.read_csv(fpath, usecols=['timestamp'])
                                row_count = len(df)
                                latest_ts_dt = None
                                if row_count > 0:
                                    ts_series = pd.to_datetime(df['timestamp'], utc=True).dt.tz_localize(None)
                                    latest_ts_dt = ts_series.max().to_pydatetime()
                                size_kb = 0.0
                                try:
                                    size_kb = os.path.getsize(fpath) / 1024.0
                                except Exception:
                                    size_kb = 0.0
                                # 保存到数据库
                                self.storage_manager.save_ohlcv_stats(symbol, interval, row_count, latest_ts_dt or datetime.utcnow(), size_kb, fpath)
                                stats.append({
                                    'symbol': symbol,
                                    'count': row_count,
                                    'latest_ts': int((latest_ts_dt or datetime.utcnow()).timestamp()),
                                    'file_size_kb': round(float(size_kb), 2)
                                })
                            except Exception:
                                continue
                        total_points = sum(s.get('count', 0) for s in stats)
                return jsonify({'interval': interval, 'stats': stats, 'total_symbols': len(stats), 'total_points': total_points})
            except Exception as e:
                logger.error(f"v2统计失败: {str(e)}")
                return jsonify({"error": str(e), "code": "stats_failed"}), 500
        
        @self.app.route('/api/collect_async', methods=['POST'])
        def api_collect_async():
            try:
                data = request.get_json() or {}
                symbol = data.get('symbol')
                interval = data.get('interval', '1h')
                start_date = data.get('start_time')
                end_date = data.get('end_time')
                if not symbol:
                    return jsonify({"error": "交易对不能为空", "code": "invalid_param"}), 400
                ports = [self.api_config.get('port', 8081), 8081]
                last_error = None
                for p in ports:
                    try:
                        import requests
                        url = f"http://127.0.0.1:{p}/api/data/fetch"
                        payload = {"pairs": [symbol], "timeframe": interval}
                        if start_date:
                            payload["start_date"] = start_date
                        if end_date:
                            payload["end_date"] = end_date
                        r = requests.post(url, json=payload, timeout=10)
                        if r.status_code in (200, 202):
                            return jsonify(r.json()), r.status_code
                        last_error = r.text
                    except Exception as e:
                        last_error = str(e)
                return jsonify({"error": last_error or "无法启动采集", "code": "collect_start_failed"}), 500
            except Exception as e:
                logger.error(f"创建异步采集任务失败: {str(e)}")
                return jsonify({"error": str(e)}), 500
        
        @self.app.route('/api/tasks')
        def api_tasks():
            """获取所有任务列表"""
            try:
                # 从存储管理器获取所有任务
                tasks = self.storage_manager.get_all_tasks()
                tasks_list = []
                
                # 处理不同类型的返回值
                if isinstance(tasks, dict):
                    # 如果返回的是字典
                    for task_id, task in tasks.items():
                        try:
                            # 创建基本任务信息
                            task_info = {
                                "id": str(task_id),  # 确保task_id是字符串类型
                                "status": "unknown",
                                "progress": 0,
                                "created_at": "",
                                "updated_at": ""
                            }
                            
                            # 只在task是字典类型时尝试访问其字段
                            if isinstance(task, dict):
                                try:
                                    task_info["status"] = task.get("status", "unknown")
                                    task_info["progress"] = task.get("progress", 0)
                                    task_info["created_at"] = task.get("created_at", "")
                                    task_info["updated_at"] = task.get("updated_at", "")
                                except Exception as inner_e:
                                    logger.warning(f"处理任务基本信息时出错: {str(inner_e)}")
                            tasks_list.append(task_info)
                        except Exception as e:
                            logger.error(f"处理任务 {task_id} 时出错: {str(e)}")
                elif isinstance(tasks, list):
                    # 如果返回的是列表
                    for task in tasks:
                        try:
                            if isinstance(task, dict):
                                # 从任务字典中获取id
                                task_id = task.get("id", str(uuid.uuid4()))
                                # 创建基本任务信息
                                task_info = {
                                    "id": str(task_id),
                                    "status": task.get("status", "unknown"),
                                    "progress": task.get("progress", 0),
                                    "created_at": task.get("created_at", ""),
                                    "updated_at": task.get("updated_at", "")
                                }
                                tasks_list.append(task_info)
                        except Exception as e:
                            logger.error(f"处理任务项时出错: {str(e)}")
                    
                    # 为每个任务安全地添加可选字段
                    for task_info in tasks_list:
                        try:
                            # 查找对应的原始任务
                            original_task = None
                            if isinstance(tasks, dict):
                                original_task = tasks.get(task_info["id"]) or tasks.get(int(task_info["id"]))
                            elif isinstance(tasks, list):
                                for t in tasks:
                                    if isinstance(t, dict) and str(t.get("id")) == task_info["id"]:
                                        original_task = t
                                        break
                            
                            # 如果找到原始任务，添加可选字段
                            if isinstance(original_task, dict):
                                try:
                                    if "symbol" in original_task:
                                        task_info["symbol"] = original_task.get("symbol", "")
                                    if "symbols" in original_task:
                                        task_info["symbols"] = original_task.get("symbols", [])
                                    if "interval" in original_task:
                                        task_info["interval"] = original_task.get("interval", "")
                                    if "source" in original_task:
                                        task_info["source"] = original_task.get("source", "")
                                except Exception as inner_e:
                                    logger.warning(f"处理任务可选字段时出错: {str(inner_e)}")
                        except Exception as e:
                            logger.error(f"为任务添加可选字段时出错: {str(e)}")
                
                # 返回任务列表，格式化为前端期望的JSON结构
                return jsonify({"tasks": tasks_list})
            except Exception as e:
                # 记录异常并返回安全的错误响应
                logger.error(f"获取任务列表时出错: {str(e)}")
                # 保持与成功响应相同的基本结构，但添加错误信息
                return jsonify({"tasks": [], "error": str(e)}), 500
        
        @self.app.route('/api/task/<task_id>')
        def api_task_detail(task_id: str):
            """获取特定任务详情，包含完整的进度和日志信息"""
            # 从存储管理器获取任务
            task = self.storage_manager.get_task(task_id)
            if not task:
                return jsonify({"error": "任务不存在"}), 404
            
            # 确保返回的任务信息是可JSON序列化的
            task_copy = task.copy()
            
            # 确保metadata中的logs字段存在
            if 'metadata' not in task_copy:
                task_copy['metadata'] = {}
            if 'logs' not in task_copy['metadata']:
                task_copy['metadata']['logs'] = []
                
            # 确保进度字段存在
            if 'progress' not in task_copy:
                task_copy['progress'] = 0
                
            # 移除任何可能不可序列化的对象
            if 'result' in task_copy and isinstance(task_copy['result'], object):
                # 将结果转换为字符串或字典格式
                try:
                    # 尝试序列化为JSON，如果失败则转换为字符串
                    import json
                    json.dumps(task_copy['result'])
                except (TypeError, ValueError):
                    task_copy['result'] = str(task_copy['result'])
            
            return jsonify(task_copy)
        
        @self.app.route('/api/symbols')
        def api_symbols():
            """获取可用交易对列表"""
            try:
                import time
                now = time.time()
                # 命中缓存
                if self._symbols_cache and self._symbols_cache_time and (now - self._symbols_cache_time) < self._symbols_cache_ttl:
                    return jsonify({
                        "symbols": self._symbols_cache,
                        "meta": {"cache": True, "ttl": self._symbols_cache_ttl, "source_count": len(self.data_source_manager.data_sources)}
                    })

                # 获取所有数据源的交易对
                all_pairs_data = self.data_source_manager.get_available_pairs_from_all_sources()
                all_symbols = set()
                for pairs in all_pairs_data.values():
                    all_symbols.update(pairs)
                symbols_list = list(all_symbols)
                # 写入缓存
                self._symbols_cache = symbols_list
                self._symbols_cache_time = now
                return jsonify({
                    "symbols": symbols_list,
                    "meta": {"cache": False, "ttl": self._symbols_cache_ttl, "source_count": len(all_pairs_data)}
                })
            except Exception as e:
                logger.error(f"获取交易对失败: {str(e)}")
                return jsonify({"error": str(e), "code": "symbols_fetch_failed"}), 500
        
        @self.app.route('/api/intervals')
        def api_intervals():
            """获取可用时间周期列表"""
            intervals = [
                {"value": "1m", "label": "1分钟"},
                {"value": "5m", "label": "5分钟"},
                {"value": "15m", "label": "15分钟"},
                {"value": "30m", "label": "30分钟"},
                {"value": "1h", "label": "1小时"},
                {"value": "4h", "label": "4小时"},
                {"value": "1d", "label": "1天"},
                {"value": "1w", "label": "1周"},
                {"value": "1M", "label": "1月"}
            ]
            return jsonify({"intervals": intervals})
        
        @self.app.route('/api/sources')
        def api_data_sources():
            """获取可用数据源列表"""
            try:
                sources = self.data_source_manager.get_available_sources()
                return jsonify({"sources": sources})
            except Exception as e:
                logger.error(f"获取数据源失败: {str(e)}")
                return jsonify({"error": str(e)}), 500
        
        @self.app.route('/api/history')
        def api_history_data():
            """获取历史数据"""
            try:
                # 获取查询参数
                pair = request.args.get('symbol')
                timeframe = request.args.get('interval', '1h')
                limit_param = request.args.get('limit')
                try:
                    limit = int(limit_param) if limit_param is not None else 0
                except (ValueError, TypeError):
                    limit = 0
                start_date_str = request.args.get('start_time')
                end_date_str = request.args.get('end_time')
                
                # 验证必要参数 - 现在允许不提供symbol参数，查询所有交易对
                # if not pair:
                #     return jsonify({"error": "symbol参数是必需的"}), 400
                
                # 解析日期
                start_date = None
                end_date = None
                
                if start_date_str:
                    try:
                        # 支持ISO格式和时间戳
                        if isinstance(start_date_str, str) and len(start_date_str) > 10:
                            start_date = datetime.fromisoformat(start_date_str.replace('Z', '+00:00'))
                        else:
                            start_date = datetime.fromtimestamp(int(float(start_date_str)))
                        # 归一化为无时区时间，避免与CSV中的无时区时间比较报错
                        if start_date.tzinfo is not None:
                            start_date = datetime.fromtimestamp(start_date.timestamp())
                    except (ValueError, TypeError):
                        return jsonify({"error": "start_time格式无效，应为ISO时间字符串或时间戳"}), 400
                
                if end_date_str:
                    try:
                        # 支持ISO格式和时间戳
                        if isinstance(end_date_str, str) and len(end_date_str) > 10:
                            end_date = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
                        else:
                            end_date = datetime.fromtimestamp(int(float(end_date_str)))
                        # 归一化为无时区时间
                        if end_date.tzinfo is not None:
                            end_date = datetime.fromtimestamp(end_date.timestamp())
                    except (ValueError, TypeError):
                        return jsonify({"error": "end_time格式无效，应为ISO时间字符串或时间戳"}), 400
                
                # 读取数据文件
                import os
                import pandas as pd
                
                # 直接从config_manager获取配置
                data_dir = getattr(self.config_manager, 'DATA_DIR', os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data'))
                default_exchange = getattr(self.config_manager, 'DEFAULT_EXCHANGE', 'binance')
                
                all_data = []
                
                # 根据是否提供symbol参数决定查询单个交易对还是所有交易对
                if pair:
                    # 查询单个交易对
                    # 替换斜杠为下划线以匹配文件名格式
                    formatted_pair = pair.replace('/', '_')
                    file_path = os.path.join(
                        data_dir,
                        default_exchange,
                        f"{formatted_pair}_{timeframe}.csv"
                    )
                    
                    if not os.path.exists(file_path):
                        return jsonify({"error": "数据文件不存在", "code": "file_missing", "symbol": pair, "interval": timeframe}), 404
                    
                    # 加载数据
                    df = pd.read_csv(file_path)
                    # 转换时间戳列为datetime类型（统一为无时区）
                    if 'timestamp' in df.columns:
                        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True).dt.tz_localize(None)
                    
                    # 按时间过滤
                    if start_date:
                        df = df[df['timestamp'] >= start_date]
                    if end_date:
                        df = df[df['timestamp'] <= end_date]
                    
                    # 限制返回记录数
                    if limit > 0:
                        df = df.tail(limit)
                    
                    # 添加交易对信息
                    df['symbol'] = pair
                    all_data = df.to_dict('records')
                else:
                    # 查询所有交易对
                    exchange_dir = os.path.join(data_dir, default_exchange)
                    
                    if not os.path.exists(exchange_dir):
                        return jsonify({"data": [], "message": "数据目录不存在"}), 200
                    
                    # 获取所有符合时间周期的文件
                    for filename in os.listdir(exchange_dir):
                        if filename.endswith(f"_{timeframe}.csv"):
                            try:
                                # 提取交易对名称
                                pair_name = filename.replace(f"_{timeframe}.csv", "")
                                file_path = os.path.join(exchange_dir, filename)
                                
                                # 加载数据
                                df = pd.read_csv(file_path)
                                # 转换时间戳列为datetime类型（统一为无时区）
                                if 'timestamp' in df.columns:
                                    df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True).dt.tz_localize(None)
                                
                                # 按时间过滤
                                if start_date:
                                    df = df[df['timestamp'] >= start_date]
                                if end_date:
                                    df = df[df['timestamp'] <= end_date]
                                
                                # 限制每个交易对的返回记录数
                                if limit > 0:
                                    df = df.tail(limit)
                                
                                # 添加交易对信息
                                df['symbol'] = pair_name
                                
                                # 将数据添加到结果集
                                all_data.extend(df.to_dict('records'))
                            except Exception as inner_e:
                                logger.error(f"读取文件 {filename} 失败: {str(inner_e)}")
                                continue
                    
                    # 按时间戳排序所有数据
                    if all_data:
                        all_data.sort(key=lambda x: x.get('timestamp', 0))
                    
                    # 进一步限制总记录数
                    if limit > 0 and len(all_data) > limit:
                        all_data = all_data[-limit:]
                
                # 格式化时间戳并转换为整数时间戳
                formatted_data = []
                for record in all_data:
                    timestamp = record.get('timestamp')
                    if isinstance(timestamp, pd.Timestamp):
                        timestamp = timestamp.timestamp()
                    elif isinstance(timestamp, datetime):
                        timestamp = timestamp.timestamp()
                    
                    formatted_record = {
                        "timestamp": int(timestamp),
                        "open": float(record.get("open", 0)),
                        "high": float(record.get("high", 0)),
                        "low": float(record.get("low", 0)),
                        "close": float(record.get("close", 0)),
                        "volume": float(record.get("volume", 0))
                    }
                    
                    # 如果有交易对信息，添加到记录中
                    if 'symbol' in record:
                        formatted_record['symbol'] = record['symbol']
                    
                    formatted_data.append(formatted_record)
                
                # 返回结果
                result = {
                    "interval": timeframe,
                    "data": formatted_data,
                    "count": len(formatted_data)
                }
                
                # 如果指定了单个交易对，添加symbol字段
                if pair:
                    result["symbol"] = pair
                
                # 当没有数据时，添加提示原因
                if result["count"] == 0:
                    result["message"] = "未在当前日期范围内找到数据"
                    result["reason"] = "filtered_empty"
                return jsonify(result)
            except Exception as e:
                logger.error(f"获取历史数据失败: {str(e)}")
                return jsonify({"error": str(e)}), 500
        
        @self.app.route('/api/validate')
        def api_validate_data():
            """验证历史数据"""
            try:
                symbol = request.args.get('symbol', required=True)
                interval = request.args.get('interval', '1h')
                
                # 获取数据并验证
                data = self.data_processor.get_historical_data(
                    symbol=symbol,
                    interval=interval
                )
                
                validation_result = self.data_validator.validate_data(data)
                
                return jsonify({
                    "symbol": symbol,
                    "interval": interval,
                    "validation_result": validation_result
                })
            except Exception as e:
                logger.error(f"验证数据失败: {str(e)}")
                return jsonify({"error": str(e)}), 500
        
        @self.app.route('/api/collect', methods=['POST'])
        def api_collect_data():
            """开始采集数据任务"""
            try:
                data = request.get_json() or {}
                symbol = data.get('symbol')
                interval = data.get('interval', '1h')
                source = data.get('source', 'auto')
                limit = int(data.get('limit', 10000))
                
                # 处理start_time和end_time，支持ISO格式字符串和时间戳
                start_time = data.get('start_time')
                start_date = None
                if start_time is not None:
                    try:
                        # 尝试解析ISO格式时间字符串
                        if isinstance(start_time, str) and len(start_time) > 10:
                            start_date = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                            start_time = start_date.timestamp()
                        else:
                            # 尝试转换为整数时间戳
                            start_time = int(float(start_time))
                            start_date = datetime.fromtimestamp(start_time)
                    except (ValueError, TypeError):
                        return jsonify({"error": "start_time必须是有效的ISO时间字符串或时间戳"}), 400
                        
                end_time = data.get('end_time')
                end_date = None
                if end_time is not None:
                    try:
                        # 尝试解析ISO格式时间字符串
                        if isinstance(end_time, str) and len(end_time) > 10:
                            end_date = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
                            end_time = end_date.timestamp()
                        else:
                            # 尝试转换为整数时间戳
                            end_time = int(float(end_time))
                            end_date = datetime.fromtimestamp(end_time)
                    except (ValueError, TypeError):
                        return jsonify({"error": "end_time必须是有效的ISO时间字符串或时间戳"}), 400
                
                if not symbol:
                    return jsonify({"error": "交易对不能为空"}), 400
                
                # 创建任务ID，替换斜杠以避免URL路由问题
                task_id = f"collect_{symbol.replace('/', '_')}_{interval}_{datetime.utcnow().timestamp()}"
                
                # 创建任务记录
                self.tasks[task_id] = {
                    "id": task_id,
                    "symbol": symbol,
                    "interval": interval,
                    "source": source,
                    "limit": limit,
                    "start_time": start_time,
                    "end_time": end_time,
                    "status": "pending",
                    "progress": 0,
                    "created_at": datetime.utcnow().isoformat(),
                    "updated_at": datetime.utcnow().isoformat(),
                    "logs": []
                }
                
                # 这里不需要额外的try块，让主要的try-except处理所有逻辑
                # 更新任务状态
                task = self.storage_manager.get_task(task_id)
                if task:
                    task["status"] = "running"
                    self.storage_manager.save_task(
                        task_id=task_id,
                        task_type=task.get("type", "data_collection"),
                        status=task["status"],
                        progress=task.get("progress", 0),
                        params=task.get("params"),
                        metadata=task.get("metadata")
                    )
                self.tasks[task_id]["logs"].append("开始采集数据...")
                    
                # 执行数据采集 - 调整参数以匹配DataProcessor方法定义
                start_date = datetime.fromtimestamp(start_time) if start_time else None
                end_date = datetime.fromtimestamp(end_time) if end_time else None
                
                # 下载数据
                result = self.data_processor.download_historical_data(
                    pairs=[symbol],  # 将单个交易对包装成列表
                    timeframe=interval,  # 参数名改为timeframe
                    start_date=start_date,  # 参数名改为start_date
                    end_date=end_date  # 参数名改为end_date
                )
                
                # 保存数据到文件
                if symbol in result and not result[symbol].empty:
                    self.tasks[task_id]["logs"].append(f"开始保存 {symbol} 数据到文件...")
                    save_success = self.data_processor.process_data(
                        pair=symbol,
                        timeframe=interval,
                        start_date=start_date,
                        end_date=end_date,
                        update_mode='full'
                    )
                    if save_success:
                        self.tasks[task_id]["logs"].append(f"成功保存 {symbol} 数据到文件")
                    else:
                        self.tasks[task_id]["logs"].append(f"警告：保存 {symbol} 数据到文件失败")
                else:
                    self.tasks[task_id]["logs"].append(f"警告：没有找到 {symbol} 的数据，跳过保存")
                    
                # 更新进度和完成状态
                self._update_task_progress(task_id, 100)
                self.tasks[task_id]["status"] = "completed"
                self.tasks[task_id]["progress"] = 100
                
                # 确保result可序列化
                try:
                    import json
                    json.dumps(result)
                    self.tasks[task_id]["result"] = result
                except (TypeError, ValueError):
                    # 如果不可序列化，转换为字符串
                    self.tasks[task_id]["result"] = str(result)
                finally:
                    # 确保无论如何都会执行后续代码
                    pass
                
                self.tasks[task_id]["logs"].append(f"数据采集完成")
                self.tasks[task_id]["updated_at"] = datetime.utcnow().isoformat()
                
                # 保存任务状态到数据库
                self.storage_manager.save_task(
                        task_id=task_id,
                        task_type="data_collection",
                    status="completed",
                    progress=100,
                    result=self.tasks[task_id].get("result"),
                    params=self.tasks[task_id].get("params"),
                    metadata={"logs": self.tasks[task_id].get("logs")}
                )
                
                return jsonify({"success": True, "task_id": task_id, "status": "completed"}), 200
            except Exception as e:
                # 更新任务失败状态
                if task_id in self.tasks:
                    self.tasks[task_id]["status"] = "failed"
                    self.tasks[task_id]["error"] = str(e)
                    self.tasks[task_id]["logs"].append(f"错误: {str(e)}")
                    self.tasks[task_id]["updated_at"] = datetime.utcnow().isoformat()
                    
                    # 保存失败状态到数据库
                    try:
                        self.storage_manager.save_task(
                            task_id=task_id,
                            task_type="data_collection",
                            status="failed",
                            progress=0,
                            error=str(e),
                            params=self.tasks[task_id].get("params"),
                            metadata={"logs": self.tasks[task_id].get("logs")}
                        )
                    except Exception as db_error:
                        logger.error(f"保存任务失败状态到数据库时出错: {str(db_error)}")
                    
                    logger.error(f"数据采集任务失败: {str(e)}")
                    return jsonify({
                        "success": False,
                        "task_id": task_id,
                        "status": "failed",
                        "error": str(e)
                    }), 500
                    
            except Exception as e:
                logger.error(f"创建数据采集任务失败: {str(e)}")
                return jsonify({"error": str(e)}), 500
                
        @self.app.route('/api/batch_collect', methods=['POST'])
        def api_batch_collect_data():
            """批量采集多个交易对的数据"""
            try:
                data = request.get_json() or {}
                symbols = data.get('symbols', [])
                interval = data.get('interval', '1h')
                source = data.get('source', 'auto')
                limit = int(data.get('limit', 1000))
                
                # 安全处理start_time和end_time，确保它们是整数
                start_time = data.get('start_time')
                if start_time is not None:
                    try:
                        start_time = int(float(start_time))
                    except (ValueError, TypeError):
                        return jsonify({"error": "start_time必须是有效的数字"}), 400
                
                end_time = data.get('end_time')
                if end_time is not None:
                    try:
                        end_time = int(float(end_time))
                    except (ValueError, TypeError):
                        return jsonify({"error": "end_time必须是有效的数字"}), 400
                
                if not symbols or not isinstance(symbols, list):
                    return jsonify({"error": "交易对列表不能为空"}), 400
                
                # 创建批量任务ID
                batch_task_id = f"batch_collect_{len(symbols)}_{datetime.utcnow().timestamp()}"
                
                # 创建批量任务记录
                task_data = {
                    "id": batch_task_id,
                    "type": "batch",
                    "symbols": symbols,
                    "interval": interval,
                    "source": source,
                    "limit": limit,
                    "total_symbols": len(symbols),
                    "completed_symbols": 0,
                    "status": "running",
                    "progress": 0,
                    "created_at": datetime.utcnow().isoformat(),
                    "updated_at": datetime.utcnow().isoformat(),
                    "logs": [f"开始批量采集 {len(symbols)} 个交易对的数据"],
                    "subtasks": []
                }
                # 保存任务到存储管理器
                self.storage_manager.save_task(
                    task_id=batch_task_id,
                    task_type=task_data.get("type", "batch_collection"),
                    status=task_data.get("status", "running"),
                    progress=task_data.get("progress", 0),
                    params={
                        "symbols": symbols,
                        "interval": interval,
                        "source": source,
                        "limit": limit
                    },
                    metadata={
                        "total_symbols": task_data.get("total_symbols", 0),
                        "completed_symbols": task_data.get("completed_symbols", 0),
                        "logs": task_data.get("logs", []),
                        "subtasks": task_data.get("subtasks", [])
                    }
                )
                
                # 逐个处理交易对 (同步处理，以确保任务真正执行)
                for i, symbol in enumerate(symbols):
                    try:
                        # 创建子任务ID
                        subtask_id = f"collect_{symbol}_{interval}_{datetime.utcnow().timestamp()}_{i}"
                        
                        # 添加到子任务列表
                        task = self.storage_manager.get_task(batch_task_id)
                        if task:
                            task["subtasks"].append({
                                "id": subtask_id,
                                "symbol": symbol,
                                "status": "pending"
                            })
                            # 保存更新后的任务
                            self.storage_manager.save_task(
                                task_id=batch_task_id,
                                task_type=task.get("type", "batch_collection"),
                                status=task.get("status", "running"),
                                progress=task.get("progress", 0),
                                params=task.get("params"),
                                metadata=task.get("metadata")
                            )
                        
                        # 执行数据采集
                        result = self.data_processor.download_historical_data(
                            symbol=symbol,
                            interval=interval,
                            limit=limit,
                            source=source,
                            start_time=start_time,
                            end_time=end_time,
                            progress_callback=lambda p, s=symbol: logger.info(f"{s} 进度: {p}%")
                        )
                        
                        # 更新子任务状态
                        task = self.storage_manager.get_task(batch_task_id)
                        if task:
                            for subtask in task["subtasks"]:
                                if subtask["id"] == subtask_id:
                                    subtask["status"] = "completed"
                                    subtask["data_count"] = len(result)
                                    break
                            
                            # 更新批量任务进度
                            task["completed_symbols"] += 1
                            progress = (task["completed_symbols"] / task["total_symbols"]) * 100
                            task["progress"] = progress
                            task["logs"].append(f"{symbol} 采集完成，获取 {len(result)} 条数据")
                            task["updated_at"] = datetime.utcnow().isoformat()
                            # 保存更新后的任务
                            self.storage_manager.save_task(
                                task_id=batch_task_id,
                                task_type=task.get("type", "batch_collection"),
                                status=task.get("status", "running"),
                                progress=task.get("progress", 0),
                                params=task.get("params"),
                                metadata=task.get("metadata")
                            )
                        
                    except Exception as e:
                        # 更新子任务失败状态
                        task = self.storage_manager.get_task(batch_task_id)
                        if task:
                            for subtask in task["subtasks"]:
                                if subtask["id"] == subtask_id:
                                    subtask["status"] = "failed"
                                    subtask["error"] = str(e)
                                    break
                            
                            task["completed_symbols"] += 1
                            progress = (task["completed_symbols"] / task["total_symbols"]) * 100
                            task["progress"] = progress
                            task["logs"].append(f"{symbol} 采集失败: {str(e)}")
                            task["updated_at"] = datetime.utcnow().isoformat()
                            # 保存更新后的任务
                            self.storage_manager.save_task(
                                task_id=batch_task_id,
                                task_type=task.get("type", "batch_collection"),
                                status=task.get("status", "running"),
                                progress=task.get("progress", 0),
                                params=task.get("params"),
                                metadata=task.get("metadata")
                            )
                
                # 所有子任务完成后更新批量任务状态
                task = self.storage_manager.get_task(batch_task_id)
                if task:
                    task["status"] = "completed"
                    task["progress"] = 100
                    task["updated_at"] = datetime.utcnow().isoformat()
                    
                    # 统计成功和失败的数量
                    success_count = sum(1 for subtask in task["subtasks"] if subtask["status"] == "completed")
                    failed_count = sum(1 for subtask in task["subtasks"] if subtask["status"] == "failed")
                    
                    task["logs"].append(f"批量采集完成: 成功 {success_count} 个，失败 {failed_count} 个")
                    # 保存更新后的任务
                    self.storage_manager.save_task(
                        task_id=batch_task_id,
                        task_type=task.get("type", "batch_collection"),
                        status=task.get("status", "completed"),
                        progress=task.get("progress", 100),
                        params=task.get("params"),
                        metadata=task.get("metadata")
                    )
                
                return jsonify({
                    "task_id": batch_task_id,
                    "status": "completed",
                    "message": f"批量采集完成，共 {len(symbols)} 个交易对",
                    "total_symbols": len(symbols)
                })
                
            except Exception as e:
                logger.error(f"创建批量采集任务失败: {str(e)}")
                logger.error(f"错误类型: {type(e)}")
                import traceback
                logger.error(f"错误堆栈: {traceback.format_exc()}")
                return jsonify({"error": str(e)}), 500
                
        @self.app.route('/api/incremental_collect', methods=['POST'])
        def api_incremental_collect_data():
            """增量采集数据（从上次采集的最新时间点开始）"""
            try:
                logger.info("收到增量采集请求")
                data = request.get_json() or {}
                symbol = data.get('symbol')
                interval = data.get('interval', '1h')
                source = data.get('source', 'auto')
                
                logger.info(f"增量采集参数: symbol={symbol}, interval={interval}, source={source}")
                
                if not symbol:
                    logger.warning("交易对为空")
                    return jsonify({"error": "交易对不能为空"}), 400
                
                # 获取上次采集的最新时间
                try:
                    last_timestamp = self.data_processor.get_latest_timestamp(symbol, interval)
                    logger.info(f"获取到的last_timestamp: {last_timestamp}, 类型: {type(last_timestamp)}")
                except Exception as e:
                    logger.error(f"获取last_timestamp时出错: {str(e)}")
                    return jsonify({"error": f"获取历史时间戳失败: {str(e)}"}), 500
                
                if not last_timestamp:
                    logger.warning(f"未找到交易对 {symbol} 的历史数据")
                    return jsonify({"error": "未找到历史数据，请先进行完整采集"}), 400
                
                # 创建任务ID
                task_id = f"incremental_{symbol}_{interval}_{datetime.utcnow().timestamp()}"
                
                # 创建任务记录 - 简化版本，避免可能的序列化问题
                try:
                    # 构建简单的任务数据
                    params_data = {
                        "symbol": symbol,
                        "interval": interval,
                        "source": source,
                        "last_timestamp": str(last_timestamp) if last_timestamp else None
                    }
                    metadata_data = {
                        "created_at": datetime.utcnow().isoformat(),
                        "updated_at": datetime.utcnow().isoformat(),
                        "logs": [f"开始增量采集，从时间戳 {str(last_timestamp) if last_timestamp else '未知'} 开始"]
                    }
                    
                    logger.info(f"准备保存任务: task_id={task_id}")
                    # 内联检查JSON序列化
                    import json
                    try:
                        json.dumps(params_data)
                        logger.info(f"params_data可JSON序列化")
                    except Exception as e:
                        logger.error(f"params_data不可JSON序列化: {str(e)}")
                    try:
                        json.dumps(metadata_data)
                        logger.info(f"metadata_data可JSON序列化")
                    except Exception as e:
                        logger.error(f"metadata_data不可JSON序列化: {str(e)}")
                    logger.info(f"logs字段类型: {type(metadata_data['logs'])}, 内容: {metadata_data['logs']}")
                    
                    # 保存任务到存储管理器
                    self.storage_manager.save_task(
                        task_id=task_id,
                        task_type="incremental_collection",
                        status="pending",
                        progress=0,
                        params=params_data,
                        metadata=metadata_data
                    )
                    logger.info("任务保存成功")
                except Exception as e:
                    logger.error(f"保存任务时出错: {str(e)}")
                    logger.error(f"错误类型: {type(e)}")
                    import traceback
                    logger.error(f"错误堆栈: {traceback.format_exc()}")
                    return jsonify({"error": f"保存任务失败: {str(e)}"}), 500
                
                # 异步执行数据采集
                try:
                    logger.info("准备更新任务状态为running")
                    # 更新任务状态 - 直接创建新的任务数据，避免依赖get_task返回的结构
                    update_metadata = {
                        "created_at": datetime.utcnow().isoformat(),
                        "updated_at": datetime.utcnow().isoformat(),
                        "logs": [f"开始增量采集，从时间戳 {str(last_timestamp) if last_timestamp else '未知'} 开始", "开始采集数据..."]
                    }
                    
                    self.storage_manager.save_task(
                        task_id=task_id,
                        task_type="incremental_collection",
                        status="running",
                        progress=0,
                        params=params_data,
                        metadata=update_metadata
                    )
                    logger.info("任务状态更新成功")
                    
                    # 执行增量数据采集
                    # 处理时间戳类型转换，确保与DataProcessor兼容
                    if isinstance(last_timestamp, pd.Timestamp):
                        # 如果已经是Timestamp类型，直接使用
                        start_date = last_timestamp
                    else:
                        # 否则转换为datetime对象
                        try:
                            # 处理可能的毫秒时间戳
                            if float(last_timestamp) > 1e12:
                                start_date = datetime.fromtimestamp(float(last_timestamp) / 1000)
                            else:
                                start_date = datetime.fromtimestamp(float(last_timestamp))
                        except (ValueError, TypeError):
                            # 如果转换失败，使用当前时间减去一小时
                            start_date = datetime.utcnow() - timedelta(hours=1)
                    
                    # 调用正确的方法，传入交易对列表
                    result_dict = self.data_processor.download_historical_data(
                        pairs=[symbol],
                        timeframe=interval,
                        start_date=start_date,
                        end_date=datetime.utcnow()
                    )
                    
                    # 从结果字典中获取数据
                    result = result_dict.get(symbol, pd.DataFrame())
                    
                    # 更新任务完成状态 - 直接创建新的任务数据，避免访问get_task返回的logs
                    completion_metadata = {
                        "created_at": datetime.utcnow().isoformat(),
                        "updated_at": datetime.utcnow().isoformat(),
                        "logs": [
                            f"开始增量采集，从时间戳 {str(last_timestamp) if last_timestamp else '未知'} 开始",
                            "开始采集数据...",
                            f"增量采集完成，获取 {len(result)} 条新数据"
                        ]
                    }
                    
                    self.storage_manager.save_task(
                        task_id=task_id,
                        task_type="incremental_collection",
                        status="completed",
                        progress=100,
                        result={"new_data_count": len(result)},
                        params=params_data,
                        metadata=completion_metadata
                    )
                    
                    return jsonify({
                        "success": True,
                        "task_id": task_id,
                        "status": "started",
                        "message": "增量数据采集任务已开始",
                        "last_timestamp": last_timestamp,
                        "new_data_count": len(result)
                    })
                    
                except Exception as e:
                    # 更新任务失败状态 - 直接创建新的任务数据，避免访问get_task返回的logs
                    error_metadata = {
                        "created_at": datetime.utcnow().isoformat(),
                        "updated_at": datetime.utcnow().isoformat(),
                        "logs": [
                            f"开始增量采集，从时间戳 {str(last_timestamp) if last_timestamp else '未知'} 开始",
                            "开始采集数据...",
                            f"错误: {str(e)}"
                        ]
                    }
                    
                    self.storage_manager.save_task(
                        task_id=task_id,
                        task_type="incremental_collection",
                        status="failed",
                        progress=0,
                        error=str(e),
                        params=params_data,
                        metadata=error_metadata
                    )
                    
                    logger.error(f"增量数据采集任务失败: {str(e)}")
                    return jsonify({
                        "task_id": task_id,
                        "status": "failed",
                        "error": str(e)
                    }), 500
                    
            except Exception as e:
                logger.error(f"创建增量采集任务失败: {str(e)}")
                return jsonify({"error": str(e)}), 500
                
        @self.app.route('/api/historical_range', methods=['GET'])
        def api_get_historical_range():
            """获取某个交易对的历史数据时间范围"""
            try:
                symbol = request.args.get('symbol', required=True)
                interval = request.args.get('interval', '1h')
                
                if not symbol:
                    return jsonify({"error": "交易对不能为空"}), 400
                
                # 获取时间范围
                time_range = self.data_processor.get_historical_data_range(symbol, interval)
                
                return jsonify({
                    "symbol": symbol,
                    "interval": interval,
                    "first_timestamp": time_range.get('first_timestamp'),
                    "last_timestamp": time_range.get('last_timestamp'),
                    "data_points": time_range.get('data_points'),
                    "time_span_hours": time_range.get('time_span_hours')
                })
            except Exception as e:
                logger.error(f"获取历史数据范围失败: {str(e)}")
                return jsonify({"error": str(e)}), 500
        
        @self.app.route('/api/task/<task_id>/cancel', methods=['POST'])
        def api_cancel_task(task_id: str):
            """取消任务"""
            # 从存储管理器获取任务
            task = self.storage_manager.get_task(task_id)
            if not task:
                return jsonify({"error": "任务不存在"}), 404
            
            if task["status"] in ["completed", "failed", "canceled"]:
                return jsonify({"error": "任务已结束，无法取消"}), 400
            
            # 更新任务状态为取消
            task["status"] = "canceled"
            task["updated_at"] = datetime.utcnow().isoformat()
            
            # 安全地添加日志
            if 'metadata' not in task:
                task['metadata'] = {}
            if 'logs' not in task['metadata']:
                task['metadata']['logs'] = []
            task['metadata']['logs'].append("任务已取消")
            
            # 保存更新后的任务
            self.storage_manager.save_task(task_id, task)
            
            # 这里应该有取消实际执行任务的逻辑
            
            return jsonify({"status": "success", "message": "任务已取消"})
        
        @self.app.route('/api/config')
        def api_get_config():
            """获取系统配置"""
            config = {
                "api": self.api_config,
                "data_collection": self.data_config,
                "data_sources": self.config_manager.get_section("DATA_SOURCES"),
                "base": self.config_manager.get_section("BASE_CONFIG")
            }
            return jsonify(config)
        
        @self.app.route('/api/config', methods=['POST'])
        def api_update_config():
            """更新系统配置"""
            try:
                data = request.get_json()
                self.config_manager.update(data)
                
                # 重新加载配置
                self.api_config = self.config_manager.get_section("API")
                self.data_config = self.config_manager.get_section("DATA_COLLECTION")
                
                return jsonify({"status": "success", "message": "配置已更新"})
            except Exception as e:
                logger.error(f"更新配置失败: {str(e)}")
                return jsonify({"error": str(e)}), 500
        
        @self.app.route('/static/<path:filename>')
        def serve_static(filename):
            """提供静态文件"""
            return send_from_directory(self.app.static_folder, filename)
    
    def _update_task_progress(self, task_id: str, progress: float):
        """
        更新任务进度
        
        Args:
            task_id: 任务ID
            progress: 进度百分比 (0-100)
        """
        task = self.storage_manager.get_task(task_id)
        if task:
            task["progress"] = min(100, max(0, progress))
            task["updated_at"] = datetime.utcnow().isoformat()
            self.storage_manager.save_task(task_id, task)
    
    def start(self, host: Optional[str] = None, port: Optional[int] = None, debug: Optional[bool] = None):
        """
        启动Web服务
        
        Args:
            host: 主机地址
            port: 端口号
            debug: 是否启用调试模式
        """
        # 确保模板和静态文件夹存在
        self._ensure_directories()
        
        # 使用配置或传入的参数
        host = host or self.api_config.get("host", "0.0.0.0")
        port = port or self.api_config.get("port", 8000)
        debug = debug or self.api_config.get("debug", False)
        
        logger.info(f"Web服务启动在 http://{host}:{port}")
        
        # 启动Flask应用
        self.app.run(
            host=host,
            port=port,
            debug=debug,
            threaded=True
        )
    
    def _ensure_directories(self):
        """
        确保必要的目录存在
        """
        # 确保模板目录存在
        if not os.path.exists(self.app.template_folder):
            os.makedirs(self.app.template_folder, exist_ok=True)
            logger.info(f"创建模板目录: {self.app.template_folder}")
        
        # 确保静态目录存在
        if not os.path.exists(self.app.static_folder):
            os.makedirs(self.app.static_folder, exist_ok=True)
            logger.info(f"创建静态目录: {self.app.static_folder}")
            
            # 创建静态文件子目录
            for subdir in ['css', 'js', 'images', 'fonts']:
                os.makedirs(os.path.join(self.app.static_folder, subdir), exist_ok=True)
                
        # 确保数据目录存在
        data_dir = self.data_config.get("data_dir", os.path.join(os.getcwd(), "data"))
        if not os.path.exists(data_dir):
            os.makedirs(data_dir, exist_ok=True)
            logger.info(f"创建数据目录: {data_dir}")
    
    def stop(self):
        """
        停止Web服务
        """
        logger.info("停止Web服务...")
        # Flask没有直接的停止方法，在生产环境中通常由WSGI服务器管理
        # 这里可以添加清理资源的代码
        logger.info("Web服务已停止")


def create_web_service() -> WebService:
    """
    创建并返回WebService实例
    
    Returns:
        WebService实例
    """
    return WebService()