"""
系统监控与优雅降级服务
提供数据源健康监控、告警和降级处理
"""

import logging
import threading
import time
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta
from collections import defaultdict, deque

logger = logging.getLogger(__name__)

class DegradationMonitor:
    """
    系统降级监控器
    监控数据源健康状态，提供告警和降级处理
    """
    
    def __init__(self, unified_fetcher=None):
        self.unified_fetcher = unified_fetcher
        self.monitoring_enabled = True
        self.health_check_interval = 30  # 30秒检查一次
        self.degradation_threshold = 0.6  # 健康分数低于此值触发降级
        self.critical_threshold = 0.3  # 健康分数低于此值触发严重告警
        
        # 告警配置
        self.alert_callbacks = []
        self.alert_cooldown = 300  # 5分钟冷却时间
        self.last_alerts = {}
        
        # 状态监控
        self.system_status = {
            'status': 'healthy',  # healthy, degraded, critical
            'health_score': 1.0,
            'degraded_sources': [],
            'failed_sources': [],
            'last_check': 0,
            'degradation_start_time': None,
            'total_degradation_time': 0
        }
        
        # 历史记录
        self.status_history = deque(maxlen=1000)  # 保留最近1000条记录
        self.error_stats = defaultdict(lambda: {'count': 0, 'last_occurrence': None})
        
        # 监控线程
        self.monitor_thread = None
        self.running = False
        
    def add_alert_callback(self, callback: Callable[[str, Dict[str, Any]], None]):
        """添加告警回调函数"""
        self.alert_callbacks.append(callback)
    
    def start_monitoring(self):
        """开始监控"""
        if self.running:
            return
            
        self.running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        logger.info("系统降级监控已启动")
    
    def stop_monitoring(self):
        """停止监控"""
        self.running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        logger.info("系统降级监控已停止")
    
    def _monitor_loop(self):
        """监控主循环"""
        while self.running:
            try:
                self._perform_health_check()
                time.sleep(self.health_check_interval)
            except Exception as e:
                logger.error(f"监控循环出错: {str(e)}")
                time.sleep(10)  # 出错后等待10秒再试
    
    def _perform_health_check(self):
        """执行健康检查"""
        if not self.unified_fetcher:
            logger.warning("统一数据获取器未设置，跳过健康检查")
            return
        
        try:
            # 获取系统健康状态
            health_report = self.unified_fetcher.get_system_health()
            
            # 更新状态历史
            self.status_history.append({
                'timestamp': datetime.now().isoformat(),
                'health_report': health_report
            })
            
            # 分析健康状态
            self._analyze_health_status(health_report)
            
            # 检查是否需要告警
            self._check_alerts()
            
        except Exception as e:
            logger.error(f"健康检查失败: {str(e)}")
            self._handle_health_check_failure()
    
    def _analyze_health_status(self, health_report: Dict[str, Any]):
        """分析健康状态"""
        old_status = self.system_status['status']
        health_score = health_report.get('health_score', 0)
        
        # 更新系统状态
        self.system_status.update({
            'health_score': health_score,
            'last_check': time.time(),
            'degraded_sources': [],
            'failed_sources': []
        })
        
        # 分析数据源状态
        sources_by_status = health_report.get('sources_by_health_status', {})
        
        for status, sources in sources_by_status.items():
            if status == 'warning':
                self.system_status['degraded_sources'].extend([
                    s.get('source_id') for s in sources if s.get('source_id')
                ])
            elif status == 'critical':
                self.system_status['failed_sources'].extend([
                    s.get('source_id') for s in sources if s.get('source_id')
                ])
        
        # 确定系统状态
        if health_score >= self.degradation_threshold:
            new_status = 'healthy'
            if old_status != 'healthy':
                self.system_status['degradation_start_time'] = None
        elif health_score >= self.critical_threshold:
            new_status = 'degraded'
            if old_status == 'healthy':
                self.system_status['degradation_start_time'] = time.time()
        else:
            new_status = 'critical'
            if old_status != 'critical':
                self.system_status['degradation_start_time'] = time.time()
        
        self.system_status['status'] = new_status
        
        # 计算降级时间
        if self.system_status['degradation_start_time']:
            degradation_time = time.time() - self.system_status['degradation_start_time']
            self.system_status['total_degradation_time'] = degradation_time
        
        logger.info(f"系统健康状态: {new_status} (分数: {health_score:.2f})")
    
    def _check_alerts(self):
        """检查告警条件"""
        current_time = time.time()
        status = self.system_status['status']
        
        # 检查是否需要发送告警
        alert_key = f"{status}_alert"
        last_alert = self.last_alerts.get(alert_key, 0)
        
        if current_time - last_alert < self.alert_cooldown:
            return  # 冷却时间内不重复告警
        
        # 根据状态发送不同级别的告警
        if status == 'degraded':
            self._send_alert('degradation', {
                'message': '系统进入降级模式',
                'health_score': self.system_status['health_score'],
                'degraded_sources': self.system_status['degraded_sources'],
                'recommendation': '建议检查数据源连接或切换到备用数据源'
            })
            self.last_alerts[alert_key] = current_time
            
        elif status == 'critical':
            self._send_alert('critical', {
                'message': '系统进入严重故障状态',
                'health_score': self.system_status['health_score'],
                'failed_sources': self.system_status['failed_sources'],
                'recommendation': '系统可能无法正常工作，建议立即干预'
            })
            self.last_alerts[alert_key] = current_time
    
    def _send_alert(self, alert_type: str, data: Dict[str, Any]):
        """发送告警"""
        alert_data = {
            'type': alert_type,
            'timestamp': datetime.now().isoformat(),
            'data': data
        }
        
        logger.warning(f"[{alert_type.upper()}] {data.get('message', '未知告警')}")
        
        # 调用所有注册的回调函数
        for callback in self.alert_callbacks:
            try:
                callback(alert_type, alert_data)
            except Exception as e:
                logger.error(f"告警回调函数出错: {str(e)}")
    
    def _handle_health_check_failure(self):
        """处理健康检查失败"""
        self.system_status['status'] = 'critical'
        self.system_status['health_score'] = 0.0
        
        self._send_alert('health_check_failed', {
            'message': '健康检查失败，系统可能完全不可用',
            'recommendation': '请检查系统配置和网络连接'
        })
    
    def get_status_summary(self) -> Dict[str, Any]:
        """获取状态摘要"""
        return {
            'system_status': self.system_status.copy(),
            'uptime': self._calculate_uptime(),
            'recent_errors': dict(self.error_stats),
            'status_history_count': len(self.status_history),
            'monitoring_enabled': self.monitoring_enabled
        }
    
    def _calculate_uptime(self) -> Dict[str, Any]:
        """计算运行时间"""
        if not self.status_history:
            return {'total_seconds': 0, 'formatted': '0h 0m 0s'}
        
        start_time = datetime.fromisoformat(self.status_history[0]['timestamp'])
        current_time = datetime.now()
        uptime_delta = current_time - start_time
        
        total_seconds = uptime_delta.total_seconds()
        hours = int(total_seconds // 3600)
        minutes = int((total_seconds % 3600) // 60)
        seconds = int(total_seconds % 60)
        
        return {
            'total_seconds': round(total_seconds, 2),
            'formatted': f"{hours}h {minutes}m {seconds}s"
        }
    
    def record_error(self, error_type: str, error_message: str):
        """记录错误"""
        self.error_stats[error_type]['count'] += 1
        self.error_stats[error_type]['last_occurrence'] = datetime.now().isoformat()
        
        logger.error(f"[{error_type}] {error_message}")


class ConfigurationManager:
    """
    配置管理器
    外部化关键配置参数
    """
    
    def __init__(self):
        self.config = {}
        self.load_default_config()
        self.load_environment_config()
    
    def load_default_config(self):
        """加载默认配置"""
        self.config = {
            'price_validation': {
                'spike_threshold_pct': 0.12,  # 价格突变检测阈值
                'cross_divergence_pct': 0.08,  # 跨源验证阈值
                'max_deviation_pct': 0.15,  # 最大允许偏差
                'validation_enabled': True
            },
            'risk_management': {
                'max_slippage_pct': 0.02,  # 最大滑点
                'risk_per_trade_pct': 0.01,  # 每笔交易风险比例
                'max_position_size_pct': 0.1,  # 最大仓位比例
                'stop_loss_pct': 0.05,  # 止损比例
                'take_profit_pct': 0.10  # 止盈比例
            },
            'system': {
                'health_check_interval': 30,  # 健康检查间隔（秒）
                'state_reconcile_interval': 600,  # 状态同步间隔（秒）
                'data_sync_batch_size': 100,  # 数据同步批大小
                'max_retry_attempts': 3,  # 最大重试次数
                'retry_delay': 2  # 重试延迟（秒）
            },
            'data_sources': {
                'primary_sources': ['jinse', 'cmc'],  # 主要数据源
                'fallback_sources': ['coingecko', 'cryptocompare', 'binance'],  # 备用数据源
                'timeout': 10,  # 数据源超时时间
                'max_consecutive_failures': 5  # 最大连续失败次数
            }
        }
    
    def load_environment_config(self):
        """从环境变量加载配置"""
        import os
        
        # 价格验证配置
        self._load_env_float('PRICE_SPIKE_THRESHOLD_PCT', ['price_validation', 'spike_threshold_pct'])
        self._load_env_float('CROSS_SOURCE_MAX_DIVERGENCE_PCT', ['price_validation', 'cross_divergence_pct'])
        self._load_env_float('MAX_DEVIATION_PCT', ['price_validation', 'max_deviation_pct'])
        self._load_env_bool('VALIDATION_ENABLED', ['price_validation', 'validation_enabled'])
        
        # 风险管理配置
        self._load_env_float('MAX_SLIPPAGE_PCT', ['risk_management', 'max_slippage_pct'])
        self._load_env_float('RISK_PER_TRADE_PCT', ['risk_management', 'risk_per_trade_pct'])
        self._load_env_float('MAX_POSITION_SIZE_PCT', ['risk_management', 'max_position_size_pct'])
        self._load_env_float('STOP_LOSS_PCT', ['risk_management', 'stop_loss_pct'])
        self._load_env_float('TAKE_PROFIT_PCT', ['risk_management', 'take_profit_pct'])
        
        # 系统配置
        self._load_env_int('HEALTH_CHECK_INTERVAL_SEC', ['system', 'health_check_interval'])
        self._load_env_int('STATE_RECONCILE_INTERVAL_SEC', ['system', 'state_reconcile_interval'])
        self._load_env_int('DATA_SYNC_BATCH_SIZE', ['system', 'data_sync_batch_size'])
        self._load_env_int('MAX_RETRY_ATTEMPTS', ['system', 'max_retry_attempts'])
        self._load_env_int('RETRY_DELAY_SEC', ['system', 'retry_delay'])
        
        # 数据源配置
        self._load_env_list('PRIMARY_DATA_SOURCES', ['data_sources', 'primary_sources'])
        self._load_env_list('FALLBACK_DATA_SOURCES', ['data_sources', 'fallback_sources'])
        self._load_env_int('DATA_SOURCE_TIMEOUT', ['data_sources', 'timeout'])
        self._load_env_int('MAX_CONSECUTIVE_FAILURES', ['data_sources', 'max_consecutive_failures'])
    
    def _load_env_float(self, env_var: str, config_path: List[str]):
        """从环境变量加载浮点数配置"""
        import os
        value = os.environ.get(env_var)
        if value:
            try:
                float_val = float(value)
                self._set_nested_config(config_path, float_val)
                logger.info(f"从环境变量 {env_var} 加载配置: {float_val}")
            except ValueError:
                logger.warning(f"环境变量 {env_var} 的值不是有效浮点数: {value}")
    
    def _load_env_int(self, env_var: str, config_path: List[str]):
        """从环境变量加载整数配置"""
        import os
        value = os.environ.get(env_var)
        if value:
            try:
                int_val = int(value)
                self._set_nested_config(config_path, int_val)
                logger.info(f"从环境变量 {env_var} 加载配置: {int_val}")
            except ValueError:
                logger.warning(f"环境变量 {env_var} 的值不是有效整数: {value}")
    
    def _load_env_bool(self, env_var: str, config_path: List[str]):
        """从环境变量加载布尔值配置"""
        import os
        value = os.environ.get(env_var)
        if value:
            bool_val = value.lower() in ('true', '1', 'yes', 'on')
            self._set_nested_config(config_path, bool_val)
            logger.info(f"从环境变量 {env_var} 加载配置: {bool_val}")
    
    def _load_env_list(self, env_var: str, config_path: List[str]):
        """从环境变量加载列表配置"""
        import os
        value = os.environ.get(env_var)
        if value:
            try:
                # 支持逗号分隔的列表
                list_val = [item.strip() for item in value.split(',') if item.strip()]
                self._set_nested_config(config_path, list_val)
                logger.info(f"从环境变量 {env_var} 加载配置: {list_val}")
            except Exception as e:
                logger.warning(f"环境变量 {env_var} 的值不是有效列表: {value}, 错误: {str(e)}")
    
    def _set_nested_config(self, path: List[str], value: Any):
        """设置嵌套配置值"""
        current = self.config
        for key in path[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        current[path[-1]] = value
    
    def get_config(self, path: Optional[List[str]] = None) -> Any:
        """获取配置值"""
        if path is None:
            return self.config.copy()
        
        current = self.config
        for key in path:
            if key not in current:
                return None
            current = current[key]
        return current
    
    def get_risk_config(self) -> Dict[str, Any]:
        """获取风险管理配置"""
        return self.get_config(['risk_management'])
    
    def get_validation_config(self) -> Dict[str, Any]:
        """获取验证配置"""
        return self.get_config(['price_validation'])
    
    def get_system_config(self) -> Dict[str, Any]:
        """获取系统配置"""
        return self.get_config(['system'])
    
    def get_data_source_config(self) -> Dict[str, Any]:
        """获取数据源配置"""
        return self.get_config(['data_sources'])


# 全局实例
_config_manager = None
_config_lock = threading.Lock()

def get_config_manager() -> ConfigurationManager:
    """获取配置管理器单例"""
    global _config_manager
    
    if _config_manager is None:
        with _config_lock:
            if _config_manager is None:
                _config_manager = ConfigurationManager()
    
    return _config_manager

# 全局降级监控器实例
_degradation_monitor = None
_monitor_lock = threading.Lock()

def get_degradation_monitor(unified_fetcher=None) -> DegradationMonitor:
    """获取降级监控器单例"""
    global _degradation_monitor
    
    if _degradation_monitor is None:
        with _monitor_lock:
            if _degradation_monitor is None:
                _degradation_monitor = DegradationMonitor(unified_fetcher)
    
    return _degradation_monitor