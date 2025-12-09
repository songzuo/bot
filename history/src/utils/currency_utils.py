#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import re
from typing import Dict, Optional


def normalize_symbol(symbol: str) -> str:
    """
    规范化币种符号，确保格式一致
    
    Args:
        symbol: 原始币种符号
        
    Returns:
        规范化后的币种符号
    """
    if not symbol:
        raise ValueError("币种符号不能为空")
    
    # 转换为大写
    symbol = symbol.upper()
    
    # 移除空格
    symbol = symbol.strip()
    
    # 处理不同分隔符的情况
    if '_' in symbol:
        symbol = symbol.replace('_', '/')
    elif '-' in symbol:
        symbol = symbol.replace('-', '/')
    
    # 确保格式为 BASE/QUOTE
    if '/' not in symbol:
        # 尝试智能解析
        # 常见的计价货币长度
        quote_currencies = ['USDT', 'USD', 'BTC', 'ETH', 'BNB', 'USDC', 'BUSD', 'DAI']
        
        # 优先匹配长的计价货币符号
        quote_currencies.sort(key=len, reverse=True)
        
        for quote in quote_currencies:
            if symbol.endswith(quote) and len(symbol) > len(quote):
                base = symbol[:-len(quote)]
                return f"{base}/{quote}"
    
    # 如果无法解析，返回原始符号（可能需要进一步处理）
    return symbol


def get_symbol_mapping(exchange: str, symbol: str) -> str:
    """
    获取特定交易所的币种符号映射
    
    Args:
        exchange: 交易所名称
        symbol: 标准币种符号
        
    Returns:
        交易所特定的币种符号
    """
    # 定义各交易所的币种符号映射规则
    mappings = {
        'binance': {
            'BTC/USD': 'BTCUSDT',  # Binance默认使用USDT而不是USD
            'ETH/USD': 'ETHUSDT',
        },
        'coinbase': {
            'BTC/USDT': 'BTC-USD',  # Coinbase使用连字符而不是斜杠，且优先使用USD
            'ETH/USDT': 'ETH-USD',
        },
        'huobi': {
            'BTC/USDT': 'btcusdt',  # Huobi使用小写
            'ETH/USDT': 'ethusdt',
        },
        'okx': {
            'BTC/USDT': 'BTC-USDT',  # OKX使用连字符
            'ETH/USDT': 'ETH-USDT',
        },
        'kraken': {
            'BTC/USDT': 'XXBTZUSD',  # Kraken使用特殊格式
            'ETH/USDT': 'XETHZUSD',
        }
    }
    
    # 获取该交易所的映射表
    exchange_mappings = mappings.get(exchange.lower(), {})
    
    # 先尝试直接映射
    mapped = exchange_mappings.get(symbol)
    if mapped:
        return mapped
    
    # 如果没有直接映射，则根据交易所的一般规则进行转换
    return _convert_symbol_by_exchange_rules(exchange, symbol)


def _convert_symbol_by_exchange_rules(exchange: str, symbol: str) -> str:
    """
    根据交易所的一般规则转换币种符号
    
    Args:
        exchange: 交易所名称
        symbol: 标准币种符号
        
    Returns:
        转换后的币种符号
    """
    exchange = exchange.lower()
    
    # 如果符号中没有分隔符，直接返回
    if '/' not in symbol:
        return symbol
    
    base, quote = symbol.split('/')
    
    # 交易所特定的转换规则
    if exchange == 'binance':
        # Binance 使用无分隔符的大写格式
        return f"{base}{quote}"
    elif exchange == 'coinbase':
        # Coinbase 使用连字符分隔，且可能优先使用USD
        if quote == 'USDT':
            quote = 'USD'  # Coinbase优先使用USD
        return f"{base}-{quote}"
    elif exchange == 'huobi':
        # Huobi 使用小写且无分隔符
        return f"{base.lower()}{quote.lower()}"
    elif exchange == 'okx':
        # OKX 使用连字符分隔
        return f"{base}-{quote}"
    elif exchange == 'kraken':
        # Kraken 使用特殊格式，这里简化处理
        kraken_codes = {
            'BTC': 'XXBT',
            'ETH': 'XETH',
            'USD': 'ZUSD',
            'EUR': 'ZEUR',
            'USDT': 'USDT'
        }
        
        # 转换基础货币和计价货币
        kraken_base = kraken_codes.get(base, base)
        kraken_quote = kraken_codes.get(quote, quote)
        
        return f"{kraken_base}{kraken_quote}"
    else:
        # 默认使用标准格式
        return symbol


