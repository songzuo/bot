# -*- coding: utf-8 -*-
import sys
import os
# 设置默认编码为utf-8
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'history'))

from flask import Flask, render_template, jsonify, request
import sqlite3
import threading
import time
import logging
import os
from typing import List, Optional

from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine
from history.main import HistoryService
from unified_data_fetcher import get_unified_data_fetcher, initialize_unified_data_fetcher
from monitoring_service import get_degradation_monitor, get_config_manager
from state_sync_service import get_state_synchronizer

# Initialize logger
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

data_service = None
trading_engine = None
history_service = None
system_initialized = False

try:
    os.environ.setdefault('EXTERNAL_API_KEYS_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'external_keys'))
except Exception:
    pass

def prepare_dashboard_data(data_service, trading_engine):
    """准备仪表板数据 - 确保数据完整性"""
    logger.info("开始准备仪表板数据...")
    try:
        margin_used_mem = round(sum(getattr(p, 'margin_used', 0.0) for p in trading_engine.positions.values()), 2)
    except Exception:
        margin_used_mem = 0.0
    try:
        unrealized_mem = round(sum(getattr(p, 'unrealized_pnl', 0.0) for p in trading_engine.positions.values()), 4)
    except Exception:
        unrealized_mem = 0.0

    # 直接从数据库读取真实的开仓仓位（trades 表，动态适配列名）
    positions_list = []
    try:
        conn = sqlite3.connect('intelligent_trading_system.db', timeout=1.0)
        cursor = conn.cursor()
        try:
            cursor.execute("PRAGMA busy_timeout=1000")
        except Exception:
            pass
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='trades'")
        if cursor.fetchone():
            cursor.execute("PRAGMA table_info(trades)")
            trade_cols = [r[1] for r in cursor.fetchall()]

            def pick(col_candidates: List[str]) -> Optional[str]:
                for c in col_candidates:
                    if c in trade_cols:
                        return c
                return None

            # 动态列名映射
            cols = {
                'symbol': pick(['symbol', 'pair']),
                'side': pick(['side', 'direction']),
                'size': pick(['size', 'amount', 'qty']),
                'entry_price': pick(['entry_price', 'price_entry', 'open_price']),
                'current_price': pick(['current_price', 'price_current', 'last_price']),
                'leverage': pick(['leverage', 'lev']),
                'unrealized_pnl': pick(['unrealized_pnl', 'pnl_unrealized', 'unrealized']),
                'margin_used': pick(['margin_used', 'margin', 'used_margin']),
                'entry_time': pick(['entry_time', 'open_time', 'timestamp']),
                'status': pick(['status', 'state'])
            }

            # 构建SELECT语句（缺列时用0或默认）
            def sel(name, default='0'):
                return cols[name] if cols[name] else default

            select_sql = f"""
                SELECT
                    {sel('symbol', '""')} as symbol,
                    {sel('side', '"open"')} as side,
                    COALESCE({sel('size')}, 0) as size,
                    COALESCE({sel('entry_price')}, 0) as entry_price,
                    COALESCE({sel('current_price', sel('entry_price'))}, {sel('entry_price')}) as current_price,
                    COALESCE({sel('leverage', '1')}, 1) as leverage,
                    COALESCE({sel('unrealized_pnl')}, 0) as unrealized_pnl,
                    COALESCE({sel('margin_used')}, 0) as margin_used,
                    COALESCE({sel('entry_time', str(int(time.time())) )}, {str(int(time.time()))}) as entry_time,
                    COALESCE({sel('status', '"open"')}, 'open') as status
                FROM trades
                WHERE COALESCE({sel('status', '"open"')}, 'open')='open'
            """
            cursor.execute(select_sql)
            for p in cursor.fetchall():
                positions_list.append({
                    'symbol': p[0],
                    'side': p[1],
                    'size': float(p[2] or 0.0),
                    'entry_price': float(p[3] or 0.0),
                    'current_price': float(p[4] or (p[3] or 0.0)),
                    'leverage': float(p[5] or 1.0),
                    'unrealized_pnl': float(p[6] or 0.0),
                    'margin_used': float(p[7] or 0.0),
                    'entry_time': float(p[8] or time.time()),
                    'status': p[9] or 'open'
                })
        conn.close()
    except Exception as e:
        logger.warning(f"仪表板读取真实仓位失败，使用内存仓位: {e}")
        for symbol, position in trading_engine.positions.items():
            positions_list.append({
                'symbol': symbol,
                'side': position.side,
                'size': position.size,
                'entry_price': position.entry_price,
                'current_price': position.current_price,
                'leverage': position.leverage,
                'unrealized_pnl': position.unrealized_pnl,
                'margin_used': position.margin_used,
            })

    trading_history_data = trading_engine.trading_history[-20:] if trading_engine.trading_history else []

    try:
        from database_manager import get_database_manager
        dm = get_database_manager()
        dm.recalc_margins_for_open_trades()
        margin_used_db = dm.sum_open_margins()
        with dm.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM trades WHERE status='open'")
            open_count_db = int(cur.fetchone()[0] or 0)
            cur.execute("SELECT SUM(unrealized_pnl) FROM trades WHERE status='open'")
            unrealized_db = float(cur.fetchone()[0] or 0.0)
            cur.execute("SELECT SUM(realized_pnl) FROM trades WHERE status='closed'")
            realized_db = float(cur.fetchone()[0] or 0.0)
    except Exception:
        margin_used_db = margin_used_mem
        open_count_db = len(positions_list)
        unrealized_db = unrealized_mem
        realized_db = round(getattr(trading_engine, 'total_pnl', 0.0), 4)
    acc_bal = round(getattr(trading_engine, 'account_balance', 0.0), 2)
    avail_bal = max(0.0, round(acc_bal - float(margin_used_db or 0.0), 2))
    total_pnl_db = round(realized_db + unrealized_db, 4)
    account_data = {
        'account_balance': acc_bal,
        'available_balance': avail_bal,
        'margin_used': float(margin_used_db or 0.0),
        'total_pnl': total_pnl_db,
        'unrealized_pnl': float(unrealized_db or 0.0),
        'is_trading_running': trading_engine.is_running,
        'strategy_mode': trading_engine.strategy_mode,
        'max_leverage': trading_engine.leverage_limits.get(trading_engine.strategy_mode, 5),
        'open_positions': int(open_count_db)
    }

    strategies = data_service.get_strategy_list()
    market_stats = data_service.get_market_stats()
    try:
        all_market_data = dict(getattr(data_service, 'market_data', {}))
    except Exception:
        all_market_data = {}

    # 转换市场数据为模板需要的格式，确保每个条目都包含必要字段
    market_data_list = []
    for symbol, data in all_market_data.items():
        try:
            md = data if isinstance(data, dict) else getattr(data, '__dict__', {})
            market_data_list.append((symbol, {
                'price': float(md.get('price', 0)),
                'change': float(md.get('change_24h', md.get('change', 0))),
                'volume': float(md.get('volume_24h', md.get('volume', 0))),
                'timestamp': md.get('timestamp', time.time())
            }))
        except Exception:
            continue
    
    # 移除默认模拟数据，保持空列表以便前端明确显示无数据状态
    if not market_data_list:
        logger.warning("当前无可用市场数据，未注入模拟数据")

    history_status = {}
    try:
        if history_service and hasattr(history_service, 'scheduler_service'):
            history_status = history_service.scheduler_service.get_status()
    except Exception:
        history_status = {}

    result = {
        'account_data': account_data,
        'stats': account_data,
        'positions': positions_list,
        'positions_data': positions_list,
        'trading_history_data': trading_history_data,
        'market_data_list': market_data_list,
        'market_data': market_data_list,
        'strategy_data': (strategies, strategies[0] if strategies else None),
        'strategies': strategies,
        'active_strategy': strategies[0] if strategies else None,
        'market_stats_data': {
            'active_pairs': len(all_market_data),
            'data_sources': market_stats.get('data_sources', 0)
        },
        'history_status': history_status,
        'data_metrics': getattr(data_service, 'metrics', {}),
        'timestamp': time.time()
    }

    logger.info(f"准备仪表板数据完成: {len(market_data_list)}个市场数据")
    return result

def force_reset_global_state():
    """强制重置所有全局状态 - 解决模块缓存问题"""
    global data_service, trading_engine, system_initialized

    logger.info("🔥 强制重置全局状态...")
    data_service = None
    trading_engine = None
    system_initialized = False
    logger.info("  ✅ 全局状态已重置")

def update_data_intelligently():
    """智能数据更新线程 - 带重试机制"""
    global data_service
    max_retries = 3  # 最大重试次数
    base_interval = 10  # 基础更新间隔（秒）
    
    while True:
        try:
            if not data_service:
                logger.warning("数据服务未初始化，跳过更新")
                time.sleep(base_interval)
                continue
                
            # 带重试机制的数据更新
            success = False
            for attempt in range(max_retries):
                try:
                    logger.info(f"开始市场数据更新 (尝试 {attempt + 1}/{max_retries})")
                    try:
                        now = time.time()
                        if hasattr(data_service, '_refresh_open_positions_prices'):
                            data_service._refresh_open_positions_prices(now)
                    except Exception:
                        pass
                    data_service.update_market_data()
                    try:
                        from database_manager import get_database_manager
                        dm = get_database_manager()
                        def _prov(sym: str):
                            try:
                                if hasattr(data_service, 'get_price_for_symbol'):
                                    px = data_service.get_price_for_symbol(sym)
                                    if px and px > 0:
                                        return px
                                md = data_service.get_market_data(sym)
                                if md and md.get('price'):
                                    return float(md.get('price'))
                                return None
                            except Exception:
                                return None
                        dm.update_unrealized_for_open_trades(_prov)
                    except Exception:
                        pass
                    success = True
                    logger.info("智能数据更新完成")
                    break  # 成功后跳出重试循环
                except Exception as e:
                    logger.error(f"数据更新尝试 {attempt + 1} 失败: {e}")
                    if attempt < max_retries - 1:
                        retry_delay = 5  # 重试前等待5秒
                        logger.info(f"将在 {retry_delay} 秒后重试...")
                        time.sleep(retry_delay)
            
            # 根据更新结果调整下次更新间隔
            if success:
                time.sleep(base_interval)
            else:
                # 所有重试都失败，延长等待时间
                error_interval = 60
                logger.warning(f"所有更新尝试失败，将在 {error_interval} 秒后再次尝试")
                time.sleep(error_interval)
                
        except KeyboardInterrupt:
            logger.info("数据更新线程收到停止信号")
            break
        except Exception as e:
            logger.error(f"数据更新线程发生未预期错误: {e}")
            # 防止线程意外退出
            time.sleep(base_interval)

def initialize_system():
    """初始化系统组件 - 增强版"""
    global data_service, trading_engine, system_initialized

    logger.info("开始系统初始化...")

    # 重置全局状态
    system_initialized = False
    data_service = None
    trading_engine = None
    history_service = None
    
    try:
        fast_boot = os.environ.get('FAST_BOOT', '0') not in ('0', 'false', 'False')
        # 强制重置全局状态，防止模块缓存问题
        force_reset_global_state()
        
        if not fast_boot:
            logger.info("初始化统一数据获取器...")
            unified_config = {
                'price_fetcher': {
                    'max_retries': 3,
                    'retry_delay': 2,
                    'timeout': 10,
                    'price_deviation_threshold': 0.05,
                    'min_valid_sources': 2,
                    'consensus_threshold': 0.7,
                    'use_cached_prices': True,
                    'spike_threshold_pct': float(os.environ.get('PRICE_SPIKE_THRESHOLD_PCT', '0.12')),
                    'cross_divergence_pct': float(os.environ.get('CROSS_SOURCE_MAX_DIVERGENCE_PCT', '0.08'))
                },
                'data_sources': {
                    'priority_order': ['jinse', 'cmc', 'coingecko', 'cryptocompare', 'binance', 'okx', 'huobi'],
                    'enabled_regions': ['global', 'china'],
                    'fallback_to_drift': True
                }
            }
            if not initialize_unified_data_fetcher(unified_config):
                logger.error("统一数据获取器初始化失败")
                return False
            logger.info("统一数据获取器初始化成功")
        else:
            logger.info("FAST_BOOT=1，跳过统一数据获取器的重型初始化")
        
        # 初始化配置管理器
        logger.info("初始化配置管理器...")
        config_manager = get_config_manager()
        logger.info("配置管理器初始化成功")
        
        # 初始化降级监控器
        logger.info("初始化降级监控器...")
        unified_fetcher = get_unified_data_fetcher() if not fast_boot else None
        degradation_monitor = get_degradation_monitor(unified_fetcher) if unified_fetcher else get_degradation_monitor(None)
        def alert_callback(alert_type: str, data: dict):
            logger.warning(f"[系统告警] {alert_type}: {data.get('message', '未知告警')}")
        degradation_monitor.add_alert_callback(alert_callback)
        degradation_monitor.start_monitoring()
        logger.info("降级监控器初始化成功")
        
        # 初始化状态同步服务
        logger.info("初始化状态同步服务...")
        sync_config = {
            'sync_interval': int(os.environ.get('STATE_SYNC_INTERVAL', '300')),  # 5分钟
            'validation_enabled': os.environ.get('CSV_VALIDATION_ENABLED', 'true').lower() == 'true',
            'auto_recovery': os.environ.get('AUTO_RECOVERY_ENABLED', 'true').lower() == 'true',
            'sync_batch_size': int(os.environ.get('SYNC_BATCH_SIZE', '100'))
        }
        
        try:
            state_synchronizer = get_state_synchronizer()
            if state_synchronizer:
                logger.info("状态同步服务初始化成功")
            else:
                logger.warning("状态同步服务未正确初始化，继续启动")
        except Exception as e:
            logger.warning(f"状态同步服务初始化异常: {e}，继续启动")
        
        # 初始化数据服务 - 带错误恢复
        logger.info("初始化数据服务...")
        data_service = IntelligentRealDataService()
        if not fast_boot:
            unified_fetcher = get_unified_data_fetcher()
            data_service.set_price_provider(unified_fetcher.get_price_with_fallback)
            data_service.set_external_fallback_enabled(True)
        else:
            logger.info("FAST_BOOT=1，数据服务使用延迟注入价格提供者，依赖后台刷新线程")
        
        logger.info(f"数据服务实例ID: {id(data_service)}")
        logger.info(f"数据服务初始化成功，当前市场数据数量: {len(data_service.market_data) if hasattr(data_service, 'market_data') else '未知'}")
        
        logger.info("初始化智能交易引擎...")
        trading_engine = IntelligentTradingEngine(data_service)
        logger.info(f"交易引擎实例ID: {id(trading_engine)}")
        logger.info(f"交易引擎初始余额: {trading_engine.account_balance}")
        
        # 确保交易引擎的positions字典被正确初始化
        if not hasattr(trading_engine, 'positions'):
            trading_engine.positions = {}
            logger.warning("已为交易引擎初始化空positions字典")
        
        # 从数据库加载仓位与资金流水，避免遗漏与重复开仓
        try:
            from database_manager import get_database_manager
            dm = get_database_manager()
            dm.load_to_trading_engine(trading_engine)
            try:
                # 以数据库最新资金流水为准设置余额，并对齐可用余额
                with dm.get_connection() as conn:
                    cur = conn.cursor()
                    cur.execute("SELECT balance_after FROM fund_transactions ORDER BY timestamp DESC LIMIT 1")
                    row = cur.fetchone()
                    if row and row[0] is not None:
                        trading_engine.account_balance = float(row[0])
                total_margin = sum(getattr(p, 'margin_used', 0.0) for p in trading_engine.positions.values())
                trading_engine.available_balance = max(0.0, round(trading_engine.account_balance - total_margin, 2))
            except Exception:
                pass
            logger.info("数据库仓位与资金流水已加载到交易引擎")
        except Exception as e:
            logger.error(f"加载数据库仓位失败: {e}")
        
        logger.info("交易引擎初始化成功")
        
        # 连接状态同步服务到核心组件
        logger.info("连接状态同步服务到核心组件...")
        state_synchronizer = get_state_synchronizer(trading_engine, data_service)
        if state_synchronizer:
            # 启动同步线程
            state_synchronizer.start_syncing()
            logger.info("状态同步服务已连接到核心组件并启动")
        else:
            logger.warning("状态同步服务未正确初始化，跳过连接")

        # 立即进行一次市场数据更新与未实现盈亏计算，避免初始为0
        try:
            logger.info("执行首次市场数据更新与盈亏计算")
            data_service.update_market_data()
            from database_manager import get_database_manager
            dm = get_database_manager()
            def _prov(sym: str):
                try:
                    if hasattr(data_service, 'get_price_for_symbol'):
                        px = data_service.get_price_for_symbol(sym)
                        if px and px > 0:
                            return px
                    md = data_service.get_market_data(sym)
                    if md and md.get('price'):
                        return float(md.get('price'))
                    return None
                except Exception:
                    return None
            dm.update_unrealized_for_open_trades(_prov)
            logger.info("首次更新完成")
        except Exception as e:
            logger.warning(f"首次市场数据更新失败: {e}")

        try:
            import os as _os
            _enable_hist = '0' if fast_boot else _os.environ.get('ENABLE_HISTORY_SERVICE', '0')
            if _enable_hist and _enable_hist not in ('0', 'false', 'False'):
                history_service = HistoryService()
                threading.Thread(target=history_service.start, daemon=True).start()
                logger.info("历史数据采集服务已并行启动")
                # 注入统一价格获取器（Jinse→CMC→漂移）
                from history.fetcher_adapter import set_shared_fetcher
                set_shared_fetcher(data_service.data_fetcher)
                logger.info("已注入统一价格获取器到 History 模块")
            else:
                logger.info("历史数据采集服务未启用 (ENABLE_HISTORY_SERVICE=0)")
            def price_provider(symbol: str):
                try:
                    res = history_service.get_currency_price(symbol, days=1, region=None)
                    if isinstance(res, dict):
                        if 'price' in res and res['price']:
                            return float(res['price'])
                        cp = res.get('consensus_price') or res.get('consensus')
                        if cp:
                            return float(cp)
                    return None
                except Exception:
                    return None
            if hasattr(data_service, 'set_price_provider'):
                data_service.set_price_provider(price_provider)
            if hasattr(data_service, 'set_external_fallback_enabled'):
                data_service.set_external_fallback_enabled(True)
        except Exception as e:
            logger.error(f"历史数据采集服务启动失败: {e}")
        
        # 初始化检查
        if data_service and trading_engine:
            system_initialized = True
            logger.info("✅ 系统初始化完成")
            logger.info(f"- 数据服务状态: 运行中")
            logger.info(f"- 交易引擎状态: 运行中")
            return True
        else:
            raise RuntimeError("系统初始化不完整")
            
    except Exception as e:
        logger.error(f"❌ 系统初始化失败: {str(e)}")
        # 尝试清理资源
        try:
            if data_service:
                logger.info("清理数据服务资源...")
                data_service = None
            if trading_engine:
                logger.info("清理交易引擎资源...")
                trading_engine = None
        except:
            pass
        return False

def create_app():
    """创建Flask应用"""
    global data_service, trading_engine

    # 确保系统已初始化
    if not system_initialized:
        initialize_system()

    # 创建Flask应用
    logger.info("初始化Flask应用...")
    app = Flask(__name__, 
                template_folder=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates'),
                static_folder=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static'))

    # 禁用调试模式以避免重启问题
    app.config['DEBUG'] = False

    # 【缓存禁用配置】
    # 1. 模板缓存禁用
    app.config['TEMPLATES_AUTO_RELOAD'] = True
    app.config['EXPLAIN_TEMPLATE_LOADING'] = True
    app.jinja_env.cache = {}
    app.jinja_env.globals.update(cache_clear=lambda: None)
    app.jinja_env.cache_size = 0
    
    # 2. 静态文件缓存禁用
    app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0
    app.config['SEND_FILE_ETag'] = False

    # 3. 全局响应头禁用缓存
    @app.after_request
    def no_cache(response):
        """所有响应强制不缓存"""
        response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '-1'
        # 确保响应使用UTF-8编码
        if response.content_type.startswith('text/html'):
            response.headers['Content-Type'] = 'text/html; charset=utf-8'
        return response

    @app.template_filter('datetime')
    def datetime_filter(timestamp):
        try:
            import datetime
            return datetime.datetime.fromtimestamp(float(timestamp)).strftime('%Y-%m-%d %H:%M:%S')
        except:
            return ''

    # ========== 路由定义 ==========
    @app.route('/')
    def index():
        try:
            # 准备仪表板数据
            dashboard_data = prepare_dashboard_data(data_service, trading_engine)
            # 使用更轻量的首页模板以避免渲染阻塞
            dashboard_data['now'] = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())
            return render_template('dashboard_simple.html', **dashboard_data)
        except Exception as e:
            logger.error(f"渲染首页失败: {e}")
            # 安全地获取数据，避免在异常处理中再次抛出错误
            account_balance = getattr(trading_engine, 'account_balance', 0) if trading_engine else 0
            try:
                market_data_count = len(data_service.get_all_market_data()) if data_service else 0
            except:
                market_data_count = 0
            total_pnl = getattr(trading_engine, 'total_pnl', 0) if trading_engine else 0
            
            # 使用简单的HTML响应，避免复杂的字符串格式化问题
            # 手动构建HTML，避免format方法解析CSS中的大括号
            html_start = """
            <!DOCTYPE html>
            <html lang="zh-CN">
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>Freqtrade 集成服务器</title>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 0; padding: 20px; background-color: #f5f5f5; }}
                    .container {{ max-width: 800px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
                    h1 {{ color: #2c3e50; }}
                    .error {{ color: #e74c3c; }}
                    pre {{ background: #f8f9fa; padding: 15px; border-radius: 4px; overflow-x: auto; }}
                </style>
            </head>
            <body>
                <div class="container">
                    <h1>Freqtrade 集成服务器</h1>
                    <div class="error">⚠️ 首页渲染失败</div>
                    <pre>错误信息: """
            
            html_end = """
                    </pre>
                    <p>版本: 2025.10</p>
                    <p>API地址: <a href="/api/v1/">http://127.0.0.1:9000/api/v1/</a></p>
                </div>
            </body>
            </html>
            """
            
            # 安全地拼接错误信息
            return html_start + str(e) + html_end

    @app.route('/health')
    def health_check():
        try:
            return jsonify({
                'status': 'healthy',
                'service': 'Freqtrade 集成服务器',
                'port': int(os.environ.get('PORT', '9000')),
                'timestamp': time.time(),
                'market_data_count': len(data_service.get_all_market_data()) if data_service else 0,
                'trading_engine_running': trading_engine.is_running if trading_engine else False
            })
        except Exception as e:
            logger.error(f"健康检查失败: {e}")
            return jsonify({'status': 'unhealthy', 'error': str(e)}), 500

    @app.route('/api/v1/test')
    def api_test():
        return jsonify({
            'success': True,
            'message': 'API测试成功',
            'timestamp': time.time(),
            'service': 'integrated_server'
        })

    @app.route('/api/v1/account/balance')
    def api_account_balance():
        try:
            summary = trading_engine.get_account_summary()
            return jsonify({
                'success': True,
                'data': summary,
                'timestamp': time.time()
            })
        except Exception as e:
            logger.error(f"获取账户余额失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/account/deposit', methods=['POST'])
    def api_deposit():
        try:
            data = request.get_json() or {}
            amount = float(data.get('amount', 0))
            note = data.get('note', '')
            
            success, message = trading_engine.deposit_funds(amount, note)
            if success:
                return jsonify({
                    'success': True,
                    'message': message,
                    'new_balance': trading_engine.account_balance,
                    'timestamp': time.time()
                })
            else:
                return jsonify({
                    'success': False,
                    'message': message,
                    'timestamp': time.time()
                }), 400
        except Exception as e:
            logger.error(f"入金API失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/account/withdraw', methods=['POST'])
    def api_withdraw():
        try:
            data = request.get_json() or {}
            amount = float(data.get('amount', 0))
            note = data.get('note', '')

            success, message = trading_engine.withdraw_funds(amount, note)
            if success:
                return jsonify({
                    'success': True,
                    'message': message,
                    'new_balance': trading_engine.account_balance,
                    'timestamp': time.time()
                })
            else:
                return jsonify({
                    'success': False,
                    'message': message,
                    'timestamp': time.time()
                }), 400
        except Exception as e:
            logger.error(f"出金API失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/account/transactions')
    def api_account_transactions():
        """获取资金变动记录 - 保留重构后的交易流水功能"""
        try:
            limit = request.args.get('limit', 50, type=int)
            from database_manager import get_database_manager
            dm = get_database_manager()
            try:
                transactions = dm.get_fund_transactions(limit=limit)
            except Exception as db_error:
                logger.warning(f"从数据库获取交易记录失败，使用内存记录: {db_error}")
                transactions = [t.to_dict() for t in trading_engine.fund_transactions[-limit:]]
                transactions.reverse()
            current_balance = trading_engine.account_balance
            if transactions:
                try:
                    current_balance = float(transactions[0].get('balance_after', current_balance))
                except Exception:
                    pass
            if not transactions:
                transactions = []
            return jsonify({
                "success": True,
                "data": {
                    "transactions": transactions,
                    "count": len(transactions),
                    "current_balance": current_balance,
                    "timestamp": time.time()
                }
            })
        except Exception as e:
            logger.error(f"获取交易记录失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    # 兼容旧前端路由别名
    @app.route('/api/v1/trading/transactions')
    def api_account_transactions_alias():
        return api_account_transactions()
    @app.route('/api/v1/trading/records')
    def api_account_records_alias():
        return api_account_transactions()
    @app.route('/api/v1/transactions')
    def api_transactions_unified():
        try:
            limit = request.args.get('limit', 100, type=int)
            from database_manager import get_database_manager
            dm = get_database_manager()
            trades = []
            try:
                db_trades = dm.get_trades(limit=limit)
                for t in db_trades:
                    action = 'close_position' if t.status == 'closed' else 'open_position'
                    ts = t.exit_time if t.status == 'closed' and t.exit_time else t.entry_time
                    price = t.current_price if t.status == 'closed' and t.current_price > 0 else t.entry_price
                    fee = t.fee_close if t.status == 'closed' else t.fee_open
                    pnl = t.realized_pnl if t.status == 'closed' else 0.0
                    trades.append({
                        'timestamp': ts,
                        'action': action,
                        'symbol': t.symbol,
                        'side': t.side,
                        'size': float(t.size or 0.0),
                        'price': float(price or 0.0),
                        'leverage': int(t.leverage or 1),
                        'fee': float(fee or 0.0),
                        'pnl': float(pnl or 0.0),
                        'balance_after': None,
                        'reason': t.exit_reason if t.status == 'closed' else (t.enter_tag or '')
                    })
            except Exception as e:
                logger.warning(f"读取数据库交易失败，使用内存记录: {e}")
                trades = trading_engine.trading_history[-limit:] if hasattr(trading_engine, 'trading_history') else []
            try:
                fts = dm.get_fund_transactions(limit=1000) or []
                asc_fts = sorted(fts, key=lambda r: float(r.get('timestamp', 0)))
                def balance_at(ts):
                    last = None
                    for r in asc_fts:
                        rt = float(r.get('timestamp', 0) or 0)
                        if rt <= float(ts or 0):
                            last = r.get('balance_after')
                        else:
                            break
                    return float(last) if last is not None else float(getattr(trading_engine, 'account_balance', 0.0))
                for tr in trades:
                    try:
                        tr['balance_after'] = balance_at(tr.get('timestamp'))
                    except Exception:
                        tr['balance_after'] = float(getattr(trading_engine, 'account_balance', 0.0))
            except Exception:
                for tr in trades:
                    tr['balance_after'] = float(getattr(trading_engine, 'account_balance', 0.0))
            return jsonify({'success': True, 'data': {'transactions': trades, 'count': len(trades)}, 'timestamp': time.time()})
        except Exception as e:
            logger.error(f"获取统一交易流水失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/timeline')
    def api_timeline():
        try:
            limit = request.args.get('limit', 200, type=int)
            from database_manager import get_database_manager
            dm = get_database_manager()
            # 资金流水（升序）
            fts = dm.get_fund_transactions(limit=1000) or []
            fund_asc = sorted(fts, key=lambda r: float(r.get('timestamp', 0) or 0))
            current_balance = float(fund_asc[-1]['balance_after']) if fund_asc else float(getattr(trading_engine, 'account_balance', 0.0))
            def balance_at(ts):
                bal = None
                for r in fund_asc:
                    rt = float(r.get('timestamp', 0) or 0)
                    if rt <= float(ts or 0):
                        bal = r.get('balance_after')
                    else:
                        break
                return float(bal) if bal is not None else current_balance
            timeline = []
            # 合并资金事件
            for ft in fts:
                timeline.append({
                    'kind': 'fund',
                    'timestamp': float(ft.get('timestamp', 0) or 0),
                    'type': ft.get('type'),
                    'type_text': ft.get('type_text', ft.get('type', '')),
                    'amount': float(ft.get('amount', 0.0) or 0.0),
                    'balance_after': float(ft.get('balance_after', 0.0) or 0.0),
                    'note': ft.get('note', '')
                })
            # 合并交易事件
            try:
                db_trades = dm.get_trades(limit=1000)
            except Exception:
                db_trades = []
            for t in db_trades:
                ts = t.exit_time if t.status == 'closed' and t.exit_time else t.entry_time
                price = t.current_price if t.status == 'closed' and t.current_price > 0 else t.entry_price
                fee = t.fee_close if t.status == 'closed' else t.fee_open
                pnl = t.realized_pnl if t.status == 'closed' else 0.0
                timeline.append({
                    'kind': 'trade',
                    'timestamp': float(ts or 0.0),
                    'action': 'close_position' if t.status == 'closed' else 'open_position',
                    'symbol': t.symbol,
                    'side': t.side,
                    'size': float(t.size or 0.0),
                    'price': float(price or 0.0),
                    'leverage': int(t.leverage or 1),
                    'fee': float(fee or 0.0),
                    'pnl': float(pnl or 0.0),
                    'balance_at': balance_at(ts),
                    'reason': t.exit_reason if t.status == 'closed' else (t.enter_tag or '')
                })
            timeline_sorted = sorted(timeline, key=lambda e: e['timestamp'], reverse=True)
            timeline_sorted = timeline_sorted[:limit]
            return jsonify({'success': True, 'data': {'timeline': timeline_sorted, 'count': len(timeline_sorted), 'current_balance': current_balance}, 'timestamp': time.time()})
        except Exception as e:
            logger.error(f"获取统一时间线失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/positions/open', methods=['POST'])
    def api_open_position():
        try:
            data = request.get_json() or {}
            symbol = data.get('symbol')
            side = data.get('side')
            size = float(data.get('size', 0))
            leverage = float(data.get('leverage', 1))
            if not symbol or not side or size <= 0:
                return jsonify({'success': False, 'error': '参数错误'}), 400
            md = data_service.get_market_data(symbol)
            if not md:
                return jsonify({'success': False, 'error': '交易对未找到'}), 404
            entry_price = float(md.get('price', 0))
            signal = type('S', (), {})()
            signal.symbol = symbol
            signal.signal_type = 'long' if side == 'long' else 'short'
            signal.confidence = 0.8
            signal.entry_price = entry_price
            signal.stop_loss = entry_price * 0.98 if side == 'long' else entry_price * 1.02
            signal.take_profit = entry_price * 1.02 if side == 'long' else entry_price * 0.98
            signal.leverage = leverage
            signal.timestamp = time.time()
            signal.reason = 'manual_open_request'
            ok = trading_engine.execute_signal(signal, entry_price)
            return jsonify({'success': bool(ok), 'symbol': symbol, 'side': side, 'size': size, 'leverage': leverage})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/trading/close-position', methods=['POST'])
    def api_close_position():
        try:
            data = request.get_json() or {}
            symbol = data.get('symbol')
            if not symbol:
                return jsonify({'success': False, 'error': '缺少symbol'}), 400
            ok = False
            if symbol in trading_engine.positions:
                cp = float(data_service.get_market_data(symbol).get('price', 0)) if data_service.get_market_data(symbol) else 0
                ok = trading_engine.close_position(symbol, reason='manual_close', exit_price=cp)
            return jsonify({'success': bool(ok), 'symbol': symbol})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    # 管理接口：系统原子重置
    @app.route('/admin/reset', methods=['POST'])
    def admin_reset():
        """系统原子重置接口：清空交易与资金数据并初始化。支持 initial_balance 参数。"""
        try:
            initial_balance = request.args.get('initial_balance', 1000.0, type=float)
            ok = trading_engine.reset_all_data(initial_balance=initial_balance)
            if ok:
                return jsonify({
                    'success': True,
                    'message': '系统已重置',
                    'initial_balance': float(initial_balance),
                    'timestamp': time.time()
                })
            else:
                return jsonify({'success': False, 'error': '系统重置失败'}), 500
        except Exception as e:
            logger.error(f"系统重置接口错误: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/admin/reconcile', methods=['POST'])
    def admin_reconcile():
        try:
            try:
                trading_engine.stop_trading()
            except Exception:
                pass
            from database_manager import get_database_manager
            dm = get_database_manager()
            res = dm.reconcile_inconsistent_open_trades()
            last_balance = dm.get_last_balance()
            sum_margin = dm.sum_open_margins()
            if last_balance is not None:
                trading_engine.account_balance = float(last_balance)
            trading_engine.available_balance = max(0.0, round(trading_engine.account_balance - float(sum_margin or 0.0), 2))
            try:
                dm.load_to_trading_engine(trading_engine)
            except Exception:
                pass
            return jsonify({'success': True, 'data': res, 'account_balance': trading_engine.account_balance, 'available_balance': trading_engine.available_balance})
        except Exception as e:
            logger.error(f"对齐修复失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/market/prices')
    def api_market_prices():
        try:
            all_data = data_service.get_all_market_data()
            return jsonify({
                "success": True,
                "data": all_data,
                "timestamp": time.time(),
                "count": len(all_data),
                "data_source": "real"
            })
        except Exception as e:
            logger.error(f"获取市场价格失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/debug/margins')
    def api_debug_margins():
        try:
            from database_manager import get_database_manager
            dm = get_database_manager()
            with dm.get_connection() as conn:
                cur = conn.cursor()
                cur.execute("SELECT SUM(margin_used) FROM trades WHERE status='open'")
                sum_margin = cur.fetchone()[0] or 0.0
                cur.execute("SELECT COUNT(*) FROM trades WHERE status='open'")
                cnt_open = cur.fetchone()[0] or 0
            eng = trading_engine.get_account_summary()
            return jsonify({
                'success': True,
                'engine': {
                    'account_balance': eng.get('account_balance'),
                    'available_balance': eng.get('available_balance'),
                    'margin_used': eng.get('margin_used'),
                    'positions_count': eng.get('positions_count'),
                    'total_unrealized_pnl': eng.get('total_unrealized_pnl')
                },
                'database': {
                    'open_count': cnt_open,
                    'sum_margin_used': round(float(sum_margin), 2)
                },
                'timestamp': time.time()
            })
        except Exception as e:
            logger.error(f"调试接口失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/market/stats')
    def api_market_stats():
        try:
            stats = data_service.get_market_stats()
            return jsonify({
                "success": True,
                "data": stats,
                "timestamp": time.time()
            })
        except Exception as e:
            logger.error(f"获取市场统计失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/aggregated/prices')
    def api_aggregated_prices():
        try:
            res = data_service.data_fetcher.fetch_all_sources()
            return jsonify({'success': bool(res), 'data': res or {}, 'timestamp': time.time()})
        except Exception as e:
            logger.error(f"聚合价格接口失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/history/status')
    def api_history_status():
        try:
            status = {}
            if history_service and hasattr(history_service, 'scheduler_service'):
                status = history_service.scheduler_service.get_status()
            return jsonify({'success': True, 'data': status, 'timestamp': time.time()})
        except Exception as e:
            logger.error(f"获取历史服务状态失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/market/refresh', methods=['GET'])
    def refresh_market_data():
        """强制刷新市场数据 - 直接调用更新方法，用于测试真实数据获取"""
        try:
            logger.info("🔄 手动触发市场数据刷新")
            # 直接调用data_service的更新方法，绕过定时任务间隔检查
            success = False
            
            # 尝试获取真实数据
            data_service.update_market_data()
            
            # 检查是否有市场数据
            market_data = data_service.get_all_market_data()
            if market_data and len(market_data) > 0:
                success = True
                logger.info(f"✅ 市场数据刷新成功，共 {len(market_data)} 个交易对")
            else:
                logger.error("❌ 全部数据源都失败，无法获取真实市场数据")
                success = False
            
            # 总是返回当前可用的市场数据
            return jsonify({
                "success": success,
                "message": "市场数据刷新完成",
                "data": market_data,
                "timestamp": time.time(),
                "data_source": "real"  # 我们已经禁用了模拟数据
            })
        except Exception as e:
            logger.error(f"刷新市场数据时发生异常: {str(e)}")
            return jsonify({"success": False, "error": str(e)}), 500

    @app.route('/api/v1/positions')
    def api_positions():
        """返回当前开放仓位列表（从数据库 trades 表读取以确保真实）"""
        try:
            positions = []
            margin_used_total = 0.0
            try:
                conn = sqlite3.connect('intelligent_trading_system.db')
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='trades'")
                if cursor.fetchone():
                    cursor.execute('''
                        SELECT symbol, side, size, entry_price, current_price, leverage,
                               unrealized_pnl, margin_used, entry_time, status
                        FROM trades
                        WHERE status='open'
                    ''')
                    for p in cursor.fetchall():
                        pos_dict = {
                            'symbol': p[0],
                            'side': p[1],
                            'size': float(p[2] or 0.0),
                            'entry_price': float(p[3] or 0.0),
                            'current_price': float(p[4] or (p[3] or 0.0)),
                            'leverage': float(p[5] or 1.0),
                            'unrealized_pnl': float(p[6] or 0.0),
                            'margin_used': float(p[7] or 0.0),
                            'entry_time': float(p[8] or time.time()),
                            'status': p[9] or 'open'
                        }
                        positions.append(pos_dict)
                        margin_used_total += pos_dict['margin_used']
                conn.close()
            except Exception as db_error:
                logger.warning(f"数据库读取仓位失败，使用内存仓位: {db_error}")
                for symbol, pos in trading_engine.positions.items():
                    pos_dict = {
                        'symbol': symbol,
                        'side': getattr(pos, 'side', ''),
                        'size': float(getattr(pos, 'size', 0.0)),
                        'entry_price': float(getattr(pos, 'entry_price', 0.0)),
                        'current_price': float(getattr(pos, 'current_price', getattr(pos, 'entry_price', 0.0))),
                        'leverage': float(getattr(pos, 'leverage', 1.0)),
                        'unrealized_pnl': float(getattr(pos, 'unrealized_pnl', 0.0)),
                        'margin_used': float(getattr(pos, 'margin_used', 0.0)),
                        'entry_time': float(getattr(pos, 'entry_time', time.time())),
                        'status': getattr(pos, 'status', 'open')
                    }
                    positions.append(pos_dict)
                    margin_used_total += pos_dict['margin_used']

            return jsonify({
                'success': True,
                'data': {
                    'positions': positions,
                    'count': len(positions),
                    'margin_used_total': round(margin_used_total, 2)
                },
                'timestamp': time.time()
            })
        except Exception as e:
            logger.error(f"获取仓位失败: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    # ========== 挂载 History 采集系统蓝图 ==========
    try:
        from history_blueprint import register_history_blueprint
        register_history_blueprint(app)
        logger.info("History 采集蓝图已挂载到 /history*")
    except Exception as e:
        logger.warning(f"History 蓝图挂载失败: {e}")

    @app.route('/api/v1/routes')
    def api_routes():
        routes = []
        for rule in app.url_map.iter_rules():
            routes.append({
                'url': str(rule),
                'methods': list(rule.methods)
            })
        return jsonify({
            'success': True,
            'data': routes,
            'count': len(routes),
            'timestamp': time.time()
        })

    @app.route('/api/v1/market/refresh-lite')
    def api_market_refresh_lite():
        try:
            def _task():
                try:
                    now = time.time()
                    if hasattr(data_service, '_refresh_open_positions_prices'):
                        data_service._refresh_open_positions_prices(now)
                    from database_manager import get_database_manager
                    dm = get_database_manager()
                    def _prov(sym: str):
                        try:
                            px = data_service.get_price_for_symbol(sym)
                            return float(px) if px and float(px) > 0 else None
                        except Exception:
                            return None
                    dm.update_unrealized_for_open_trades(_prov)
                except Exception as e:
                    logger.error(f"refresh-lite 任务失败: {e}")
            threading.Thread(target=_task, daemon=True).start()
            return jsonify({'success': True, 'queued': True, 'timestamp': time.time()})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/v1/positions/prices')
    def api_positions_prices():
        try:
            from database_manager import get_database_manager
            dm = get_database_manager()
            with dm.get_connection() as conn:
                cur = conn.cursor()
                cur.execute("SELECT symbol, current_price, unrealized_pnl FROM trades WHERE status='open'")
                rows = cur.fetchall()
            items = []
            for r in rows:
                items.append({'symbol': r[0], 'current_price': float(r[1] or 0.0), 'unrealized_pnl': float(r[2] or 0.0)})
            return jsonify({'success': True, 'data': items, 'count': len(items), 'timestamp': time.time()})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/admin/engine/cooldown', methods=['POST'])
    def admin_engine_cooldown():
        try:
            value = request.args.get('value', 0, type=int)
            trading_engine.repeat_position_cooldown = int(value)
            if hasattr(trading_engine, 'last_position_time'):
                trading_engine.last_position_time.clear()
            return jsonify({'success': True, 'cooldown': trading_engine.repeat_position_cooldown})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    # 统一注册扩展API路由（包含 /api/v1/trading/start /stop 等）
    try:
        from api_routes import register_api_routes
        register_api_routes(app, data_service, trading_engine)
        logger.info("统一API路由注册成功")
    except Exception as e:
        logger.error(f"统一API路由注册失败: {e}")

    # 健康检查和监控API
    @app.route('/api/v1/health')
    def api_health():
        """系统健康检查"""
        try:
            degradation_monitor = get_degradation_monitor()
            status = degradation_monitor.get_status_summary()
            
            return jsonify({
                'success': True,
                'data': {
                    'system_status': status['system_status'],
                    'uptime': status['uptime'],
                    'recent_errors': status['recent_errors'],
                    'timestamp': time.time()
                }
            })
        except Exception as e:
            logger.error(f"健康检查API失败: {e}")
            return jsonify({
                'success': False,
                'error': str(e),
                'timestamp': time.time()
            }), 500
    
    @app.route('/api/v1/system/config')
    def api_system_config():
        """获取系统配置"""
        try:
            config_manager = get_config_manager()
            config = config_manager.get_config()
            
            # 过滤敏感信息
            safe_config = {
                'price_validation': config.get('price_validation', {}),
                'risk_management': config.get('risk_management', {}),
                'system': config.get('system', {}),
                'data_sources': {
                    'primary_sources': config.get('data_sources', {}).get('primary_sources', []),
                    'fallback_sources': config.get('data_sources', {}).get('fallback_sources', [])
                }
            }
            
            return jsonify({
                'success': True,
                'data': safe_config,
                'timestamp': time.time()
            })
        except Exception as e:
            logger.error(f"获取系统配置失败: {e}")
            return jsonify({
                'success': False,
                'error': str(e),
                'timestamp': time.time()
            }), 500
    
    @app.route('/api/v1/system/status')
    def api_system_status():
        """获取系统状态"""
        try:
            # 获取统一数据获取器状态
            unified_fetcher = get_unified_data_fetcher()
            fetcher_health = unified_fetcher.get_system_health() if unified_fetcher else {'status': 'unknown'}
            
            # 获取降级监控器状态
            degradation_monitor = get_degradation_monitor()
            monitor_status = degradation_monitor.get_status_summary()
            
            # 获取数据服务状态
            data_service_status = {
                'market_data_count': len(data_service.market_data) if data_service and hasattr(data_service, 'market_data') else 0,
                'last_update_time': getattr(data_service, 'last_update_time', 0) if data_service else 0,
                'metrics': getattr(data_service, 'metrics', {}) if data_service else {}
            }
            
            # 获取交易引擎状态
            trading_engine_status = {
                'account_balance': getattr(trading_engine, 'account_balance', 0) if trading_engine else 0,
                'positions_count': len(getattr(trading_engine, 'positions', {})) if trading_engine else 0,
                'margin_used': getattr(trading_engine, 'margin_used', 0) if trading_engine else 0
            }
            
            return jsonify({
                'success': True,
                'data': {
                    'fetcher_health': fetcher_health,
                    'monitor_status': monitor_status,
                    'data_service': data_service_status,
                    'trading_engine': trading_engine_status,
                    'timestamp': time.time()
                }
            })
        except Exception as e:
            logger.error(f"获取系统状态失败: {e}")
            return jsonify({
                'success': False,
                'error': str(e),
                'timestamp': time.time()
            }), 500

    # 状态同步和验证API
    @app.route('/api/v1/sync/trigger', methods=['POST'])
    def api_sync_trigger():
        """手动触发状态同步"""
        try:
            state_synchronizer = get_state_synchronizer()
            if not state_synchronizer:
                return jsonify({
                    'success': False,
                    'error': '状态同步服务未初始化',
                    'timestamp': time.time()
                }), 500
            
            # 执行同步
            sync_result = state_synchronizer.perform_sync()
            
            return jsonify({
                'success': True,
                'data': {
                    'synced_positions': sync_result.get('positions_synced', 0),
                    'synced_transactions': sync_result.get('transactions_synced', 0),
                    'errors': sync_result.get('errors', []),
                    'duration': sync_result.get('duration', 0)
                },
                'timestamp': time.time()
            })
        except Exception as e:
            logger.error(f"手动同步失败: {e}")
            return jsonify({
                'success': False,
                'error': str(e),
                'timestamp': time.time()
            }), 500
    
    @app.route('/api/v1/sync/status')
    def api_sync_status():
        """获取状态同步服务状态"""
        try:
            state_synchronizer = get_state_synchronizer()
            if not state_synchronizer:
                return jsonify({
                    'success': False,
                    'error': '状态同步服务未初始化',
                    'timestamp': time.time()
                }), 500
            
            status = state_synchronizer.get_status()
            
            return jsonify({
                'success': True,
                'data': status,
                'timestamp': time.time()
            })
        except Exception as e:
            logger.error(f"获取同步状态失败: {e}")
            return jsonify({
                'success': False,
                'error': str(e),
                'timestamp': time.time()
            }), 500
    
    @app.route('/api/v1/validation/csv', methods=['POST'])
    def api_validation_csv():
        """验证CSV历史数据完整性"""
        try:
            data = request.get_json() or {}
            file_path = data.get('file_path')
            
            if not file_path:
                return jsonify({
                    'success': False,
                    'error': '缺少file_path参数',
                    'timestamp': time.time()
                }), 400
            
            state_synchronizer = get_state_synchronizer()
            if not state_synchronizer:
                return jsonify({
                    'success': False,
                    'error': '状态同步服务未初始化',
                    'timestamp': time.time()
                }), 500
            
            # 执行CSV验证
            validation_result = state_synchronizer.validate_csv_data(file_path)
            
            return jsonify({
                'success': True,
                'data': validation_result,
                'timestamp': time.time()
            })
        except Exception as e:
            logger.error(f"CSV验证失败: {e}")
            return jsonify({
                'success': False,
                'error': str(e),
                'timestamp': time.time()
            }), 500
    
    @app.route('/api/v1/validation/database')
    def api_validation_database():
        """验证数据库数据完整性"""
        try:
            state_synchronizer = get_state_synchronizer()
            if not state_synchronizer:
                return jsonify({
                    'success': False,
                    'error': '状态同步服务未初始化',
                    'timestamp': time.time()
                }), 500
            
            # 执行数据库验证
            validation_result = state_synchronizer.validate_database_integrity()
            
            return jsonify({
                'success': True,
                'data': validation_result,
                'timestamp': time.time()
            })
        except Exception as e:
            logger.error(f"数据库验证失败: {e}")
            return jsonify({
                'success': False,
                'error': str(e),
                'timestamp': time.time()
            }), 500

    return app

def main():
    """主函数 - 增强版"""
    import sys
    # 声明所有全局变量 - 必须在使用前声明
    global data_service, trading_engine, system_initialized
    
    # 从环境变量获取端口，提供默认值
    try:
        PORT = int(os.environ.get('PORT', 9000))
        logger.info(f"使用端口: {PORT}")
    except ValueError:
        logger.warning("环境变量中的PORT不是有效整数，使用默认端口9000")
        PORT = 9000
    
    print("\n" + "="*80)
    print("Freqtrade 集成服务器 - 启动中...")
    print("="*80 + "\n")
    
    # 初始化系统 - 带重试逻辑
    max_init_attempts = 2
    init_success = False
    
    for attempt in range(max_init_attempts):
        logger.info(f"开始系统初始化 (尝试 {attempt + 1}/{max_init_attempts})")
        if initialize_system():
            init_success = True
            break
        elif attempt < max_init_attempts - 1:
            logger.warning(f"初始化失败，3秒后重试...")
            time.sleep(3)
    
    if not init_success:
        logger.critical("系统初始化失败，无法启动服务！")
        print("\n❌ 系统初始化失败，无法启动服务！")
        sys.exit(1)
    
    # 验证核心组件
    if not data_service or not trading_engine:
        logger.critical("核心组件未正确初始化，无法启动服务")
        print("\n❌ 核心组件未正确初始化，无法启动服务")
        sys.exit(1)
    
    # 创建Flask应用
    try:
        app = create_app()
        logger.info("Flask应用创建成功")
    except Exception as app_error:
        logger.critical(f"创建Flask应用失败: {app_error}")
        print(f"\n❌ 创建Flask应用失败: {app_error}")
        sys.exit(1)

    # 启动数据更新线程
    logger.info("启动智能数据更新线程...")
    data_thread = threading.Thread(target=update_data_intelligently, daemon=False)  # 设为非守护线程以确保正确清理
    data_thread.start()

    # 自动启动交易循环（后台线程，避免阻塞Web监听）
    try:
        threading.Thread(target=trading_engine.start_trading, daemon=True).start()
        logger.info("交易引擎已自动启动（后台线程）")
    except Exception as e:
        logger.error(f"交易引擎后台启动失败: {e}")

    # 打印启动信息
    print("\n" + "="*80)
    print("🎉 系统启动成功！")
    print("="*80)
    print("\n服务信息:")
    print(f"   - Web界面: http://127.0.0.1:{PORT}")
    print(f"   - API接口: http://127.0.0.1:{PORT}/api/v1/")
    print(f"   - 健康检查: http://127.0.0.1:{PORT}/health")
    print("\n数据源信息:")
    print(f"   - 监控交易对: {len(data_service.market_data) if hasattr(data_service, 'market_data') else '未知'}个")
    print("   - 更新间隔: 30秒")
    print("\n交易信息:")
    print(f"   - 当前余额: ${trading_engine.account_balance:.2f}")
    print("\n集成特性:")
    print("   1. 保留交易流水重构功能")
    print("   2. 修复市场数据显示问题")
    print("   3. 确保总盈亏不为空")
    print(f"   4. 使用端口{PORT}避免冲突")
    print("   5. 增强版初始化与错误处理")
    print("   6. 统一数据获取器 (Jinse→CMC→漂移)")
    print("   7. 状态同步服务 (内存↔数据库)")
    print("   8. CSV数据完整性验证")
    print("   9. 优雅降级与告警系统")
    print("\n" + "="*80)
    print("开始运行集成交易系统...")
    print("="*80 + "\n")

    # 打印已注册的路由
    print("已注册的路由:")
    for rule in app.url_map.iter_rules():
        if 'static' not in str(rule):
            print(f"  {rule}")
    print()

    # 启动Flask应用
    try:
        os.environ['PORT'] = str(PORT)
        app.run(
            host='0.0.0.0',
            port=PORT,
            debug=False,
            threaded=True,
            use_reloader=False
        )
    except KeyboardInterrupt:
        logger.info("\n收到停止信号，正在关闭系统...")
    except Exception as server_error:
        logger.error(f"服务器运行出错: {server_error}")
        print(f"\n❌ 服务器运行出错: {server_error}")
    finally:
        # 确保清理所有资源
        logger.info("开始清理系统资源...")
        
        # 停止状态同步服务
        try:
            state_synchronizer = get_state_synchronizer()
            if state_synchronizer:
                state_synchronizer.stop_sync_thread()
                logger.info("状态同步服务已停止")
        except Exception as e:
            logger.error(f"停止状态同步服务时出错: {e}")
        
        # 停止交易引擎
        if trading_engine:
            try:
                trading_engine.stop_trading()
                logger.info("交易引擎已停止")
            except Exception as e:
                logger.error(f"停止交易引擎时出错: {e}")
        
        # 重置全局变量
        data_service = None
        trading_engine = None
        
        logger.info("✅ 系统已安全关闭")
        print("\n✅ 系统已安全关闭")


if __name__ == '__main__':
    main()
