#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
异常处理模块
定义数据获取过程中可能出现的各种异常
"""

class DataSourceError(Exception):
    """数据源相关的基础异常类"""
    pass

class DataFetchError(DataSourceError):
    """
    数据获取异常
    当从数据源获取数据失败时抛出
    """
    
    def __init__(self, message: str, source: str = None, symbol: str = None, status_code: int = None):
        """
        初始化数据获取异常
        
        Args:
            message: 异常消息
            source: 数据源名称
            symbol: 交易对符号
            status_code: HTTP状态码（如果适用）
        """
        self.source = source
        self.symbol = symbol
        self.status_code = status_code
        
        # 构建更详细的错误消息
        detailed_message = message
        if source:
            detailed_message = f"[{source}] {message}"
        if symbol:
            detailed_message = f"{detailed_message} (交易对: {symbol})"
        if status_code:
            detailed_message = f"{detailed_message} (状态码: {status_code})"
        
        super().__init__(detailed_message)

class SourceValidationError(DataSourceError):
    """
    数据源验证异常
    当数据源验证失败时抛出
    """
    
    def __init__(self, message: str, source: str = None, validation_type: str = None):
        """
        初始化数据源验证异常
        
        Args:
            message: 异常消息
            source: 数据源名称
            validation_type: 验证类型（如 'rate_limit', 'authentication', 'data_format'）
        """
        self.source = source
        self.validation_type = validation_type
        
        detailed_message = message
        if source:
            detailed_message = f"[{source}] {message}"
        if validation_type:
            detailed_message = f"{detailed_message} (验证类型: {validation_type})"
        
        super().__init__(detailed_message)

class FailoverError(DataSourceError):
    """故障转移失败异常"""
    
    def __init__(self, message: str, primary_source: str = None, fallback_source: str = None, source_errors: dict = None):
        """
        初始化故障转移异常
        
        Args:
            message: 异常消息
            primary_source: 主数据源名称
            fallback_source: 备用数据源名称
            source_errors: 各数据源的错误信息字典
        """
        self.primary_source = primary_source
        self.fallback_source = fallback_source
        self.source_errors = source_errors or {}
        
        detailed_message = message
        if primary_source and fallback_source:
            detailed_message = f"从 {primary_source} 到 {fallback_source} 的故障转移失败: {message}"
        
        super().__init__(detailed_message)

class RateLimitError(DataFetchError):
    """
    速率限制异常
    当超过API速率限制时抛出
    """
    
    def __init__(self, message: str, source: str = None, retry_after: int = None):
        """
        初始化速率限制异常
        
        Args:
            message: 异常消息
            source: 数据源名称
            retry_after: 建议的重试等待时间（秒）
        """
        super().__init__(message, source=source, status_code=429)
        self.retry_after = retry_after

class AuthenticationError(DataFetchError):
    """
    认证异常
    当API认证失败时抛出
    """
    
    def __init__(self, message: str, source: str = None):
        """
        初始化认证异常
        
        Args:
            message: 异常消息
            source: 数据源名称
        """
        super().__init__(message, source=source, status_code=401)

class DataValidationError(Exception):
    """
    数据验证异常
    当获取的数据无效或异常时抛出
    """
    
    def __init__(self, message: str, symbol: str = None, price: float = None, reason: str = None):
        """
        初始化数据验证异常
        
        Args:
            message: 异常消息
            symbol: 交易对符号
            price: 价格数据
            reason: 验证失败原因
        """
        self.symbol = symbol
        self.price = price
        self.reason = reason
        
        detailed_message = message
        if symbol:
            detailed_message = f"[{symbol}] {message}"
        if price is not None:
            detailed_message = f"{detailed_message} (价格: {price})"
        if reason:
            detailed_message = f"{detailed_message} (原因: {reason})"
        
        super().__init__(detailed_message)

class AllSourcesFailedError(Exception):
    """
    所有数据源失败异常
    当所有数据源都无法提供有效数据时抛出
    """
    
    def __init__(self, message: str, symbol: str = None, source_errors: dict = None):
        """
        初始化所有数据源失败异常
        
        Args:
            message: 异常消息
            symbol: 交易对符号
            source_errors: 各数据源的错误信息字典
        """
        self.symbol = symbol
        self.source_errors = source_errors or {}
        
        detailed_message = message
        if symbol:
            detailed_message = f"[{symbol}] {message}"
        
        # 添加各数据源的错误信息
        if self.source_errors:
            detailed_message += "\n数据源错误详情:"
            for source, error in self.source_errors.items():
                detailed_message += f"\n  - {source}: {error}"
        
        super().__init__(detailed_message)

class TimeoutError(DataFetchError):
    """
    超时异常
    当API请求超时时抛出
    """
    
    def __init__(self, message: str, source: str = None, timeout: float = None):
        """
        初始化超时异常
        
        Args:
            message: 异常消息
            source: 数据源名称
            timeout: 超时时间（秒）
        """
        super().__init__(message, source=source)
        self.timeout = timeout

class UnexpectedResponseError(DataFetchError):
    """
    意外响应异常
    当API返回意外格式或内容时抛出
    """
    
    def __init__(self, message: str, source: str = None, response_content: str = None):
        """
        初始化意外响应异常
        
        Args:
            message: 异常消息
            source: 数据源名称
            response_content: 原始响应内容（可选，避免记录敏感信息）
        """
        super().__init__(message, source=source)
        self.response_content = response_content

class ConfigError(Exception):
    """
    配置错误异常
    当配置无效或不完整时抛出
    """
    
    def __init__(self, message: str, config_key: str = None):
        """
        初始化配置错误异常
        
        Args:
            message: 异常消息
            config_key: 相关的配置键
        """
        self.config_key = config_key
        
        detailed_message = message
        if config_key:
            detailed_message = f"配置项 '{config_key}': {message}"
        
        super().__init__(detailed_message)

class CacheError(Exception):
    """
    缓存错误异常
    当缓存操作失败时抛出
    """
    
    def __init__(self, message: str, operation: str = None, key: str = None):
        """
        初始化缓存错误异常
        
        Args:
            message: 异常消息
            operation: 缓存操作类型（如 'get', 'set', 'delete'）
            key: 缓存键
        """
        self.operation = operation
        self.key = key
        
        detailed_message = message
        if operation:
            detailed_message = f"[{operation}] {message}"
        if key:
            detailed_message = f"{detailed_message} (键: {key})"
        
        super().__init__(detailed_message)