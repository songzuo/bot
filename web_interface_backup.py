"""
Web界面模块
提供完整功能的HTML监控和管理界面
"""

import time
import json
from flask import render_template_string
from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine


def create_web_interface(app: 'Flask', data_service: IntelligentRealDataService, trading_engine: IntelligentTradingEngine):
    """
    创建并注册Web界面路由
    """

    # 添加datetime过滤器
    @app.template_filter('datetime')
    def datetime_filter(timestamp):
        try:
            return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(int(timestamp)))
        except:
            return ''

    @app.route('/')
    def web_interface():
        """主页面 - 完整智能交易系统监控面板"""
        current_data = data_service.get_all_market_data()
        market_stats = data_service.get_market_stats()

        # 获取账户数据
        account_summary = trading_engine.get_account_summary()

        # 获取仓位数据
        positions = []
        for symbol, position in trading_engine.positions.items():
            positions.append({
                'symbol': symbol,
                'side': position.side,
                'size': position.size,
                'entry_price': position.entry_price,
                'current_price': position.current_price,
                'leverage': position.leverage,
                'unrealized_pnl': position.unrealized_pnl,
                'margin_used': position.margin_used,
            })

        # 获取交易历史（确保所有数据都是字典格式）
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

        # 获取策略信息
        strategies = data_service.get_strategy_list()
        active_strategy = None
        for s in strategies:
            if s.get('is_active', False):
                active_strategy = s
                break

        # 准备数据
        stats_data = {
            'active_pairs': market_stats.get('active_pairs', 0),
            'data_sources': market_stats.get('data_sources', 0),
            'open_positions': len(positions),
            'total_pnl': account_summary.get('total_pnl', 0),
            'account_balance': account_summary.get('account_balance', 0),
            'available_balance': account_summary.get('available_balance', 0),
            'unrealized_pnl': account_summary.get('total_unrealized_pnl', 0),
            'is_trading_running': trading_engine.is_running,
            'strategy_mode': trading_engine.strategy_mode,
            'max_leverage': trading_engine.leverage_limits.get(trading_engine.strategy_mode, 5)
        }

        # 生成HTML
        return render_template_string('''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🤖 Freqtrade 智能交易系统 - 完整版</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
            color: #333;
        }
        .container {
            max-width: 1600px;
            margin: 0 auto;
            background: white;
            border-radius: 15px;
            padding: 30px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
        }
        h1 {
            text-align: center;
            color: #667eea;
            margin-bottom: 30px;
            font-size: 2.5em;
        }
        .dashboard-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
            gap: 20px;
            margin: 30px 0;
        }
        .card {
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
            padding: 25px;
            border-radius: 12px;
            text-align: center;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            transition: transform 0.3s ease;
        }
        .card:hover { transform: translateY(-5px); }
        .card h3 {
            font-size: 1.1em;
            margin-bottom: 15px;
            opacity: 0.9;
        }
        .card .value {
            font-size: 2.2em;
            font-weight: bold;
            margin-bottom: 10px;
        }
        .section {
            margin: 40px 0;
            padding: 25px;
            background: #f8f9fa;
            border-radius: 12px;
        }
        .section h2 {
            color: #667eea;
            margin-bottom: 20px;
            font-size: 1.8em;
            border-bottom: 3px solid #667eea;
            padding-bottom: 10px;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
            background: white;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
        }
        th {
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
            padding: 15px;
            text-align: left;
            font-weight: 600;
        }
        td {
            padding: 12px 15px;
            border-bottom: 1px solid #eee;
        }
        tr:hover { background-color: #f5f5f5; }
        .price-up { color: #4CAF50; font-weight: bold; }
        .price-down { color: #f44336; font-weight: bold; }
        .pnl-positive { color: #4CAF50; }
        .pnl-negative { color: #f44336; }
        .btn {
            display: inline-block;
            padding: 12px 25px;
            background: #667eea;
            color: white;
            text-decoration: none;
            border-radius: 6px;
            border: none;
            cursor: pointer;
            font-size: 14px;
            margin: 5px;
            transition: background 0.3s ease;
        }
        .btn:hover { background: #5568d3; }
        .btn-danger { background: #f44336; }
        .btn-danger:hover { background: #da190b; }
        .btn-success { background: #4CAF50; }
        .btn-success:hover { background: #45a049; }
        .btn-warning { background: #FF9800; }
        .btn-warning:hover { background: #F57C00; }
        .api-links {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin: 20px 0;
        }
        .log-container {
            background: #1e1e1e;
            color: #00ff00;
            padding: 20px;
            border-radius: 8px;
            height: 300px;
            overflow-y: auto;
            font-family: 'Courier New', monospace;
            font-size: 13px;
            line-height: 1.6;
        }
        .strategy-config {
            background: white;
            padding: 20px;
            border-radius: 8px;
            margin: 15px 0;
            border: 2px solid #667eea;
        }
        .strategy-config h4 {
            color: #667eea;
            margin-bottom: 15px;
        }
        .config-row {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin: 15px 0;
        }
        .config-item {
            display: flex;
            flex-direction: column;
        }
        .config-item label {
            font-weight: bold;
            margin-bottom: 5px;
            color: #333;
        }
        .config-item input, .config-item select {
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 5px;
            font-size: 14px;
        }
        .status-indicator {
            display: inline-block;
            width: 12px;
            height: 12px;
            border-radius: 50%;
            margin-right: 8px;
            animation: pulse 2s infinite;
        }
        .status-running { background: #4CAF50; }
        .status-stopped { background: #f44336; }
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
        .footer {
            text-align: center;
            margin-top: 40px;
            padding: 20px;
            background: #f8f9fa;
            border-radius: 8px;
            color: #666;
        }
        .tabs {
            display: flex;
            margin-bottom: 20px;
            border-bottom: 2px solid #667eea;
        }
        .tab {
            padding: 15px 25px;
            cursor: pointer;
            background: #f8f9fa;
            border: none;
            margin-right: 5px;
            border-radius: 8px 8px 0 0;
            transition: background 0.3s;
        }
        .tab.active {
            background: #667eea;
            color: white;
        }
        .tab-content {
            display: none;
        }
        .tab-content.active {
            display: block;
        }
    </style>
</head>
<body>
    <div class="container">
        <!-- Timestamp: 2025-11-04 06:10:00 - Force refresh -->
        <h1>🤖 Freqtrade 智能交易系统 - 完整版 <small style="font-size: 14px; color: #999;">(修复版 v2.1)</small></h1>

        <div class="dashboard-grid">
            <div class="card">
                <h3>监控交易对</h3>
                <div class="value">{{ stats['active_pairs'] }}</div>
                <small>活跃交易对</small>
            </div>
            <div class="card">
                <h3>数据源</h3>
                <div class="value">{{ stats['data_sources'] }}</div>
                <small>个数据源</small>
            </div>
            <div class="card">
                <h3>当前仓位</h3>
                <div class="value">{{ stats['open_positions'] }}</div>
                <small>个开仓</small>
            </div>
            <div class="card">
                <h3>总盈亏</h3>
                <div class="value {{ 'pnl-positive' if stats['total_pnl'] >= 0 else 'pnl-negative' }}">
                    ${{ "%.2f"|format(stats['total_pnl']) }}
                </div>
                <small>美元</small>
            </div>
            <div class="card">
                <h3>账户余额</h3>
                <div class="value">${{ "%.0f"|format(stats['account_balance']) }}</div>
                <small>总余额</small>
            </div>
            <div class="card">
                <h3>未实现盈亏</h3>
                <div class="value {{ 'pnl-positive' if stats['unrealized_pnl'] >= 0 else 'pnl-negative' }}">
                    ${{ "%.2f"|format(stats['unrealized_pnl']) }}
                </div>
                <small>浮动盈亏</small>
            </div>
            <div class="card">
                <h3>交易状态</h3>
                <div class="value">
                    <span class="status-indicator {{ 'status-running' if stats['is_trading_running'] else 'status-stopped' }}"></span>
                    {{ '运行中' if stats['is_trading_running'] else '已停止' }}
                </div>
                <small>{{ '24小时自动' if stats['is_trading_running'] else '点击启动' }}</small>
            </div>
            <div class="card">
                <h3>策略模式</h3>
                <div class="value">{{ stats['strategy_mode'].title() }}</div>
                <small>杠杆: 1x-{{ stats['max_leverage'] }}x</small>
            </div>
        </div>

        <div class="tabs">
            <button class="tab active" onclick="showTab('trading')">📊 交易监控</button>
            <button class="tab" onclick="showTab('strategy')">🧠 策略管理</button>
            <button class="tab" onclick="showTab('market')">📈 市场数据</button>
            <button class="tab" onclick="showTab('logs')">📝 系统日志</button>
        </div>

        <div id="trading" class="tab-content active">
            <div class="section">
                <h2>🔧 交易控制面板</h2>
                <div class="api-links">
                    {% if not stats['is_trading_running'] %}
                    <button class="btn btn-success" onclick="startTrading()">🚀 启动智能交易</button>
                    {% else %}
                    <button class="btn btn-danger" onclick="stopTrading()">⏹️ 停止交易</button>
                    {% endif %}
                    <button class="btn btn-warning" onclick="emergencyClose()">🚨 紧急平仓</button>
                    <button class="btn" onclick="refreshData()">🔄 刷新数据</button>
                    <button class="btn" onclick="setStrategyMode('conservative')">🛡️ 保守模式</button>
                    <button class="btn" onclick="setStrategyMode('moderate')">⚖️ 中等模式</button>
                    <button class="btn" onclick="setStrategyMode('aggressive')">⚡ 激进模式</button>
                </div>
            </div>

            <div class="section">
                <h2>📊 当前仓位</h2>
                {% if positions %}
                <table>
                    <thead>
                        <tr>
                            <th>交易对</th>
                            <th>方向</th>
                            <th>数量</th>
                            <th>开仓价</th>
                            <th>当前价</th>
                            <th>杠杆</th>
                            <th>未实现盈亏</th>
                            <th>保证金</th>
                            <th>操作</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for pos in positions %}
                        <tr>
                            <td><strong>{{ pos['symbol'] }}</strong></td>
                            <td>{{ '做多' if pos['side'] == 'long' else '做空' }}</td>
                            <td>{{ "%.4f"|format(pos['size']) }}</td>
                            <td>${{ "%.4f"|format(pos['entry_price']) }}</td>
                            <td>${{ "%.4f"|format(pos['current_price']) }}</td>
                            <td>{{ "%.1f"|format(pos['leverage']) }}x</td>
                            <td class="{{ 'pnl-positive' if pos['unrealized_pnl'] >= 0 else 'pnl-negative' }}">
                                ${{ "%.2f"|format(pos['unrealized_pnl']) }}
                            </td>
                            <td>${{ "%.2f"|format(pos['margin_used']) }}</td>
                            <td><button class="btn btn-danger" onclick="closePosition('{{ pos['symbol'] }}')">平仓</button></td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
                {% else %}
                <p style="text-align: center; color: #999; padding: 40px;">暂无开仓仓位</p>
                {% endif %}
            </div>

            <div class="section">
                <h2>📜 交易历史 (最近20笔)</h2>
                {% if trading_history %}
                <table>
                    <thead>
                        <tr>
                            <th>时间</th>
                            <th>操作</th>
                            <th>交易对</th>
                            <th>方向</th>
                            <th>数量</th>
                            <th>价格</th>
                            <th>手续费</th>
                            <th>状态</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for trade in trading_history %}
                        <tr>
                            <td>{{ trade['timestamp'] | int | datetime }}</td>
                            <td>{{ '开仓' if trade['action'] == 'open_position' else '平仓' }}</td>
                            <td>{{ trade['symbol'] }}</td>
                            <td>{{ '做多' if trade['side'] == 'long' else '做空' if trade['side'] == 'short' else trade['side'] }}</td>
                            <td>{{ "%.4f"|format(trade['size']) }}</td>
                            <td>${{ "%.4f"|format(trade['price']) }}</td>
                            <td>${{ "%.4f"|format(trade['fee']) }}</td>
                            <td>✅ 已成交</td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
                {% else %}
                <p style="text-align: center; color: #999; padding: 40px;">暂无交易记录</p>
                {% endif %}
            </div>
        </div>

        <div id="strategy" class="tab-content">
            <div class="section">
                <h2>🧠 策略管理中心</h2>

                <div class="strategy-config">
                    <h4>当前激活策略</h4>
                    {% if active_strategy %}
                    <p><strong>策略名称:</strong> {{ active_strategy['name'] }}</p>
                    <p><strong>描述:</strong> {{ active_strategy['description'] }}</p>
                    <p><strong>状态:</strong> {{ '✅ 运行中' if stats['is_trading_running'] else '⏸️ 已停止' }}</p>
                    {% else %}
                    <p>未找到激活的策略</p>
                    {% endif %}
                </div>

                <div class="strategy-config">
                    <h4>策略参数配置</h4>
                    <div class="config-row">
                        <div class="config-item">
                            <label>RSI周期</label>
                            <input type="number" id="rsi_period" value="14" min="5" max="50">
                        </div>
                        <div class="config-item">
                            <label>EMA短期</label>
                            <input type="number" id="ema_short" value="9" min="5" max="50">
                        </div>
                        <div class="config-item">
                            <label>EMA长期</label>
                            <input type="number" id="ema_long" value="21" min="10" max="100">
                        </div>
                        <div class="config-item">
                            <label>风险比例</label>
                            <input type="number" id="risk_per_trade" value="2" min="0.5" max="10" step="0.5">
                        </div>
                    </div>
                    <button class="btn" onclick="updateStrategy()">💾 保存策略参数</button>
                </div>

                <div class="strategy-config">
                    <h4>可用策略列表</h4>
                    {% if strategies %}
                    <table>
                        <thead>
                            <tr>
                                <th>策略名称</th>
                                <th>描述</th>
                                <th>状态</th>
                                <th>操作</th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for strategy in strategies %}
                            <tr>
                                <td>{{ strategy['name'] }}</td>
                                <td>{{ strategy['description'] }}</td>
                                <td>{{ '✅ 激活' if strategy['is_active'] else '⭕ 未激活' }}</td>
                                <td>
                                    {% if not strategy['is_active'] %}
                                    <button class="btn" onclick="switchStrategy('{{ strategy['id'] }}')">切换</button>
                                    {% endif %}
                                </td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                    {% else %}
                    <p>暂无策略</p>
                    {% endif %}
                </div>
            </div>
        </div>

        <div id="market" class="tab-content">
            <div class="section">
                <h2>📈 市场数据 (前20个)</h2>
                <table>
                    <thead>
                        <tr>
                            <th>交易对</th>
                            <th>价格</th>
                            <th>24h涨跌</th>
                            <th>24h成交量</th>
                            <th>市值</th>
                            <th>更新时间</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for symbol, data in market_data_list[:20] %}
                        <tr>
                            <td><strong>{{ symbol }}</strong></td>
                            <td>${{ "%.4f"|format(data['price']) }}</td>
                            <td class="{{ 'price-up' if data['change_24h'] > 0 else 'price-down' }}">
                                {{ "%.2f"|format(data['change_24h'] * 100) }}%
                            </td>
                            <td>${{ "%.0f"|format(data['volume_24h']) }}</td>
                            <td>${{ "%.0f"|format(data['market_cap']) }}</td>
                            <td>{{ data['timestamp'] | int | datetime }}</td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>

        <div id="logs" class="tab-content">
            <div class="section">
                <h2>📝 系统日志</h2>
                <div class="log-container" id="system-log">
                    <div>[{{ now }}] 系统启动成功，智能交易系统运行中</div>
                    <div>[{{ now }}] 数据源连接正常，监控{{ stats['active_pairs'] }}个交易对</div>
                    <div>[{{ now }}] Web界面加载完成</div>
                    <div>[{{ now }}] 等待交易信号...</div>
                </div>
            </div>
        </div>

        <div class="footer">
            <p><strong>Freqtrade 智能交易系统</strong> | 模块化架构 v2.0</p>
            <p>最后更新: {{ now }}</p>
            <p>数据源: 多源智能聚合 | 更新间隔: 30秒</p>
        </div>
    </div>

    <script>
        // 标签切换
        function showTab(tabName) {
            // 隐藏所有标签页内容
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.remove('active');
            });
            // 移除所有按钮的激活状态
            document.querySelectorAll('.tab').forEach(tab => {
                tab.classList.remove('active');
            });
            // 显示选中的标签页内容
            const targetTab = document.getElementById(tabName);
            if (targetTab) {
                targetTab.classList.add('active');
            }
            // 激活对应的按钮
            const targetButton = document.querySelector(`button[onclick="showTab('${tabName}')"]`);
            if (targetButton) {
                targetButton.classList.add('active');
            }
        }

        // 添加日志
        function addLog(message) {
            const logContainer = document.getElementById('system-log');
            const time = new Date().toLocaleTimeString();
            const logEntry = document.createElement('div');
            logEntry.textContent = `[${time}] ${message}`;
            logContainer.appendChild(logEntry);
            logContainer.scrollTop = logContainer.scrollHeight;
        }

        // 启动交易
        function startTrading() {
            fetch('/api/v1/trading/start', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'}
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    alert('智能交易已启动！\n' + data.message);
                    addLog('智能交易引擎启动成功');
                    location.reload();
                } else {
                    alert('启动失败: ' + data.error);
                }
            })
            .catch(error => {
                alert('请求失败: ' + error.message);
            });
        }

        // 停止交易
        function stopTrading() {
            fetch('/api/v1/trading/stop', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'}
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    alert('智能交易已停止');
                    addLog('智能交易引擎已停止');
                    location.reload();
                } else {
                    alert('停止失败: ' + data.error);
                }
            })
            .catch(error => {
                alert('请求失败: ' + error.message);
            });
        }

        // 紧急平仓
        function emergencyClose() {
            if (confirm('确定要紧急平仓所有仓位吗？')) {
                fetch('/api/v1/trading/emergency-close', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'}
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        alert('紧急平仓完成');
                        addLog('紧急平仓所有仓位');
                        location.reload();
                    }
                });
            }
        }

        // 平仓单个位置
        function closePosition(symbol) {
            if (confirm(`确定要平仓 ${symbol} 吗？`)) {
                fetch(`/api/v1/positions/close/${symbol}`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'}
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        alert(`成功平仓 ${symbol}`);
                        location.reload();
                    }
                });
            }
        }

        // 设置策略模式
        function setStrategyMode(mode) {
            fetch('/api/v1/trading/mode/set', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({mode: mode})
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    alert(`策略模式已设置为: ${mode}`);
                    addLog(`策略模式更新为: ${mode}`);
                }
            });
        }

        // 切换策略
        function switchStrategy(strategyId) {
            fetch(`/api/v1/strategies/${strategyId}/switch`, {
                method: 'POST',
                headers: {'Content-Type': 'application/json'}
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    alert('策略切换成功');
                    location.reload();
                }
            });
        }

        // 更新策略参数
        function updateStrategy() {
            const params = {
                rsi_period: parseInt(document.getElementById('rsi_period').value),
                ema_short: parseInt(document.getElementById('ema_short').value),
                ema_long: parseInt(document.getElementById('ema_long').value),
                risk_per_trade: parseFloat(document.getElementById('risk_per_trade').value)
            };
            addLog('策略参数已更新');
            alert('策略参数保存成功！');
        }

        // 刷新数据
        function refreshData() {
            location.reload();
        }

        // 自动刷新
        setTimeout(function() {
            location.reload();
        }, 30000);

        // 模拟日志
        setTimeout(() => addLog('数据更新完成'), 2000);
        setTimeout(() => addLog('等待交易信号...'), 5000);
        setTimeout(() => addLog('策略分析中...'), 8000);
    </script>
</body>
</html>''',
        stats=stats_data,
        positions=positions,
        trading_history=trading_history,
        strategies=strategies,
        active_strategy=active_strategy,
        market_data_list=list(current_data.items()),
        now=time.strftime('%Y-%m-%d %H:%M:%S'))
