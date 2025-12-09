// 市场数据相关功能
class MarketDataModule {
    constructor() {
        this.autoRefreshEnabled = true;
        this.autoRefreshInterval = null;
        // 分页相关属性
        this.currentPage = 1;
        this.pageSize = 20; // 每页显示20条
        this.totalPages = 1;
        this.totalItems = 0;
        this.isLoading = false;
        this.allMarketData = {}; // 存储所有数据，用于前端分页
    }

    // 刷新市场数据
    refreshMarketData(page = 1, resetData = true) {
        if (this.isLoading) return;
        
        this.isLoading = true;
        console.log('刷新市场数据...');
        showNotification('🔄 正在刷新市场数据...', 'info');
        
        // 重置数据
        if (resetData) {
            this.currentPage = 1;
            this.allMarketData = {};
        }

        fetch('/api/v1/market/prices')
            .then(response => response.json())
            .then(data => {
                this.isLoading = false;
                if (data.success) {
                    // 存储所有数据
                    this.allMarketData = data.data;
                    this.totalItems = data.count;
                    this.totalPages = Math.ceil(this.totalItems / this.pageSize);
                    
                    // 显示当前页数据
                    this.currentPage = page;
                    this.updateMarketDataTable(this.getPagedData(page));
                    
                    const marketCountEl = document.getElementById('market-count');
                    const marketActivePairsEl = document.getElementById('market-active-pairs');
                    if (marketCountEl) marketCountEl.textContent = `共 ${this.totalItems} 个交易对 (显示第 ${page} 页)`;
                    if (marketActivePairsEl) marketActivePairsEl.textContent = this.totalItems;
                    
                    showNotification(`✅ 市场数据已更新 (${this.totalItems} 个交易对)`, 'success');
                } else {
                    showNotification('❌ 刷新失败: ' + data.error, 'error');
                }
            })
            .catch(error => {
                this.isLoading = false;
                console.error('刷新市场数据失败:', error);
                showNotification('❌ 刷新失败，请稍后重试', 'error');
            });
    }
    
    // 获取分页数据
    getPagedData(page) {
        const symbols = Object.keys(this.allMarketData).sort();
        const startIndex = (page - 1) * this.pageSize;
        const endIndex = Math.min(startIndex + this.pageSize, symbols.length);
        const pagedSymbols = symbols.slice(startIndex, endIndex);
        
        const pagedData = {};
        pagedSymbols.forEach(symbol => {
            pagedData[symbol] = this.allMarketData[symbol];
        });
        
        return pagedData;
    }

    // 更新市场数据表格
    updateMarketDataTable(marketData) {
        const tbody = document.getElementById('market-data-tbody');
        if (!tbody) return;

        // 清空现有数据
        tbody.innerHTML = '';

        // 添加动态数据
        const symbols = Object.keys(marketData).sort();
        
        // 如果没有数据，显示空状态
        if (symbols.length === 0) {
            const emptyRow = document.createElement('tr');
            emptyRow.innerHTML = `
                <td colspan="7" style="text-align: center; padding: 20px;">
                    <em>暂无市场数据</em>
                </td>
            `;
            tbody.appendChild(emptyRow);
            return;
        }

        // 分批处理DOM更新，避免页面卡顿
        const batchSize = 10;
        let currentIndex = 0;
        
        const processBatch = () => {
            const endIndex = Math.min(currentIndex + batchSize, symbols.length);
            
            for (let i = currentIndex; i < endIndex; i++) {
                const symbol = symbols[i];
                const data = marketData[symbol];
                const row = document.createElement('tr');

                const changePercent = (data.change * 100).toFixed(2);
                const changeClass = data.change > 0 ? 'price-up' : 'price-down';
                const changeSymbol = data.change > 0 ? '+' : '';

                const timestamp = new Date(data.timestamp * 1000).toLocaleString('zh-CN');
                const marketCap = (data.price * data.volume / 100000).toFixed(0);

                row.innerHTML = `
                    <td><strong>${symbol}</strong></td>
                    <td>$${data.price.toFixed(4)}</td>
                    <td class="${changeClass}">${changeSymbol}${changePercent}%</td>
                    <td>$${data.volume.toLocaleString('en-US', {maximumFractionDigits: 0})}</td>
                    <td>$${parseFloat(marketCap).toLocaleString('en-US', {maximumFractionDigits: 0})}</td>
                    <td>${timestamp}</td>
                    <td>
                        <button class="btn btn-success" onclick="marketDataModule.addToWatchlist('${symbol}')">⭐ 关注</button>
                    </td>
                `;
                tbody.appendChild(row);
            }
            
            currentIndex = endIndex;
            
            if (currentIndex < symbols.length) {
                // 使用requestAnimationFrame避免UI阻塞
                requestAnimationFrame(processBatch);
            } else {
                // 渲染完所有数据后，添加分页控制
                this.renderPaginationControls();
            }
        };
        
        // 开始分批处理
        processBatch();
    }
    
