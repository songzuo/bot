"""
API路由模块
定义所有RESTful API端点
"""

import time
import sys
import logging
from flask import jsonify, request
from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine
from models import FundTransaction, TradingSignal

# Freqtrade集成功能
try:
    from integrations.protection_api import register_protection_api_routes
    INTEGRATION_PROTECTIONS_AVAILABLE = True
except ImportError:
    INTEGRATION_PROTECTIONS_AVAILABLE = False

logger = logging.getLogger(__name__)

# 全局配置：禁用手动开仓，仅允许策略自动开仓
MANUAL_OPEN_ENABLED = True


def register_api_routes(app: 'Flask', data_service: IntelligentRealDataService, trading_engine: IntelligentTradingEngine):
    """
    注册所有API路由
    """
    # 🔥 强制调试输出
    import sys
    import os
    import time
    print(f"\n\n{'='*80}", flush=True)
    print(f"[REGISTER-CALL] register_api_routes 被调用！时间: {time.time()}", flush=True)
    print(f"[REGISTER-CALL] 工作目录: {os.getcwd()}", flush=True)
    print(f"[REGISTER-CALL] Python路径: {sys.path[0]}", flush=True)
    print(f"[REGISTER-CALL] trading_engine实例ID: {id(trading_engine)}", flush=True)
    print(f"{'='*80}\n", flush=True)

    # 关键调试：打印传递给API路由的trading_engine实例信息
    logger.info(f"[API-REGISTER] 注册API路由，trading_engine实例ID: {id(trading_engine)}")
    logger.info(f"[REGISTER] trading_engine.db_manager: {trading_engine.db_manager}")
    logger.info(f"[REGISTER] trading_engine.account_balance: {trading_engine.account_balance}")
    logger.info(f"[REGISTER] trading_engine初始fund_transactions数量: {len(trading_engine.fund_transactions)}")

    # ========== 市场数据API ==========

    @app.route('/api/v1/market/prices', methods=['GET'])
    def get_all_prices():
        """获取所有交易对的当前价格"""
        try:
            data_service.update_market_data()
            all_data = data_service.get_all_market_data()

            return jsonify({
                "success": True,
                "data": all_data,
                "source": "intelligent_real_data",
                "timestamp": time.time(),
                "data_type": "real_market_prices",
                "update_interval": "30_seconds",
                "note": "多源聚合智能数据服务"
            })
        except Exception as e:
            logger.error(f"获取价格数据时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/market/history', methods=['GET'])
    def get_historical_data():
        """获取历史数据"""
        try:
            symbol = request.args.get('symbol', 'BTC/USDT')
            limit = int(request.args.get('limit', 100))

            data = data_service.get_historical_data(symbol, limit)

            return jsonify({
                "success": True,
                "symbol": symbol,
                "data": data,
                "count": len(data),
                "timestamp": time.time(),
                "source": "intelligent_real_data"
            })
        except Exception as e:
            logger.error(f"获取历史数据时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/market/ticker/<symbol>', methods=['GET'])
    def get_ticker(symbol):
        """获取单个交易对的ticker数据"""
        try:
            # 修复路径转换逻辑
            if '/' not in symbol:
                if '_' in symbol:
                    symbol = symbol.replace('_', '/')
                elif symbol.endswith('USDT'):
                    symbol = symbol.replace('USDT', '/USDT')
                else:
                    symbol += '/USDT'

            data = data_service.get_market_data(symbol)

            if data:
                return jsonify({
                    "success": True,
                    "data": data,
                    "timestamp": time.time(),
                    "source": "intelligent_real_data"
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "交易对未找到",
                    "symbol": symbol,
                    "available_pairs": list(data_service.market_data.keys())
                }), 404

        except Exception as e:
            logger.error(f"获取ticker数据时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/market/stats', methods=['GET'])
    def get_market_stats():
        """获取市场统计数据"""
        try:
            stats = data_service.get_market_stats()

            return jsonify({
                "success": True,
                "data": stats,
                "timestamp": time.time(),
                "source": "intelligent_real_data"
            })
        except Exception as e:
            logger.error(f"获取市场统计时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/pairs', methods=['GET'])
    def get_pairs():
        """获取所有可用的交易对"""
        try:
            all_data = data_service.get_all_market_data()
            pairs = list(all_data.keys())

            return jsonify({
                "success": True,
                "data": {
                    "pairs": pairs,
                    "count": len(pairs),
                    "active_pairs": len(pairs)
                },
                "timestamp": time.time(),
                "source": "intelligent_real_data"
            })
        except Exception as e:
            logger.error(f"获取交易对列表时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    # ========== 策略管理API ==========

    @app.route('/api/v1/strategy/status', methods=['GET'])
    def get_strategy_status():
        """获取策略状态"""
        return jsonify({
            "success": True,
            "data": {
                "strategy_name": "ExternalDataStrategy",
                "status": "running",
                "enabled_pairs": list(data_service.market_data.keys()),
                "last_update": data_service.get_market_stats()['last_update'],
                "data_source": "intelligent_real_data",
                "auto_trading": trading_engine.is_running,  # 显示实际运行状态
                "paper_trading": True,
                "data_quality": "intelligent_real_time",
                "auto_execution": "24小时不间断运行",
                "performance": {
                    "total_trades": len(trading_engine.trading_history),
                    "win_rate": 0.0,
                    "profit_loss": trading_engine.total_pnl,
                    "sharpe_ratio": 0.0
                }
            },
            "timestamp": time.time()
        })

    # ========== 智能交易API ==========

    @app.route('/api/v1/trading/start', methods=['POST'])
    def start_trading():
        """启动智能交易"""
        try:
            success, message = trading_engine.start_trading()
            return jsonify({
                "success": success,
                "message": message,
                "mode": "paper_trading",
                "data_source": "intelligent_real_data",
                "features": [
                    "做多做空双向交易",
                    f"杠杆支持 (1x-{trading_engine.leverage_limits[trading_engine.strategy_mode]}x)",
                    "56个主流币种",
                    "宽松交易条件",
                    "24小时自动运行"
                ],
                "timestamp": time.time()
            })
        except Exception as e:
            return jsonify({
                "success": False,
                "error": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/trading/stop', methods=['POST'])
    def stop_trading():
        """停止交易"""
        try:
            success, message = trading_engine.stop_trading()
            return jsonify({
                "success": success,
                "message": message,
                "timestamp": time.time()
            })
        except Exception as e:
            return jsonify({
                "success": False,
                "error": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/trading/mode/set', methods=['POST'])
    def set_trading_mode():
        """设置策略模式"""
        try:
            data = request.get_json()
            mode = data.get('mode')
            valid_modes = ['conservative', 'moderate', 'aggressive']

            if mode not in valid_modes:
                return jsonify({
                    "success": False,
                    "error": f"无效的模式。有效模式: {valid_modes}"
                }), 400

            success = trading_engine.set_strategy_mode(mode)
            if success:
                return jsonify({
                    "success": True,
                    "message": f"策略模式已设置为: {mode}",
                    "mode": mode,
                    "max_leverage": trading_engine.leverage_limits[mode],
                    "features": {
                        'conservative': '3x杠杆，低风险',
                        'moderate': '5x杠杆，中等风险',
                        'aggressive': '10x杠杆，高风险高收益'
                    }[mode],
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "设置模式失败"
                }), 500

        except Exception as e:
            return jsonify({
                "success": False,
                "error": str(e)
            }), 500

    @app.route('/api/v1/trading/emergency-close', methods=['POST'])
    def emergency_close_all():
        """紧急平仓所有仓位 - 增强版本，确保仓位被完全清除"""
        try:
            # 记录操作开始
            logger.info("🚨 API调用紧急平仓功能")
            initial_positions = len(trading_engine.positions)
            logger.info(f"紧急平仓前仓位数量: {initial_positions}")
            
            # 调用交易引擎的紧急平仓方法
            closed_count, failed_count = trading_engine.emergency_close_all()
            
            # 验证并处理可能的残留仓位
            remaining_positions = len(trading_engine.positions)
            if remaining_positions > 0:
                logger.warning(f"⚠️ 紧急平仓后仍有{remaining_positions}个仓位未清除，执行强制清理")
                
                # 尝试强制清理残留仓位
                for symbol in list(trading_engine.positions.keys()):
                    try:
                        position = trading_engine.positions[symbol]
                        logger.warning(f"  强制清理仓位: {symbol}")
                        trading_engine._close_position(symbol, 'emergency_close_forced', position.current_price)
                    except Exception as e:
                        logger.error(f"  强制清理失败: {symbol}, 错误: {e}")
                
                # 再次保存到数据库
                trading_engine.save_to_database()
                remaining_positions_after = len(trading_engine.positions)
                logger.info(f"强制清理后剩余仓位: {remaining_positions_after}")
            
            # 最终状态检查
            final_positions = len(trading_engine.positions)
            success = final_positions == 0
            
            logger.info(f"✅ 紧急平仓操作完成: 成功{closed_count}个, 失败{failed_count}个, 最终剩余{final_positions}个")
            
            return jsonify({
                "success": success,
                "message": "紧急平仓操作完成",
                "initial_positions": initial_positions,
                "closed_positions": closed_count,
                "failed_positions": failed_count,
                "remaining_positions": final_positions,
                "timestamp": time.time()
            })
        except Exception as e:
            logger.error(f"❌ 紧急平仓API调用失败: {e}")
            import traceback
            traceback.print_exc()
            return jsonify({
                "success": False,
                "error": str(e),
                "timestamp": time.time()
            }), 500

    @app.route('/api/v1/trading/positions/detail', methods=['GET'])
    def get_positions_detail():
        """获取详细仓位信息"""
        try:
            positions_list = []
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
                    'liquidation_price': position.liquidation_price,
                    'entry_time': position.entry_time,
                    'pnl_percentage': (position.unrealized_pnl / position.margin_used * 100) if position.margin_used > 0 else 0
                })

            return jsonify({
                "success": True,
                "data": {
                    "positions": positions_list,
                    "total_count": len(positions_list),
                    "total_unrealized_pnl": sum(pos['unrealized_pnl'] for pos in positions_list),
                    "total_margin_used": sum(pos['margin_used'] for pos in positions_list)
                },
                "timestamp": time.time()
            })

        except Exception as e:
            return jsonify({
                "success": False,
                "error": str(e)
            }), 500

    @app.route('/api/v1/trading/history', methods=['GET'])
    def get_trading_history():
        """获取交易历史 - 从数据库直接获取，支持分页"""
        print("🔥 API CALLED: get_trading_history")  # 调试信息
        try:
            page = request.args.get('page', 1, type=int)
            limit = request.args.get('limit', 200, type=int)

            # 🔥 修复：从数据库直接获取交易历史，而不是从内存
            if trading_engine.db_manager:
                try:
                    with trading_engine.db_manager.get_connection() as conn:
                        cursor = conn.cursor()

                        # 获取总记录数
                        cursor.execute("SELECT COUNT(*) FROM trades")
                        total_trades = cursor.fetchone()[0]

                        # 计算分页
                        total_pages = (total_trades + limit - 1) // limit if limit > 0 else 1
                        offset = (page - 1) * limit

                        # 获取分页数据
                        cursor.execute("""
                            SELECT id, symbol, side, size, entry_price, current_price, leverage,
                                   unrealized_pnl, realized_pnl, entry_time, exit_time, status,
                                   margin_used, liquidation_price, stop_loss, take_profit,
                                   fee_open, fee_close, exchange, open_trade_value, max_rate,
                                   min_rate, max_stake_amount, strategy, enter_tag, exit_reason,
                                   created_at, updated_at
                            FROM trades
                            ORDER BY created_at DESC
                            LIMIT ? OFFSET ?
                        """, (limit, offset))

                        rows = cursor.fetchall()

                        # 转换为标准格式
                        history = []
                        for row in rows:
                            # 判断是开仓还是平仓
                            action = 'close_position' if row[10] else 'open_position'  # exit_time存在则为平仓

                            history.append({
                                'id': row[0],
                                'timestamp': row[26] if row[26] else row[9],  # 优先使用created_at，其次entry_time
                                'action': action,
                                'symbol': row[1],
                                'side': row[2],
                                'size': row[3],
                                'entry_price': row[4],
                                'exit_price': row[10] if row[10] else None,
                                'current_price': row[5],
                                'leverage': row[6],
                                'unrealized_pnl': row[7],
                                'pnl': row[8],  # realized_pnl
                                'fee': row[16] + row[17] if row[16] and row[17] else 0,  # fee_open + fee_close
                                'margin_used': row[12],
                                'liquidation_price': row[13],
                                'stop_loss': row[14],
                                'take_profit': row[15],
                                'exchange': row[18],
                                'open_trade_value': row[19],
                                'strategy': row[22],
                                'enter_tag': row[23],
                                'exit_reason': row[24],
                                'status': row[11]
                            })

                        logger.info(f"✅ 从数据库获取历史: 第{page}页，{len(history)}条记录，总计{total_trades}条")

                        return jsonify({
                            "success": True,
                            "data": {
                                "history": history,
                                "pagination": {
                                    "page": page,
                                    "limit": limit,
                                    "total_trades": total_trades,
                                    "total_pages": total_pages,
                                    "has_next": page < total_pages,
                                    "has_prev": page > 1
                                },
                                "current_positions": len(trading_engine.positions),
                                "total_pnl": trading_engine.total_pnl
                            },
                            "timestamp": time.time(),
                            "source": "database_direct"
                        })

                except Exception as e:
                    logger.error(f"从数据库获取失败: {e}")
                    import traceback
                    traceback.print_exc()

            # 🔄 兼容旧版本：如果没有数据库管理器，从trading_engine获取
            total_trades = len(trading_engine.trading_history)
            total_pages = (total_trades + limit - 1) // limit if limit > 0 else 1
            offset = (page - 1) * limit

            if limit > 0:
                sorted_history = sorted(trading_engine.trading_history, key=lambda x: x.get('timestamp', 0), reverse=True)
                start_idx = offset
                end_idx = min(offset + limit, total_trades)
                history = sorted_history[start_idx:end_idx]
                logger.info(f"⚠️ 从trading_engine获取历史: 第{page}页，{len(history)}条记录（兼容模式）")
            else:
                history = sorted(trading_engine.trading_history, key=lambda x: x.get('timestamp', 0), reverse=True)

            return jsonify({
                "success": True,
                "data": {
                    "history": history,
                    "pagination": {
                        "page": page,
                        "limit": limit,
                        "total_trades": total_trades,
                        "total_pages": total_pages,
                        "has_next": page < total_pages,
                        "has_prev": page > 1
                    },
                    "current_positions": len(trading_engine.positions),
                    "total_pnl": trading_engine.total_pnl
                },
                "timestamp": time.time(),
                "source": "trading_engine_compat"
            })

        except Exception as e:
            logger.error(f"获取交易历史失败: {e}")
            import traceback
            traceback.print_exc()
            return jsonify({
                "success": False,
                "error": str(e)
            }), 500

    # ========== 账户和仓位管理API ==========

    @app.route('/api/v1/account/balance', methods=['GET'])
def get_account_balance():
    """
    获取账户余额和盈亏统计 - 增强版：确保精度和前端兼容性
    """
    try:
        # 先执行保证金一致性检查
        trading_engine._verify_margin_consistency()
        
        # 🔥 关键修复：追踪API使用的实例ID
        logger.info(f"[API追踪] get_account_balance - trading_engine ID: {id(trading_engine)}")
        logger.info(f"[API追踪] trading_engine.account_balance: {trading_engine.account_balance}")
        logger.info(f"[API追踪] trading_engine.is_running: {trading_engine.is_running}")

        # 使用交易引擎获取真实账户数据
        account_data = trading_engine.get_account_summary()
        
        # 确保所有数值精度一致，统一四舍五入到两位小数
        enhanced_data = {
            "account_balance": round(account_data.get('account_balance', 0), 2),
            "available_funds": round(account_data.get('available_funds', 0), 2),
            "total_margin_used": round(account_data.get('total_margin_used', 0), 2),
            "total_unrealized_pnl": round(account_data.get('total_unrealized_pnl', 0), 2),
            "total_pnl": round(account_data.get('total_pnl', 0), 2),
            "positions_count": account_data.get('positions_count', 0),
            "positions": account_data.get('positions', []),
            "trading_history": account_data.get('trading_history', [])[-50:],  # 限制历史记录数量
            "engine_status": account_data.get('engine_status', 'unknown'),
            "source": account_data.get('source', 'intelligent_trading_engine_v2'),
            # 添加额外的兼容性字段
            "total_balance": round(account_data.get('total_balance', 0), 2),  # 包含未实现盈亏的总余额
            "margin_ratio": 0,  # 默认值
            "margin_usage": 0  # 保证金使用率
        }
        
        # 计算保证金使用率
        if enhanced_data["account_balance"] > 0:
            enhanced_data["margin_ratio"] = round((enhanced_data["total_margin_used"] / enhanced_data["account_balance"]) * 100, 2)
            enhanced_data["margin_usage"] = enhanced_data["margin_ratio"]
        
        logger.debug(f"API返回账户余额: 可用={enhanced_data['available_funds']}, 保证金={enhanced_data['total_margin_used']}, 仓位数={enhanced_data['positions_count']}")
        
        return jsonify({
            "success": True,
            "data": enhanced_data,
            "timestamp": time.time(),
            "source": "intelligent_trading_engine_v2"
        })
    except Exception as e:
        logger.error(f"获取账户余额时发生错误: {e}")
        import traceback
        traceback.print_exc()
        
        # 返回基本安全数据，确保前端能正确显示
        try:
            safe_data = {
                "account_balance": round(trading_engine.account_balance, 2),
                "available_funds": round(trading_engine.available_balance, 2),
                "total_margin_used": 0,
                "total_unrealized_pnl": 0,
                "total_pnl": 0,
                "positions_count": 0,
                "positions": [],
                "trading_history": [],
                "engine_status": "error",
                "source": "error_recovery",
                "total_balance": round(trading_engine.account_balance, 2),
                "margin_ratio": 0,
                "margin_usage": 0,
                "error": str(e)
            }
        except:
            safe_data = {
                "error": "无法获取账户数据",
                "engine_status": "error",
                "source": "critical_failure"
            }
            
        return jsonify({
            "success": False,
            "data": safe_data,
            "timestamp": time.time()
        }), 200  # 返回200而不是500，确保前端能接收到基本数据

    @app.route('/api/v1/account/clear-history', methods=['POST'])
    def clear_trading_history():
        """清理交易历史记录 - 用于修复数据错误"""
        try:
            # 调用交易引擎的清理方法
            success = trading_engine.clear_trading_history()
            if success:
                return jsonify({
                    "success": True,
                    "message": "交易历史清理完成",
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "清理失败"
                }), 500
        except Exception as e:
            logger.error(f"清理交易历史时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/positions', methods=['GET'])
    def get_positions():
        """获取所有仓位信息和盈亏"""
        try:
            # 调试信息：输出trading_engine状态
            logger.info(f"🔍 DEBUG: trading_engine.positions长度: {len(trading_engine.positions)}")
            logger.info(f"🔍 DEBUG: trading_engine.available_balance: {trading_engine.available_balance}")
            logger.info(f"🔍 DEBUG: trading_engine.is_running: {trading_engine.is_running}")

            # 从正确的数据源获取仓位信息：trading_engine.positions
            positions_list = []
            total_unrealized_pnl = 0.0
            total_realized_pnl = 0.0

            for symbol, position in trading_engine.positions.items():
                position_data = {
                    'symbol': symbol,
                    'side': position.side,
                    'size': position.size,
                    'entry_price': position.entry_price,
                    'current_price': position.current_price,
                    'leverage': position.leverage,
                    'unrealized_pnl': position.unrealized_pnl,
                    'realized_pnl': position.realized_pnl,
                    'stop_loss': getattr(position, 'stop_loss', 0.0),
                    'take_profit': getattr(position, 'take_profit', 0.0),
                    'status': getattr(position, 'status', 'open'),
                    'entry_time': getattr(position, 'entry_time', time.time()),
                    'exit_time': getattr(position, 'exit_time', None)
                }
                positions_list.append(position_data)
                total_unrealized_pnl += position.unrealized_pnl
                total_realized_pnl += position.realized_pnl

            positions_data = {
                'total_positions': len(trading_engine.positions),
                'open_positions': len(trading_engine.positions),
                'closed_positions': 0,  # 当前版本只显示开仓仓位
                'positions': positions_list,
                'total_unrealized_pnl': total_unrealized_pnl,
                'total_realized_pnl': total_realized_pnl,
                'recent_closed': [],  # 可以从trading_engine.trading_history获取
                'debug_info': {
                    'available_balance': trading_engine.available_balance,
                    'is_running': trading_engine.is_running,
                    'positions_count': len(trading_engine.positions)
                }
            }

            return jsonify({
                "success": True,
                "data": positions_data,
                "timestamp": time.time(),
                "source": "intelligent_trading_engine"
            })
        except Exception as e:
            logger.error(f"获取仓位信息时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/trades/history', methods=['GET'])
    def get_trade_history():
        """获取历史交易记录"""
        try:
            limit = int(request.args.get('limit', 50))
            trade_data = data_service.get_trade_history(limit)
            return jsonify({
                "success": True,
                "data": trade_data,
                "count": len(trade_data),
                "timestamp": time.time(),
                "source": "intelligent_trading_system"
            })
        except Exception as e:
            logger.error(f"获取交易历史时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/positions/open', methods=['POST'])
    def open_position():
        """开仓（经交易引擎执行，确保风控与持仓一致）"""
        try:
            # 明确禁止手动开仓，统一通过策略自动执行
            if not MANUAL_OPEN_ENABLED:
                return jsonify({
                    "success": False,
                    "error": "已禁用手动开仓",
                    "message": "请启动策略后，由系统根据信号自动开仓",
                    "strategy_auto": True
                }), 403

            data = request.get_json()
            symbol = data.get('symbol')
            side = data.get('side')  # 'long' or 'short'
            size = float(data.get('size'))
            leverage = float(data.get('leverage', 1.0))

            if not symbol or not side or size <= 0:
                return jsonify({
                    "success": False,
                    "error": "参数错误",
                    "message": "symbol, side, size 必填且 size>0"
                }), 400

            # 获取当前价格
            market_data = data_service.get_market_data(symbol)
            if not market_data:
                return jsonify({
                    "success": False,
                    "error": "交易对未找到",
                    "symbol": symbol
                }), 404

            entry_price = market_data['price']

            # 构建交易信号，交由交易引擎统一处理（含风控/资金/持仓/数据库）
            signal = TradingSignal(
                symbol=symbol,
                signal_type='long' if side == 'long' else 'short',
                confidence=0.8,  # 手工开仓默认较高置信度
                entry_price=entry_price,
                stop_loss=entry_price * (1 - trading_engine.risk_settings['stop_loss_percentage']) if side == 'long' else entry_price * (1 + trading_engine.risk_settings['stop_loss_percentage']),
                take_profit=entry_price * (1 + trading_engine.risk_settings['stop_loss_percentage'] * trading_engine.risk_settings['take_profit_ratio']) if side == 'long' else entry_price * (1 - trading_engine.risk_settings['stop_loss_percentage'] * trading_engine.risk_settings['take_profit_ratio']),
                leverage=leverage,
                timestamp=time.time(),
                reason='manual_open_request'
            )

            success = trading_engine.execute_signal(signal, entry_price)
            if not success:
                return jsonify({
                    "success": False,
                    "error": "开仓被风控或余额限制拒绝",
                    "details": {
                        "available_balance": trading_engine.available_balance,
                        "open_positions": len(trading_engine.positions),
                        "max_total_positions": trading_engine.risk_settings.get('max_total_positions')
                    }
                }), 400

            pos = trading_engine.positions.get(symbol)
            return jsonify({
                "success": True,
                "message": f"成功开仓 {symbol} {side} {size}",
                "data": {
                    'symbol': symbol,
                    'side': side,
                    'size': pos.size if pos else size,
                    'entry_price': entry_price,
                    'leverage': leverage,
                    'status': pos.status if pos else 'open'
                },
                "timestamp": time.time()
            })

        except Exception as e:
            logger.error(f"开仓时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/trading/close-position', methods=['POST'])
    def close_position_v1():
        """平仓 - 专门为前端dashboard.html提供的接口 - 支持失败时强制移除错误仓位"""
        try:
            data = request.get_json()
            if not data or 'symbol' not in data:
                return jsonify({
                    "success": False,
                    "error": "缺少symbol参数",
                    "message": "请提供要平仓的交易对symbol"
                }), 400

            symbol = data.get('symbol')
            logger.info(f"API平仓请求: {symbol}")

            # 首先尝试正常平仓
            normal_success = trading_engine.close_position(symbol, reason='manual_close')

            # 如果正常平仓失败，则启用强制移除功能再次尝试
            if not normal_success:
                logger.warning(f"正常平仓失败，尝试强制移除错误仓位: {symbol}")
                force_success = trading_engine.close_position(symbol, reason='manual_close', force_remove=True)
            else:
                force_success = False

            if normal_success or force_success:
                # 检查是否是强制移除成功
                if force_success:
                    message = f"成功强制移除错误仓位: {symbol}"
                else:
                    message = f"成功平仓 {symbol}"
                
                # 🔥 关键修复：API层面再次确认保证金一致性
                trading_engine._verify_margin_consistency()
                
                return jsonify({
                    "success": True,
                    "message": message,
                    "symbol": symbol,
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": f"平仓失败: {symbol}",
                    "symbol": symbol
                }), 500

        except Exception as e:
            logger.error(f"平仓时发生错误: {e}")
            import traceback
            traceback.print_exc()
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/positions/close/<path:position_id>', methods=['POST'])
    def close_position(position_id):
        """
        平仓 - 增强版：支持symbol或position_id，实现三级清理策略和精确保证金处理
        1. 正常平仓
        2. 强制移除
        3. 紧急内存清理
        确保100%清理异常仓位并保持保证金一致性
        """
        symbol = None
        try:
            # 解析请求体获取额外参数
            data = request.get_json() or {}
            request_symbol = data.get('symbol')
            
            # 优先使用请求体中的symbol
            if request_symbol:
                logger.info(f"[API] 使用请求体中的symbol: {request_symbol}")
                symbol = request_symbol
            # 尝试直接作为symbol使用
            elif position_id in trading_engine.positions:
                logger.info(f"[API] position_id直接匹配仓位: {position_id}")
                symbol = position_id
            else:
                # 如果不是symbol，尝试从数据库查询
                if trading_engine.db_manager:
                    try:
                        with trading_engine.db_manager.get_connection() as conn:
                            cursor = conn.cursor()
                            # 查找最近的开放交易
                            cursor.execute("""
                                SELECT symbol FROM trades
                                WHERE status = 'open' AND symbol LIKE ?
                                ORDER BY created_at DESC
                                LIMIT 1
                            """, (f"%{position_id}%",))
                            row = cursor.fetchone()
                            if row:
                                symbol = row[0]
                                logger.info(f"[API] 从数据库查询到symbol: {symbol}")
                    except Exception as e:
                        logger.error(f"查询symbol失败: {e}")
                
                # 如果数据库查询失败，尝试直接使用position_id作为symbol
                if not symbol:
                    symbol = position_id
                    logger.info(f"[API] 直接使用position_id作为symbol: {symbol}")

            # 验证symbol
            if not symbol or (symbol not in trading_engine.positions and hasattr(trading_engine, 'positions')):
                available_positions = list(trading_engine.positions.keys()) if hasattr(trading_engine, 'positions') else []
                logger.warning(f"[API] 未找到仓位: {symbol}, 可用仓位: {available_positions}")
                return jsonify({
                    "success": False,
                    "error": f"未找到仓位: {symbol}",
                    "available_positions": available_positions,
                    "position_id_received": position_id
                }), 404

            # 记录完整操作日志
            logger.info(f"[API] 开始平仓操作: position_id={position_id}, determined_symbol={symbol}")
            operation_start = time.time()
            
            # 初始化结果跟踪
            close_type = 'unknown'
            
            # 第一阶段：正常平仓
            logger.info(f"[API] 第一阶段：尝试正常平仓 {symbol}")
            try:
                normal_success = trading_engine.close_position(symbol, reason='manual_close')
                
                # 检查仓位是否已被移除
                position_removed = symbol not in trading_engine.positions
                
                if normal_success and position_removed:
                    logger.info(f"[API] 正常平仓成功: {symbol}")
                    close_type = 'normal_close'
                    
                    # 记录最后平仓时间，防止重复建仓（两小时防重复机制）
                    if hasattr(trading_engine, 'last_position_time'):
                        trading_engine.last_position_time[symbol] = time.time() + 7200  # +2小时
                        logger.info(f"[API] 记录平仓时间，禁止{symbol}在2小时内重复建仓")
                    
                    # 确保保证金精度控制
                    if hasattr(trading_engine, 'available_balance'):
                        trading_engine.available_balance = round(trading_engine.available_balance, 2)
                else:
                    logger.warning(f"[API] 正常平仓失败或仓位仍存在，进入第二阶段")
                    # 进入第二阶段
                    normal_success = False
            except Exception as normal_error:
                logger.error(f"[API] 正常平仓异常: {symbol}, 错误: {normal_error}")
                normal_success = False
            
            # 第二阶段：强制移除
            if not normal_success:
                logger.warning(f"[API] 第二阶段：尝试强制移除错误仓位: {symbol}")
                try:
                    force_success = trading_engine.close_position(symbol, reason='manual_close', force_remove=True)
                    position_removed = symbol not in trading_engine.positions
                    
                    if force_success and position_removed:
                        logger.warning(f"[API] 强制移除成功: {symbol}")
                        close_type = 'force_remove'
                        normal_success = True
                        
                        # 记录最后平仓时间，防止重复建仓（两小时防重复机制）
                        if hasattr(trading_engine, 'last_position_time'):
                            trading_engine.last_position_time[symbol] = time.time() + 7200  # +2小时
                            logger.info(f"[API] 记录强制移除时间，禁止{symbol}在2小时内重复建仓")
                        
                        # 确保保证金精度控制
                        if hasattr(trading_engine, 'available_balance'):
                            trading_engine.available_balance = round(trading_engine.available_balance, 2)
                    else:
                        logger.error(f"[API] 强制移除失败，进入第三阶段")
                except Exception as force_error:
                    logger.error(f"[API] 强制移除异常: {symbol}, 错误: {force_error}")
            
            # 第三阶段：紧急内存清理 - 作为最后的补救措施
            if not normal_success and symbol in trading_engine.positions:
                logger.error(f"[API] 第三阶段：执行紧急内存清理 {symbol}")
                try:
                    position = trading_engine.positions[symbol]
                    
                    # 记录清理前的保证金状态
                    pre_cleanup_balance = getattr(trading_engine, 'available_balance', 0)
                    margin_used = round(getattr(position, 'margin_used', 0), 2)  # 确保精度
                    
                    # 安全释放保证金，确保精度控制
                    if hasattr(trading_engine, 'available_balance') and margin_used > 0:
                        trading_engine.available_balance = round(trading_engine.available_balance, 2)
                        trading_engine.available_balance += margin_used
                        trading_engine.available_balance = max(0, trading_engine.available_balance)
                        trading_engine.available_balance = round(trading_engine.available_balance, 2)
                        logger.info(f"[API] 紧急清理: 释放保证金 {margin_used:.2f}，余额从 {pre_cleanup_balance:.2f} 变为 {trading_engine.available_balance:.2f}")
                    
                    # 记录最后平仓时间，防止重复建仓（两小时防重复机制）
                    if hasattr(trading_engine, 'last_position_time'):
                        trading_engine.last_position_time[symbol] = time.time() + 7200  # +2小时
                    
                    # 记录到交易历史
                    if hasattr(trading_engine, 'trading_history'):
                        trading_engine.trading_history.append({
                            'action': 'api_emergency_cleanup',
                            'symbol': symbol,
                            'side': getattr(position, 'side', 'unknown'),
                            'size': getattr(position, 'size', 0),
                            'margin_returned': margin_used,
                            'reason': 'api_force_cleanup',
                            'timestamp': time.time(),
                            'next_allowed_entry': time.time() + 7200  # 两小时后允许再次建仓
                        })
                    
                    # 从内存中删除
                    del trading_engine.positions[symbol]
                    logger.warning(f"[API] 紧急内存清理成功: {symbol}，禁止建仓时间: 2小时")
                    close_type = 'emergency_cleanup'
                    normal_success = True
                    position_removed = True
                except Exception as cleanup_error:
                    logger.critical(f"[API] 紧急内存清理异常: {symbol}, 错误: {cleanup_error}")
                    import traceback
                    traceback.print_exc()

            # 🔥 关键修复：API层面再次确认保证金一致性（安全调用）
            try:
                if hasattr(trading_engine, '_verify_margin_consistency'):
                    trading_engine._verify_margin_consistency(precision_mode=True)
                    logger.info(f"[API] 保证金一致性检查通过")
            except Exception as check_error:
                logger.error(f"[API] 保证金一致性检查失败: {check_error}")
            
            # 如果强制移除也失败，使用最后手段直接清理内存
            if not position_removed and hasattr(trading_engine, 'positions') and symbol in trading_engine.positions:
                logger.critical(f"强制移除失败，使用紧急措施直接清理内存仓位: {symbol}")
                try:
                    position = trading_engine.positions[symbol]
                    # 释放保证金
                    if hasattr(trading_engine, 'available_balance') and hasattr(position, 'margin_used'):
                        trading_engine.available_balance += position.margin_used
                        trading_engine.available_balance = max(0, trading_engine.available_balance)
                    # 从内存中删除仓位
                    del trading_engine.positions[symbol]
                    
                    # 记录到交易历史
                    if hasattr(trading_engine, 'trading_history'):
                        trading_engine.trading_history.append({
                            'action': 'emergency_remove_position',
                            'symbol': symbol,
                            'side': getattr(position, 'side', 'unknown'),
                            'size': getattr(position, 'size', 0),
                            'reason': 'emergency_manual_remove',
                            'timestamp': time.time()
                        })
                    
                    position_removed = True
                    logger.warning(f"紧急清理成功: {symbol}")
                except Exception as cleanup_error:
                    logger.critical(f"紧急清理失败: {symbol}, 错误: {cleanup_error}")

            if position_removed:
                # 确定关闭类型
                if force_success:
                    message = f"成功强制移除错误仓位: {symbol}"
                    close_type = "force_remove"
                elif normal_success:
                    message = f"成功平仓: {symbol}"
                    close_type = "normal_close"
                else:
                    message = f"成功紧急清理错误仓位: {symbol}"
                    close_type = "emergency_cleanup"
                
                return jsonify({
                    "success": True,
                    "message": message,
                    "symbol": symbol,
                    "close_type": close_type,
                    "timestamp": time.time()
                })
            else:
                logger.error(f"所有平仓尝试都失败: {symbol}")
                return jsonify({
                    "success": False,
                    "error": f"平仓失败: {symbol}，所有移除方法都无效",
                    "symbol": symbol,
                    "warning": "无法移除仓位，可能需要系统重启或手动干预"
                }), 500

        except Exception as e:
            logger.error(f"平仓时发生错误: {e}")
            import traceback
            traceback.print_exc()
            
            # 即使发生异常，也要尝试强制清理仓位
            if symbol and hasattr(trading_engine, 'positions') and symbol in trading_engine.positions:
                try:
                    logger.warning(f"API异常情况下强制清理仓位: {symbol}")
                    position = trading_engine.positions[symbol]
                    # 释放保证金
                    if hasattr(trading_engine, 'available_balance') and hasattr(position, 'margin_used'):
                        trading_engine.available_balance += position.margin_used
                        trading_engine.available_balance = max(0, trading_engine.available_balance)
                    # 从内存中删除仓位
                    del trading_engine.positions[symbol]
                    
                    return jsonify({
                        "success": True,
                        "message": f"API异常但仓位已紧急清理: {symbol}",
                        "symbol": symbol,
                        "close_type": "exception_cleanup",
                        "timestamp": time.time()
                    })
                except Exception as cleanup_error:
                    logger.critical(f"异常清理也失败: {symbol}, 错误: {cleanup_error}")
            
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/positions/close_all', methods=['POST'])
def close_all_positions():
    """
    关闭所有仓位 - 增强版：支持分层清理和详细报告
    """
    try:
        logger.warning("🚨 API收到紧急平仓所有仓位请求")
        
        # 记录初始状态
        initial_positions_count = len(trading_engine.positions)
        logger.warning(f"🚨 紧急平仓前仓位数量: {initial_positions_count}")
        
        # 调用交易引擎的增强版紧急平仓方法
        closed_count = trading_engine.emergency_close_all()
        
        # 获取清理后的状态
        remaining_count = len(trading_engine.positions)
        
        # 执行保证金一致性检查
        trading_engine._verify_margin_consistency()
        
        # 获取最新账户摘要
        account_summary = trading_engine.get_account_summary()
        
        logger.warning(f"🚨 紧急平仓API返回: 关闭 {closed_count} 个, 剩余 {remaining_count} 个")
        
        # 返回详细的清理报告
        return jsonify({
            "success": True,
            "message": f"紧急平仓完成",
            "emergency_report": {
                "initial_positions": initial_positions_count,
                "closed_positions": closed_count,
                "remaining_positions": remaining_count,
                "completion_rate": (closed_count / initial_positions_count * 100) if initial_positions_count > 0 else 100,
                "account_update": {
                    "available_funds": round(account_summary['available_funds'], 2),
                    "total_margin_used": round(account_summary['total_margin_used'], 2),
                    "positions_count": account_summary['positions_count']
                },
                "timestamp": time.time()
            }
        })
        
    except Exception as e:
        logger.error(f"关闭所有仓位错误: {e}")
        import traceback
        traceback.print_exc()
        
        # 即使API出错，也尝试返回当前状态
        try:
            current_status = {
                "remaining_positions": len(trading_engine.positions),
                "available_funds": round(trading_engine.available_balance, 2)
            }
        except:
            current_status = {"unknown": True}
            
        return jsonify({
            "success": False,
            "error": "内部服务器错误",
            "message": str(e),
            "current_status": current_status,
            "error_suggestion": "请检查服务器日志，可能需要手动重启服务"
        }), 500
            
    @app.route('/api/v1/positions/cleanup_error_positions', methods=['POST'])
    def cleanup_error_positions():
        """强制清理所有错误仓位 - 极端情况下使用的最后手段，直接从内存中移除所有仓位"""
        try:
            cleaned_positions = []
            failed_positions = []
            
            if hasattr(trading_engine, 'positions'):
                # 创建一个副本，避免在迭代中修改字典
                positions_to_clean = list(trading_engine.positions.keys())
                
                for symbol in positions_to_clean:
                    try:
                        logger.warning(f"强制清理错误仓位: {symbol}")
                        position = trading_engine.positions[symbol]
                        
                        # 释放保证金
                        if hasattr(trading_engine, 'available_balance') and hasattr(position, 'margin_used'):
                            trading_engine.available_balance += position.margin_used
                            trading_engine.available_balance = max(0, trading_engine.available_balance)
                        
                        # 从内存中删除仓位
                        del trading_engine.positions[symbol]
                        
                        # 记录到交易历史
                        if hasattr(trading_engine, 'trading_history'):
                            trading_engine.trading_history.append({
                                'action': 'cleanup_error_position',
                                'symbol': symbol,
                                'side': getattr(position, 'side', 'unknown'),
                                'size': getattr(position, 'size', 0),
                                'reason': 'admin_cleanup',
                                'timestamp': time.time()
                            })
                        
                        cleaned_positions.append({
                            'symbol': symbol,
                            'side': getattr(position, 'side', 'unknown'),
                            'size': getattr(position, 'size', 0),
                            'margin_used': getattr(position, 'margin_used', 0)
                        })
                        
                    except Exception as cleanup_error:
                        logger.error(f"清理仓位失败: {symbol}, 错误: {cleanup_error}")
                        failed_positions.append(symbol)
            
            # 尝试更新数据库中所有开放仓位状态
            if trading_engine.db_manager:
                try:
                    # 更新trading_positions表
                    with trading_engine.db_manager.get_connection() as conn:
                        cursor = conn.cursor()
                        # 标记所有开放仓位为已强制清理
                        sql = """
                            UPDATE trading_positions 
                            SET status = 'closed', 
                                exit_reason = 'admin_cleanup', 
                                exit_time = ?, 
                                realized_pnl = 0
                            WHERE status = 'open'
                        """
                        cursor.execute(sql, (time.time(),))
                        conn.commit()
                        logger.info("数据库中开放仓位已标记为清理")
                    
                    # 同样更新trades表
                    with trading_engine.db_manager.get_connection() as conn:
                        cursor = conn.cursor()
                        sql = """
                            UPDATE trades 
                            SET status = 'closed', 
                                exit_reason = 'admin_cleanup', 
                                exit_time = ?, 
                                realized_pnl = 0, 
                                unrealized_pnl = 0
                            WHERE status = 'open'
                        """
                        cursor.execute(sql, (time.time(),))
                        conn.commit()
                except Exception as db_error:
                    logger.error(f"更新数据库失败: {db_error}")
            
            result = {
                "success": len(cleaned_positions) > 0 or len(failed_positions) == 0,
                "message": f"清理完成，成功: {len(cleaned_positions)}, 失败: {len(failed_positions)}",
                "cleaned_positions": cleaned_positions,
                "failed_positions": failed_positions,
                "total_positions_before": len(cleaned_positions) + len(failed_positions),
                "remaining_positions": len(trading_engine.positions) if hasattr(trading_engine, 'positions') else 0,
                "timestamp": time.time()
            }
            
            return jsonify(result)
            
        except Exception as e:
            logger.critical(f"清理错误仓位API发生严重错误: {e}")
            import traceback
            traceback.print_exc()
            return jsonify({
                "success": False,
                "error": "清理过程中发生严重错误",
                "message": str(e)
            }), 500

    # ========== 策略管理API ==========

    @app.route('/api/v1/strategies', methods=['GET'])
    def get_strategies():
        """获取所有策略列表"""
        try:
            strategies = data_service.get_strategy_list()
            return jsonify({
                "success": True,
                "data": strategies,
                "count": len(strategies),
                "timestamp": time.time(),
                "source": "intelligent_trading_system"
            })
        except Exception as e:
            logger.error(f"获取策略列表时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/strategies', methods=['POST'])
    def create_strategy():
        """创建新策略"""
        try:
            data = request.get_json()
            name = data.get('name')
            description = data.get('description', '')
            file_path = data.get('file_path', '')
            parameters = data.get('parameters', {})

            if not name:
                return jsonify({
                    "success": False,
                    "error": "策略名称不能为空"
                }), 400

            success = data_service.add_strategy(name, description, file_path, parameters)
            if success:
                return jsonify({
                    "success": True,
                    "message": f"策略 {name} 创建成功",
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "策略创建失败"
                }), 500

        except Exception as e:
            logger.error(f"创建策略时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/strategies/<strategy_id>', methods=['PUT'])
    def update_strategy(strategy_id):
        """更新策略"""
        try:
            data = request.get_json()
            name = data.get('name')
            description = data.get('description')
            parameters = data.get('parameters')

            success = data_service.update_strategy(strategy_id, name, description, parameters)
            if success:
                return jsonify({
                    "success": True,
                    "message": f"策略 {strategy_id} 更新成功",
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "策略未找到或更新失败",
                    "strategy_id": strategy_id
                }), 404

        except Exception as e:
            logger.error(f"更新策略时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/strategies/<strategy_id>', methods=['DELETE'])
    def delete_strategy(strategy_id):
        """删除策略"""
        try:
            success = data_service.delete_strategy(strategy_id)
            if success:
                return jsonify({
                    "success": True,
                    "message": f"策略 {strategy_id} 删除成功",
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "策略未找到或无法删除（可能是当前激活的策略）",
                    "strategy_id": strategy_id
                }), 404

        except Exception as e:
            logger.error(f"删除策略时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/strategies/<strategy_id>/switch', methods=['POST'])
    def switch_strategy(strategy_id):
        """切换策略"""
        try:
            success = data_service.switch_strategy(strategy_id)
            if success:
                return jsonify({
                    "success": True,
                    "message": f"成功切换到策略 {strategy_id}",
                    "active_strategy": strategy_id,
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "策略未找到或切换失败",
                    "strategy_id": strategy_id
                }), 404

        except Exception as e:
            logger.error(f"切换策略时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    # ========== 资金管理API ==========

    @app.route('/api/v1/account/deposit', methods=['POST'])
    def deposit_funds():
        """入金 - 增加账户资金"""
        try:
            data = request.get_json()
            if not data:
                return jsonify({
                    "success": False,
                    "error": "缺少请求数据"
                }), 400

            amount = data.get('amount', 0)
            note = data.get('note', '')

            if amount <= 0:
                return jsonify({
                    "success": False,
                    "error": "金额必须大于0"
                }), 400

            # 调用交易引擎的入金方法
            success, message = trading_engine.deposit_funds(amount, note)

            if success:
                # ✅ 强制同步：入金后立即保存到数据库
                if trading_engine.db_manager:
                    try:
                        trading_engine.save_to_database()
                        logger.debug("✅ 入金API：数据已同步到数据库")
                    except Exception as e:
                        logger.warning(f"⚠️ 入金后同步数据库失败: {e}")

                return jsonify({
                    "success": True,
                    "message": message,
                    "data": {
                        "amount": amount,
                        "new_balance": trading_engine.account_balance,
                        "new_available_balance": trading_engine.available_balance
                    },
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": message
                }), 400

        except Exception as e:
            logger.error(f"入金时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/account/withdraw', methods=['POST'])
    def withdraw_funds():
        """出金 - 从账户提取资金"""
        try:
            data = request.get_json()
            if not data:
                return jsonify({
                    "success": False,
                    "error": "缺少请求数据"
                }), 400

            amount = data.get('amount', 0)
            note = data.get('note', '')

            if amount <= 0:
                return jsonify({
                    "success": False,
                    "error": "金额必须大于0"
                }), 400

            # 检查可用余额
            if amount > trading_engine.available_balance:
                return jsonify({
                    "success": False,
                    "error": f"可用余额不足 (${trading_engine.available_balance:.2f} < ${amount:.2f})"
                }), 400

            # 调用交易引擎的出金方法
            success, message = trading_engine.withdraw_funds(amount, note)

            if success:
                return jsonify({
                    "success": True,
                    "message": message,
                    "data": {
                        "amount": amount,
                        "new_balance": trading_engine.account_balance,
                        "new_available_balance": trading_engine.available_balance
                    },
                    "timestamp": time.time()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": message
                }), 400

        except Exception as e:
            logger.error(f"出金时发生错误: {e}")
            return jsonify({
                "success": False,
                "error": "内部服务器错误",
                "message": str(e)
            }), 500

    @app.route('/api/v1/test/simple', methods=['GET'])
    def test_simple():
        """简单的测试路由"""
        print(f"\n\n{'*'*80}", flush=True)
        print(f"[SIMPLE-TEST] test_simple 被调用！", flush=True)
        print(f"{'*'*80}\n", flush=True)
        sys.stdout.flush()
        return jsonify({"message": "测试成功！"})

    @app.route('/api/v1/account/transactions', methods=['GET'])
    def get_fund_transactions():
        """获取资金变动记录 - 终极硬编码版本"""
        # 强制输出到控制台
        import sys as _sys
        import time as _time
        import os as _os
        _sys.stdout.write(f"\n\n{'!'*120}\n")
        _sys.stdout.write(f"[终极硬编码版本] get_fund_transactions 被调用！时间: {_time.time()}\n")
        _sys.stdout.write(f"[终极硬编码版本] PID: {_os.getpid()}\n")
        _sys.stdout.write(f"{'!'*120}\n\n")
        _sys.stdout.flush()

        # 直接使用内联SQL查询数据库，不依赖任何外部函数
        try:
            import sqlite3 as _sqlite
            import json as _json

            # 直接连接数据库
            _sys.stdout.write("[SQL] 开始直接查询数据库...\n")
            _sys.stdout.flush()

            _conn = _sqlite.connect('intelligent_trading_system.db')
            _cursor = _conn.cursor()
            _cursor.execute("SELECT id, type, amount, balance_before, balance_after, timestamp, note, status FROM fund_transactions ORDER BY timestamp ASC LIMIT 100")
            _rows = _cursor.fetchall()
            _conn.close()

            _sys.stdout.write(f"[SQL] 获取到 {len(_rows)} 条记录\n")
            _sys.stdout.flush()

            # 转换为字典格式
            _transactions = []
            for _row in _rows:
                _transactions.append({
                    'id': _row[0],
                    'type': _row[1],
                    'type_text': '入金' if _row[1] == 'deposit' else ('出金' if _row[1] == 'withdraw' else _row[1]),
                    'amount': _row[2],
                    'balance_before': _row[3],
                    'balance_after': _row[4],
                    'timestamp': _row[5],
                    'note': _row[6] or '',
                    'status': _row[7]
                })

            # 直接返回，不使用jsonify
            _result = {
                "success": True,
                "data": {
                    "transactions": _transactions,
                    "count": len(_transactions)
                },
                "timestamp": _time.time(),
                "source": "inline_sql_direct"
            }

            _sys.stdout.write(f"[RESULT] 准备返回 {len(_transactions)} 条记录\n")
            _sys.stdout.flush()

            from flask import Response as _Response
            return _Response(
                response=_json.dumps(_result, ensure_ascii=False),
                status=200,
                mimetype='application/json'
            )
        except Exception as _e:
            import traceback as _tb
            _sys.stdout.write(f"[ERROR] 错误: {str(_e)}\n")
            _sys.stdout.write(f"{_tb.format_exc()}\n")
            _sys.stdout.flush()
            return jsonify({
                "success": False,
                "error": str(_e),
                "data": {"transactions": [], "count": 0}
            }), 500

    @app.route('/api/v1/health', methods=['GET'])
    def health_check():
        """健康检查端点"""
        return jsonify({
            'status': 'healthy',
            'service': 'Freqtrade External Data Service',
            'timestamp': time.time(),
            'data_sources': len(data_service.data_fetcher.data_sources),
            'supported_pairs': len(data_service.data_fetcher.symbol_mapping)
        })

    # ========== 注册Freqtrade集成功能 ==========

    # 注册保护机制API（如果可用）
    if INTEGRATION_PROTECTIONS_AVAILABLE:
        try:
            register_protection_api_routes(app, data_service, trading_engine)
            logger.info("✅ Freqtrade保护机制API已注册")
        except Exception as e:
            logger.error(f"注册保护机制API失败: {e}")

    # 记录所有已注册的API端点
    logger.info("=" * 60)
    logger.info("API路由注册完成")
    logger.info("=" * 60)
    logger.info(f"市场数据API: ✅ 已注册")
    logger.info(f"交易管理API: ✅ 已注册")
    logger.info(f"账户管理API: ✅ 已注册")
    logger.info(f"策略管理API: ✅ 已注册")
    if INTEGRATION_PROTECTIONS_AVAILABLE:
        logger.info(f"保护机制API: ✅ 已注册")
    else:
        logger.info(f"保护机制API: ⚠️ 未启用")
    logger.info("=" * 60)
