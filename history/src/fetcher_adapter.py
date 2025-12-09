"""
History 价格获取器适配器
直接复用 integrated_server 的 data_fetcher（已含 Jinse→CMC→漂移优先级）
"""

import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

# 由 integrated_server 注入
data_fetcher = None

def set_shared_fetcher(fetcher):
    """供 integrated_server 启动时注入"""
    global data_fetcher
    data_fetcher = fetcher
    logger.info("History 模块已复用 integrated_server 的 data_fetcher（Jinse→CMC→漂移）")

def get_comprehensive_price_fetcher(config: Optional[Dict] = None):
    """
    保持与原接口一致，但返回共享实例
    如果 data_fetcher 为 None，会抛异常，确保必须先注入
    """
    if data_fetcher is None:
        raise RuntimeError("必须先调用 set_shared_fetcher() 注入 data_fetcher")
    return data_fetcher