def parse_symbol(symbol: str) -> tuple:
    """
    解析币种符号，分离基础货币和计价货币
    
    Args:
        symbol: 币种符号
        
    Returns:
        (base, quote) 元组
    """
    # 先规范化符号
    normalized = normalize_symbol(symbol)
    
    if '/' in normalized:
        base, quote = normalized.split('/')
        return (base, quote)
    elif '-' in normalized:
        base, quote = normalized.split('-')
        return (base, quote)
    elif '_' in normalized:
        base, quote = normalized.split('_')
        return (base, quote)
    else:
        # 无法解析，返回整个符号作为基础货币，空字符串作为计价货币
        return (normalized, '')


def is_valid_symbol(symbol: str) -> bool:
    """
    检查币种符号是否有效
    
    Args:
        symbol: 币种符号
        
    Returns:
        是否有效
    """
    if not symbol or not isinstance(symbol, str):
        return False
    
    # 规范化符号
    normalized = normalize_symbol(symbol)
    
    # 检查符号格式
    # 有效的符号应该包含基础货币和计价货币，且不包含特殊字符
    valid_pattern = r'^[A-Z0-9]+(/|-|_)?[A-Z0-9]+$'
    return bool(re.match(valid_pattern, normalized))


def standardize_quote_currency(quote: str) -> str:
    """
    标准化计价货币
    
    Args:
        quote: 计价货币
        
    Returns:
        标准化后的计价货币
    """
    quote = quote.upper()
    
    # 处理一些特殊情况
    equivalents = {
        'USDT': 'USDT',
        'USD': 'USD',
        'USDC': 'USDC',
        'DAI': 'DAI',
        'BUSD': 'BUSD',
        'BTC': 'BTC',
        'ETH': 'ETH',
        'BNB': 'BNB'
    }
    
    return equivalents.get(quote, quote)


def get_standard_pair(base: str, quote: str) -> str:
    """
    获取标准格式的交易对
    
    Args:
        base: 基础货币
        quote: 计价货币
        
    Returns:
        标准交易对符号
    """
    base = base.upper()
    quote = standardize_quote_currency(quote)
    
    return f"{base}/{quote}"


def is_stablecoin(currency: str) -> bool:
    """
    判断是否为稳定币
    
    Args:
        currency: 货币符号
        
    Returns:
        是否为稳定币
    """
    currency = currency.upper()
    
    # 常见稳定币列表
    stablecoins = {
        'USDT', 'USD', 'USDC', 'BUSD', 'DAI', 'UST', 'TUSD', 'USDP',
        'GUSD', 'PAX', 'EURT', 'EURC', 'XAUT', 'WBTC'
    }
    
    return currency in stablecoins


def get_currency_precision(currency: str) -> int:
    """
    获取货币的精度（小数位数）
    
    Args:
        currency: 货币符号
        
    Returns:
        推荐的小数位数
    """
    currency = currency.upper()
    
    # 为不同货币设置不同的精度
    precision_map = {
        # 主流币种
        'BTC': 2,
        'ETH': 2,
        'BNB': 2,
        # 稳定币
        'USDT': 2,
        'USD': 2,
        'USDC': 2,
        'BUSD': 2,
        'DAI': 2,
        # 其他常见币种
        'SOL': 2,
        'ADA': 4,
        'XRP': 4,
        'DOT': 3,
        'DOGE': 5,
        'LINK': 2,
        'AVAX': 2,
        'MATIC': 3
    }
    
    # 如果找不到特定币种的精度，根据是否为稳定币设置默认值
    if currency in precision_map:
        return precision_map[currency]
    elif is_stablecoin(currency):
        return 2  # 稳定币默认保留2位小数
    else:
        return 3  # 其他币种默认保留3位小数