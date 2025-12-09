// 资金管理相关功能
class FundsModule {
    // 加载资金变动记录
    loadFundTransactions() {
        console.log('加载资金变动记录...');
        
        fetch('/api/v1/account/transactions?limit=100')
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    const transactions = data.data.transactions;
                    const tbody = document.getElementById('fund-transactions-tbody');
                    
                    if (!tbody) return;
                    
                    if (transactions.length === 0) {
                        tbody.innerHTML = '<tr><td colspan="7" style="text-align: center; padding: 20px; color: #999;">暂无资金变动记录</td></tr>';
                        return;
                    }
                    
                    tbody.innerHTML = '';
                    
                    transactions.forEach(tx => {
                        const row = document.createElement('tr');
                        const time = new Date(tx.timestamp * 1000).toLocaleString('zh-CN');
                        const typeClass = tx.type === 'deposit' ? 'color: #4caf50; font-weight: bold;' : 'color: #f44336; font-weight: bold;';
                        
                        row.innerHTML = `
                            <td>${time}</td>
                            <td style="${typeClass}">${tx.type_text}</td>
                            <td style="${typeClass}">$${tx.amount.toFixed(2)}</td>
                            <td>$${tx.balance_before.toFixed(2)}</td>
                            <td>$${tx.balance_after.toFixed(2)}</td>
                            <td>${tx.note || '-'}</td>
                            <td>✅ ${tx.status}</td>
                        `;
                        
                        tbody.appendChild(row);
                    });

                    // 不在这里更新余额，由 accountModule.updateAccountBalance 统一处理
                    // 注意：loadFundTransactions 使用 /api/v1/account/transactions API
                    // 而余额更新使用 /api/v1/account/balance API

                } else {
                    console.error('加载资金变动记录失败:', data.error);
                }
            })
            .catch(error => {
                console.error('加载资金变动记录失败:', error);
            });
    }

    // 处理入金
    handleDeposit() {
        const amountInput = document.getElementById('deposit-amount');
        const noteInput = document.getElementById('deposit-note');
        
        const amount = parseFloat(amountInput.value);
        const note = noteInput.value || '';
        
        if (!amount || amount <= 0) {
            alert('请输入有效的入金金额！');
            amountInput.focus();
            return;
        }
        
        console.log('提交入金请求:', { amount, note });
        
        fetch('/api/v1/account/deposit', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                amount: amount,
                note: note
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                alert(`✅ ${data.message}`);
                amountInput.value = '';
                noteInput.value = '';
                this.loadFundTransactions();

                // 关键修复：入金成功后刷新所有余额显示
                accountModule.updateAccountBalance().then(() => {
                    showNotification('🎉 余额已更新', 'success');
                });
            } else {
                alert(`❌ 入金失败: ${data.error}`);
            }
        })
        .catch(error => {
            console.error('入金请求失败:', error);
            alert('❌ 入金请求失败，请稍后重试');
        });
    }

    // 处理出金
    handleWithdraw() {
        const amountInput = document.getElementById('withdraw-amount');
        const noteInput = document.getElementById('withdraw-note');
        
        const amount = parseFloat(amountInput.value);
        const note = noteInput.value || '';
        
        if (!amount || amount <= 0) {
            alert('请输入有效的出金金额！');
            amountInput.focus();
            return;
        }
        
        if (!confirm(`确定要出金 $${amount.toFixed(2)} 吗？`)) {
            return;
        }
        
        console.log('提交出金请求:', { amount, note });
        
        fetch('/api/v1/account/withdraw', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                amount: amount,
                note: note
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                alert(`✅ ${data.message}`);
                amountInput.value = '';
                noteInput.value = '';
                this.loadFundTransactions();

                // 关键修复：出金成功后刷新所有余额显示
                accountModule.updateAccountBalance().then(() => {
                    showNotification('🎉 余额已更新', 'success');
                });
            } else {
                alert(`❌ 出金失败: ${data.error}`);
            }
        })
        .catch(error => {
            console.error('出金请求失败:', error);
            alert('❌ 出金请求失败，请稍后重试');
        });
    }
}

// 创建全局实例
const fundsModule = new FundsModule();