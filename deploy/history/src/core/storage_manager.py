import os
import sqlite3
import json
import logging
import pandas as pd
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)


class StorageManager:
    """
    存储管理器 - 负责所有数据的持久化存储和读取
    使用SQLite作为后端存储
    """
    
    def __init__(self, db_path: str = None):
        """
        初始化存储管理器
        
        Args:
            db_path: 数据库文件路径
        """
        if db_path is None:
            # 默认数据库路径
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            self.db_path = os.path.join(base_dir, 'history.db')
        else:
            self.db_path = db_path
        
        self.conn = None
        self._init_db()
    
    def _init_db(self):
        """
        初始化数据库连接和表结构
        """
        try:
            # 确保数据库目录存在
            db_dir = os.path.dirname(self.db_path)
            if db_dir and not os.path.exists(db_dir):
                os.makedirs(db_dir, exist_ok=True)
                
            # 连接数据库
            self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row  # 允许通过列名访问
            
            # 创建表
            self._create_tables()
            logger.info(f"数据库初始化成功: {self.db_path}")
            
        except Exception as e:
            logger.error(f"数据库初始化失败: {str(e)}")
            raise
    
    def _create_tables(self):
        """
        创建所有需要的表
        """
        cursor = self.conn.cursor()
        
        # 任务状态表
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,
            type TEXT NOT NULL,
            status TEXT NOT NULL,
            progress REAL DEFAULT 0,
            result TEXT,
            error TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            params TEXT,
            metadata TEXT
        )
        ''')
        
        # 数据源配置表
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS data_sources (
            source_id TEXT PRIMARY KEY,
            type TEXT NOT NULL,
            name TEXT NOT NULL,
            config TEXT NOT NULL,
            enabled BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # 数据源健康状态表
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS source_health (
            source_id TEXT PRIMARY KEY,
            status TEXT DEFAULT 'unknown',
            last_check TIMESTAMP,
            response_time REAL,
            error_rate REAL DEFAULT 0,
            available_since TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # 数据源统计信息表
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS source_stats (
            source_id TEXT PRIMARY KEY,
            total_calls INTEGER DEFAULT 0,
            successful_calls INTEGER DEFAULT 0,
            failed_calls INTEGER DEFAULT 0,
            total_time REAL DEFAULT 0,
            last_success_time TIMESTAMP,
            last_fail_time TIMESTAMP,
            error_count INTEGER DEFAULT 0,
            consecutive_errors INTEGER DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # 增量采集时间戳表
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS incremental_timestamps (
            symbol TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            last_timestamp TIMESTAMP NOT NULL,
            source_id TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (symbol, timeframe)
        )
        ''')
        
        # 系统配置表
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS system_config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # 数据验证记录
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS validation_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            status TEXT NOT NULL,
            issues TEXT,
            fixed BOOLEAN DEFAULT 0,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # 添加索引
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tasks_created_at ON tasks(created_at)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_sources_type ON data_sources(type)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_validation_symbol ON validation_records(symbol)')

        # 历史数据统计表
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS ohlcv_stats (
            symbol TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            row_count INTEGER DEFAULT 0,
            latest_ts TIMESTAMP,
            file_size_kb REAL DEFAULT 0,
            file_path TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (symbol, timeframe)
        )
        ''')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_ohlcv_stats_timeframe ON ohlcv_stats(timeframe)')
        
        self.conn.commit()
    
    # 任务相关方法
    def save_task(self, task_id: str, task_type: str, status: str, progress: float = 0,
                 result: Any = None, error: str = None, params: Dict = None, metadata: Dict = None):
        """
        保存任务状态
        """
        try:
            cursor = self.conn.cursor()
            
            # 序列化JSON数据
            result_json = json.dumps(result) if result is not None else None
            params_json = json.dumps(params) if params is not None else None
            metadata_json = json.dumps(metadata) if metadata is not None else None
            
            # 检查任务是否存在
            cursor.execute("SELECT id FROM tasks WHERE id = ?", (task_id,))
            exists = cursor.fetchone() is not None
            
            if exists:
                # 更新任务
                cursor.execute('''
                UPDATE tasks SET type = ?, status = ?, progress = ?, result = ?, error = ?, 
                               updated_at = CURRENT_TIMESTAMP, params = ?, metadata = ?
                WHERE id = ?
                ''', (task_type, status, progress, result_json, error, params_json, metadata_json, task_id))
            else:
                # 创建新任务
                cursor.execute('''
                INSERT INTO tasks (id, type, status, progress, result, error, params, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (task_id, task_type, status, progress, result_json, error, params_json, metadata_json))
            
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存任务失败: {str(e)}")
            self.conn.rollback()
            return False
    
    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        获取任务信息
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            row = cursor.fetchone()
            
            if not row:
                return None
            
            # 转换为字典并解析JSON字段
            task = dict(row)
            if task.get('result'):
                task['result'] = json.loads(task['result'])
            if task.get('params'):
                task['params'] = json.loads(task['params'])
            if task.get('metadata'):
                task['metadata'] = json.loads(task['metadata'])
            
            return task
        except Exception as e:
            logger.error(f"获取任务失败: {str(e)}")
            return None
    
    def get_tasks(self, status: str = None, limit: int = 100) -> List[Dict[str, Any]]:
        """
        获取任务列表
        """
        try:
            cursor = self.conn.cursor()
            
            if status:
                cursor.execute(
                    "SELECT * FROM tasks WHERE status = ? ORDER BY created_at DESC LIMIT ?", 
                    (status, limit)
                )
            else:
                cursor.execute(
                    "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", 
                    (limit,)
                )
            
            rows = cursor.fetchall()
            tasks = []
            
            for row in rows:
                task = dict(row)
                if task.get('result'):
                    task['result'] = json.loads(task['result'])
                if task.get('params'):
                    task['params'] = json.loads(task['params'])
                if task.get('metadata'):
                    task['metadata'] = json.loads(task['metadata'])
                tasks.append(task)
            
            return tasks
        except Exception as e:
            logger.error(f"获取任务列表失败: {str(e)}")
            return []
            
    def get_all_tasks(self) -> List[Dict[str, Any]]:
        """
        获取所有任务列表
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT * FROM tasks ORDER BY created_at DESC")
            
            rows = cursor.fetchall()
            tasks = []
            
            for row in rows:
                task = dict(row)
                if task.get('result'):
                    task['result'] = json.loads(task['result'])
                if task.get('params'):
                    task['params'] = json.loads(task['params'])
                if task.get('metadata'):
                    task['metadata'] = json.loads(task['metadata'])
                tasks.append(task)
            
            return tasks
        except Exception as e:
            logger.error(f"获取所有任务列表失败: {str(e)}")
            return []

    def save_ohlcv_stats(self, symbol: str, timeframe: str, row_count: int, latest_ts: datetime, file_size_kb: float, file_path: str = None) -> bool:
        try:
            cursor = self.conn.cursor()
            latest_ts_str = latest_ts.strftime('%Y-%m-%d %H:%M:%S') if hasattr(latest_ts, 'strftime') else str(latest_ts)
            cursor.execute('SELECT symbol FROM ohlcv_stats WHERE symbol = ? AND timeframe = ?', (symbol, timeframe))
            exists = cursor.fetchone() is not None
            if exists:
                cursor.execute('''
                UPDATE ohlcv_stats SET row_count = ?, latest_ts = ?, file_size_kb = ?, file_path = ?, updated_at = CURRENT_TIMESTAMP
                WHERE symbol = ? AND timeframe = ?
                ''', (row_count, latest_ts_str, file_size_kb, file_path, symbol, timeframe))
            else:
                cursor.execute('''
                INSERT INTO ohlcv_stats (symbol, timeframe, row_count, latest_ts, file_size_kb, file_path)
                VALUES (?, ?, ?, ?, ?, ?)
                ''', (symbol, timeframe, row_count, latest_ts_str, file_size_kb, file_path))
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存历史数据统计失败: {str(e)}")
            self.conn.rollback()
            return False

    def get_ohlcv_stats_by_timeframe(self, timeframe: str) -> List[Dict[str, Any]]:
        try:
            cursor = self.conn.cursor()
            cursor.execute('SELECT * FROM ohlcv_stats WHERE timeframe = ? ORDER BY row_count DESC, symbol ASC', (timeframe,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取历史数据统计失败: {str(e)}")
            return []
    
    # 数据源相关方法
    def save_data_source(self, source_id: str, source_type: str, name: str, config: Dict, enabled: bool = True):
        """
        保存数据源配置
        """
        try:
            cursor = self.conn.cursor()
            config_json = json.dumps(config)
            
            # 检查是否存在
            cursor.execute("SELECT source_id FROM data_sources WHERE source_id = ?", (source_id,))
            exists = cursor.fetchone() is not None
            
            if exists:
                # 更新
                cursor.execute('''
                UPDATE data_sources SET type = ?, name = ?, config = ?, enabled = ?, updated_at = CURRENT_TIMESTAMP
                WHERE source_id = ?
                ''', (source_type, name, config_json, enabled, source_id))
            else:
                # 插入
                cursor.execute('''
                INSERT INTO data_sources (source_id, type, name, config, enabled)
                VALUES (?, ?, ?, ?, ?)
                ''', (source_id, source_type, name, config_json, enabled))
            
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存数据源配置失败: {str(e)}")
            self.conn.rollback()
            return False
    
    def get_data_source(self, source_id: str) -> Optional[Dict[str, Any]]:
        """
        获取数据源配置
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT * FROM data_sources WHERE source_id = ?", (source_id,))
            row = cursor.fetchone()
            
            if not row:
                return None
            
            source = dict(row)
            if source.get('config'):
                source['config'] = json.loads(source['config'])
            
            return source
        except Exception as e:
            logger.error(f"获取数据源配置失败: {str(e)}")
            return None
    
    def get_all_data_sources(self) -> List[Dict[str, Any]]:
        """
        获取所有数据源配置
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT * FROM data_sources")
            rows = cursor.fetchall()
            
            sources = []
            for row in rows:
                source = dict(row)
                if source.get('config'):
                    source['config'] = json.loads(source['config'])
                sources.append(source)
            
            return sources
        except Exception as e:
            logger.error(f"获取所有数据源配置失败: {str(e)}")
            return []
    
    # 数据源健康状态相关方法
    def save_source_health(self, source_id: str, status: str, last_check: datetime = None, 
                         response_time: float = None, error_rate: float = None, 
                         available_since: datetime = None):
        """
        保存数据源健康状态
        """
        try:
            cursor = self.conn.cursor()
            
            # 检查是否存在
            cursor.execute("SELECT source_id FROM source_health WHERE source_id = ?", (source_id,))
            exists = cursor.fetchone() is not None
            
            if exists:
                # 更新
                cursor.execute('''
                UPDATE source_health SET status = ?, last_check = ?, response_time = ?, 
                                     error_rate = ?, available_since = ?, updated_at = CURRENT_TIMESTAMP
                WHERE source_id = ?
                ''', (status, last_check, response_time, error_rate, available_since, source_id))
            else:
                # 插入
                cursor.execute('''
                INSERT INTO source_health (source_id, status, last_check, response_time, error_rate, available_since)
                VALUES (?, ?, ?, ?, ?, ?)
                ''', (source_id, status, last_check, response_time, error_rate, available_since))
            
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存数据源健康状态失败: {str(e)}")
            self.conn.rollback()
            return False
    
    # 数据源统计信息相关方法
    def save_source_stats(self, source_id: str, stats: Dict[str, Any]):
        """
        保存数据源统计信息
        """
        try:
            cursor = self.conn.cursor()
            
            # 检查是否存在
            cursor.execute("SELECT source_id FROM source_stats WHERE source_id = ?", (source_id,))
            exists = cursor.fetchone() is not None
            
            if exists:
                # 更新
                cursor.execute('''
                UPDATE source_stats SET total_calls = ?, successful_calls = ?, failed_calls = ?, 
                                    total_time = ?, last_success_time = ?, last_fail_time = ?, 
                                    error_count = ?, consecutive_errors = ?, updated_at = CURRENT_TIMESTAMP
                WHERE source_id = ?
                ''', (
                    stats.get('total_calls', 0),
                    stats.get('successful_calls', 0),
                    stats.get('failed_calls', 0),
                    stats.get('total_time', 0),
                    stats.get('last_success_time'),
                    stats.get('last_fail_time'),
                    stats.get('error_count', 0),
                    stats.get('consecutive_errors', 0),
                    source_id
                ))
            else:
                # 插入
                cursor.execute('''
                INSERT INTO source_stats (source_id, total_calls, successful_calls, failed_calls, 
                                       total_time, last_success_time, last_fail_time, 
                                       error_count, consecutive_errors)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    source_id,
                    stats.get('total_calls', 0),
                    stats.get('successful_calls', 0),
                    stats.get('failed_calls', 0),
                    stats.get('total_time', 0),
                    stats.get('last_success_time'),
                    stats.get('last_fail_time'),
                    stats.get('error_count', 0),
                    stats.get('consecutive_errors', 0)
                ))
            
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存数据源统计信息失败: {str(e)}")
            self.conn.rollback()
            return False
    
    # 增量采集时间戳相关方法
    def save_incremental_timestamp(self, symbol: str, timeframe: str, last_timestamp: datetime, source_id: str = None):
        """
        保存增量采集的最后时间戳
        """
        try:
            cursor = self.conn.cursor()
            
            # 将pandas Timestamp转换为SQLite支持的字符串格式
            if hasattr(last_timestamp, 'strftime'):
                timestamp_str = last_timestamp.strftime('%Y-%m-%d %H:%M:%S.%f')
            else:
                timestamp_str = str(last_timestamp)
            
            # 检查是否存在
            cursor.execute(
                "SELECT symbol FROM incremental_timestamps WHERE symbol = ? AND timeframe = ?", 
                (symbol, timeframe)
            )
            exists = cursor.fetchone() is not None
            
            if exists:
                # 更新
                cursor.execute('''
                UPDATE incremental_timestamps SET last_timestamp = ?, source_id = ?, updated_at = CURRENT_TIMESTAMP
                WHERE symbol = ? AND timeframe = ?
                ''', (timestamp_str, source_id, symbol, timeframe))
            else:
                # 插入
                cursor.execute('''
                INSERT INTO incremental_timestamps (symbol, timeframe, last_timestamp, source_id)
                VALUES (?, ?, ?, ?)
                ''', (symbol, timeframe, timestamp_str, source_id))
            
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存增量采集时间戳失败: {str(e)}")
            self.conn.rollback()
            return False
    
    def get_incremental_timestamp(self, symbol: str, timeframe: str) -> Optional[datetime]:
        """
        获取增量采集的最后时间戳
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute(
                "SELECT last_timestamp FROM incremental_timestamps WHERE symbol = ? AND timeframe = ?", 
                (symbol, timeframe)
            )
            row = cursor.fetchone()
            
            if not row:
                return None
            
            # 转换为datetime对象
            return datetime.fromisoformat(row['last_timestamp'])
        except Exception as e:
            logger.error(f"获取增量采集时间戳失败: {str(e)}")
            return None
    
    def get_all_incremental_timestamps(self) -> List[Dict[str, Any]]:
        """
        获取所有增量采集时间戳
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT * FROM incremental_timestamps ORDER BY updated_at DESC")
            rows = cursor.fetchall()
            
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取所有增量采集时间戳失败: {str(e)}")
            return []
    
    # 系统配置相关方法
    def save_system_config(self, key: str, value: Any):
        """
        保存系统配置项
        """
        try:
            cursor = self.conn.cursor()
            value_json = json.dumps(value)
            
            # 检查是否存在
            cursor.execute("SELECT key FROM system_config WHERE key = ?", (key,))
            exists = cursor.fetchone() is not None
            
            if exists:
                # 更新
                cursor.execute(
                    "UPDATE system_config SET value = ?, updated_at = CURRENT_TIMESTAMP WHERE key = ?",
                    (value_json, key)
                )
            else:
                # 插入
                cursor.execute(
                    "INSERT INTO system_config (key, value) VALUES (?, ?)",
                    (key, value_json)
                )
            
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存系统配置失败: {str(e)}")
            self.conn.rollback()
            return False
    
    def get_system_config(self, key: str, default: Any = None) -> Any:
        """
        获取系统配置项
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT value FROM system_config WHERE key = ?", (key,))
            row = cursor.fetchone()
            
            if not row:
                return default
            
            return json.loads(row['value'])
        except Exception as e:
            logger.error(f"获取系统配置失败: {str(e)}")
            return default
    
    # 数据验证记录相关方法
    def save_validation_record(self, symbol: str, timeframe: str, status: str, 
                             issues: List[Dict] = None, fixed: bool = False):
        """
        保存数据验证记录
        """
        try:
            cursor = self.conn.cursor()
            issues_json = json.dumps(issues) if issues else None
            
            cursor.execute('''
            INSERT INTO validation_records (symbol, timeframe, status, issues, fixed)
            VALUES (?, ?, ?, ?, ?)
            ''', (symbol, timeframe, status, issues_json, fixed))
            
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存数据验证记录失败: {str(e)}")
            self.conn.rollback()
            return False
    
    # 事务管理
    def execute_transaction(self, func):
        """
        执行事务的装饰器
        """
        def wrapper(*args, **kwargs):
            try:
                result = func(*args, **kwargs)
                self.conn.commit()
                return result
            except Exception as e:
                logger.error(f"事务执行失败: {str(e)}")
                self.conn.rollback()
                raise
        return wrapper
    
    # 数据完整性验证和修复相关方法
    def check_database_integrity(self) -> Dict[str, Any]:
        """
        检查数据库完整性
        
        Returns:
            包含完整性检查结果的字典
        """
        try:
            cursor = self.conn.cursor()
            
            # 执行PRAGMA integrity_check
            cursor.execute("PRAGMA integrity_check")
            result = cursor.fetchone()
            
            # 检查所有表是否存在
            required_tables = ['tasks', 'data_sources', 'source_health', 'source_stats', 
                             'incremental_timestamps', 'system_config', 'validation_records']
            
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            existing_tables = [row[0] for row in cursor.fetchall()]
            
            missing_tables = [table for table in required_tables if table not in existing_tables]
            
            # 检查外键约束
            referential_integrity = True
            integrity_issues = []
            
            # 检查data_sources和source_health的关联
            cursor.execute("SELECT source_id FROM source_health")
            health_source_ids = {row[0] for row in cursor.fetchall()}
            
            cursor.execute("SELECT source_id FROM data_sources")
            valid_source_ids = {row[0] for row in cursor.fetchall()}
            
            orphaned_health = health_source_ids - valid_source_ids
            if orphaned_health:
                referential_integrity = False
                integrity_issues.append(f"发现{len(orphaned_health)}个孤立的健康状态记录")
            
            return {
                'integrity_check': result[0] == 'ok' if result else False,
                'missing_tables': missing_tables,
                'referential_integrity': referential_integrity,
                'integrity_issues': integrity_issues,
                'valid': result and result[0] == 'ok' and not missing_tables and referential_integrity
            }
        except Exception as e:
            logger.error(f"数据库完整性检查失败: {str(e)}")
            return {'valid': False, 'error': str(e)}
    
    def repair_database_integrity(self) -> Dict[str, Any]:
        """
        修复数据库完整性问题
        
        Returns:
            修复结果
        """
        try:
            # 先检查完整性
            check_result = self.check_database_integrity()
            if check_result.get('valid', False):
                return {'success': True, 'message': '数据库完整性良好，无需修复'}
            
            # 开始修复
            repairs = []
            
            # 重建缺失的表
            if check_result.get('missing_tables'):
                logger.info(f"重建缺失的表: {check_result['missing_tables']}")
                self._create_tables()
                repairs.append(f"重建了{len(check_result['missing_tables'])}个缺失的表")
            
            # 清理孤立的记录
            cursor = self.conn.cursor()
            
            # 清理source_health中孤立的记录
            cursor.execute("""
                DELETE FROM source_health 
                WHERE source_id NOT IN (SELECT source_id FROM data_sources)
            """)
            deleted_health = cursor.rowcount
            if deleted_health > 0:
                repairs.append(f"删除了{deleted_health}个孤立的健康状态记录")
            
            # 清理source_stats中孤立的记录
            cursor.execute("""
                DELETE FROM source_stats 
                WHERE source_id NOT IN (SELECT source_id FROM data_sources)
            """)
            deleted_stats = cursor.rowcount
            if deleted_stats > 0:
                repairs.append(f"删除了{deleted_stats}个孤立的统计信息记录")
            
            self.conn.commit()
            
            # 再次检查
            final_check = self.check_database_integrity()
            
            return {
                'success': final_check.get('valid', False),
                'repairs': repairs,
                'final_integrity': final_check
            }
        except Exception as e:
            logger.error(f"修复数据库完整性失败: {str(e)}")
            self.conn.rollback()
            return {'success': False, 'error': str(e)}
    
    def backup_database(self, backup_path: str = None) -> bool:
        """
        备份数据库
        
        Args:
            backup_path: 备份文件路径，如果不指定则自动生成
            
        Returns:
            是否成功备份
        """
        try:
            if not backup_path:
                # 自动生成备份路径
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_path = f"{self.db_path}.{timestamp}.bak"
            
            # 确保备份目录存在
            backup_dir = os.path.dirname(backup_path)
            if backup_dir and not os.path.exists(backup_dir):
                os.makedirs(backup_dir, exist_ok=True)
            
            # 使用SQLite的backup API
            with sqlite3.connect(backup_path) as backup_conn:
                self.conn.backup(backup_conn)
            
            logger.info(f"数据库备份成功: {backup_path}")
            
            # 保存备份信息到系统配置
            self.save_system_config('last_backup', {
                'path': backup_path,
                'timestamp': datetime.now().isoformat()
            })
            
            return True
        except Exception as e:
            logger.error(f"数据库备份失败: {str(e)}")
            return False
    
    def restore_database(self, backup_path: str) -> bool:
        """
        从备份恢复数据库
        
        Args:
            backup_path: 备份文件路径
            
        Returns:
            是否成功恢复
        """
        try:
            if not os.path.exists(backup_path):
                logger.error(f"备份文件不存在: {backup_path}")
                return False
            
            # 关闭当前连接
            if self.conn:
                self.conn.close()
                self.conn = None
            
            # 创建临时目录用于恢复
            temp_path = f"{self.db_path}.restoring"
            
            # 复制备份文件到目标位置
            import shutil
            shutil.copy2(backup_path, temp_path)
            
            # 重命名文件
            if os.path.exists(self.db_path):
                # 先备份当前数据库
                current_backup = f"{self.db_path}.pre_restore.bak"
                shutil.copy2(self.db_path, current_backup)
                logger.info(f"恢复前备份: {current_backup}")
                
                # 删除原文件
                os.remove(self.db_path)
            
            # 重命名临时文件
            shutil.move(temp_path, self.db_path)
            
            # 重新连接
            self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
            
            logger.info(f"数据库恢复成功: {backup_path}")
            
            # 保存恢复记录
            self.save_system_config('last_restore', {
                'backup_path': backup_path,
                'timestamp': datetime.now().isoformat()
            })
            
            return True
        except Exception as e:
            logger.error(f"数据库恢复失败: {str(e)}")
            # 尝试重新连接原数据库
            try:
                if self.conn:
                    self.conn.close()
                self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
                self.conn.row_factory = sqlite3.Row
            except:
                pass
            return False
    
    # 连接恢复机制
    def _ensure_connection(self) -> bool:
        """
        确保数据库连接有效，如果无效则尝试重新连接
        
        Returns:
            连接是否有效
        """
        try:
            if not self.conn:
                logger.warning("数据库连接不存在，正在重新连接")
                self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
                self.conn.row_factory = sqlite3.Row
                return True
            
            # 测试连接
            cursor = self.conn.cursor()
            cursor.execute("SELECT 1")
            return True
        except Exception as e:
            logger.error(f"数据库连接测试失败: {str(e)}")
            try:
                # 尝试重新连接
                self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
                self.conn.row_factory = sqlite3.Row
                logger.info("数据库连接已重新建立")
                return True
            except Exception as re:
                logger.error(f"数据库重连失败: {str(re)}")
                return False
    
    # 增强的事务管理
    def execute_with_retry(self, func, max_retries: int = 3) -> Any:
        """
        带重试机制的函数执行
        
        Args:
            func: 要执行的函数
            max_retries: 最大重试次数
            
        Returns:
            函数执行结果
        """
        retries = 0
        last_error = None
        
        while retries <= max_retries:
            try:
                # 确保连接有效
                if not self._ensure_connection():
                    retries += 1
                    if retries > max_retries:
                        raise Exception("无法建立数据库连接")
                    logger.warning(f"连接无效，等待重试... (第{retries}次)")
                    import time
                    time.sleep(min(2 ** retries, 10))  # 指数退避
                    continue
                
                # 执行函数
                return func()
            except sqlite3.OperationalError as e:
                last_error = e
                retries += 1
                if retries > max_retries:
                    raise
                
                error_msg = str(e)
                # 处理特定的可恢复错误
                if any(keyword in error_msg.lower() for keyword in ['locked', 'database is locked', 'database busy']):
                    logger.warning(f"数据库锁定，等待重试... (第{retries}次)")
                    import time
                    time.sleep(min(2 ** retries, 10))  # 指数退避
                else:
                    # 其他操作错误直接抛出
                    raise
            except Exception as e:
                last_error = e
                raise
        
        if last_error:
            raise last_error
    
    # 清理方法
    def cleanup_old_tasks(self, days: int = 7):
        """
        清理旧任务记录
        """
        def _cleanup():
            cursor = self.conn.cursor()
            cursor.execute(
                "DELETE FROM tasks WHERE created_at < datetime('now', '-' || ? || ' days')",
                (days,)
            )
            self.conn.commit()
            logger.info(f"已清理 {days} 天前的任务记录")
            return True
        
        try:
            return self.execute_with_retry(_cleanup)
        except Exception as e:
            logger.error(f"清理旧任务记录失败: {str(e)}")
            return False
    
    def cleanup_validation_records(self, days: int = 30):
        """
        清理旧的验证记录
        """
        def _cleanup():
            cursor = self.conn.cursor()
            cursor.execute(
                "DELETE FROM validation_records WHERE timestamp < datetime('now', '-' || ? || ' days')",
                (days,)
            )
            self.conn.commit()
            logger.info(f"已清理 {days} 天前的验证记录")
            return True
        
        try:
            return self.execute_with_retry(_cleanup)
        except Exception as e:
            logger.error(f"清理验证记录失败: {str(e)}")
            return False
    
    def validate_incremental_timestamps(self) -> Dict[str, Any]:
        """
        验证增量采集时间戳的有效性
        
        Returns:
            验证结果
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT symbol, timeframe, last_timestamp FROM incremental_timestamps")
            timestamps = cursor.fetchall()
            
            invalid_timestamps = []
            for row in timestamps:
                try:
                    # 尝试解析时间戳
                    timestamp_str = row['last_timestamp']
                    if isinstance(timestamp_str, str):
                        datetime.fromisoformat(timestamp_str)
                    # 检查时间戳是否合理（不应该是未来时间或太旧的时间）
                    now = datetime.now()
                    if isinstance(timestamp_str, datetime):
                        ts = timestamp_str
                    else:
                        ts = datetime.fromisoformat(timestamp_str)
                    
                    # 检查是否是未来时间
                    if ts > now:
                        invalid_timestamps.append({
                            'symbol': row['symbol'],
                            'timeframe': row['timeframe'],
                            'issue': '未来时间戳',
                            'timestamp': timestamp_str
                        })
                    # 检查是否是太旧的时间（早于10年前）
                    elif (now - ts).days > 3650:
                        invalid_timestamps.append({
                            'symbol': row['symbol'],
                            'timeframe': row['timeframe'],
                            'issue': '时间戳太旧',
                            'timestamp': timestamp_str
                        })
                except Exception as e:
                    invalid_timestamps.append({
                        'symbol': row['symbol'],
                        'timeframe': row['timeframe'],
                        'issue': f'无效的时间戳格式: {str(e)}',
                        'timestamp': row['last_timestamp']
                    })
            
            return {
                'valid': len(invalid_timestamps) == 0,
                'invalid_count': len(invalid_timestamps),
                'invalid_timestamps': invalid_timestamps
            }
        except Exception as e:
            logger.error(f"验证增量时间戳失败: {str(e)}")
            return {'valid': False, 'error': str(e)}
    
    # 关闭连接
    def close(self):
        """
        关闭数据库连接
        """
        if self.conn:
            self.conn.close()
            logger.info("数据库连接已关闭")


# 全局存储管理器实例
_storage_manager_instance = None


def get_storage_manager(db_path: str = None) -> StorageManager:
    """
    获取全局存储管理器实例
    
    Args:
        db_path: 数据库文件路径
        
    Returns:
        存储管理器实例
    """
    global _storage_manager_instance
    
    if _storage_manager_instance is None:
        _storage_manager_instance = StorageManager(db_path)
    
    return _storage_manager_instance


def initialize_storage(db_path: str = None) -> StorageManager:
    """
    初始化全局存储管理器
    
    Args:
        db_path: 数据库文件路径
        
    Returns:
        存储管理器实例
    """
    global _storage_manager_instance
    _storage_manager_instance = StorageManager(db_path)
    return _storage_manager_instance