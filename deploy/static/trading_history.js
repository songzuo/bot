// 交易历史相关功能
class TradingHistoryModule {
    constructor() {
        this.transactionsPage = 1;
        this.totalTransactions = 0;
    }

    // 加载交易流水页面
    loadTransactionsPage(page = 1) {
        console.log('加载交易流水 - page:', page);

        const btn = document.getElementById('transactions-load-btn');
        const tbody = document.getElementById('transactions-tbody');
        const countElement = document.getElementById('transactions-count');

        // 如果是刷新操作（点击按钮），总是从第一页开始
        if (btn && btn.textContent && btn.textContent.includes('刷新')) {
            page = 1;
            console.log('刷新操作：重置到第一页');
            tbody.innerHTML = '';
        }

        // 如果是第一页，清空现有数据
        if (page === 1) {
            tbody.innerHTML = '';
        }

        if (btn) {
            btn.disabled = true;
            btn.textContent = '⏳ 加载中...';
        }

        // 使用资金流水API（包含累积余额计算）
        console.log('加载交易流水 - 使用资金流水API，包含累积余额');
        
        // 注：资金流水API不支持分页，每次加载都获取最新的limit条记录
        fetch(`/api/v1/account/transactions?limit=200`)
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    const transactions = data.data.transactions;
                    this.totalTransactions = data.data.count;

                    // 转换为前端需要的格式
                    const history = transactions.map(tx => {
                        const isClose = tx.type === 'close_trade';
                        return {
                            'id': tx.id,
                            'timestamp': tx.timestamp,
                            'action': isClose ? 'close_position' : 'open_position',
                            'symbol': tx.note.replace(/.*平仓|.*开仓/, '').trim(),
                            'side': 'long',  // 简化处理
                            'size': 0,  // 资金流水没有size字段
                            'entry_price': 0,
                            'exit_price': 0,
                            'current_price': 0,
                            'leverage': 1,
                            'unrealized_pnl': 0,
                            'pnl': tx.amount,  // 使用amount作为盈亏
                            'fee': 0,
                            'margin_used': 0,
                            'liquidation_price': 0,
                            'stop_loss': 0,
                            'take_profit': 0,
                            'exchange': 'intelligent_exchange',
                            'open_trade_value': 0,
                            'strategy': 'IntelligentStrategy',
                            'enter_tag': '',
                            'exit_reason': tx.note,
                            'status': 'completed',
                            // 新增：累积余额字段
                            'balance_before': tx.balance_before,
                            'balance_after': tx.balance_after
                        };
                    });

                    // 统计不同类型的交易
                    const openCount = history.filter(trade => trade.action === 'open_position').length;
                    const closeCount = history.filter(trade => trade.action === 'close_position').length;
                    const currentPositions = 0;  // 资金流水不包含当前仓位信息

                    // 更新详细的统计信息
                    if (countElement) {
                        countElement.textContent = `总${this.totalTransactions}笔 (开仓${openCount}笔, 平仓${closeCount}笔, 当前${currentPositions}仓位)`;
                    }

                    if (history.length > 0) {
                        // 艹！先移除已存在的"加载更多"按钮，避免重复！
                        const existingLoadMoreRow = document.getElementById('load-more-row');
                        if (existingLoadMoreRow) {
                            existingLoadMoreRow.remove();
                        }

                        // 使用累积余额：每笔交易显示该笔交易后的余额
                        // 最后一行显示系统真实最终余额
                        // 倒数第二行 = 最后一行余额 - 最后一行记录的盈亏
                        // 以此类推直到第一行 = 系统初始化余额
                        const displayBalance = accountModule.accountBalance || 1000.0;

                        console.log('✅ 余额显示策略 - 使用累积余额:', displayBalance);
                        console.log('✅ 交易记录数:', history.length);
                        console.log('✅ accountModule.accountBalance变量值:', accountModule.accountBalance);

                        // 添加新数据
                        history.forEach((trade, index) => {
                            const row = document.createElement('tr');
                            const actionText = trade.action === 'open_position' ? '🔵 开仓' : '🔴 平仓';
                            const sideText = trade.side === 'long' ? '做多' : (trade.side === 'short' ? '做空' : trade.side);

                            // 艹！确保使用正确的交易时间戳
                            let tradeTimestamp = trade.timestamp;
                            let timestamp;

                            // 验证并转换时间戳
                            if (!tradeTimestamp || tradeTimestamp === null || tradeTimestamp === undefined) {
                                timestamp = '❌ 时间戳缺失';
                                console.error('交易记录缺少时间戳:', trade);
                            } else if (typeof tradeTimestamp !== 'number' || isNaN(tradeTimestamp)) {
                                timestamp = `❌ 无效时间戳: ${tradeTimestamp}`;
                                console.error('无效的时间戳类型:', tradeTimestamp, trade);
                            } else {
                                // 转换时间戳
                                try {
                                    const tradeDate = new Date(tradeTimestamp * 1000);
                                    if (isNaN(tradeDate.getTime())) {
                                        timestamp = '❌ 转换失败';
                                        console.error('Date转换失败:', tradeTimestamp, trade);
                                    } else {
                                        timestamp = tradeDate.toLocaleString('zh-CN', {
                                            year: 'numeric',
                                            month: '2-digit',
                                            day: '2-digit',
                                            hour: '2-digit',
                                            minute: '2-digit',
                                            second: '2-digit',
                                            hour12: false
                                        });
                                    }
                                } catch (error) {
                                    timestamp = '❌ 转换错误';
                                    console.error('时间转换异常:', error, tradeTimestamp, trade);
                                }
                            }

                            // 计算盈亏
                            let pnl = 0;
                            let unrealizedPnl = 0;

                            if (trade.action === 'close_position') {
                                // 已实现盈亏
                                pnl = trade.pnl || 0;
                            } else if (trade.action === 'open_position') {
                                // 未实现盈亏 - 计算基于当前价格
                                const entryPrice = trade.entry_price || 0;
                                // 这里应该使用当前市场价格来计算未实现盈亏，暂时为0
                                unrealizedPnl = 0;
                            }

                            // 使用累积余额：每笔交易显示该笔交易后的余额
                            // 最后一行显示系统真实最终余额
                            // 倒数第二行 = 最后一行余额 - 最后一行记录的盈亏
                            // 以此类推直到第一行 = 系统初始化余额
                            const balance = trade.balance_after !== undefined ? trade.balance_after : displayBalance;

                            // 修复价格字段，使用正确的字段名
                            const tradePrice = trade.entry_price || trade.exit_price || 0;

                            row.innerHTML = `
                                <td>${timestamp}</td>
                                <td>${actionText}</td>
                                <td>${trade.symbol}</td>
                                <td>${sideText}</td>
                                <td>${parseFloat(trade.size).toFixed(4)}</td>
                                <td>$${parseFloat(tradePrice).toFixed(4)}</td>
                                <td>${trade.leverage || 1}x</td>
                                <td>$${parseFloat(trade.fee || 0).toFixed(4)}</td>
                                <td class="${pnl >= 0 ? 'pnl-positive' : 'pnl-negative'}">
                                    ${pnl >= 0 ? '+' : ''}${pnl.toFixed(2)}
                                    ${trade.action === 'open_position' ? '<small style="display:block; color:#888; font-size:11px;">(未实现)</small>' : '<small style="display:block; color:#888; font-size:11px;">(已实现)</small>'}
                                </td>
                                <td>$${balance.toFixed(2)}</td>
                                <td>${trade.reason || ''}</td>
                            `;
                            tbody.appendChild(row);
                        });

                        // 注：资金流水API不支持分页，因此不显示"加载更多"按钮
                        // 如果需要查看更多记录，请点击"刷新"按钮获取最新数据
                        console.log('✅ 资金流水API不支持分页，每次刷新获取最新数据');
                    } else {
                        if (page === 1) {
                            // 修复：无交易记录时仍显示当前余额信息
                            const now = new Date().toLocaleString('zh-CN');
                            const currentBalance = accountModule.accountBalance || 1000.0;

                            tbody.innerHTML = `
                                <tr>
                                    <td>${now}</td>
                                    <td>💰 账户余额</td>
                                    <td>-</td>
                                    <td>-</td>
                                    <td>-</td>
                                    <td>-</td>
                                    <td>-</td>
                                    <td>-</td>
                                    <td style="color: #4CAF50; font-weight: bold;">$0.00</td>
                                    <td style="color: #4CAF50; font-weight: bold;">$${currentBalance.toFixed(2)}</td>
                                    <td>当前账户余额</td>
                                </tr>
                            `;
                            console.log('🔥 无交易记录，显示当前余额:', currentBalance);
                        }
                    }

                    if (btn) {
                        btn.textContent = '🔄 刷新交易流水';
                        btn.disabled = false;
                    }
                } else {
                    throw new Error(data.error || '加载失败');
                }
            })
            .catch(error => {
                console.error('加载交易流水失败:', error);
                if (tbody) {
                    tbody.innerHTML = `<tr><td colspan="11" style="text-align: center; padding: 40px; color: #f44336;">❌ 加载失败: ${error.message}</td></tr>`;
                }
                if (btn) {
                    btn.textContent = '🔄 重新加载';
                    btn.disabled = false;
                }
            });
    }
}

// 创建全局实例
const tradingHistoryModule = new TradingHistoryModule();