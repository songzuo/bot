"""
Freqtrade工具模块API接口
为前端提供工具函数的RESTful API
"""

import time
import logging
from flask import jsonify, request
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


def register_utility_api_routes(app, data_service, trading_engine):
    """
    注册工具模块API路由
    """

    # ========== 数据格式化API ==========

    @app.route('/api/v1/tools/format/coin', methods=['POST'])
    def format_coin():
        """格式化加密货币数值"""
        try:
            data = request.get_json()
            value = data.get('value', 0)
            symbol = data.get('symbol', '')
            style = data.get('style', 'coin')
            decimals = data.get('decimals', 8)

            from integrations.utility_modules import fmt_coin, fmt_coin2

            if style == 'coin2':
                formatted = fmt_coin2(value, symbol)
            else:
                formatted = fmt_coin(value, symbol, decimals)

            return jsonify({
                "success": True,
                "data": {
                    "original": value,
                    "formatted": formatted,
                    "symbol": symbol,
                    "style": style
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"格式化货币错误: {e}")
            return jsonify({
                "success": False,
                "error": "格式化失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/tools/format/duration', methods=['POST'])
    def format_duration():
        """格式化时长"""
        try:
            data = request.get_json()
            seconds = data.get('seconds', 0)

            from integrations.utility_modules import format_duration

            formatted = format_duration(seconds)

            return jsonify({
                "success": True,
                "data": {
                    "seconds": seconds,
                    "formatted": formatted
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"格式化时长错误: {e}")
            return jsonify({
                "success": False,
                "error": "格式化失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    # ========== 时间处理API ==========

    @app.route('/api/v1/tools/time/now', methods=['GET'])
    def get_current_time():
        """获取当前时间"""
        try:
            from integrations.utility_modules import dt_now, dt_ts, format_ms_time

            now = dt_now()
            timestamp = dt_ts(now)
            formatted = format_ms_time(int(timestamp * 1000))

            return jsonify({
                "success": True,
                "data": {
                    "datetime": now.isoformat(),
                    "timestamp": timestamp,
                    "formatted": formatted
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"获取时间错误: {e}")
            return jsonify({
                "success": False,
                "error": "获取时间失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/tools/time/convert', methods=['POST'])
    def convert_time():
        """转换时间格式"""
        try:
            data = request.get_json()
            timestamp = data.get('timestamp')
            format_type = data.get('format_type', 'human')

            from integrations.utility_modules import (
                dt_from_ts, dt_humanize_delta, format_ms_time, format_date
            )

            if timestamp:
                # 从时间戳转换
                dt = dt_from_ts(float(timestamp))

                if format_type == 'human':
                    delta = time.time() - dt.timestamp()
                    result = dt_humanize_delta(delta)
                elif format_type == 'date':
                    result = format_date(dt)
                elif format_type == 'ms':
                    result = format_ms_time(int(dt.timestamp() * 1000))
                else:
                    result = dt.strftime('%Y-%m-%d %H:%M:%S')
            else:
                # 获取当前时间
                now = dt_now()
                delta = time.time() - now.timestamp()
                result = dt_humanize_delta(delta)

            return jsonify({
                "success": True,
                "data": {
                    "result": result,
                    "format_type": format_type,
                    "input": timestamp
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"转换时间错误: {e}")
            return jsonify({
                "success": False,
                "error": "时间转换失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    # ========== 高精度计算API ==========

    @app.route('/api/v1/tools/calculate', methods=['POST'])
    def calculate():
        """高精度计算"""
        try:
            data = request.get_json()
            a = data.get('a', 0)
            b = data.get('b', 0)
            operator = data.get('operator', '+')

            from integrations.utility_modules import Precise

            result = Precise(a)
            operand = Precise(b)

            if operator == '+':
                result = result + operand
            elif operator == '-':
                result = result - operand
            elif operator == '*':
                result = result * operand
            elif operator == '/':
                result = result / operand
            else:
                return jsonify({
                    "success": False,
                    "error": "不支持的操作符",
                    "message": f"操作符 {operator} 不支持",
                    "timestamp": time.time()
                }), 400

            return jsonify({
                "success": True,
                "data": {
                    "a": str(a),
                    "b": str(b),
                    "operator": operator,
                    "result": str(result),
                    "result_float": result.to_float()
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"计算错误: {e}")
            return jsonify({
                "success": False,
                "error": "计算失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/tools/calculate/stoploss', methods=['POST'])
    def calculate_stoploss():
        """计算止损价格"""
        try:
            data = request.get_json()
            open_stake = data.get('open_stake', 0)
            open_rate = data.get('open_rate', 0)
            stoploss = data.get('stoploss', 0.02)

            from integrations.utility_modules import stoploss_from_open

            stop_price = stoploss_from_open(open_stake, open_rate, stoploss)

            return jsonify({
                "success": True,
                "data": {
                    "open_stake": open_stake,
                    "open_rate": open_rate,
                    "stoploss": stoploss,
                    "stop_price": stop_price,
                    "loss_amount": (open_rate - stop_price) * (open_stake / open_rate)
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"计算止损错误: {e}")
            return jsonify({
                "success": False,
                "error": "计算止损失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    # ========== 验证工具API ==========

    @app.route('/api/v1/tools/validate/symbol', methods=['POST'])
    def validate_symbol_api():
        """验证交易对"""
        try:
            data = request.get_json()
            symbol = data.get('symbol', '')

            from integrations.utility_modules import validate_symbol

            is_valid = validate_symbol(symbol)

            return jsonify({
                "success": True,
                "data": {
                    "symbol": symbol,
                    "valid": is_valid
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"验证交易对错误: {e}")
            return jsonify({
                "success": False,
                "error": "验证失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/tools/validate/timeframe', methods=['POST'])
    def validate_timeframe_api():
        """验证时间框架"""
        try:
            data = request.get_json()
            timeframe = data.get('timeframe', '')

            from integrations.utility_modules import validate_timeframe

            is_valid = validate_timeframe(timeframe)

            # 提供建议的时间框架
            valid_timeframes = [
                '1m', '3m', '5m', '15m', '30m', '1h', '2h', '4h', '6h', '8h', '12h',
                '1d', '3d', '1w', '1M'
            ]

            return jsonify({
                "success": True,
                "data": {
                    "timeframe": timeframe,
                    "valid": is_valid,
                    "suggestions": valid_timeframes
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"验证时间框架错误: {e}")
            return jsonify({
                "success": False,
                "error": "验证失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/tools/validate/number', methods=['POST'])
    def validate_number_api():
        """验证数值"""
        try:
            data = request.get_json()
            value = data.get('value', 0)
            min_val = data.get('min_val')
            max_val = data.get('max_val')

            from integrations.utility_modules import validate_numeric

            is_valid = validate_numeric(value, min_val, max_val)

            return jsonify({
                "success": True,
                "data": {
                    "value": value,
                    "min": min_val,
                    "max": max_val,
                    "valid": is_valid
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"验证数值错误: {e}")
            return jsonify({
                "success": False,
                "error": "验证失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    # ========== 配置处理API ==========

    @app.route('/api/v1/tools/config/sanitize', methods=['POST'])
    def sanitize_config_api():
        """清理配置敏感信息"""
        try:
            data = request.get_json()

            from integrations.utility_modules import sanitize_config

            sanitized = sanitize_config(data)

            return jsonify({
                "success": True,
                "data": {
                    "original_keys": list(data.keys()),
                    "sanitized_keys": list(sanitized.keys()),
                    "sanitized_config": sanitized
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"清理配置错误: {e}")
            return jsonify({
                "success": False,
                "error": "清理配置失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    # ========== 数据处理API ==========

    @app.route('/api/v1/tools/data/merge', methods=['POST'])
    def merge_data():
        """深度合并数据"""
        try:
            data = request.get_json()
            dict1 = data.get('dict1', {})
            dict2 = data.get('dict2', {})

            from integrations.utility_modules import deep_merge_dicts

            merged = deep_merge_dicts(dict1, dict2)

            return jsonify({
                "success": True,
                "data": {
                    "dict1": dict1,
                    "dict2": dict2,
                    "merged": merged
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"合并数据错误: {e}")
            return jsonify({
                "success": False,
                "error": "合并数据失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/tools/data/safe-fallback', methods=['POST'])
    def safe_fallback():
        """安全获取值"""
        try:
            data = request.get_json()
            value = data.get('value')
            fallback = data.get('fallback', None)

            from integrations.utility_modules import safe_value_fallback

            result = safe_value_fallback(value, fallback)

            return jsonify({
                "success": True,
                "data": {
                    "original_value": value,
                    "fallback": fallback,
                    "result": result
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"安全获取值错误: {e}")
            return jsonify({
                "success": False,
                "error": "获取值失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    # ========== 工具模块信息API ==========

    @app.route('/api/v1/tools/info', methods=['GET'])
    def get_tools_info():
        """获取工具模块信息"""
        try:
            from integrations.utility_modules import __all__

            tools_info = {
                "time_tools": [
                    {"name": "dt_now", "description": "获取当前UTC时间"},
                    {"name": "dt_ts", "description": "datetime转时间戳"},
                    {"name": "dt_from_ts", "description": "时间戳转datetime"},
                    {"name": "format_ms_time", "description": "格式化毫秒时间"},
                    {"name": "format_date", "description": "格式化日期"},
                    {"name": "dt_humanize_delta", "description": "时间差人性化"}
                ],
                "format_tools": [
                    {"name": "fmt_coin", "description": "格式化加密货币数值"},
                    {"name": "fmt_coin2", "description": "格式化加密货币数值（千分位）"},
                    {"name": "decimals_per_coin", "description": "获取币种小数位数"},
                    {"name": "round_value", "description": "舍入数值"},
                    {"name": "format_duration", "description": "格式化时长"}
                ],
                "calculate_tools": [
                    {"name": "Precise", "description": "高精度计算类"},
                    {"name": "stoploss_from_open", "description": "计算止损价格"},
                    {"name": "measure_time", "description": "测量执行时间"}
                ],
                "validate_tools": [
                    {"name": "validate_symbol", "description": "验证交易对格式"},
                    {"name": "validate_timeframe", "description": "验证时间框架"},
                    {"name": "validate_numeric", "description": "验证数值范围"}
                ],
                "config_tools": [
                    {"name": "sanitize_config", "description": "清理配置敏感信息"},
                    {"name": "deep_merge_dicts", "description": "深度合并字典"},
                    {"name": "safe_value_fallback", "description": "安全获取值"}
                ]
            }

            return jsonify({
                "success": True,
                "data": {
                    "total_tools": len(__all__),
                    "categories": tools_info,
                    "version": "1.0.0"
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"获取工具信息错误: {e}")
            return jsonify({
                "success": False,
                "error": "获取信息失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    # ========== 批量工具操作API ==========

    @app.route('/api/v1/tools/batch/format', methods=['POST'])
    def batch_format():
        """批量格式化数据"""
        try:
            data = request.get_json()
            items = data.get('items', [])

            results = []

            from integrations.utility_modules import fmt_coin, format_duration

            for item in items:
                item_type = item.get('type')

                if item_type == 'coin':
                    value = item.get('value', 0)
                    symbol = item.get('symbol', '')
                    formatted = fmt_coin(value, symbol)
                elif item_type == 'duration':
                    seconds = item.get('seconds', 0)
                    formatted = format_duration(seconds)
                else:
                    formatted = str(item.get('value', ''))

                results.append({
                    "original": item,
                    "formatted": formatted
                })

            return jsonify({
                "success": True,
                "data": {
                    "total": len(items),
                    "results": results
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"批量格式化错误: {e}")
            return jsonify({
                "success": False,
                "error": "批量格式化失败",
                "message": str(e),
                "timestamp": time.time()
            }), 500

    logger.info("✅ 工具模块API路由已注册")


if __name__ == "__main__":
    # 测试API路由
    from flask import Flask

    app = Flask(__name__)

    # 这里可以添加测试代码
    print("工具模块API已准备就绪")
