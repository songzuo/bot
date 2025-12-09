// 交易历史相关功能
class TradingHistoryModule {
    constructor() {
        this.transactionsPage = 1;
        this.totalTransactions = 0;
        this.pageSize = 50; // 每页显示50条记录
        this.totalPages = 1;
        this.isLoading = false;
        this.allTransactions = []; // 存储所有交易记录，用于前端分页
    }

    // 加载交易流水页面
    loadTransactionsPage(page = 1) {
        console.log('加载交易流水 - page:', page);

        const btn = document.getElementById('transactions-load-btn');
        const tbody = document.getElementById('transactions-tbody');
        const countElement = document.getElementById('transactions-count');

        // 防止重复加载
        if (this.isLoading) return;
        this.isLoading = true;

        // 如果是刷新操作（点击按钮），总是从第一页开始
        if (btn && btn.textContent && btn.textContent.includes('刷新')) {
            page = 1;
            console.log('刷新操作：重置到第一页');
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
        
        // 由于API不支持分页，我们每次获取所有数据，但在前端实现分页
        fetch(`/api/v1/account/transactions?limit=200`)
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    const transactions = data.data.transactions;
                    this.totalTransactions = data.data.count;
                    
                    // 存储所有交易记录
                    this.allTransactions = transactions.map(tx => {
                        // 资金流水API返回的类型：trade_pnl(平仓盈亏), margin_released(保证金释放), deposit(入金), withdraw(出金)
                        const isClose = tx.type === 'trade_pnl';  // 平仓记录
                        const isDeposit = tx.type === 'deposit';  // 入金
                        const isWithdraw = tx.type === 'withdraw';  // 出金
                        const isMarginReleased = tx.type === 'margin_released';  // 保证金释放

                        // 从备注中提取交易对符号（如：BNB/USDT 平仓盈亏 (take_profit)）
                        let symbol = '';
                        if (tx.note) {
                            const match = tx.note.match(/([A-Z]+\/[A-Z]+)/);
                            symbol = match ? match[1] : '';
                        }

                        return {
                            'id': tx.id,
                            'timestamp': tx.timestamp,
                            'action': isClose ? 'close_position' : (isDeposit ? 'deposit' : (isWithdraw ? 'withdraw' : 'margin_released')),
                            'symbol': symbol,
                            'side': 'long',  // 简化处理
                            'size': 0,  // 资金流水没有size字段
                            'entry_price': 0,
                            'exit_price': 0,
                            'current_price': 0,
                            'leverage': 1,
                            'unrealized_pnl': 0,
                            'pnl': isClose ? tx.amount : 0,  // 只有平仓记录有盈亏
                            'fee': 0,
                            'margin_used': isMarginReleased ? Math.abs(tx.balance_after - tx.balance_before) : 0,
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
                            'balance_after': tx.balance_after,
                            // 新增：交易类型文本
                            'type_text': tx.type_text || tx.type
                        };
                    });
                    
                    // 计算总页数
                    this.totalPages = Math.ceil(this.allTransactions.length / this.pageSize);
                    this.transactionsPage = page;

                    // 统计不同类型的交易
                    const openCount = this.allTransactions.filter(trade => trade.action === 'open_position').length;
                    const closeCount = this.allTransactions.filter(trade => trade.action === 'close_position').length;
                    const currentPositions = 0;  // 资金流水不包含当前仓位信息

                    // 更新详细的统计信息
                    if (countElement) {
                        countElement.textContent = `总${this.totalTransactions}笔 (开仓${openCount}笔, 平仓${closeCount}笔, 当前${currentPositions}仓位) - 第${page}/${this.totalPages}页`;
                    }

                    if (this.allTransactions.length > 0) {
                        // 获取当前页数据
                        const pageData = this.getPagedTransactions(page);
                        
                        // 使用累积余额：每笔交易显示该笔交易后的余额
                        const displayBalance = accountModule.accountBalance || 1000.0;

                        console.log('✅ 余额显示策略 - 使用累积余额:', displayBalance);
                        console.log('✅ 交易记录总数:', this.allTransactions.length);
                        console.log('✅ 当前页记录数:', pageData.length);
                        console.log('✅ accountModule.accountBalance变量值:', accountModule.accountBalance);

                        // 分批渲染数据，避免页面卡顿
                        this.renderTransactionsInBatches(pageData, tbody, displayBalance, () => {
                            // 渲染分页控件
                            this.renderPaginationControls();
                            
                            if (btn) {
                                btn.textContent = '🔄 刷新交易流水';
                                btn.disabled = false;
                            }
                            this.isLoading = false;
                        });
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
                        
                        if (btn) {
                            btn.textContent = '🔄 刷新交易流水';
                            btn.disabled = false;
                        }
                        this.isLoading = false;
                    }
                } else {
                    throw new Error(data.error || '加载失败');
                }
            })
            .catch(error => {
                this.isLoading = false;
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
    
    // 获取分页后的交易记录
    getPagedTransactions(page) {
        const startIndex = (page - 1) * this.pageSize;
        const endIndex = Math.min(startIndex + this.pageSize, this.allTransactions.length);
        return this.allTransactions.slice(startIndex, endIndex);
    }
    
    // 分批渲染交易记录
    renderTransactionsInBatches(transactions, tbody, displayBalance, callback) {
        // 清空现有数据
        tbody.innerHTML = '';
        
        const batchSize = 10; // 每批10条
        let currentIndex = 0;
        
        const renderBatch = () => {
            const endIndex = Math.min(currentIndex + batchSize, transactions.length);
            
            for (let i = currentIndex; i < endIndex; i++) {
                const trade = transactions[i];
                const row = document.createElement('tr');
                const actionText = trade.action === 'open_position' ? '🔵 开仓' : '🔴 平仓';
                const sideText = trade.side === 'long' ? '做多' : (trade.side === 'short' ? '做空' : trade.side);

                // 确保使用正确的交易时间戳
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
            }
            
            currentIndex = endIndex;
            
            if (currentIndex < transactions.length) {
                // 使用requestAnimationFrame避免UI阻塞
                requestAnimationFrame(renderBatch);
            } else {
                // 完成渲染后执行回调
                if (callback) callback();
            }
        };
        
        // 开始渲染
        renderBatch();
    }
    
    // 渲染分页控件
    renderPaginationControls() {
        const container = document.getElementById('transactions-pagination-container');
        if (!container) {
            // 如果容器不存在，创建它
            const transactionsContainer = document.getElementById('transactions-container');
            if (transactionsContainer) {
                const paginationDiv = document.createElement('div');
                paginationDiv.id = 'transactions-pagination-container';
                paginationDiv.style.textAlign = 'center';
                paginationDiv.style.marginTop = '20px';
                transactionsContainer.appendChild(paginationDiv);
                container = paginationDiv;
            } else {
                return;
            }
        }
        
        // 创建分页HTML
        let paginationHTML = `
            <div style="display: inline-block; margin: 10px 0;">
                <button class="btn" onclick="tradingHistoryModule.changePage(${Math.max(1, this.transactionsPage - 1)})" 
                        ${this.transactionsPage === 1 ? 'disabled' : ''}>上一页</button>
                <span style="margin: 0 10px;">第 ${this.transactionsPage} / ${this.totalPages} 页</span>
                <button class="btn" onclick="tradingHistoryModule.changePage(${this.transactionsPage + 1})" 
                        ${this.transactionsPage >= this.totalPages ? 'disabled' : ''}>下一页</button>
            </div>
        `;
        
        container.innerHTML = paginationHTML;
    }
    
    // 切换页面
    changePage(page) {
        if (page < 1 || page > this.totalPages || this.isLoading) return;
        
        this.isLoading = true;
        this.transactionsPage = page;
        
        // 平滑滚动到表格顶部
        const table = document.querySelector('#transactions-table');
        if (table) {
            table.scrollIntoView({ behavior: 'smooth' });
        }
        
        // 显示加载状态
        const tbody = document.getElementById('transactions-tbody');
        const loadingRow = document.createElement('tr');
        loadingRow.innerHTML = `
            <td colspan="11" style="text-align: center; padding: 20px;">
                <span>加载中...</span>
            </td>
        `;
        tbody.appendChild(loadingRow);
        
        // 使用setTimeout避免UI阻塞
        setTimeout(() => {
            const pageData = this.getPagedTransactions(page);
            const displayBalance = accountModule.accountBalance || 1000.0;
            
            this.renderTransactionsInBatches(pageData, tbody, displayBalance, () => {
                // 更新统计信息
                const countElement = document.getElementById('transactions-count');
                if (countElement) {
                    const openCount = this.allTransactions.filter(trade => trade.action === 'open_position').length;
                    const closeCount = this.allTransactions.filter(trade => trade.action === 'close_position').length;
                    const currentPositions = 0;
                    countElement.textContent = `总${this.totalTransactions}笔 (开仓${openCount}笔, 平仓${closeCount}笔, 当前${currentPositions}仓位) - 第${page}/${this.totalPages}页`;
                }
                
                this.renderPaginationControls();
                this.isLoading = false;
            });
        }, 100);
    }
    }
}

// 创建全局实例
const tradingHistoryModule = new TradingHistoryModule();