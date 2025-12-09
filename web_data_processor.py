"""
Web数据处理器
负责处理和格式化Web界面所需的数据
"""

import time
from typing import Dict, List, Any


def process_account_data(trading_engine) -> Dict[str, Any]:
    """处理账户数据"""
    account_summary = trading_engine.get_account_summary()
    
    return {
        'account_balance': account_summary.get('account_balance', 0),
        'available_balance': account_summary.get('available_balance', 0),
        'margin_used': account_summary.get('margin_used', 0),
        'total_pnl': account_summary.get('total_pnl', 0),
        'unrealized_pnl': account_summary.get('total_unrealized_pnl', 0),
        'is_trading_running': trading_engine.is_running,
        'strategy_mode': trading_engine.strategy_mode,
        'max_leverage': trading_engine.leverage_limits.get(trading_engine.strategy_mode, 5),
        'open_positions': len(trading_engine.positions)
    }


def process_positions_data(trading_engine) -> List[Dict[str, Any]]:
    """处理仓位数据"""
    positions = []
    for symbol, position in trading_engine.positions.items():
        # 添加安全检查，处理position可能是字典的情况
        if hasattr(position, 'side'):
            # position是对象
            positions.append({
                'symbol': symbol,
                'side': position.side,
                'size': position.size,
                'entry_price': position.entry_price,
                'current_price': position.current_price,
                'leverage': position.leverage,
                'unrealized_pnl': position.unrealized_pnl,
                'margin_used': getattr(position, 'margin_used', 0),
            })
        else:
            # position是字典
            positions.append({
                'symbol': symbol,
                'side': position.get('side', 'long'),
                'size': position.get('size', 0),
                'entry_price': position.get('entry_price', 0),
                'current_price': position.get('current_price', 0),
                'leverage': position.get('leverage', 1),
                'unrealized_pnl': position.get('unrealized_pnl', 0),
                'margin_used': position.get('margin_used', 0),
            })
    return positions


def process_trading_history_data(trading_engine) -> List[Dict[str, Any]]:
    """处理交易历史数据"""
    trading_history = []
    for trade in trading_engine.trading_history[-20:] if trading_engine.trading_history else []:
        trading_history.append({
            'timestamp': trade.get('timestamp', time.time()) if isinstance(trade, dict) else time.time(),
            'action': trade.get('action', 'open') if isinstance(trade, dict) else 'open',
            'symbol': trade.get('symbol', 'N/A') if isinstance(trade, dict) else 'N/A',
            'side': trade.get('side', 'long') if isinstance(trade, dict) else 'long',
            'size': trade.get('size', 0) if isinstance(trade, dict) else 0,
            'price': trade.get('price', 0) if isinstance(trade, dict) else 0,
            'fee': trade.get('fee', 0) if isinstance(trade, dict) else 0
        })
    return trading_history


def process_market_data(market_data_list: List[tuple]) -> List[tuple]:
    """处理市场数据 - 显示全部"""
    return market_data_list  # 返回所有市场数据，不限制数量


def process_strategy_data(data_service) -> tuple:
    """处理策略数据"""
    strategies = data_service.get_strategy_list()
    active_strategy = None
    for s in strategies:
        if s.get('is_active', False):
            active_strategy = s
            break
    return strategies, active_strategy


def process_market_stats_data(data_service) -> Dict[str, Any]:
    """处理市场统计数据"""
    market_stats = data_service.get_market_stats()
    return {
        'active_pairs': market_stats.get('active_pairs', 0),
        'data_sources': market_stats.get('data_sources', 0)
    }


def prepare_dashboard_data(data_service, trading_engine) -> Dict[str, Any]:
    """准备仪表板所有数据"""
    # 获取市场统计数据
    market_stats = process_market_stats_data(data_service)
    
    # 获取账户数据
    account_data = process_account_data(trading_engine)
    
    # 获取仓位数据
    positions = process_positions_data(trading_engine)
    
    # 获取交易历史数据
    trading_history = process_trading_history_data(trading_engine)
    
    # 获取市场数据
    current_data = data_service.get_all_market_data()
    market_data_list = process_market_data(list(current_data.items()))
    
    # 获取策略数据
    strategies, active_strategy = process_strategy_data(data_service)
    
    # 合并所有数据
    dashboard_data = {
        'stats': {
            'active_pairs': market_stats.get('active_pairs', 0),
            'data_sources': market_stats.get('data_sources', 0),
            'open_positions': len(positions),
            'total_pnl': account_data.get('total_pnl', 0),
            'account_balance': account_data.get('account_balance', 0),
            'available_balance': account_data.get('available_balance', 0),
            'margin_used': account_data.get('margin_used', 0),  # 艹！总算加上这个该死的字段了！
            'unrealized_pnl': account_data.get('unrealized_pnl', 0),
            'is_trading_running': account_data.get('is_trading_running', False),
            'strategy_mode': account_data.get('strategy_mode', 'moderate'),
            'max_leverage': account_data.get('max_leverage', 5)
        },
        'positions': positions,
        # 艹！停止传递trading_history数据，避免服务器端渲染和客户端加载冲突！
        # 'trading_history': trading_history,
        'strategies': strategies,
        'active_strategy': active_strategy,
        'market_data_list': market_data_list,
        'now': time.strftime('%Y-%m-%d %H:%M:%S')
    }
    
    return dashboard_data