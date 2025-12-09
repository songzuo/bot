#!/usr/bin/env python3
"""
定时任务服务模块
负责自动触发数据采集任务
"""

import logging
import threading
import time
from datetime import datetime
from typing import List, Dict, Any, Optional
import schedule
from concurrent.futures import ThreadPoolExecutor

from ..core.data_processor import DataProcessor
from ..core.data_source import DataSourceManager
from ..core.exchange_manager import ExchangeManager

logger = logging.getLogger('scheduler_service')


class SchedulerService:
    """
    定时任务服务类
    管理和执行定期数据采集任务
    """
    
    def __init__(self, config):
        self.config = config
        self.running = False
        self.scheduler_thread = None
        self.api_service = None  # 将在HistoryService中设置
        
        # 创建数据源管理器
        self.data_source_manager = DataSourceManager(config)
        
        # 创建ExchangeManagerWrapper包装器
        class ExchangeManagerWrapper:
            def __init__(self, config, data_source_manager):
                self.config = config
                # 组合ExchangeManager
                self._exchange_manager = ExchangeManager(config, data_source_manager=data_source_manager)
                self.fetch_ohlcv = self._exchange_manager.fetch_ohlcv
                self.fetch_ohlcv_fallback = self._exchange_manager.fetch_ohlcv
            
            def __getattr__(self, name):
                if hasattr(self.config, name):
                    return getattr(self.config, name)
                raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")
        
        # 使用包装器初始化数据处理器
        exchange_wrapper = ExchangeManagerWrapper(config, self.data_source_manager)
        self.data_processor = DataProcessor(exchange_wrapper)
        
        self.executor = ThreadPoolExecutor(max_workers=2)
        self.task_lock = threading.Lock()
        self.running_jobs = 0
        self.active_scheduled_tasks = {}  # 存储当前活动的定时任务
        
        # 默认交易对和时间周期配置
        self.default_pairs = getattr(config, 'DEFAULT_PAIRS', [
            'BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'SOL/USDT', 'ADA/USDT',
            'XRP/USDT', 'DOT/USDT', 'DOGE/USDT', 'LINK/USDT', 'AVAX/USDT'
        ])
        self.default_timeframes = getattr(config, 'DEFAULT_TIMEFRAMES', [
            '1m', '5m', '15m', '1h', '4h', '1d'
        ])
        self.update_interval = getattr(config, 'SCHEDULER_INTERVAL', 60)  # 默认60分钟
    
    def set_api_service(self, api_service):
        """
        设置API服务引用，用于注册定时任务到running_tasks中
        """
        self.api_service = api_service
        logger.info("已设置API服务引用，定时任务将在任务列表中显示")
    
    def start(self):
        """
        启动定时任务服务
        """
        if self.running:
            logger.warning("定时任务服务已经在运行中")
            return
        
        logger.info("启动定时任务服务...")
        self.running = True
        
        # 设置定时任务
        self._setup_schedules()
        
        # 在独立线程中运行调度器
        self.scheduler_thread = threading.Thread(target=self._run_scheduler, daemon=True)
        self.scheduler_thread.start()
        
        # 立即执行一次全量数据采集
        self.executor.submit(self._perform_full_collection)
        
        logger.info(f"定时任务服务已启动，数据更新间隔: {self.update_interval}分钟")
        return True
    
    def stop(self):
        """
        停止定时任务服务
        """
        if not self.running:
            logger.warning("定时任务服务已经停止")
            return
        
        logger.info("停止定时任务服务...")
        self.running = False
        
        # 等待调度器线程结束
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5)
        
        # 关闭线程池
        self.executor.shutdown(wait=False)
        
        logger.info("定时任务服务已停止")
    
    def _setup_schedules(self):
        """
        设置定时任务
        """
        # 清除所有现有任务
        schedule.clear()
        
        # 设置定期增量更新任务
        interval_minutes = self.update_interval
        schedule.every(interval_minutes).minutes.do(self._perform_incremental_collection)
        logger.info(f"已设置每 {interval_minutes} 分钟执行一次增量数据采集")
        
        # 设置每天凌晨2点执行一次全量更新
        schedule.every().day.at("02:00").do(self._perform_full_collection)
        logger.info("已设置每天凌晨2:00执行一次全量数据采集")
    
    def _run_scheduler(self):
        """
        运行调度器的主循环
        """
        while self.running:
            try:
                # 检查并运行待执行的任务
                schedule.run_pending()
                # 每秒检查一次
                time.sleep(1)
            except Exception as e:
                logger.error(f"调度器运行出错: {str(e)}")
                # 短暂暂停后继续
                time.sleep(10)
    
    def _register_scheduled_task(self, task_id, update_mode):
        """
        将定时任务注册到API服务和数据库
        """
        # 注册到API服务的running_tasks字典
        if self.api_service and hasattr(self.api_service, 'running_tasks') and hasattr(self.api_service, 'task_lock'):
            with self.api_service.task_lock:
                self.api_service.running_tasks[task_id] = {
                    'status': 'running',
                    'started_at': datetime.now().isoformat(),
                    'params': {
                        'pairs': self.default_pairs,
                        'timeframe': self.default_timeframes,
                        'update_mode': update_mode
                    },
                    'progress': 0,
                    'scheduled': True,
                    'type': 'scheduled_collection'
                }
                # 增加活跃任务计数
                if hasattr(self.api_service, 'active_task_count'):
                    self.api_service.active_task_count += 1
            logger.info(f"定时任务 {task_id} 已注册到任务列表")
        
        # 尝试保存到数据库
        if self.api_service and hasattr(self.api_service, 'storage_manager'):
            try:
                # 使用正确的参数顺序保存任务
                self.api_service.storage_manager.save_task(
                    task_id,
                    'scheduled_collection',
                    'running',
                    0,
                    None,
                    None,
                    {
                        'pairs': self.default_pairs,
                        'timeframe': self.default_timeframes,
                        'update_mode': update_mode
                    },
                    {
                        'started_at': datetime.now().isoformat(),
                        'scheduled': True
                    }
                )
                logger.info(f"定时任务 {task_id} 已保存到数据库")
            except Exception as e:
                logger.error(f"保存定时任务到数据库失败: {str(e)}")
        
        # 也在本地记录
        self.active_scheduled_tasks[task_id] = {
            'status': 'running',
            'started_at': datetime.now().isoformat(),
            'update_mode': update_mode
        }
    
    def _update_scheduled_task_progress(self, task_id, progress, current_pair=None, current_timeframe=None):
        """
        更新定时任务的进度
        """
        metadata = {'progress': progress}
        if current_pair:
            metadata['current_pair'] = current_pair
        if current_timeframe:
            metadata['current_timeframe'] = current_timeframe
            
        # 更新本地进度
        if task_id in self.active_scheduled_tasks:
            self.active_scheduled_tasks[task_id]['progress'] = progress
            if current_pair:
                self.active_scheduled_tasks[task_id]['current_pair'] = current_pair
            if current_timeframe:
                self.active_scheduled_tasks[task_id]['current_timeframe'] = current_timeframe
        
        # 更新API服务中的任务进度
        if self.api_service and hasattr(self.api_service, 'running_tasks') and task_id in self.api_service.running_tasks:
            self.api_service.running_tasks[task_id]['progress'] = progress
            if current_pair:
                self.api_service.running_tasks[task_id]['current_pair'] = current_pair
            if current_timeframe:
                self.api_service.running_tasks[task_id]['current_timeframe'] = current_timeframe
        
        # 尝试更新数据库
        if self.api_service and hasattr(self.api_service, 'storage_manager'):
            try:
                # 构建任务参数
                task_params = {}
                if task_id in self.api_service.running_tasks and 'params' in self.api_service.running_tasks[task_id]:
                    task_params = self.api_service.running_tasks[task_id]['params']
                    
                # 使用正确的参数顺序更新任务进度
                self.api_service.storage_manager.save_task(
                    task_id,
                    'scheduled_collection',
                    'running',
                    progress,
                    None,
                    None,
                    task_params,
                    metadata
                )
                logger.debug(f"定时任务 {task_id} 进度已更新到数据库: {progress}%")
            except Exception as e:
                logger.error(f"更新定时任务进度到数据库失败: {str(e)}")
    
    def _complete_scheduled_task(self, task_id, success=True, error=None):
        """
        完成定时任务，更新状态
        """
        completion_time = datetime.now().isoformat()
        status = 'completed' if success else 'error'
        metadata = {'completed_at': completion_time}
        
        if error:
            metadata['error'] = error
        
        # 更新本地任务状态
        if task_id in self.active_scheduled_tasks:
            self.active_scheduled_tasks[task_id]['status'] = status
            self.active_scheduled_tasks[task_id]['completed_at'] = completion_time
            if error:
                self.active_scheduled_tasks[task_id]['error'] = error
        
        # 更新API服务中的任务状态
        if self.api_service and hasattr(self.api_service, 'running_tasks') and task_id in self.api_service.running_tasks:
            with self.api_service.task_lock:
                self.api_service.running_tasks[task_id]['status'] = status
                self.api_service.running_tasks[task_id]['completed_at'] = completion_time
                if error:
                    self.api_service.running_tasks[task_id]['error'] = error
                # 减少活跃任务计数
                if hasattr(self.api_service, 'active_task_count'):
                    self.api_service.active_task_count -= 1
            logger.info(f"定时任务 {task_id} 已更新为完成状态")
        
        # 尝试更新数据库
        if self.api_service and hasattr(self.api_service, 'storage_manager'):
            try:
                # 构建任务参数
                task_params = {}
                if task_id in self.api_service.running_tasks and 'params' in self.api_service.running_tasks[task_id]:
                    task_params = self.api_service.running_tasks[task_id]['params']
                
                # 使用正确的参数顺序更新任务状态
                self.api_service.storage_manager.save_task(
                    task_id,
                    'scheduled_collection',
                    status,
                    100 if success else 0,
                    None if success else None,
                    error,
                    task_params,
                    metadata
                )
                logger.info(f"定时任务 {task_id} 状态已保存到数据库")
            except Exception as e:
                logger.error(f"更新定时任务状态到数据库失败: {str(e)}")
    
    def _perform_incremental_collection(self):
        """
        执行增量数据采集
        """
        # 使用锁防止任务重叠
        with self.task_lock:
            if self.running_jobs >= 2:  # 最多运行2个并发任务
                logger.warning("任务过多，跳过本次增量采集")
                return
            self.running_jobs += 1
        
        # 创建任务ID
        task_id = f"scheduled_incr_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        # 注册任务
        self._register_scheduled_task(task_id, 'incremental')
        
        try:
            logger.info("开始执行增量数据采集任务")
            self._collect_data(update_mode='incremental', task_id=task_id)
            logger.info("增量数据采集任务完成")
            self._complete_scheduled_task(task_id, success=True)
        except Exception as e:
            error_msg = str(e)
            logger.error(f"增量数据采集任务失败: {error_msg}")
            self._complete_scheduled_task(task_id, success=False, error=error_msg)
        finally:
            with self.task_lock:
                self.running_jobs -= 1
    
    def _perform_full_collection(self):
        """
        执行全量数据采集
        """
        # 使用锁防止任务重叠
        with self.task_lock:
            if self.running_jobs >= 2:  # 最多运行2个并发任务
                logger.warning("任务过多，跳过本次全量采集")
                return
            self.running_jobs += 1
        
        # 创建任务ID
        task_id = f"scheduled_full_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        # 注册任务
        self._register_scheduled_task(task_id, 'full')
        
        try:
            logger.info("开始执行全量数据采集任务")
            self._collect_data(update_mode='full', task_id=task_id)
            logger.info("全量数据采集任务完成")
            self._complete_scheduled_task(task_id, success=True)
        except Exception as e:
            error_msg = str(e)
            logger.error(f"全量数据采集任务失败: {error_msg}")
            self._complete_scheduled_task(task_id, success=False, error=error_msg)
        finally:
            with self.task_lock:
                self.running_jobs -= 1
    
    def _collect_data(self, update_mode: str = 'incremental', task_id: Optional[str] = None):
        """
        执行数据采集
        
        Args:
            update_mode: 更新模式 ('full' 或 'incremental')
            task_id: 任务ID，用于更新进度
        """
        total_pairs = len(self.default_pairs)
        total_timeframes = len(self.default_timeframes)
        total_tasks = total_pairs * total_timeframes
        completed_tasks = 0
        success_count = 0
        
        logger.info(f"开始采集 {total_pairs} 个交易对，{total_timeframes} 个时间周期的数据，更新模式: {update_mode}")
        
        # 遍历所有交易对和时间周期
        for pair in self.default_pairs:
            for timeframe in self.default_timeframes:
                try:
                    # 执行数据处理
                    success = self.data_processor.process_data(
                        pair=pair,
                        timeframe=timeframe,
                        update_mode=update_mode
                    )
                    
                    completed_tasks += 1
                    if success:
                        success_count += 1
                        logger.debug(f"成功采集 {pair} ({timeframe}) 数据")
                    else:
                        logger.warning(f"采集 {pair} ({timeframe}) 数据失败")
                    
                    # 计算进度
                    progress = int((completed_tasks / total_tasks) * 100)
                    
                    # 更新任务进度
                    if task_id:
                        self._update_scheduled_task_progress(task_id, progress, current_pair=pair, current_timeframe=timeframe)
                    
                    # 输出进度
                    if completed_tasks % 5 == 0 or completed_tasks == total_tasks:
                        logger.info(f"数据采集进度: {completed_tasks}/{total_tasks} ({progress:.1f}%)，成功: {success_count}")
                    
                    # 短暂暂停，避免请求过于频繁
                    time.sleep(0.5)
                    
                except Exception as e:
                    logger.error(f"处理 {pair} ({timeframe}) 数据时出错: {str(e)}")
                    completed_tasks += 1
                    # 即使出错也要更新进度
                    if task_id:
                        progress = int((completed_tasks / total_tasks) * 100)
                        self._update_scheduled_task_progress(task_id, progress)
        
        logger.info(f"数据采集任务结束，共 {completed_tasks} 个任务，成功 {success_count} 个，失败 {completed_tasks - success_count} 个")
        
        # 如果有任务ID，更新最终结果
        if task_id:
            if self.api_service and hasattr(self.api_service, 'running_tasks') and task_id in self.api_service.running_tasks:
                self.api_service.running_tasks[task_id]['results'] = {
                    'total': total_tasks,
                    'success': success_count,
                    'failed': completed_tasks - success_count
                }
                self.api_service.running_tasks[task_id]['summary'] = {
                    'total': total_tasks,
                    'success': success_count,
                    'failed': completed_tasks - success_count
                }
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取定时任务服务状态
        
        Returns:
            包含状态信息的字典
        """
        return {
            'running': self.running,
            'update_interval': self.update_interval,
            'default_pairs_count': len(self.default_pairs),
            'default_timeframes_count': len(self.default_timeframes),
            'running_jobs': self.running_jobs,
            'active_scheduled_tasks': len(self.active_scheduled_tasks),
            'scheduled_tasks_details': list(self.active_scheduled_tasks.keys()),
            'next_jobs': self._get_next_jobs_info(),
            'timestamp': datetime.now().isoformat()
        }
    
    def _get_next_jobs_info(self) -> List[Dict[str, Any]]:
        """
        获取下一个要执行的任务信息
        
        Returns:
            任务信息列表
        """
        next_jobs = []
        for job in schedule.get_jobs():
            # 获取下一次运行时间
            next_run = job.next_run
            if next_run:
                next_jobs.append({
                    'job_id': job.id,
                    'next_run': next_run.isoformat(),
                    'interval': str(job.interval),
                    'function': job.job_func.__name__
                })
        return next_jobs


def get_scheduler_service(config):
    """
    获取调度器服务实例（单例模式）
    
    Args:
        config: 配置对象
        
    Returns:
        SchedulerService 实例
    """
    if not hasattr(get_scheduler_service, '_instance'):
        get_scheduler_service._instance = SchedulerService(config)
    return get_scheduler_service._instance