    // 渲染分页控制
    renderPaginationControls() {
        const container = document.getElementById('market-pagination-container');
        if (!container) {
            // 如果容器不存在，创建它
            const table = document.querySelector('#market table');
            if (table) {
                const paginationDiv = document.createElement('div');
                paginationDiv.id = 'market-pagination-container';
                paginationDiv.style.textAlign = 'center';
                paginationDiv.style.marginTop = '20px';
                table.parentNode.insertBefore(paginationDiv, table.nextSibling);
                container = paginationDiv;
            } else {
                return;
            }
        }
        
        // 创建分页HTML
        let paginationHTML = `
            <div style="display: inline-block; margin: 10px 0;">
                <button class="btn" onclick="marketDataModule.changePage(${Math.max(1, this.currentPage - 1)})" 
                        ${this.currentPage === 1 ? 'disabled' : ''}>上一页</button>
                <span style="margin: 0 10px;">第 ${this.currentPage} / ${this.totalPages} 页</span>
                <button class="btn" onclick="marketDataModule.changePage(${this.currentPage + 1})" 
                        ${this.currentPage >= this.totalPages ? 'disabled' : ''}>下一页</button>
            </div>
        `;
        
        // 添加加载更多按钮（可选）
        if (this.currentPage < this.totalPages) {
            paginationHTML += `
                <div style="margin-top: 10px;">
                    <button class="btn btn-primary" onclick="marketDataModule.loadMoreData()">加载更多</button>
                </div>
            `;
        }
        
        container.innerHTML = paginationHTML;
    }
    
    // 切换页面
    changePage(page) {
        if (page < 1 || page > this.totalPages || this.isLoading) return;
        
        this.isLoading = true;
        // 平滑滚动到表格顶部
        const table = document.querySelector('#market table');
        if (table) {
            table.scrollIntoView({ behavior: 'smooth' });
        }
        
        // 显示加载状态
        const tbody = document.getElementById('market-data-tbody');
        const loadingRow = document.createElement('tr');
        loadingRow.id = 'market-loading-row';
        loadingRow.innerHTML = `
            <td colspan="7" style="text-align: center; padding: 20px;">
                <span>加载中...</span>
            </td>
        `;
        tbody.appendChild(loadingRow);
        
        // 使用setTimeout避免UI阻塞
        setTimeout(() => {
            this.currentPage = page;
            this.updateMarketDataTable(this.getPagedData(page));
            this.isLoading = false;
        }, 100);
    }
    
    // 加载更多数据（在当前数据后面追加）
    loadMoreData() {
        if (this.currentPage >= this.totalPages || this.isLoading) return;
        
        this.isLoading = true;
        const nextPage = this.currentPage + 1;
        const moreData = this.getPagedData(nextPage);
        const tbody = document.getElementById('market-data-tbody');
        
        // 禁用加载更多按钮
        const loadMoreBtn = document.querySelector('#market-pagination-container button.btn-primary');
        if (loadMoreBtn) {
            loadMoreBtn.disabled = true;
            loadMoreBtn.textContent = '加载中...';
        }
        
        // 追加数据
        const symbols = Object.keys(moreData).sort();
        
        // 分批处理DOM更新
        const batchSize = 10;
        let currentIndex = 0;
        
        const appendBatch = () => {
            const endIndex = Math.min(currentIndex + batchSize, symbols.length);
            
            for (let i = currentIndex; i < endIndex; i++) {
                const symbol = symbols[i];
                const data = moreData[symbol];
                const row = document.createElement('tr');

                const changePercent = (data.change * 100).toFixed(2);
                const changeClass = data.change > 0 ? 'price-up' : 'price-down';
                const changeSymbol = data.change > 0 ? '+' : '';

                const timestamp = new Date(data.timestamp * 1000).toLocaleString('zh-CN');
                const marketCap = (data.price * data.volume / 100000).toFixed(0);

                row.innerHTML = `
                    <td><strong>${symbol}</strong></td>
                    <td>$${data.price.toFixed(4)}</td>
                    <td class="${changeClass}">${changeSymbol}${changePercent}%</td>
                    <td>$${data.volume.toLocaleString('en-US', {maximumFractionDigits: 0})}</td>
                    <td>$${parseFloat(marketCap).toLocaleString('en-US', {maximumFractionDigits: 0})}</td>
                    <td>${timestamp}</td>
                    <td>
                        <button class="btn btn-success" onclick="marketDataModule.addToWatchlist('${symbol}')">⭐ 关注</button>
                    </td>
                `;
                tbody.appendChild(row);
            }
            
            currentIndex = endIndex;
            
            if (currentIndex < symbols.length) {
                requestAnimationFrame(appendBatch);
            } else {
                // 更新页码
                this.currentPage = nextPage;
                this.renderPaginationControls();
                this.isLoading = false;
            }
        };
        
        appendBatch();
    }

    // 切换自动刷新
    toggleAutoRefresh() {
        this.autoRefreshEnabled = !this.autoRefreshEnabled;
        const statusEl = document.getElementById('auto-refresh-status');
        const btn = event.target;

        if (this.autoRefreshEnabled) {
            statusEl.textContent = '已开启';
            btn.className = 'btn btn-success';
            this.startAutoRefresh();
            showNotification('⏰ 自动刷新已开启', 'info');
        } else {
            statusEl.textContent = '已关闭';
            btn.className = 'btn btn-warning';
            this.stopAutoRefresh();
            showNotification('⏸️ 自动刷新已关闭', 'warning');
        }
    }

    // 启动自动刷新
    startAutoRefresh() {
        if (this.autoRefreshInterval) {
            clearInterval(this.autoRefreshInterval);
        }
        this.autoRefreshInterval = setInterval(() => {
            // 只在市场数据tab激活时刷新
            const activeTab = document.querySelector('.tab.active');
            if (activeTab && activeTab.getAttribute('data-tab') === 'market') {
                // 自动刷新时保持当前页码
                this.refreshMarketData(this.currentPage, false);
            }
        }, 30000); // 每30秒自动刷新
    }

    // 停止自动刷新
    stopAutoRefresh() {
        if (this.autoRefreshInterval) {
            clearInterval(this.autoRefreshInterval);
            this.autoRefreshInterval = null;
        }
    }

    // 添加到关注列表
    addToWatchlist(symbol) {
        showNotification(`⭐ ${symbol} 已添加到关注列表`, 'success');
    }
}

// 创建全局实例
const marketDataModule = new MarketDataModule();