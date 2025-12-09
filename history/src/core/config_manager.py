import os
import json
import yaml
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class ConfigManager:
    """
    配置管理器 - 负责加载、验证和提供系统配置
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """
        初始化配置管理器
        
        Args:
            config_path: 配置文件路径，如果不提供则使用默认路径
        """
        self.config_path = config_path or self._get_default_config_path()
        self.config = self._load_config()
        self._validate_config()
    
    def _get_default_config_path(self) -> str:
        """
        获取默认配置文件路径
        """
        # 首先尝试从当前目录查找
        current_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        
        # 尝试不同的配置文件格式
        for ext in ['.json', '.yaml', '.yml']:
            config_path = os.path.join(current_dir, f'config{ext}')
            if os.path.exists(config_path):
                return config_path
        
        # 如果没有找到配置文件，返回默认路径
        return os.path.join(current_dir, 'config.py')
    
    def _load_config(self) -> Dict[str, Any]:
        """
        加载配置文件
        """
        logger.info(f"正在加载配置文件: {self.config_path}")
        
        config = {}
        
        try:
            # 根据文件扩展名选择不同的加载方法
            file_ext = os.path.splitext(self.config_path)[1].lower()
            
            if file_ext in ['.json']:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
            
            elif file_ext in ['.yaml', '.yml']:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
            
            elif file_ext in ['.py']:
                # 对于Python文件，使用导入的方式
                import importlib.util
                spec = importlib.util.spec_from_file_location("config_module", self.config_path)
                if spec and spec.loader:
                    config_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(config_module)
                    
                    # 提取所有大写变量作为配置
                    config = {k: v for k, v in config_module.__dict__.items() if k.isupper()}
            
            else:
                logger.warning(f"不支持的配置文件格式: {file_ext}")
                # 使用默认配置
                config = self._get_default_config()
                
        except FileNotFoundError:
            logger.warning(f"配置文件不存在: {self.config_path}，使用默认配置")
            config = self._get_default_config()
        except Exception as e:
            logger.error(f"加载配置文件失败: {str(e)}，使用默认配置")
            config = self._get_default_config()
        
        # 合并默认配置和用户配置
        default_config = self._get_default_config()
        merged_config = self._merge_configs(default_config, config)
        
        logger.info("配置加载完成")
        return merged_config
    
    def _get_default_config(self) -> Dict[str, Any]:
        """
        获取默认配置
        """
        # 基础配置
        default_config = {
            "BASE_CONFIG": {
                "project_name": "freqtrade-history-service",
                "version": "1.0.0",
                "log_level": "INFO",
                "log_file": "history_service.log",
                "data_dir": os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data"),
                "backup_dir": os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "backups"),
                "enable_metrics": True,
                "metrics_port": 9090,
                "health_check_interval": 300,  # 秒
            },
            
            # 数据库配置
            "DATABASE": {
                "type": "sqlite",  # sqlite, mysql, postgresql
                "connection_string": "sqlite:///history.db",
                "max_connections": 10,
                "pool_timeout": 30,
                "enable_cache": True,
                "cache_ttl": 3600,  # 秒
            },
            
            # API配置
            "API": {
                "host": "0.0.0.0",
                "port": 8000,
                "debug": False,
                "auth_required": False,
                "api_key": "",
                "rate_limit": {
                    "enabled": True,
                    "requests_per_minute": 100,
                    "burst_limit": 20
                },
                "cors": {
                    "enabled": True,
                    "origins": ["*"]
                }
            },
            
            # 数据采集配置
            "DATA_COLLECTION": {
                "max_workers": 10,
                "request_timeout": 30,  # 秒
                "retry_attempts": 3,
                "retry_delay": 5,  # 秒
                "backoff_factor": 2.0,
                "max_batch_size": 100,
                "min_data_points": 10,
                "max_data_points": 10000,
                "throttle_factor": 0.1,  # 秒，请求间隔
            },
            
            # 数据源配置
            "DATA_SOURCES": {
                "primary": "exchange",  # exchange, aggregator, web
                "failover": ["aggregator", "web"],
                "timeout": 30,  # 秒
                "connection_timeout": 10,  # 秒
                "read_timeout": 30,  # 秒
                "keepalive": True,
                "keepalive_interval": 60,  # 秒
            },
            
            # 交易所配置
            "EXCHANGES": {
                "primary": {
                    "name": "binance",
                    "api_key": "",
                    "api_secret": "",
                    "enable_rate_limit": True,
                    "rateLimit": 1200,
                    "options": {
                        "defaultType": "spot"
                    }
                },
                "backup": [
                    {
                        "name": "coinbasepro",
                        "api_key": "",
                        "api_secret": "",
                        "enable_rate_limit": True
                    },
                    {
                        "name": "kraken",
                        "api_key": "",
                        "api_secret": "",
                        "enable_rate_limit": True
                    }
                ]
            },
            
            # 聚合平台配置
            "AGGREGATORS": {
                "coingecko": {
                    "api_key": "",
                    "base_url": "https://api.coingecko.com/api/v3",
                    "rate_limit": 50,  # 请求/分钟
                },
                "cryptocompare": {
                    "api_key": "",
                    "base_url": "https://min-api.cryptocompare.com/data",
                    "rate_limit": 300,  # 请求/分钟
                },
                "binance_aggregator": {
                    "api_key": "",
                    "base_url": "https://fapi.binance.com",
                    "rate_limit": 1200,  # 请求/分钟
                }
            },
            
            # 网页抓取配置
            "WEB_SCRAPERS": {
                "timeout": 60,
                "headers": {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
                },
                "use_selenium": False,
                "selenium_timeout": 120,
                "retry_wait_time": 10,
                "max_page_load_time": 60,
            },
            
            # 数据验证配置
            "VALIDATOR": {
                "enabled": True,
                "missing_threshold": 0.05,  # 5% 允许的缺失值比例
                "duplicate_threshold": 0.01,  # 1% 允许的重复值比例
                "outlier_threshold": 3.0,  # 标准差倍数
                "volume_threshold": 0.0,  # 交易量最小阈值
                "price_jump_threshold": 0.1,  # 10% 价格跳跃阈值
                "time_gap_threshold": 3600,  # 秒
                "enabled_validators": {
                    "basic": True,
                    "completeness": True,
                    "consistency": True,
                    "authenticity": True,
                    "statistical": True
                },
                "auto_fix": True,  # 自动修复非严重问题
            },
            
            # 数据存储配置
            "STORAGE": {
                "format": "json",  # json, csv, parquet
                "compression": False,
                "compression_format": "gzip",
                "rotation": {
                    "enabled": True,
                    "max_size": 100,  # MB
                    "max_age": 30,  # 天
                    "max_backups": 10
                },
                "write_batch_size": 1000,
                "flush_interval": 60,  # 秒
            },
            
            # 缓存配置
            "CACHE": {
                "enabled": True,
                "type": "memory",  # memory, redis
                "ttl": 3600,  # 秒
                "max_size": 10000,  # 最大缓存条目数
                "redis": {
                    "host": "localhost",
                    "port": 6379,
                    "db": 0,
                    "password": ""
                }
            },
            
            # 监控配置
            "MONITORING": {
                "enabled": True,
                "log_level": "INFO",
                "metrics": {
                    "requests": True,
                    "response_time": True,
                    "error_rate": True,
                    "memory_usage": True,
                    "cpu_usage": True,
                },
                "alerts": {
                    "enabled": False,
                    "channels": [],  # email, slack, webhook
                    "thresholds": {
                        "error_rate": 0.05,  # 5%
                        "response_time": 5.0,  # 秒
                    }
                }
            }
        }
        
        return default_config
    
    def _merge_configs(self, default: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
        """
        递归合并配置字典
        
        Args:
            default: 默认配置
            user: 用户配置
            
        Returns:
            合并后的配置
        """
        merged = default.copy()
        
        for key, value in user.items():
            if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
                # 递归合并嵌套字典
                merged[key] = self._merge_configs(merged[key], value)
            else:
                # 直接覆盖
                merged[key] = value
        
        return merged
    
    def _validate_config(self):
        """
        验证配置的有效性
        """
        logger.info("验证配置...")
        
        # 确保必要的配置部分存在
        required_sections = ["BASE_CONFIG", "API", "DATA_COLLECTION", "DATA_SOURCES"]
        
        for section in required_sections:
            if section not in self.config:
                logger.warning(f"配置缺少必要部分: {section}，使用默认值")
                default_config = self._get_default_config()
                if section in default_config:
                    self.config[section] = default_config[section]
        
        # 验证API配置
        if "API" in self.config:
            api_config = self.config["API"]
            # 确保主机和端口有效
            api_config["host"] = api_config.get("host", "0.0.0.0")
            api_config["port"] = int(api_config.get("port", 8000))
            
            # 确保端口在有效范围内
            if not (1 <= api_config["port"] <= 65535):
                logger.warning(f"无效的API端口: {api_config['port']}，使用默认端口8000")
                api_config["port"] = 8000
        
        # 验证数据目录存在
        if "BASE_CONFIG" in self.config and "data_dir" in self.config["BASE_CONFIG"]:
            data_dir = self.config["BASE_CONFIG"]["data_dir"]
            try:
                os.makedirs(data_dir, exist_ok=True)
                logger.info(f"数据目录已准备: {data_dir}")
            except Exception as e:
                logger.error(f"创建数据目录失败: {str(e)}")
        
        # 验证工作线程数
        if "DATA_COLLECTION" in self.config:
            data_collection = self.config["DATA_COLLECTION"]
            max_workers = data_collection.get("max_workers", 10)
            # 限制最大工作线程数在合理范围内
            data_collection["max_workers"] = min(max_workers, 50)
        
        logger.info("配置验证完成")
    
    def get_config(self) -> Dict[str, Any]:
        """
        获取完整配置
        
        Returns:
            配置字典
        """
        return self.config
    
    def get_section(self, section: str) -> Dict[str, Any]:
        """
        获取特定配置部分
        
        Args:
            section: 配置部分名称
            
        Returns:
            配置部分字典，如果不存在则返回空字典
        """
        return self.config.get(section, {})
    
    def get(self, key_path: str, default: Any = None) -> Any:
        """
        获取特定配置项，支持点号分隔的路径
        
        Args:
            key_path: 配置项路径，如 "API.port"
            default: 默认值
            
        Returns:
            配置值或默认值
        """
        keys = key_path.split('.')
        value = self.config
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        
        return value
    
    def update(self, updates: Dict[str, Any]):
        """
        更新配置
        
        Args:
            updates: 要更新的配置项
        """
        self.config = self._merge_configs(self.config, updates)
        self._validate_config()
        logger.info("配置已更新")
    
    def save(self, path: Optional[str] = None):
        """
        保存配置到文件
        
        Args:
            path: 保存路径，如果不提供则覆盖当前配置文件
        """
        save_path = path or self.config_path
        
        try:
            # 根据文件扩展名选择保存格式
            file_ext = os.path.splitext(save_path)[1].lower()
            
            if file_ext in ['.json']:
                with open(save_path, 'w', encoding='utf-8') as f:
                    json.dump(self.config, f, indent=2, ensure_ascii=False)
            
            elif file_ext in ['.yaml', '.yml']:
                with open(save_path, 'w', encoding='utf-8') as f:
                    yaml.dump(self.config, f, default_flow_style=False, allow_unicode=True)
            
            else:
                # 默认保存为JSON
                json_path = os.path.splitext(save_path)[0] + '.json'
                with open(json_path, 'w', encoding='utf-8') as f:
                    json.dump(self.config, f, indent=2, ensure_ascii=False)
                save_path = json_path
            
            logger.info(f"配置已保存到: {save_path}")
            return True
            
        except Exception as e:
            logger.error(f"保存配置失败: {str(e)}")
            return False
    
    def reload(self):
        """
        重新加载配置
        """
        logger.info("重新加载配置...")
        self.config = self._load_config()
        self._validate_config()
        logger.info("配置已重新加载")


# 全局配置管理器实例
_config_manager_instance = None


def get_config_manager() -> ConfigManager:
    """
    获取全局配置管理器实例
    
    Returns:
        配置管理器实例
    """
    global _config_manager_instance
    
    if _config_manager_instance is None:
        _config_manager_instance = ConfigManager()
    
    return _config_manager_instance


def get_config() -> Dict[str, Any]:
    """
    便捷函数：获取配置
    
    Returns:
        配置字典
    """
    return get_config_manager().get_config()


def get_setting(key_path: str, default: Any = None) -> Any:
    """
    便捷函数：获取特定配置项
    
    Args:
        key_path: 配置项路径
        default: 默认值
        
    Returns:
        配置值
    """
    return get_config_manager().get(key_path, default)