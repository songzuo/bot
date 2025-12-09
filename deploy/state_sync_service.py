"""
状态同步服务
定期同步内存状态与数据库状态，防止数据不一致
"""

import logging
import threading
import time
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class StateSynchronizer:
    """
    状态同步器
    定期同步交易引擎内存状态与数据库状态
    """
    
    def __init__(self, trading_engine=None, data_service=None):
        self.trading_engine = trading_engine
        self.data_service = data_service
        self.sync_interval = 600  # 默认10分钟同步一次
        self.sync_enabled = True
        self.batch_size = 100
        self.max_retry_attempts = 3
        self.retry_delay = 5
        
        # 同步统计
        self.sync_stats = {
            'total_syncs': 0,
            'successful_syncs': 0,
            'failed_syncs': 0,
            'last_sync_time': 0,
            'last_sync_duration': 0,
            'positions_synced': 0,
            'balances_synced': 0
        }
        
        # 同步线程
        self.sync_thread = None
        self.running = False
        self.sync_lock = threading.Lock()
        
        # 同步回调
        self.sync_callbacks = []
        
    def set_sync_interval(self, interval: int):
        """设置同步间隔（秒）"""
        self.sync_interval = max(60, interval)  # 最少1分钟
        logger.info(f"状态同步间隔设置为 {self.sync_interval} 秒")
    
    def add_sync_callback(self, callback: Callable[[Dict[str, Any]], None]):
        """添加同步回调函数"""
        self.sync_callbacks.append(callback)
    
    def start_syncing(self):
        """开始状态同步"""
        if self.running:
            return
            
        self.running = True
        self.sync_thread = threading.Thread(target=self._sync_loop, daemon=True)
        self.sync_thread.start()
        logger.info("状态同步服务已启动")
    
    def stop_syncing(self):
        """停止状态同步"""
        self.running = False
        if self.sync_thread:
            self.sync_thread.join(timeout=10)
        logger.info("状态同步服务已停止")
    
    def _sync_loop(self):
        """同步主循环"""
        while self.running:
            try:
                if self.sync_enabled:
                    self._perform_sync()
                time.sleep(self.sync_interval)
            except Exception as e:
                logger.error(f"同步循环出错: {str(e)}")
                time.sleep(60)  # 出错后等待1分钟再试
    
    def _perform_sync(self):
        """执行状态同步"""
        with self.sync_lock:
            start_time = time.time()
            logger.info("开始状态同步...")
            
            try:
                # 同步仓位状态
                positions_synced = self._sync_positions()
                
                # 同步余额状态
                balances_synced = self._sync_balances()
                
                # 同步数据服务状态
                data_synced = self._sync_data_service()
                
                # 更新统计
                sync_duration = time.time() - start_time
                self.sync_stats.update({
                    'total_syncs': self.sync_stats['total_syncs'] + 1,
                    'successful_syncs': self.sync_stats['successful_syncs'] + 1,
                    'last_sync_time': start_time,
                    'last_sync_duration': sync_duration,
                    'positions_synced': positions_synced,
                    'balances_synced': balances_synced
                })
                
                logger.info(f"状态同步完成: 仓位{positions_synced}个, 余额{balances_synced}个, 耗时{sync_duration:.2f}秒")
                
                # 调用同步回调
                sync_result = {
                    'positions_synced': positions_synced,
                    'balances_synced': balances_synced,
                    'data_synced': data_synced,
                    'duration': sync_duration,
                    'timestamp': start_time
                }
                
                for callback in self.sync_callbacks:
                    try:
                        callback(sync_result)
                    except Exception as e:
                        logger.error(f"同步回调函数出错: {str(e)}")
                
            except Exception as e:
                self.sync_stats['failed_syncs'] += 1
                logger.error(f"状态同步失败: {str(e)}")
                raise
    
    def _sync_positions(self) -> int:
        """同步仓位状态"""
        if not self.trading_engine:
            return 0
            
        try:
            from database_manager import get_database_manager
            dm = get_database_manager()
            
            # 获取内存中的仓位
            memory_positions = getattr(self.trading_engine, 'positions', {})
            
            # 获取数据库中的开仓记录
            with dm.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT symbol, side, size, entry_price, leverage, margin_used, status
                    FROM trades 
                    WHERE status = 'open'
                """)
                db_positions = cursor.fetchall()
            
            positions_synced = 0
            
            # 同步每个数据库仓位到内存
            for db_pos in db_positions:
                symbol, side, size, entry_price, leverage, margin_used, status = db_pos
                
                if symbol not in memory_positions:
                    # 内存中缺少该仓位，需要恢复
                    logger.info(f"发现数据库中存在但内存中缺失的仓位: {symbol}")
                    
                    # 创建仓位对象
                    from trading_engine import Position
                    position = Position(
                        symbol=symbol,
                        side=side,
                        size=float(size),
                        entry_price=float(entry_price),
                        leverage=int(leverage),
                        margin_used=float(margin_used)
                    )
                    
                    # 添加到内存
                    memory_positions[symbol] = position
                    positions_synced += 1
                    logger.info(f"已恢复仓位: {symbol}")
            
            # 检查内存中是否存在数据库中已平仓的仓位
            db_symbols = {pos[0] for pos in db_positions}
            memory_symbols = set(memory_positions.keys())
            
            for symbol in memory_symbols - db_symbols:
                # 内存中存在但数据库中已平仓
                logger.warning(f"内存中存在但数据库中已平仓的仓位: {symbol}")
                # 可以选择移除或标记为异常
                
            return positions_synced
            
        except Exception as e:
            logger.error(f"同步仓位状态失败: {str(e)}")
            return 0
    
    def _sync_balances(self) -> int:
        """同步余额状态"""
        if not self.trading_engine:
            return 0
            
        try:
            from database_manager import get_database_manager
            dm = get_database_manager()
            
            # 获取最新的资金流水记录
            with dm.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT balance_after, timestamp
                    FROM fund_transactions 
                    ORDER BY timestamp DESC 
                    LIMIT 1
                """)
                latest_balance = cursor.fetchone()
            
            balances_synced = 0
            
            if latest_balance:
                db_balance, timestamp = latest_balance
                memory_balance = getattr(self.trading_engine, 'account_balance', 0)
                
                # 比较余额差异
                if abs(float(db_balance) - float(memory_balance)) > 0.01:  # 允许0.01的误差
                    logger.warning(f"余额不一致: 数据库={db_balance}, 内存={memory_balance}")
                    
                    # 以数据库为准更新内存余额
                    setattr(self.trading_engine, 'account_balance', float(db_balance))
                    balances_synced = 1
                    logger.info(f"已同步余额: {db_balance}")
            
            return balances_synced
            
        except Exception as e:
            logger.error(f"同步余额状态失败: {str(e)}")
            return 0
    
    def _sync_data_service(self) -> bool:
        """同步数据服务状态"""
        if not self.data_service:
            return False
            
        try:
            # 这里可以添加数据服务的同步逻辑
            # 例如同步市场数据、验证数据一致性等
            
            logger.debug("数据服务状态同步完成")
            return True
            
        except Exception as e:
            logger.error(f"同步数据服务状态失败: {str(e)}")
            return False
    
    def get_sync_stats(self) -> Dict[str, Any]:
        """获取同步统计"""
        return self.sync_stats.copy()
    
    def force_sync(self) -> Dict[str, Any]:
        """强制立即同步"""
        logger.info("执行强制状态同步...")
        
        start_time = time.time()
        try:
            self._perform_sync()
            duration = time.time() - start_time
            
            return {
                'success': True,
                'duration': duration,
                'stats': self.sync_stats.copy(),
                'timestamp': start_time
            }
            
        except Exception as e:
            duration = time.time() - start_time
            return {
                'success': False,
                'error': str(e),
                'duration': duration,
                'timestamp': start_time
            }
    
    def enable_syncing(self, enabled: bool = True):
        """启用/禁用同步"""
        self.sync_enabled = enabled
        logger.info(f"状态同步已{'启用' if enabled else '禁用'}")


