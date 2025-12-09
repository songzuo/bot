// 账户管理相关功能
class AccountModule {
    constructor() {
        this.accountBalance = 1000.0;
    }

    // 动态获取最新账户余额的函数
    updateAccountBalance() {
        return fetch('/api/v1/account/balance')
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    // 更新全局变量
                    this.accountBalance = parseFloat(data.data.account_balance);
                    
                    // 更新首页余额显示
                    this.updateHomepageBalance(data.data);
                    
                    // 更新资金管理页面余额显示
                    this.updateFundsPageBalance(data.data);
                    
                    return this.accountBalance;
                }
            })
            .catch(error => {
                console.error('获取账户余额失败:', error);
                return this.accountBalance; // 返回当前值
            });
    }

    // 更新首页余额显示
    updateHomepageBalance(balance) {
        // 更新首页各个余额字段（统一转换为数字，防止NaN）
        const fields = {
            'homepage-account-balance': Number(balance.account_balance) || 0,
            'homepage-available-balance': Number(balance.available_balance) || 0,
            'homepage-margin-used': Number(balance.margin_used) || 0,
            'homepage-unrealized-pnl': Number(balance.total_unrealized_pnl) || 0
        };

        // 计算总盈亏（优先使用后端提供的 total_pnl，否则用 realized+unrealized）
        const realized = Number(balance.total_realized_pnl) || 0;
        const unrealized = Number(balance.total_unrealized_pnl) || 0;
        const totalFromBackend = Number(balance.total_pnl);
        const totalPnl = Number.isFinite(totalFromBackend) ? totalFromBackend : (realized + unrealized);
        fields['homepage-total-pnl'] = totalPnl;

        // 更新每个字段
        for (const [id, rawValue] of Object.entries(fields)) {
            const element = document.getElementById(id);
            if (element) {
                const value = Number(rawValue) || 0;
                const formattedValue = value.toLocaleString('en-US', {
                    minimumFractionDigits: 2,
                    maximumFractionDigits: 2
                });

                // 处理盈亏字段的颜色
                if (id.includes('pnl')) {
                    element.className = `value ${value >= 0 ? 'pnl-positive' : 'pnl-negative'}`;
                }

                element.textContent = `$${formattedValue}`;
            }
        }
    }

    // 更新资金管理页面余额显示
    updateFundsPageBalance(balance) {
        const totalBalanceEl = document.getElementById('fund-total-balance');
        const availableBalanceEl = document.getElementById('fund-available-balance');

        // 使用API返回的正确字段名
        if (totalBalanceEl) {
            totalBalanceEl.textContent = `$${balance.account_balance.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;
        }
        if (availableBalanceEl) {
            // 注意：available_balance可能是负数（使用了保证金），直接显示
            const available = balance.available_balance;
            const formatted = available.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
            availableBalanceEl.textContent = `$${formatted}`;
            availableBalanceEl.style.color = available < 0 ? '#f44336' : '#4CAF50';
        }
    }

    // 手动刷新资金管理页面
    refreshFundsPage() {
        showNotification('🔄 正在刷新资金数据...', 'info');
        this.updateAccountBalance().then(() => {
            // loadFundTransactions(); // 这个函数在其他模块中定义
            showNotification('✅ 资金数据已刷新', 'success');
        });
    }
}

// 创建全局实例
const accountModule = new AccountModule();