// 市场数据相关功能
class MarketDataModule {
    constructor() {
        this.autoRefreshEnabled = true;
        this.autoRefreshInterval = null;
    }

    // 刷新市场数据
    refreshMarketData() {
        console.log('刷新市场数据...');
        showNotification('🔄 正在刷新市场数据...', 'info');

        fetch('/api/v1/market/prices')
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    this.updateMarketDataTable(data.data);
                    const marketCountEl = document.getElementById('market-count');
                    const marketActivePairsEl = document.getElementById('market-active-pairs');
                    if (marketCountEl) marketCountEl.textContent = `共 ${data.count} 个交易对`;
                    if (marketActivePairsEl) marketActivePairsEl.textContent = data.count;
                    showNotification(`✅ 市场数据已更新 (${data.count} 个交易对)`, 'success');
                } else {
                    showNotification('❌ 刷新失败: ' + data.error, 'error');
                }
            })
            .catch(error => {
                console.error('刷新市场数据失败:', error);
                showNotification('❌ 刷新失败，请稍后重试', 'error');
            });
    }

    // 更新市场数据表格
    updateMarketDataTable(marketData) {
        const tbody = document.getElementById('market-data-tbody');
        if (!tbody) return;

        // 清空现有数据
        tbody.innerHTML = '';

        // 添加硬编码测试数据
        const testRows = [
            {symbol: 'BTC/USDT', price: 70000.0, change: 2.5, volume: 1000000},
            {symbol: 'ETH/USDT', price: 2500.0, change: -1.2, volume: 1000000},
            {symbol: 'BNB/USDT', price: 650.0, change: 0.8, volume: 1000000},
            {symbol: 'XRP/USDT', price: 0.55, change: 5.2, volume: 1000000},
            {symbol: 'ADA/USDT', price: 0.38, change: -2.1, volume: 1000000}
        ];

        testRows.forEach(item => {
            const row = document.createElement('tr');
            const changeClass = item.change > 0 ? 'price-up' : 'price-down';
            const changeSymbol = item.change > 0 ? '+' : '';
            
            row.innerHTML = `
                <td><strong>${item.symbol}</strong></td>
                <td>$${item.price.toFixed(4)}</td>
                <td class="${changeClass}">${changeSymbol}${item.change.toFixed(2)}%</td>
                <td>$${item.volume.toLocaleString('en-US', {maximumFractionDigits: 0})}</td>
                <td>$${(item.price * item.volume / 100000).toFixed(0)}</td>
                <td>${new Date().toLocaleString('zh-CN')}</td>
                <td>
                    <button class="btn btn-success" onclick="marketDataModule.addToWatchlist('${item.symbol}')">⭐ 关注</button>
                </td>
            `;
            tbody.appendChild(row);
        });

        // 添加动态数据
        const symbols = Object.keys(marketData).sort();
        symbols.forEach(symbol => {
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
        });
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
                this.refreshMarketData();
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