class DataIntegrityValidator:
    """
    数据完整性验证器
    验证CSV历史数据完整性
    """
    
    def __init__(self):
        self.validation_rules = {
            'min_rows': 100,  # 最少行数
            'required_columns': ['timestamp', 'open', 'high', 'low', 'close', 'volume'],
            'max_time_gap_hours': 48,  # 最大时间间隔（小时）
            'price_validation': {
                'min_price': 0.000001,  # 最小价格
                'max_price': 1000000,  # 最大价格
                'ohlc_consistency': True  # 检查OHLC一致性
            }
        }
        
        self.validation_stats = {
            'total_files_checked': 0,
            'valid_files': 0,
            'invalid_files': 0,
            'last_validation_time': 0
        }
    
    def validate_csv_file(self, file_path: str) -> Dict[str, Any]:
        """验证CSV文件完整性"""
        try:
            import pandas as pd
            import numpy as np
            from datetime import datetime
            
            self.validation_stats['total_files_checked'] += 1
            
            # 读取CSV文件
            try:
                df = pd.read_csv(file_path)
            except Exception as e:
                return {
                    'valid': False,
                    'errors': [f"无法读取文件: {str(e)}"],
                    'warnings': []
                }
            
            errors = []
            warnings = []
            
            # 检查行数
            if len(df) < self.validation_rules['min_rows']:
                errors.append(f"行数不足: {len(df)} < {self.validation_rules['min_rows']}")
            
            # 检查必需列
            missing_columns = set(self.validation_rules['required_columns']) - set(df.columns)
            if missing_columns:
                errors.append(f"缺少必需列: {missing_columns}")
            
            # 如果有基本错误，直接返回
            if errors:
                self.validation_stats['invalid_files'] += 1
                return {
                    'valid': False,
                    'errors': errors,
                    'warnings': warnings
                }
            
            # 检查时间戳
            try:
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                time_diffs = df['timestamp'].diff().dropna()
                max_gap = time_diffs.max()
                
                if max_gap > pd.Timedelta(hours=self.validation_rules['max_time_gap_hours']):
                    warnings.append(f"时间间隔过大: {max_gap}")
                
                # 检查时间单调性
                if not df['timestamp'].is_monotonic_increasing:
                    errors.append("时间戳不是单调递增的")
                    
            except Exception as e:
                errors.append(f"时间戳验证失败: {str(e)}")
            
            # 检查价格数据
            price_config = self.validation_rules['price_validation']
            
            # 检查价格范围
            for col in ['open', 'high', 'low', 'close']:
                if col in df.columns:
                    min_price = df[col].min()
                    max_price = df[col].max()
                    
                    if min_price < price_config['min_price']:
                        errors.append(f"{col}价格过小: {min_price}")
                    
                    if max_price > price_config['max_price']:
                        errors.append(f"{col}价格过大: {max_price}")
            
            # 检查OHLC一致性
            if price_config['ohlc_consistency']:
                if all(col in df.columns for col in ['open', 'high', 'low', 'close']):
                    # 检查 high >= max(open, close) 和 low <= min(open, close)
                    ohlc_inconsistent = (
                        (df['high'] < df[['open', 'close']].max(axis=1)) |
                        (df['low'] > df[['open', 'close']].min(axis=1))
                    )
                    
                    if ohlc_inconsistent.any():
                        inconsistent_count = ohlc_inconsistent.sum()
                        warnings.append(f"OHLC数据不一致的行数: {inconsistent_count}")
            
            # 检查交易量
            if 'volume' in df.columns:
                negative_volume = (df['volume'] < 0).sum()
                if negative_volume > 0:
                    errors.append(f"负交易量行数: {negative_volume}")
                
                zero_volume_ratio = (df['volume'] == 0).sum() / len(df)
                if zero_volume_ratio > 0.5:  # 超过50%的交易量为0
                    warnings.append(f"交易量为0的比例过高: {zero_volume_ratio:.2%}")
            
            # 更新统计
            if errors:
                self.validation_stats['invalid_files'] += 1
                return {
                    'valid': False,
                    'errors': errors,
                    'warnings': warnings
                }
            else:
                self.validation_stats['valid_files'] += 1
                return {
                    'valid': True,
                    'errors': [],
                    'warnings': warnings
                }
                
        except Exception as e:
            self.validation_stats['invalid_files'] += 1
            return {
                'valid': False,
                'errors': [f"验证过程出错: {str(e)}"],
                'warnings': []
            }
    
    def validate_data_directory(self, directory: str) -> Dict[str, Any]:
        """验证数据目录中的所有CSV文件"""
        import os
        import glob
        
        results = {
            'total_files': 0,
            'valid_files': 0,
            'invalid_files': 0,
            'file_results': {},
            'summary': {}
        }
        
        try:
            # 查找所有CSV文件
            csv_files = glob.glob(os.path.join(directory, "**", "*.csv"), recursive=True)
            results['total_files'] = len(csv_files)
            
            if not csv_files:
                return {
                    'total_files': 0,
                    'valid_files': 0,
                    'invalid_files': 0,
                    'file_results': {},
                    'summary': {'message': '未找到CSV文件'}
                }
            
            # 验证每个文件
            for file_path in csv_files:
                file_result = self.validate_csv_file(file_path)
                results['file_results'][file_path] = file_result
                
                if file_result['valid']:
                    results['valid_files'] += 1
                else:
                    results['invalid_files'] += 1
            
            # 生成摘要
            results['summary'] = {
                'validation_rate': results['valid_files'] / results['total_files'] if results['total_files'] > 0 else 0,
                'most_common_errors': self._get_most_common_errors(results['file_results']),
                'recommendations': self._generate_recommendations(results)
            }
            
            self.validation_stats['last_validation_time'] = time.time()
            
            return results
            
        except Exception as e:
            return {
                'total_files': 0,
                'valid_files': 0,
                'invalid_files': 0,
                'file_results': {},
                'summary': {'error': f"验证目录失败: {str(e)}"}
            }
    
    def _get_most_common_errors(self, file_results: Dict[str, Any]) -> List[Dict[str, Any]]:
        """获取最常见的错误"""
        error_counts = {}
        
        for file_result in file_results.values():
            if not file_result['valid']:
                for error in file_result['errors']:
                    error_counts[error] = error_counts.get(error, 0) + 1
        
        # 按错误次数排序
        sorted_errors = sorted(error_counts.items(), key=lambda x: x[1], reverse=True)
        
        return [{'error': error, 'count': count} for error, count in sorted_errors[:5]]
    
    def _generate_recommendations(self, results: Dict[str, Any]) -> List[str]:
        """生成建议"""
        recommendations = []
        
        validation_rate = results['summary']['validation_rate']
        
        if validation_rate < 0.5:
            recommendations.append("数据文件验证通过率较低，建议检查数据源质量")
        
        if results['invalid_files'] > 0:
            recommendations.append(f"有 {results['invalid_files']} 个文件验证失败，需要修复")
        
        # 根据常见错误生成建议
        common_errors = results['summary']['most_common_errors']
        if common_errors:
            most_common = common_errors[0]
            recommendations.append(f"最常见的错误: {most_common['error']} (出现 {most_common['count']} 次)")
        
        return recommendations
    
    def get_validation_stats(self) -> Dict[str, Any]:
        """获取验证统计"""
        return self.validation_stats.copy()


# 全局实例
_state_synchronizer = None
_sync_lock = threading.Lock()
_data_validator = None
_validator_lock = threading.Lock()

def get_state_synchronizer(trading_engine=None, data_service=None) -> StateSynchronizer:
    """获取状态同步器单例"""
    global _state_synchronizer
    
    if _state_synchronizer is None:
        with _sync_lock:
            if _state_synchronizer is None:
                _state_synchronizer = StateSynchronizer(trading_engine, data_service)
    
    return _state_synchronizer

def get_data_validator() -> DataIntegrityValidator:
    """获取数据完整性验证器单例"""
    global _data_validator
    
    if _data_validator is None:
        with _validator_lock:
            if _data_validator is None:
                _data_validator = DataIntegrityValidator()
    
    return _data_validator