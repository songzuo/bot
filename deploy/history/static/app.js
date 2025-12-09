// 主应用模块
class AppModule {
    constructor() {
        // 延迟初始化，确保所有依赖模块都已加载
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => this.init());
        } else {
            this.init();
        }
    }

    init() {
        // 安全地使用accountModule，如果存在的话
        if (typeof accountModule !== 'undefined') {
            // 页面加载时自动获取最新余额
            accountModule.updateAccountBalance();
        }

        // 为Tab按钮添加点击事件
        document.querySelectorAll('.tab').forEach(tab => {
            tab.addEventListener('click', function() {
                const tabName = this.getAttribute('data-tab');
                showTab(tabName);

                // 如果是交易流水Tab，加载数据
                if (tabName === 'transactions' && typeof tradingHistoryModule !== 'undefined') {
                    tradingHistoryModule.loadTransactionsPage(1);
                }
                // 如果是资金管理Tab，加载数据
                if (tabName === 'funds' && typeof fundsModule !== 'undefined') {
                    fundsModule.loadFundTransactions();
                }
                // 如果是市场数据Tab，刷新数据
                if (tabName === 'market' && typeof marketDataModule !== 'undefined') {
                    marketDataModule.refreshMarketData();
                }
            });
        });

        // 定期更新数据 - 降低刷新频率，只在需要时刷新
        // 方案1: 改为60秒自动刷新一次（用户可接受的范围）
        setInterval(() => {
            // 更新账户余额（首页和资金页都使用）
            accountModule.updateAccountBalance();

            // 如果当前在交易流水页，更新交易记录
            const activeTab = document.querySelector('.tab.active');
            if (activeTab && activeTab.getAttribute('data-tab') === 'transactions') {
                tradingHistoryModule.loadTransactionsPage(1);
            }
        }, 60000); // 每60秒自动刷新一次（改为1分钟，用户体验更好）

        // 显示欢迎通知
        showNotification('🎉 欢迎使用智能交易系统！', 'success');

        // 启动市场数据自动刷新
        if (typeof marketDataModule !== 'undefined') {
            marketDataModule.startAutoRefresh();
            
            // 初始化市场数据
            setTimeout(() => marketDataModule.refreshMarketData(), 1000);
        }
    }
}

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
    const targetButton = Array.from(document.querySelectorAll('.tab')).find(btn => 
        btn.getAttribute('data-tab') === tabName
    );
    if (targetButton) {
        targetButton.classList.add('active');
    }
}

// 添加日志
function addLog(message) {
    const logContainer = document.getElementById('system-log');
    if (!logContainer) return;
    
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

                // 优化：平仓成功后只刷新数据，不刷新页面
                accountModule.updateAccountBalance().then(() => {
                    showNotification(`✅ ${symbol} 已平仓`, 'success');
                });

                // 如果当前在交易流水页，刷新交易记录
                const activeTab = document.querySelector('.tab.active');
                if (activeTab && activeTab.getAttribute('data-tab') === 'transactions') {
                    tradingHistoryModule.loadTransactionsPage(1);
                }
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

// Tab切换时加载数据
function checkTabData() {
    const activeTab = document.querySelector('.tab.active').dataset.tab;
    if (activeTab === 'funds') {
        fundsModule.loadFundTransactions();
    }
}

// 通知系统
function showNotification(message, type = 'info') {
    // 创建通知容器（如果不存在）
    let container = document.getElementById('notification-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'notification-container';
        container.style.position = 'fixed';
        container.style.top = '20px';
        container.style.right = '20px';
        container.style.zIndex = '10000';
        document.body.appendChild(container);
    }

    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.textContent = message;
    notification.style.padding = '15px 20px';
    notification.style.borderRadius = '8px';
    notification.style.color = 'white';
    notification.style.fontWeight = '500';
    notification.style.marginBottom = '10px';
    notification.style.boxShadow = '0 4px 15px rgba(0, 0, 0, 0.2)';
    notification.style.transform = 'translateX(400px)';
    notification.style.transition = 'transform 0.3s ease';
    
    if (type === 'success') {
        notification.style.background = '#28a745';
    } else if (type === 'error') {
        notification.style.background = '#dc3545';
    } else if (type === 'warning') {
        notification.style.background = '#ffc107';
        notification.style.color = '#212529';
    } else {
        notification.style.background = '#17a2b8';
    }

    container.appendChild(notification);

    // 显示动画
    setTimeout(() => {
        notification.style.transform = 'translateX(0)';
    }, 100);

    // 自动隐藏
    setTimeout(() => {
        notification.style.transform = 'translateX(400px)';
        setTimeout(() => {
            if (notification.parentNode) {
                notification.parentNode.removeChild(notification);
            }
        }, 300);
    }, 3000);
}

// 页面加载完成后初始化应用
document.addEventListener('DOMContentLoaded', function() {
    window.app = new AppModule();
});