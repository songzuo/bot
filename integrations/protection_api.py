"""
保护机制API接口模块
为前端提供保护机制的RESTful API
"""

import time
import logging
from flask import jsonify, request
from typing import Optional

logger = logging.getLogger(__name__)


def register_protection_api_routes(app, data_service, trading_engine):
    """
    注册保护机制API路由
    """

    # ========== 保护机制状态API ==========

    @app.route('/api/v1/protections/status', methods=['GET'])
    def get_protection_status():
        """获取保护机制状态"""
        try:
            # 检查是否有保护集成
            if hasattr(trading_engine, 'protection_integration') and trading_engine.protection_integration:
                status = trading_engine.protection_integration.get_protection_status()

                return jsonify({
                    "success": True,
                    "data": status,
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "保护系统未启用",
                    "message": "请先启用保护系统",
                    "timestamp": time.time()
                }), 400

        except Exception as e:
            logger.error(f"获取保护状态错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/protections/logs', methods=['GET'])
    def get_protection_logs():
        """获取保护机制日志"""
        try:
            limit = int(request.args.get('limit', 100))
            protection_type = request.args.get('type')

            # 检查保护集成
            if hasattr(trading_engine, 'protection_integration') and trading_engine.protection_integration:
                logs = trading_engine.protection_integration.get_protection_logs(limit)

                # 如果指定了保护类型，过滤日志
                if protection_type:
                    logs = [log for log in logs if log.get('type') == protection_type]

                return jsonify({
                    "success": True,
                    "data": logs,
                    "count": len(logs),
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "保护系统未启用",
                    "message": "请先启用保护系统",
                    "timestamp": time.time()
                }), 400

        except Exception as e:
            logger.error(f"获取保护日志错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/protections/config', methods=['GET'])
    def get_protection_config():
        """获取保护机制配置"""
        try:
            if hasattr(trading_engine, 'protection_integration') and trading_engine.protection_integration:
                config = trading_engine.protection_integration.protection_manager.config

                config_dict = {
                    'max_drawdown': {
                        'enabled': config.max_drawdown_enabled,
                        'threshold': config.max_drawdown_threshold,
                        'lookback_period': config.max_drawdown_lookback_period
                    },
                    'stoploss_guard': {
                        'enabled': config.stoploss_guard_enabled,
                        'trade_limit': config.stoploss_trade_limit,
                        'profit_limit': config.stoploss_profit_limit,
                        'lookback_period': config.stoploss_lookback_period
                    },
                    'cooldown': {
                        'enabled': config.cooldown_enabled,
                        'period': config.cooldown_period
                    },
                    'low_profit': {
                        'enabled': config.low_profit_enabled,
                        'threshold': config.low_profit_threshold
                    }
                }

                return jsonify({
                    "success": True,
                    "data": config_dict,
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "保护系统未启用",
                    "timestamp": time.time()
                }), 400

        except Exception as e:
            logger.error(f"获取保护配置错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/protections/enable', methods=['POST'])
    def enable_protections():
        """启用保护机制"""
        try:
            data = request.get_json() or {}
            config_data = data.get('config', {})

            # 导入保护配置
            from protections import ProtectionConfig

            # 创建配置
            config = ProtectionConfig(
                max_drawdown_enabled=config_data.get('max_drawdown_enabled', True),
                max_drawdown_threshold=float(config_data.get('max_drawdown_threshold', 0.15)),
                max_drawdown_lookback_period=int(config_data.get('max_drawdown_lookback_period', 1440)),

                stoploss_guard_enabled=config_data.get('stoploss_guard_enabled', True),
                stoploss_trade_limit=int(config_data.get('stoploss_trade_limit', 3)),
                stoploss_profit_limit=float(config_data.get('stoploss_profit_limit', 0.0)),
                stoploss_lookback_period=int(config_data.get('stoploss_lookback_period', 60)),

                cooldown_enabled=config_data.get('cooldown_enabled', True),
                cooldown_period=int(config_data.get('cooldown_period', 30)),

                low_profit_enabled=config_data.get('low_profit_enabled', True),
                low_profit_threshold=float(config_data.get('low_profit_threshold', -0.03))
            )

            # 导入集成函数
            from integrations.engine_protection_integration import integrate_protections_into_engine

            # 集成保护系统
            if not hasattr(trading_engine, 'protection_integration'):
                trading_engine.protection_integration = integrate_protections_into_engine(trading_engine, config)
            else:
                trading_engine.protection_integration.enable_protection_features(config)

            logger.info("🛡️ 保护机制已通过API启用")

            return jsonify({
                "success": True,
                "message": "保护机制已启用",
                "config": config_data,
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"启用保护机制错误: {e}")
            return jsonify({
                "success": False,
                "error": "启用保护机制失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/protections/disable', methods=['POST'])
    def disable_protections():
        """禁用保护机制"""
        try:
            if hasattr(trading_engine, 'protection_integration') and trading_engine.protection_integration:
                trading_engine.protection_integration.disable_protection_features()

                logger.info("🛡️ 保护机制已通过API禁用")

                return jsonify({
                    "success": True,
                    "message": "保护机制已禁用",
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "保护系统未启用",
                    "timestamp": time.time()
                }), 400

        except Exception as e:
            logger.error(f"禁用保护机制错误: {e}")
            return jsonify({
                "success": False,
                "error": "禁用保护机制失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/protections/reset', methods=['POST'])
    def reset_protections():
        """重置保护机制"""
        try:
            if hasattr(trading_engine, 'protection_integration') and trading_engine.protection_integration:
                trading_engine.protection_integration.reset_protections()

                logger.info("🛡️ 保护机制已通过API重置")

                return jsonify({
                    "success": True,
                    "message": "保护机制已重置",
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "保护系统未启用",
                    "timestamp": time.time()
                }), 400

        except Exception as e:
            logger.error(f"重置保护机制错误: {e}")
            return jsonify({
                "success": False,
                "error": "重置保护机制失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/protections/check', methods=['GET'])
    def check_trading_protection():
        """手动触发保护检查"""
        try:
            if hasattr(trading_engine, 'protection_integration') and trading_engine.protection_integration:
                can_trade = trading_engine.protection_integration.check_trading_protection()

                status = trading_engine.protection_integration.get_protection_status()

                return jsonify({
                    "success": True,
                    "can_trade": can_trade,
                    "status": status,
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": True,
                    "can_trade": True,  # 如果没有保护系统，默认为可以交易
                    "message": "保护系统未启用",
                    "timestamp": time.time()
                })

        except Exception as e:
            logger.error(f"保护检查错误: {e}")
            return jsonify({
                "success": False,
                "error": "保护检查失败",
                "message": str(e),
                "can_trade": False,  # 错误时停止交易
                "timestamp": time.time()
            }), 500

    # ========== 数据库保护日志API ==========

    @app.route('/api/v1/protections/database/logs', methods=['GET'])
    def get_database_protection_logs():
        """从数据库获取保护日志"""
        try:
            limit = int(request.args.get('limit', 100))
            protection_type = request.args.get('type')

            # 检查数据库可用性
            if not trading_engine.db_manager:
                return jsonify({
                    "success": False,
                    "error": "数据库未启用",
                    "timestamp": time.time()
                }), 400

            from integrations.database_extensions import ProtectionLogManager

            with trading_engine.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                logs = ProtectionLogManager.get_protection_logs(cursor, protection_type, limit)

                return jsonify({
                    "success": True,
                    "data": logs,
                    "count": len(logs),
                    "timestamp": time.time()
                })

        except Exception as e:
            logger.error(f"获取数据库保护日志错误: {e}")
            return jsonify({
                "success": False,
                "error": "获取保护日志失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    # ========== 保护机制统计API ==========

    @app.route('/api/v1/protections/stats', methods=['GET'])
    def get_protection_stats():
        """获取保护机制统计信息"""
        try:
            if not hasattr(trading_engine, 'protection_integration') or not trading_engine.protection_integration:
                return jsonify({
                    "success": False,
                    "error": "保护系统未启用",
                    "timestamp": time.time()
                }), 400

            protection_integration = trading_engine.protection_integration

            # 获取保护日志
            logs = protection_integration.get_protection_logs(1000)

            # 统计各类型保护触发的次数
            protection_stats = {}
            for log in logs:
                ptype = log.get('type', 'unknown')
                if ptype not in protection_stats:
                    protection_stats[ptype] = {
                        'count': 0,
                        'last_triggered': 0,
                        'total_duration': 0,
                        'stopped': False
                    }

                protection_stats[ptype]['count'] += 1

                triggered_at = log.get('triggered_at', 0)
                if triggered_at > protection_stats[ptype]['last_triggered']:
                    protection_stats[ptype]['last_triggered'] = triggered_at

                if log.get('stopped'):
                    protection_stats[ptype]['stopped'] = True

                duration = log.get('duration', 0)
                if duration:
                    protection_stats[ptype]['total_duration'] += duration

            # 计算平均持续时间
            for ptype, stats in protection_stats.items():
                if stats['count'] > 0:
                    stats['avg_duration'] = stats['total_duration'] / stats['count']
                else:
                    stats['avg_duration'] = 0

            # 当前保护状态
            current_status = protection_integration.get_protection_status()
            current_stopped = current_status['status']['is_trading_stopped']
            current_reason = current_status['status']['stop_reason']

            return jsonify({
                "success": True,
                "data": {
                    "current_status": {
                        "stopped": current_stopped,
                        "reason": current_reason,
                        "stop_until": current_status['status']['stop_until']
                    },
                    "statistics": protection_stats,
                    "total_triggers": len(logs),
                    "active_protections": sum(1 for stats in protection_stats.values() if stats['stopped'])
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"获取保护统计错误: {e}")
            return jsonify({
                "success": False,
                "error": "获取保护统计失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    logger.info("✅ 保护机制API路由已注册")
