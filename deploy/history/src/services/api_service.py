import logging
import asyncio
import queue
from flask import Flask, request, jsonify
import pandas as pd
import os
from datetime import datetime
from typing import Optional, Dict, Any, List
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from ..core.data_processor import DataProcessor
from ..core.data_source import DataSourceManager
from ..core.data_validator import DataValidator
from ..services.currency_service import get_currency_service
import config

logger = logging.getLogger(__name__)


class APIService:
    """
    RESTful API服务类，提供供freqtrade系统调用的接口
    """
    
    def __init__(self, config_module=None, history_service=None):
        # 使用传入的配置模块或默认配置
        self.config = config_module if config_module else config
        self.history_service = history_service  # 保存对HistoryService的引用
        self.currency_service = get_currency_service(self.config)  # 初始化币种服务
        self.app = Flask(__name__)
        self.data_processor = DataProcessor(self.config)
        self.data_source_manager = DataSourceManager(self.config)
        self.data_validator = DataValidator(self.config)
        # 添加存储管理器用于任务的数据库存储
        from ..core.storage_manager import get_storage_manager
        self.storage_manager = get_storage_manager()
        
        # 配置线程池，设置最大并发任务数为3
        self.MAX_CONCURRENT_TASKS = 3
        self.executor = ThreadPoolExecutor(max_workers=self.MAX_CONCURRENT_TASKS)
        
        # 任务管理
        self.running_tasks = {}  # 正在运行的任务
        self.waiting_tasks = queue.Queue()  # 等待执行的任务队列
        self.task_lock = Lock()  # 任务管理锁
        self.active_task_count = 0  # 当前活跃任务数
        
        # 注册路由
        self._register_routes()
        
        # 配置Flask
        self.app.config['JSON_SORT_KEYS'] = False
        self.app.config['JSONIFY_MIMETYPE'] = 'application/json'
    
    def _register_routes(self):
        """
        注册API路由
        """
        # 健康检查
        self.app.route('/api/health', methods=['GET'])(self.health_check)
        
        # 数据采集相关接口
        self.app.route('/api/data/fetch', methods=['POST'])(self.fetch_data)
        self.app.route('/api/data/status/<task_id>', methods=['GET'])(self.get_task_status)
        self.app.route('/api/data/cancel/<task_id>', methods=['POST'])(self.cancel_task)
        
        # 数据源管理接口
        self.app.route('/api/sources', methods=['GET'])(self.list_sources)
        self.app.route('/api/sources/<source_id>/status', methods=['GET'])(self.get_source_status)
        
        # 数据查询接口
        self.app.route('/api/data/pairs', methods=['GET'])(self.get_available_pairs)
        self.app.route('/api/data/history', methods=['GET'])(self.get_historical_data)
        
        # 系统管理接口
        self.app.route('/api/system/status', methods=['GET'])(self.get_system_status)
        self.app.route('/api/system/config', methods=['GET'])(self.get_system_config)
        self.app.route('/api/config/pairs-counts', methods=['GET'])(self.get_pairs_counts)
        
        # 价格获取接口
        self.app.route('/api/prices/consensus', methods=['GET'])(self.get_consensus_price)
        self.app.route('/api/prices/regional', methods=['GET'])(self.get_regional_price)
        
        # 币种管理接口
        self.app.route('/api/currencies', methods=['GET'])(self.get_currencies)
        self.app.route('/api/currencies/validate', methods=['POST'])(self.validate_currency)
    
    def health_check(self):
        """
        健康检查接口
        """
        try:
            # 检查数据目录是否可写
            data_dir = self.config.DATA_DIR
            is_writable = os.access(data_dir, os.W_OK)
            
            # 检查是否有可用的数据源
            has_available_sources = len(self.data_source_manager.get_available_sources()) > 0
            
            status = {
                'status': 'healthy',
                'timestamp': datetime.now().isoformat(),
                'data_directory': {
                    'path': data_dir,
                    'writable': is_writable
                },
                'has_available_sources': has_available_sources
            }
            
            return jsonify(status), 200
            
        except Exception as e:
            logger.error(f"健康检查失败: {str(e)}")
            return jsonify({
                'status': 'unhealthy',
                'error': str(e)
            }), 500
    
    def fetch_data(self):
        """
        触发数据采集任务，支持最多4个并发任务
        POST参数:
        - pairs: 交易对列表
        - timeframe: 时间周期
        - start_date: 开始日期 (ISO格式)
        - end_date: 结束日期 (ISO格式，可选)
        - update_mode: 更新模式 ('full' 或 'incremental')
        - source_priority: 数据源优先级列表 (可选)
        """
        try:
            data = request.get_json()
            
            # 验证必要参数
            if not data or 'pairs' not in data or 'timeframe' not in data:
                return jsonify({
                    'error': '缺少必要参数: pairs 和 timeframe'
                }), 400
            
            pairs = data.get('pairs')
            timeframe = data.get('timeframe')
            start_date_str = data.get('start_date')
            end_date_str = data.get('end_date')
            update_mode = data.get('update_mode', 'full')
            source_priority = data.get('source_priority', [])
            
            # 验证参数类型
            if not isinstance(pairs, list) or not pairs:
                return jsonify({'error': 'pairs 必须是非空列表'}), 400
            
            # 解析日期
            start_date = None
            end_date = None
            
            if start_date_str:
                try:
                    start_date = datetime.fromisoformat(start_date_str.replace('Z', '+00:00'))
                except ValueError:
                    return jsonify({'error': 'start_date 格式无效，应为ISO格式'}), 400
            
            if end_date_str:
                try:
                    end_date = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
                except ValueError:
                    return jsonify({'error': 'end_date 格式无效，应为ISO格式'}), 400
            
            # 创建任务ID
            task_id = f"fetch_{datetime.now().strftime('%Y%m%d%H%M%S')}_{hash(str(pairs)+timeframe)}"
            
            # 准备任务参数
            task_params = {
                'task_id': task_id,
                'pairs': pairs,
                'timeframe': timeframe,
                'start_date': start_date,
                'end_date': end_date,
                'update_mode': update_mode,
                'source_priority': source_priority,
                'start_date_str': start_date_str,
                'end_date_str': end_date_str
            }
            
            with self.task_lock:
                # 保存任务状态
                task_data = {
                    'status': 'waiting',
                    'started_at': datetime.now().isoformat(),
                    'params': {
                        'pairs': pairs,
                        'timeframe': timeframe,
                        'start_date': start_date_str,
                        'end_date': end_date_str,
                        'update_mode': update_mode
                    },
                    'progress': 0,
                    'queued_at': datetime.now().isoformat()
                }
                self.running_tasks[task_id] = task_data
                
                # 同时保存到数据库
                try:
                    if hasattr(self, 'storage_manager'):
                        self.storage_manager.save_task(task_id, 'fetch_data', task_data['status'], 
                                                     task_data['progress'], None, None, 
                                                     task_data['params'], {'queued_at': task_data['queued_at']})
                        logger.info(f"任务 {task_id} 已注册到数据库")
                except Exception as e:
                    logger.error(f"保存任务到数据库失败: {str(e)}")
                
                # 并发限制：超过限制则抢占最早运行中的任务
                if self.active_task_count >= self.MAX_CONCURRENT_TASKS:
                    self._preempt_oldest_running_task()
                # 直接启动任务
                self._start_task(task_params)
                status = 'running'
                message = '数据采集任务已启动（并发限制为3）'
            
            return jsonify({
                'task_id': task_id,
                'status': status,
                'message': message,
                'queue_position': self.waiting_tasks.qsize() if status == 'queued' else 0
            }), 202
            
        except Exception as e:
            logger.error(f"启动数据采集任务失败: {str(e)}")
            return jsonify({
                'error': str(e)
            }), 500
    
    def _start_task(self, task_params):
        """
        启动一个任务并更新计数
        """
        task_id = task_params['task_id']
        
        # 更新活跃任务计数
        self.active_task_count += 1
        
        # 更新任务状态
        self.running_tasks[task_id]['status'] = 'running'
        self.running_tasks[task_id]['started_processing_at'] = datetime.now().isoformat()
                
        # 更新数据库中的任务状态
        try:
            if hasattr(self, 'storage_manager'):
                self.storage_manager.save_task(task_id, 'fetch_data', 'running', 
                                             self.running_tasks[task_id]['progress'], None, None, 
                                             self.running_tasks[task_id]['params'], 
                                             {'started_processing_at': self.running_tasks[task_id]['started_processing_at']})
        except Exception as e:
                    logger.error(f"更新任务状态到数据库失败: {str(e)}")
        
        # 提交到线程池执行
        future = self.executor.submit(
            self._fetch_data_async,
            task_params['task_id'],
            task_params['pairs'],
            task_params['timeframe'],
            task_params['start_date'],
            task_params['end_date'],
            task_params['update_mode'],
            task_params['source_priority']
        )
        
        # 保存future引用
        self.running_tasks[task_id]['future'] = future
        
        # 注册回调
        future.add_done_callback(lambda f: self._task_done_callback(task_id, f))
        
        logger.info(f"开始执行任务 {task_id}，当前活跃任务数: {self.active_task_count}")

    def _preempt_oldest_running_task(self):
        """
        抢占并取消最早的运行中任务，以维持并发不超过MAX_CONCURRENT_TASKS
        """
        try:
            # 找到最早的运行中任务
            oldest_id = None
            oldest_time = None
            for tid, t in self.running_tasks.items():
                if t.get('status') in ['running', 'processing']:
                    ts = t.get('started_processing_at') or t.get('started_at')
                    if ts:
                        if oldest_time is None or ts < oldest_time:
                            oldest_time = ts
                            oldest_id = tid
            if oldest_id:
                task = self.running_tasks.get(oldest_id)
                future = task.get('future')
                if future:
                    future.cancel()
                task['status'] = 'cancelled'
                task['completed_at'] = datetime.now().isoformat()
                # 更新数据库中的取消状态
                try:
                    if hasattr(self, 'storage_manager'):
                        self.storage_manager.save_task(oldest_id, 'fetch_data', 'cancelled', 
                                                       task.get('progress', 0), None, None, 
                                                       task.get('params'), {'completed_at': task['completed_at'], 'preempted': True})
                except Exception as e:
                    logger.error(f"更新被抢占任务状态到数据库失败: {str(e)}")
                # 减少活跃任务计数
                if self.active_task_count > 0:
                    self.active_task_count -= 1
                logger.info(f"已抢占并取消最早任务 {oldest_id}，当前活跃任务数: {self.active_task_count}")
        except Exception as e:
            logger.error(f"抢占最早任务失败: {str(e)}")
    
    def _fetch_data_async(self, task_id: str, pairs: List[str], timeframe: str,
                        start_date: Optional[datetime], end_date: Optional[datetime],
                        update_mode: str, source_priority: List[str]) -> Dict[str, Any]:
        """
        异步执行数据采集
        """
        try:
            # 更新任务状态
            with self.task_lock:
                if task_id in self.running_tasks:
                    self.running_tasks[task_id]['status'] = 'processing'
            
            # 配置数据源优先级
            if source_priority:
                self.data_source_manager.set_source_priority(source_priority)
            
            results = {}
            total_pairs = len(pairs)
            # 初始化统计信息
            metrics = {
                'pairs_total': total_pairs,
                'pairs_processed': 0,
                'per_pair': {},
                'total_points_before': 0,
                'total_points_after': 0,
                'total_points_added': 0,
            }
            
            # 逐个交易对采集数据
            for idx, pair in enumerate(pairs):
                try:
                    # 更新进度
                    progress = int((idx + 1) / total_pairs * 100)
                    self.running_tasks[task_id]['progress'] = progress
                    self.running_tasks[task_id]['current_pair'] = pair
                    
                    # 更新数据库中的任务进度
                    try:
                        if hasattr(self, 'storage_manager'):
                            self.storage_manager.save_task(task_id, 'fetch_data', 'running', 
                                                           progress, None, None, 
                                                           self.running_tasks[task_id]['params'], 
                                                           {'current_pair': pair})
                    except Exception as e:
                        logger.error(f"更新任务进度到数据库失败: {str(e)}")
                    
                    # 采集数据
                    # 统计采集前数据点数量
                    try:
                        formatted_pair = pair.replace('/', '_')
                        data_dir = getattr(self.config, 'DATA_DIR', './data')
                        exchange_dir = os.path.join(os.path.abspath(data_dir), 'binance')
                        file_path = os.path.join(exchange_dir, f"{formatted_pair}_{timeframe}.csv")
                        before_count = 0
                        if os.path.exists(file_path):
                            try:
                                df_before = pd.read_csv(file_path)
                                before_count = len(df_before)
                            except Exception:
                                before_count = 0
                    except Exception:
                        before_count = 0
                    success = self.data_processor.process_data(
                        pair=pair,
                        timeframe=timeframe,
                        start_date=start_date,
                        end_date=end_date,
                        update_mode=update_mode
                    )
                    
                    # 统计采集后数据点数量
                    after_count = before_count
                    try:
                        if os.path.exists(file_path):
                            df_after = pd.read_csv(file_path)
                            after_count = len(df_after)
                    except Exception:
                        pass
                    added = max(0, after_count - before_count)
                    metrics['per_pair'][pair] = {
                        'before': before_count,
                        'after': after_count,
                        'added': added,
                        'timeframe': timeframe,
                        'update_mode': update_mode,
                    }
                    metrics['pairs_processed'] += 1
                    metrics['total_points_before'] += before_count
                    metrics['total_points_after'] += after_count
                    metrics['total_points_added'] += added

                    results[pair] = {
                        'status': 'success' if success else 'failed',
                        'timeframe': timeframe,
                        'update_mode': update_mode
                    }
                    
                    if not success:
                        logger.warning(f"交易对 {pair} 数据采集失败")
                        
                except Exception as e:
                    logger.error(f"处理交易对 {pair} 时出错: {str(e)}")
                    results[pair] = {
                        'status': 'error',
                        'error': str(e)
                    }
            
            # 统计结果
            success_count = sum(1 for r in results.values() if r['status'] == 'success')
            failed_count = sum(1 for r in results.values() if r['status'] == 'failed')
            error_count = sum(1 for r in results.values() if r['status'] == 'error')
            
            # 计算时长
            duration_secs = None
            try:
                started = self.running_tasks.get(task_id, {}).get('started_processing_at')
                if started:
                    started_dt = datetime.fromisoformat(started)
                    duration_secs = (datetime.now() - started_dt).total_seconds()
            except Exception:
                pass

            return {
                'status': 'completed',
                'results': results,
                'summary': {
                    'total': total_pairs,
                    'success': success_count,
                    'failed': failed_count,
                    'error': error_count,
                    'duration_secs': duration_secs,
                },
                'metrics': metrics,
            }
            
        except Exception as e:
            logger.error(f"异步数据采集失败: {str(e)}")
            return {
                'status': 'error',
                'error': str(e)
            }
    
    def _task_done_callback(self, task_id: str, future):
        """
        任务完成回调，处理任务结束后的资源清理和队列管理
        """
        try:
            with self.task_lock:
                if task_id in self.running_tasks:
                    # 更新任务状态
                    if future.exception():
                        # 任务异常
                        self.running_tasks[task_id]['status'] = 'error'
                        error_msg = str(future.exception())
                        self.running_tasks[task_id]['error'] = error_msg
                        
                        # 更新数据库中的失败状态
                        try:
                            if hasattr(self, 'storage_manager'):
                                self.storage_manager.save_task(task_id, 'fetch_data', 'error', 
                                                           self.running_tasks[task_id]['progress'], 
                                                           {'error': error_msg}, error_msg, 
                                                           self.running_tasks[task_id]['params'], None)
                        except Exception as e:
                            logger.error(f"更新任务失败状态到数据库失败: {str(e)}")
                    else:
                        # 任务正常完成
                        result = future.result()
                        self.running_tasks[task_id].update(result)
                        
                        # 更新数据库中的完成状态
                        try:
                            if hasattr(self, 'storage_manager'):
                                to_save = result.copy()
                                to_save['metrics'] = self.running_tasks[task_id].get('metrics', {})
                                self.storage_manager.save_task(task_id, 'fetch_data', 'completed', 
                                                           100, to_save, None, 
                                                           self.running_tasks[task_id]['params'], None)
                                logger.info(f"任务 {task_id} 状态已更新到数据库")
                        except Exception as e:
                            logger.error(f"更新任务完成状态到数据库失败: {str(e)}")
                    
                    # 记录完成时间
                    self.running_tasks[task_id]['completed_at'] = datetime.now().isoformat()
                    
                    # 减少活跃任务计数
                    self.active_task_count -= 1
                    logger.info(f"任务 {task_id} 完成，当前活跃任务数: {self.active_task_count}")
                    
                    # 检查是否有等待的任务需要启动
                    if not self.waiting_tasks.empty() and self.active_task_count < self.MAX_CONCURRENT_TASKS:
                        next_task = self.waiting_tasks.get()
                        self._start_task(next_task)
        except Exception as e:
            logger.error(f"任务回调处理失败: {str(e)}")
    
    def get_task_status(self, task_id: str):
        """
        获取任务状态，支持查看等待队列中的任务
        """
        if task_id not in self.running_tasks:
            return jsonify({'error': '任务ID不存在'}), 404
        
        task = self.running_tasks[task_id]
        
        # 构建响应
        response = {
            'task_id': task_id,
            'status': task['status'],
            'started_at': task['started_at'],
            'progress': task.get('progress', 0),
            'params': task['params']
        }
        
        # 添加等待队列信息
        if task['status'] == 'waiting':
            response['queued_at'] = task.get('queued_at')
            # 计算当前队列位置（这是一个近似值）
            position = 0
            for t in self.waiting_tasks.queue:
                if t['task_id'] == task_id:
                    break
                position += 1
            response['queue_position'] = position + 1
        
        # 添加当前处理信息
        if 'current_pair' in task:
            response['current_pair'] = task['current_pair']
        
        # 添加完成信息
        if task['status'] in ['completed', 'error', 'cancelled']:
            response['completed_at'] = task.get('completed_at')
            if 'results' in task:
                response['results'] = task['results']
            if 'summary' in task:
                response['summary'] = task['summary']
            if 'error' in task:
                response['error'] = task['error']
            if 'metrics' in task:
                response['metrics'] = task['metrics']
            # 计算时长
            try:
                if response.get('started_at') and response.get('completed_at'):
                    start_dt = datetime.fromisoformat(response['started_at'])
                    end_dt = datetime.fromisoformat(response['completed_at'])
                    response['duration_secs'] = (end_dt - start_dt).total_seconds()
            except Exception:
                pass
        
        return jsonify(response), 200
    
    def cancel_task(self, task_id: str):
        """
        取消任务，支持取消运行中和等待中的任务
        """
        if task_id not in self.running_tasks:
            return jsonify({'error': '任务ID不存在'}), 404
        
        with self.task_lock:
            task = self.running_tasks[task_id]
            
            if task['status'] == 'waiting':
                # 从等待队列中移除（需要重新创建队列，这是一种简单的方式）
                new_queue = queue.Queue()
                found = False
                
                while not self.waiting_tasks.empty():
                    queued_task = self.waiting_tasks.get()
                    if queued_task['task_id'] != task_id or found:
                        new_queue.put(queued_task)
                    else:
                        found = True
                        logger.info(f"从等待队列中移除任务 {task_id}")
                
                # 替换队列
                self.waiting_tasks = new_queue
                
                # 更新任务状态
                task['status'] = 'cancelled'
                task['completed_at'] = datetime.now().isoformat()
                
                # 更新数据库中的取消状态
                try:
                    if hasattr(self, 'storage_manager'):
                        self.storage_manager.save_task(task_id, 'fetch_data', 'cancelled', 
                                                           task['progress'], None, None, 
                                                           task.get('params'), {'completed_at': task['completed_at']})
                except Exception as e:
                    logger.error(f"更新任务取消状态到数据库失败: {str(e)}")
                
                return jsonify({
                    'task_id': task_id,
                    'status': 'cancelled',
                    'message': '等待中的任务已取消'
                }), 200
                
            elif task['status'] in ['running', 'processing']:
                try:
                    future = task.get('future')
                    if future:
                        future.cancel()
                    
                    task['status'] = 'cancelled'
                    task['completed_at'] = datetime.now().isoformat()
                    
                    # 更新数据库中的取消状态
                    try:
                        if hasattr(self, 'storage_manager'):
                            self.storage_manager.save_task(task_id, 'fetch_data', 'cancelled', 
                                                           task['progress'], None, None, 
                                                           task.get('params'), {'completed_at': task['completed_at']})
                    except Exception as e:
                        logger.error(f"更新任务取消状态到数据库失败: {str(e)}")
                    
                    # 减少活跃任务计数
                    self.active_task_count -= 1
                    
                    # 如果有等待的任务，立即启动下一个
                    if not self.waiting_tasks.empty():
                        next_task = self.waiting_tasks.get()
                        self._start_task(next_task)
                    
                    return jsonify({
                        'task_id': task_id,
                        'status': 'cancelled',
                        'message': '运行中的任务已取消'
                    }), 200
                    
                except Exception as e:
                    logger.error(f"取消任务失败: {str(e)}")
                    return jsonify({
                        'error': str(e)
                    }), 500
            else:
                return jsonify({
                    'error': f"任务状态为 {task['status']}，无法取消"
                }), 400
    
    def list_sources(self):
        """
        列出所有可用的数据源
        """
        try:
            sources = self.data_source_manager.get_available_sources()
            
            # 获取每个数据源的状态
            sources_info = []
            for source in sources:
                try:
                    source.connect()
                    status = source.get_status()
                    sources_info.append(status)
                except Exception as e:
                    logger.warning(f"获取数据源 {source.name} 状态失败: {str(e)}")
                    sources_info.append({
                        'name': source.name,
                        'type': source._get_source_type(),
                        'connected': False,
                        'error': str(e)
                    })
                finally:
                    # 断开连接以避免资源泄漏
                    source.disconnect()
            
            return jsonify({
                'sources': sources_info,
                'total': len(sources_info)
            }), 200
            
        except Exception as e:
            logger.error(f"列出数据源失败: {str(e)}")
            return jsonify({
                'error': str(e)
            }), 500
    
    def get_source_status(self, source_id: str):
        """
        获取指定数据源的状态
        """
        try:
            source = self.data_source_manager.get_source(source_id)
            if not source:
                return jsonify({'error': '数据源不存在'}), 404
            
            # 连接并获取状态
            source.connect()
            status = source.get_status()
            
            # 测试数据源功能
            try:
                # 尝试获取第一个可用的交易对
                pairs = source.get_available_pairs()[:1]
                if pairs:
                    # 测试获取小额数据
                    sample_data = source.fetch_ohlcv(
                        pairs[0], 
                        '1d',
                        start_date=datetime.now().replace(day=1),  # 本月第一天
                        end_date=datetime.now()
                    )
                    status['test_result'] = {
                        'has_data': sample_data is not None and not sample_data.empty
                    }
            except Exception as e:
                logger.warning(f"测试数据源 {source_id} 功能失败: {str(e)}")
                status['test_result'] = {'error': str(e)}
            finally:
                source.disconnect()
            
            return jsonify(status), 200
            
        except Exception as e:
            logger.error(f"获取数据源状态失败: {str(e)}")
            return jsonify({
                'error': str(e)
            }), 500
    
    def get_available_pairs(self):
        """
        获取所有可用的交易对，同时支持数据源查询和本地文件扫描
        查询参数:
        - source: 数据源名称 (可选)
        - include_local: 是否包含本地文件中的交易对 (可选，默认为True)
        - use_defaults: 是否使用配置中的默认交易对 (可选，默认为True)
        - limit: 限制返回的交易对数量（默认不限制，0表示使用配置中的DEFAULT_PAIRS_COUNT）
        """
        try:
            # 获取查询参数
            source_name = request.args.get('source')
            include_local = request.args.get('include_local', True, type=bool)
            use_defaults = request.args.get('use_defaults', True, type=bool)
            limit_str = request.args.get('limit', '0')
            
            # 解析limit参数
            try:
                limit = int(limit_str)
                if limit < 0:
                    limit = 0
            except ValueError:
                limit = 0
                
            # 如果limit为0，则不限制返回数量
            # 不再默认使用DEFAULT_PAIRS_COUNT，确保返回所有可用交易对
            pass
            
            pairs = set()
            
            # 1. 先添加配置中的默认交易对
            if use_defaults and (hasattr(self.config, 'DEFAULT_PAIRS') or hasattr(self.config, 'SUPPORTED_PAIRS')):
                # 优先使用SUPPORTED_PAIRS，如果不存在则使用DEFAULT_PAIRS
                supported_pairs = getattr(self.config, 'SUPPORTED_PAIRS', 
                                       getattr(self.config, 'DEFAULT_PAIRS', []))
                # 不在这里限制交易对数量，留到最后统一处理
                pairs.update(supported_pairs)
                logger.info(f"添加了{len(supported_pairs)}个默认交易对")
            
            # 2. 从数据源获取交易对
            if source_name:
                # 从指定数据源获取
                source = self.data_source_manager.get_source(source_name)
                if not source:
                    return jsonify({'error': '数据源不存在'}), 404
                
                source.connect()
                try:
                    source_pairs = source.get_available_pairs()
                    pairs.update(source_pairs)
                    logger.info(f"从数据源{source_name}获取了{len(source_pairs)}个交易对")
                finally:
                    source.disconnect()
            elif not include_local:
                # 从所有可用数据源获取
                sources = self.data_source_manager.get_available_sources()
                for source in sources:
                    try:
                        source.connect()
                        source_pairs = source.get_available_pairs()
                        pairs.update(source_pairs)
                        logger.info(f"从数据源{source.name}获取了{len(source_pairs)}个交易对")
                    except Exception as e:
                        logger.warning(f"从数据源 {source.name} 获取交易对失败: {str(e)}")
                    finally:
                        source.disconnect()
            
            # 扫描本地文件获取交易对（CSV和Pickle格式）
            if include_local:
                data_dir = self.config.DATA_DIR
                if os.path.exists(data_dir):
                    # 检查交易所目录中的CSV文件（正确的目录结构）
                    for exchange in os.listdir(data_dir):
                        exchange_path = os.path.join(data_dir, exchange)
                        if os.path.isdir(exchange_path):
                            for filename in os.listdir(exchange_path):
                                if filename.endswith('.csv') and '_' in filename:
                                    # 解析格式为 pair_timeframe.csv 的文件名
                                    parts = filename[:-4].rsplit('_', 1)
                                    if len(parts) == 2:
                                        pair = parts[0].replace('_', '/')
                                        pairs.add(pair)
                    
                    # 检查传统格式的pickle文件
                    exchange_path = os.path.join(data_dir, self.config.DEFAULT_EXCHANGE)
                    if os.path.exists(exchange_path):
                        for filename in os.listdir(exchange_path):
                            if filename.endswith('.pickle') and '_' in filename:
                                # 尝试解析格式为 pair_timeframe.pickle 的文件名
                                parts = filename[:-7].rsplit('_', 1)
                                if len(parts) == 2:
                                    pair = parts[0].replace('_', '/')
                                    pairs.add(pair)
                    
                    # 检查扁平结构的CSV文件
                    for filename in os.listdir(data_dir):
                        if filename.endswith('.csv') and '_' in filename:
                            # 尝试解析格式为 timeframe_pair.csv 的文件名
                            parts = filename[:-4].split('_', 1)
                            if len(parts) == 2:
                                pair = parts[1].replace('_', '/')
                                pairs.add(pair)
            
            # 排序并应用limit限制
            sorted_pairs = sorted(list(pairs))
            if limit > 0 and len(sorted_pairs) > limit:
                sorted_pairs = sorted_pairs[:limit]
            
            return jsonify({
                'pairs': sorted_pairs,
                'total': len(sorted_pairs),
                'timestamp': datetime.now().isoformat(),
                'source': source_name if source_name else 'all',
                'limit': limit
            }), 200
            
        except Exception as e:
            logger.error(f"获取可用交易对失败: {str(e)}")
            return jsonify({
                'error': str(e)
            }), 500
    
    def get_historical_data(self):
        """
        获取历史数据，支持读取CSV格式文件
        查询参数:
        - pair: 交易对 (必须)
        - timeframe: 时间周期 (必须)
        - limit: 返回记录数限制 (可选)
        - start_date: 开始日期 (可选)
        - end_date: 结束日期 (可选)
        """
        try:
            # 获取查询参数
            pair = request.args.get('pair')
            timeframe = request.args.get('timeframe')
            limit = request.args.get('limit', 100, type=int)
            start_date_str = request.args.get('start_date')
            end_date_str = request.args.get('end_date')
            
            # 验证必要参数
            if not pair or not timeframe:
                return jsonify({'error': '缺少必要参数: pair 和 timeframe'}), 400
            
            # 解析日期
            start_date = None
            end_date = None
            
            if start_date_str:
                try:
                    start_date = datetime.fromisoformat(start_date_str.replace('Z', '+00:00'))
                except ValueError:
                    return jsonify({'error': 'start_date 格式无效，应为ISO格式'}), 400
            
            if end_date_str:
                try:
                    end_date = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
                except ValueError:
                    return jsonify({'error': 'end_date 格式无效，应为ISO格式'}), 400
            
            # 获取数据目录和格式化交易对
            data_dir = self.config.DATA_DIR
            exchange = self.config.DEFAULT_EXCHANGE
            pair_formatted = pair.replace('/', '_')
            
            # 构建DataProcessor保存的文件格式路径（正确格式）
            file_path_csv = os.path.join(data_dir, exchange, f"{pair_formatted}_{timeframe}.csv")
            
            # 也检查其他可能的格式以保持兼容性
            file_path_csv_timeframe = os.path.join(data_dir, timeframe, f"{pair_formatted}.csv")
            file_path_pickle = os.path.join(data_dir, exchange, f"{pair}_{timeframe}.pickle")
            alternative_path = os.path.join(data_dir, f"{timeframe}_{pair_formatted}.csv")
            root_csv_path = os.path.join(data_dir, f"{pair_formatted}_{timeframe}.csv")
            
            # 检查文件是否存在，优先检查DataProcessor保存的格式
            file_path = None
            file_format = None
            
            # 首先检查DataProcessor使用的正确路径格式
            if os.path.exists(file_path_csv):
                file_path = file_path_csv
                file_format = 'csv'
            elif os.path.exists(root_csv_path):
                file_path = root_csv_path
                file_format = 'csv'
            elif os.path.exists(file_path_csv_timeframe):
                file_path = file_path_csv_timeframe
                file_format = 'csv'
            elif os.path.exists(file_path_pickle):
                file_path = file_path_pickle
                file_format = 'pickle'
            elif os.path.exists(alternative_path):
                file_path = alternative_path
                file_format = 'csv'
            
            if not file_path:
                # 扫描整个数据目录查找匹配的文件
                found_files = []
                for root, _, files in os.walk(data_dir):
                    for file in files:
                        if file.endswith('.csv') and pair_formatted in file and timeframe in file:
                            found_files.append(os.path.join(root, file))
                
                if found_files:
                    file_path = found_files[0]  # 使用第一个找到的文件
                    file_format = 'csv'
                else:
                    logger.warning(f"找不到历史数据文件，尝试过的路径:\n1. {file_path_csv}\n2. {root_csv_path}\n3. {file_path_csv_timeframe}\n4. {file_path_pickle}\n5. {alternative_path}")
                    return jsonify({'error': '数据文件不存在'}), 404
            
            # 加载数据
            if file_format == 'csv':
                df = pd.read_csv(file_path)
                # 检查是否有时间戳列并设置
                if 'timestamp' in df.columns:
                    df['timestamp'] = pd.to_datetime(df['timestamp'])
            else:  # pickle格式
                df = pd.read_pickle(file_path)
            
            # 按时间过滤
            if start_date and 'timestamp' in df.columns:
                df = df[df['timestamp'] >= start_date]
            if end_date and 'timestamp' in df.columns:
                df = df[df['timestamp'] <= end_date]
            
            # 限制返回记录数
            if limit > 0:
                df = df.tail(limit)
            
            # 转换为JSON格式
            data = df.to_dict('records')
            
            # 格式化时间戳
            for record in data:
                if isinstance(record.get('timestamp'), pd.Timestamp):
                    record['timestamp'] = record['timestamp'].isoformat()
            
            return jsonify({
                'data': data,
                'pair': pair,
                'timeframe': timeframe,
                'count': len(data),
                'file_format': file_format
            }), 200
            
        except Exception as e:
            logger.error(f"获取历史数据失败: {str(e)}")
            return jsonify({
                'error': str(e)
            }), 500
    
    def get_system_status(self):
        """
        获取系统状态，包括线程和进程监控信息
        """
        try:
            # 获取系统资源信息
            import psutil
            import threading
            process = psutil.Process()
            memory_info = process.memory_info()
            
            # 获取磁盘空间信息
            disk_usage = psutil.disk_usage(self.config.DATA_DIR)
            
            # 获取任务信息
            active_tasks = sum(1 for task in self.running_tasks.values() 
                             if task['status'] in ['running', 'processing'])
            completed_tasks = sum(1 for task in self.running_tasks.values() 
                                if task['status'] == 'completed')
            failed_tasks = sum(1 for task in self.running_tasks.values() 
                             if task['status'] in ['error', 'cancelled'])
            
            # 数据目录统计
            data_files = []
            for root, dirs, files in os.walk(self.config.DATA_DIR):
                for file in files:
                    if file.endswith('.pickle'):
                        file_path = os.path.join(root, file)
                        file_size = os.path.getsize(file_path)
                        modified_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                        
                        # 解析文件名获取交易对和时间周期
                        name_parts = file.split('_')
                        if len(name_parts) >= 2:
                            pair = '_'.join(name_parts[:-1])
                            timeframe = name_parts[-1].replace('.pickle', '')
                            
                            data_files.append({
                                'file': file,
                                'path': os.path.relpath(file_path, self.config.DATA_DIR),
                                'size': file_size,
                                'modified_at': modified_time.isoformat(),
                                'pair': pair,
                                'timeframe': timeframe
                            })
            
            # 获取线程信息
            threads_info = []
            for thread in threading.enumerate():
                thread_info = {
                    'name': thread.name,
                    'ident': thread.ident,
                    'daemon': thread.daemon,
                    'alive': thread.is_alive()
                }
                # 尝试获取线程状态和相关任务
                for task_id, task in self.running_tasks.items():
                    if task['status'] in ['running', 'processing'] and 'future' in task:
                        # 这是一个近似的匹配，实际上很难直接关联线程和任务
                        threads_info[-1]['related_task'] = task_id
                        break
                threads_info.append(thread_info)
            
            # 获取进程信息
            process_info = {
                'pid': process.pid,
                'name': process.name(),
                'cpu_percent': process.cpu_percent(interval=1.0),
                'memory_percent': process.memory_percent(),
                'num_threads': process.num_threads(),
                'create_time': datetime.fromtimestamp(process.create_time()).isoformat()
            }
            
            # 获取采集线程详情
            collection_threads = []
            with self.task_lock:
                for task_id, task in self.running_tasks.items():
                    if task['status'] in ['running', 'processing']:
                        collection_threads.append({
                            'task_id': task_id,
                            'status': task['status'],
                            'progress': task.get('progress', 0),
                            'current_pair': task.get('current_pair', 'N/A'),
                            'started_at': task.get('started_processing_at', task['started_at']),
                            'params': task['params']
                        })
            
            status = {
                'timestamp': datetime.now().isoformat(),
                'memory_usage': {
                    'rss': memory_info.rss,  # 物理内存
                    'vms': memory_info.vms,  # 虚拟内存
                    'percent': process.memory_percent()
                },
                'cpu_usage': process.cpu_percent(interval=1.0),
                'disk_usage': {
                    'total': disk_usage.total,
                    'used': disk_usage.used,
                    'free': disk_usage.free,
                    'percent': disk_usage.percent
                },
                'tasks': {
                    'active': active_tasks,
                    'completed': completed_tasks,
                    'failed': failed_tasks,
                    'total': len(self.running_tasks)
                },
                'data_files': {
                    'count': len(data_files),
                    'total_size': sum(f['size'] for f in data_files)
                },
                # 添加线程和进程监控信息
                'process_info': process_info,
                'threads': {
                    'total': len(threads_info),
                    'details': threads_info
                },
                'collection_threads': collection_threads
            }
            
            return jsonify(status), 200
            
        except Exception as e:
            logger.error(f"获取系统状态失败: {str(e)}")
            return jsonify({
                'error': str(e)
            }), 500
    
    def get_system_config(self):
        """
        获取系统配置信息
        """
        try:
            # 过滤敏感信息
            config_dict = {
                'data_dir': self.config.DATA_DIR,
                'api_host': self.config.API_HOST,
                'api_port': self.config.API_PORT,
                'default_exchange': self.config.DEFAULT_EXCHANGE,
                'update_interval': self.config.UPDATE_INTERVAL,
                'api_thread_pool_size': self.config.API_THREAD_POOL_SIZE,
                'max_workers': self.config.MAX_WORKERS,
                'request_timeout': self.config.REQUEST_TIMEOUT,
                'max_retries': self.config.MAX_RETRIES,
                'default_pairs_count': getattr(self.config, 'DEFAULT_PAIRS_COUNT', 10),
                'available_pairs_counts': getattr(self.config, 'AVAILABLE_PAIRS_COUNTS', [10, 20, 50, 100, 200])
            }
            
            return jsonify({
                'config': config_dict,
                'version': '1.0.0'  # 可以从配置或包信息中获取
            }), 200
            
        except Exception as e:
            logger.error(f"获取系统配置失败: {str(e)}")
            return jsonify({
                'error': str(e)
            }), 500
    
    def run(self):
        """
        启动API服务
        """
        try:
            logger.info(f"启动API服务，监听地址: {self.config.API_HOST}:{self.config.API_PORT}")
            self.app.run(
                host=self.config.API_HOST,
                port=self.config.API_PORT,
                debug=self.config.DEBUG,
                threaded=True
            )
        except Exception as e:
            logger.error(f"启动API服务失败: {str(e)}")
            raise
    
    def get_consensus_price(self):
        """
        获取共识价格
        查询参数:
        - symbol: 币种符号
        - days: 天数，默认1
        """
        try:
            # 获取查询参数
            symbol = request.args.get('symbol', type=str)
            days = request.args.get('days', 1, type=int)
            
            # 验证参数
            if not symbol:
                return jsonify({
                    'error': '缺少必要参数: symbol',
                    'status': 'error'
                }), 400
            
            # 检查history_service是否可用
            if not self.history_service:
                return jsonify({
                    'error': '历史服务未初始化',
                    'status': 'error'
                }), 500
            
            # 获取价格数据
            result = self.history_service.get_currency_price(symbol=symbol, days=days)
            
            if result.get('success'):
                return jsonify({
                    'status': 'success',
                    'data': result
                })
            else:
                return jsonify({
                    'status': 'error',
                    'error': result.get('error', '获取价格失败')
                }), 500
                
        except Exception as e:
            logger.error(f"处理共识价格请求时出错: {str(e)}")
            return jsonify({
                'error': str(e),
                'status': 'error'
            }), 500
    
    def get_regional_price(self):
        """
        获取区域化价格
        查询参数:
        - symbol: 币种符号
        - days: 天数，默认1
        - region: 区域 ('global', 'china' 或 None)
        """
        try:
            # 获取查询参数
            symbol = request.args.get('symbol', type=str)
            days = request.args.get('days', 1, type=int)
            region = request.args.get('region', type=str)  # 'global', 'china' 或 None
            
            # 验证参数
            if not symbol:
                return jsonify({
                    'error': '缺少必要参数: symbol',
                    'status': 'error'
                }), 400
            
            # 验证区域参数
            if region and region not in ['global', 'china']:
                return jsonify({
                    'error': '无效的区域参数，支持: global, china',
                    'status': 'error'
                }), 400
            
            # 尝试添加交易对（如果不支持）
            if not self.currency_service.is_pair_supported(symbol):
                self.currency_service.add_pair(symbol)
            
            # 检查history_service是否可用
            if not self.history_service:
                return jsonify({
                    'error': '历史服务未初始化',
                    'status': 'error'
                }), 500
            
            # 获取区域化价格数据
            result = self.history_service.get_currency_price(
                symbol=symbol, 
                days=days, 
                region=region
            )
            
            if result.get('success'):
                return jsonify({
                    'status': 'success',
                    'data': result
                })
            else:
                return jsonify({
                    'status': 'error',
                    'error': result.get('error', '获取价格失败')
                }), 500
                
        except Exception as e:
                logger.error(f"处理区域化价格请求时出错: {str(e)}")
                return jsonify({
                    'error': str(e),
                    'status': 'error'
                }), 500
    
    def get_currencies(self):
        """
        获取支持的币种列表
        查询参数:
        - quote: 计价货币 (可选)
        - refresh: 是否刷新币种列表 (可选)
        """
        try:
            # 获取查询参数
            quote = request.args.get('quote', type=str)  # 可选，按计价货币过滤
            refresh = request.args.get('refresh', False, type=bool)  # 是否刷新币种列表
            
            # 如果需要刷新，调用刷新方法
            if refresh:
                self.currency_service.refresh_pairs()
            
            # 获取币种列表
            if quote:
                pairs = self.currency_service.get_pairs_by_quote(quote)
            else:
                pairs = self.currency_service.get_all_pairs()
            
            # 返回交易对列表，确保是列表格式并添加日志
            sorted_pairs = sorted(pairs)
            logger.info(f"返回 {len(sorted_pairs)} 个交易对")
            return jsonify({
                'status': 'success',
                'data': {
                    'pairs': list(sorted_pairs),  # 确保返回的是列表格式
                    'count': len(sorted_pairs),
                    'last_updated': datetime.now().isoformat()
                }
            })
            
        except Exception as e:
            logger.error(f"处理币种列表请求时出错: {str(e)}")
            return jsonify({
                'error': str(e),
                'status': 'error'
            }), 500
    
    def validate_currency(self):
        """
        验证交易对是否支持
        POST参数:
        - symbol: 交易对符号
        """
        try:
            data = request.get_json()
            
            if not data or 'symbol' not in data:
                return jsonify({
                    'error': '缺少必要参数: symbol',
                    'status': 'error'
                }), 400
            
            symbol = data['symbol']
            
            # 检查交易对是否支持
            is_supported = self.currency_service.is_pair_supported(symbol)
            
            # 获取交易对信息
            symbol_info = self.currency_service.get_symbol_info(symbol)
            
            # 如果不支持，尝试添加
            if not is_supported:
                add_result = self.currency_service.add_pair(symbol)
                if add_result:
                    is_supported = True
                    symbol_info['supported'] = True
            
            return jsonify({
                'status': 'success',
                'data': {
                    'supported': is_supported,
                    'symbol_info': symbol_info
                }
            })
            
        except Exception as e:
            logger.error(f"验证交易对时出错: {str(e)}")
            return jsonify({
                'error': str(e),
                'status': 'error'
            }), 500
    
    def get_pairs_counts(self):
        """
        获取可用的交易对数量预设选项
        
        返回：
        - 可用的交易对数量预设列表
        - 当前默认的交易对数量
        """
        try:
            # 获取配置中的交易对数量预设选项
            available_counts = getattr(self.config, 'AVAILABLE_PAIRS_COUNTS', [10, 20, 50, 100, 200])
            default_count = getattr(self.config, 'DEFAULT_PAIRS_COUNT', 10)
            
            return jsonify({
                'status': 'success',
                'data': {
                    'available_counts': available_counts,
                    'default_count': default_count
                }
            }), 200
            
        except Exception as e:
            logger.error(f"获取交易对数量预设选项失败: {str(e)}")
            return jsonify({
                'error': str(e)
            }), 500
    
    def shutdown(self):
        """
        关闭API服务
        """
        # 关闭线程池
        self.executor.shutdown(wait=True)
        
        # 断开所有数据源连接
        self.data_source_manager.shutdown()
        
        logger.info("API服务已关闭")