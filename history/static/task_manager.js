/**
 * 任务管理模块 - 处理数据采集任务的创建、查询和状态跟踪
 */
class TaskManager {
    constructor() {
        this.refreshInterval = 40000; // 默认40秒刷新一次
        this.refreshTimer = null;
        this.isPolling = false;
        this.lastUpdateTime = null;
        this.init();
    }
    
    init() {
        // 初始化设置面板
        this.initializeRefreshSettings();
        // 加载任务列表
        this.loadTasks();
        // 开始自动轮询
        this.startPolling();
        // 绑定事件监听器
        this.bindEventListeners();
    }

    // 这个方法已被移动到init方法中调用
    
    // 初始化刷新设置界面
    initializeRefreshSettings() {
        // 创建刷新设置面板
        const createRefreshSettingsPanel = () => {
            const settingsPanel = document.createElement('div');
            settingsPanel.id = 'refresh-settings-panel';
            settingsPanel.className = 'refresh-settings';
            settingsPanel.innerHTML = `
                <div class="settings-section">
                    <h3>自动刷新设置</h3>
                    <div class="settings-row">
                        <label for="refresh-interval">刷新间隔（秒）:</label>
                        <input type="number" id="refresh-interval" min="5" max="300" step="5" value="${this.refreshInterval / 1000}">
                    </div>
                    <div class="settings-row">
                        <label>
                            <input type="checkbox" id="auto-refresh-toggle" checked>
                            启用自动刷新
                        </label>
                    </div>
                    <div class="settings-row">
                        <button id="apply-settings" class="apply-button">应用设置</button>
                        <button id="manual-refresh" class="refresh-button">立即刷新</button>
                    </div>
                    <div class="last-update-info">
                        <span id="last-update-time">最后更新: 无</span>
                    </div>
                </div>
            `;
            
            // 添加样式
            const style = document.createElement('style');
            style.textContent = `
                .refresh-settings {
                    background-color: #f9f9f9;
                    border: 1px solid #ddd;
                    border-radius: 8px;
                    padding: 15px;
                    margin-bottom: 20px;
                    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                }
                
                .settings-section h3 {
                    margin-top: 0;
                    color: #333;
                    border-bottom: 1px solid #ddd;
                    padding-bottom: 10px;
                }
                
                .settings-row {
                    display: flex;
                    align-items: center;
                    margin-bottom: 10px;
                }
                
                .settings-row label {
                    margin-right: 10px;
                    font-weight: normal;
                }
                
                .settings-row input[type="number"] {
                    width: 100px;
                    padding: 5px;
                    border: 1px solid #ccc;
                    border-radius: 4px;
                }
                
                .apply-button,
                .refresh-button {
                    padding: 8px 12px;
                    margin-right: 10px;
                    border: none;
                    border-radius: 4px;
                    cursor: pointer;
                    font-size: 14px;
                }
                
                .apply-button {
                    background-color: #2196F3;
                    color: white;
                }
                
                .apply-button:hover {
                    background-color: #1976D2;
                }
                
                .refresh-button {
                    background-color: #4CAF50;
                    color: white;
                }
                
                .refresh-button:hover {
                    background-color: #45a049;
                }
                
                .last-update-info {
                    margin-top: 10px;
                    font-size: 12px;
                    color: #666;
                }
            `;
            document.head.appendChild(style);
            
            return settingsPanel;
        };
        
        // 在适当位置插入设置面板
        const taskContainer = document.querySelector('.task-container');
        if (taskContainer) {
            const settingsPanel = createRefreshSettingsPanel();
            taskContainer.insertBefore(settingsPanel, taskContainer.firstChild);
            
            // 添加事件监听
            document.getElementById('apply-settings').addEventListener('click', () => this.applyRefreshSettings());
            document.getElementById('manual-refresh').addEventListener('click', () => this.loadTasks());
            document.getElementById('auto-refresh-toggle').addEventListener('change', (e) => {
                this.isPolling = e.target.checked;
                if (this.isPolling) {
                    this.startPolling();
                } else {
                    this.stopPolling();
                }
            });
        }
    }
    
    // 应用刷新设置
    applyRefreshSettings() {
        const intervalInput = document.getElementById('refresh-interval');
        const toggleCheckbox = document.getElementById('auto-refresh-toggle');
        
        if (intervalInput && !isNaN(parseInt(intervalInput.value))) {
            // 验证输入范围
            const newInterval = Math.max(5, Math.min(300, parseInt(intervalInput.value))) * 1000; // 转换为毫秒
            this.refreshInterval = newInterval;
            
            // 更新自动刷新状态
            this.isPolling = toggleCheckbox.checked;
            
            // 重新启动轮询
            this.stopPolling();
            if (this.isPolling) {
                this.startPolling();
            }
            
            showNotification(`✅ 刷新设置已更新：${this.refreshInterval / 1000}秒 ${this.isPolling ? '(已启用)' : '(已禁用)'}`, 'success');
        }
    }
    
    // 更新最后刷新时间
    updateLastRefreshTime() {
        this.lastUpdateTime = new Date();
        const timeElement = document.getElementById('last-update-time');
        if (timeElement) {
            timeElement.textContent = `最后更新: ${this.lastUpdateTime.toLocaleTimeString('zh-CN')}`;
        }
    }

    bindEventListeners() {
        // 等待DOM加载完成后绑定事件
        document.addEventListener('DOMContentLoaded', () => {
            // 如果存在完整采集按钮，则绑定点击事件
            const fullCollectBtn = document.getElementById('start-full-collection');
            if (fullCollectBtn) {
                fullCollectBtn.addEventListener('click', () => this.startFullCollection());
            }

            // 如果存在增量采集按钮，则绑定点击事件
            const incCollectBtn = document.getElementById('start-incremental-collection');
            if (incCollectBtn) {
                incCollectBtn.addEventListener('click', () => this.startIncrementalCollection());
            }

            // 如果存在批量采集按钮，则绑定点击事件
            const batchCollectBtn = document.getElementById('start-batch-collection');
            if (batchCollectBtn) {
                batchCollectBtn.addEventListener('click', () => this.startBatchCollection());
            }

            // 如果存在任务状态刷新按钮，则绑定点击事件
            const refreshTasksBtn = document.getElementById('refresh-tasks');
            if (refreshTasksBtn) {
                refreshTasksBtn.addEventListener('click', () => this.loadTasks());
            }
        });
    }

    // 启动完整数据采集
    startFullCollection() {
        // 获取交易对输入
        const symbol = prompt('请输入要采集的交易对 (例如: BTC/USDT):', 'BTC/USDT');
        if (!symbol) {
            showNotification('⚠️ 请输入有效的交易对', 'warning');
            return;
        }
        
        // 显示加载中状态
        this.showLoading('正在准备完整数据采集...');

        // 发送API请求
        fetch('/api/collect', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({symbol: symbol})
        })
        .then(response => {
            // 隐藏加载状态
            this.hideLoading();
            
            // 先检查响应状态
            if (!response.ok) {
                throw new Error(`HTTP错误! 状态码: ${response.status}`);
            }
            
            // 尝试解析JSON
            return response.text().then(text => {
                try {
                    return JSON.parse(text);
                } catch (e) {
                    // 处理非JSON响应
                    throw new Error('服务器返回非JSON响应');
                }
            });
        })
        .then(data => {
            if (data.success) {
                showNotification(`✅ 完整数据采集任务已创建 (ID: ${data.task_id})`, 'success');
                // 自动开始轮询任务状态
                this.trackTaskStatus(data.task_id);
            } else {
                showNotification(`❌ 创建任务失败: ${data.error || '未知错误'}`, 'error');
            }
        })
        .catch(error => {
            this.hideLoading();
            // 显示友好的错误信息
            showNotification('⚠️ 数据采集服务当前不可用，请稍后再试', 'warning');
        });
    }

    // 启动增量数据采集
    startIncrementalCollection() {
        // 获取交易对输入
        const symbol = prompt('请输入要增量采集的交易对 (例如: BTC/USDT):', 'BTC/USDT');
        if (!symbol) {
            showNotification('⚠️ 请输入有效的交易对', 'warning');
            return;
        }
        
        this.showLoading('正在准备增量数据采集...');

        fetch('/api/incremental_collect', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({symbol: symbol})
        })
        .then(response => {
            this.hideLoading();
            
            // 先检查响应状态
            if (!response.ok) {
                throw new Error(`HTTP错误! 状态码: ${response.status}`);
            }
            
            // 尝试解析JSON
            return response.text().then(text => {
                try {
                    return JSON.parse(text);
                } catch (e) {
                    // 处理非JSON响应
                    throw new Error('服务器返回非JSON响应');
                }
            });
        })
        .then(data => {
            if (data.success) {
                showNotification(`✅ 增量数据采集任务已创建 (ID: ${data.task_id})`, 'success');
                this.trackTaskStatus(data.task_id);
            } else {
                // 特别处理增量采集的常见错误
                if (data.error && data.error.includes('未找到历史数据')) {
                    showNotification(`⚠️ ${data.error}\n请先进行完整采集`, 'warning');
                } else {
                    showNotification(`❌ 创建任务失败: ${data.error || '未知错误'}`, 'error');
                }
            }
        })
        .catch(error => {
            this.hideLoading();
            // 显示友好的错误信息
            showNotification('⚠️ 数据采集服务当前不可用，请稍后再试', 'warning');
        });
    }

    // 启动批量数据采集
    startBatchCollection() {
        // 允许用户输入要批量采集的交易对列表
        const symbolsInput = prompt('请输入要批量采集的交易对，用逗号分隔 (例如: BTC/USDT,ETH/USDT):', 'BTC/USDT,ETH/USDT,BNB/USDT');
        if (!symbolsInput) {
            showNotification('⚠️ 请输入有效的交易对列表', 'warning');
            return;
        }
        
        // 处理交易对列表
        const symbols = symbolsInput.split(',').map(s => s.trim()).filter(s => s);
        if (symbols.length === 0) {
            showNotification('⚠️ 请输入有效的交易对列表', 'warning');
            return;
        }

        this.showLoading(`正在准备批量数据采集 (${symbols.length}个交易对)...`);

        fetch('/api/batch_collect', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({symbols: symbols})
        })
        .then(response => {
            this.hideLoading();
            
            // 先检查响应状态
            if (!response.ok) {
                throw new Error(`HTTP错误! 状态码: ${response.status}`);
            }
            
            // 尝试解析JSON
            return response.text().then(text => {
                try {
                    return JSON.parse(text);
                } catch (e) {
                    // 处理非JSON响应
                    throw new Error('服务器返回非JSON响应');
                }
            });
        })
        .then(data => {
            if (data.success) {
                showNotification(`✅ 批量数据采集任务已创建 (ID: ${data.task_id})`, 'success');
                this.trackTaskStatus(data.task_id);
            } else {
                showNotification(`❌ 创建任务失败: ${data.error || '未知错误'}`, 'error');
            }
        })
        .catch(error => {
            this.hideLoading();
            // 显示友好的错误信息
            showNotification('⚠️ 数据采集服务当前不可用，请稍后再试', 'warning');
        });
    }

    // 轮询任务状态
    trackTaskStatus(taskId) {
        showNotification(`🔄 正在跟踪任务 ${taskId} 的状态...`, 'info');
        
        // 初始化重试计数
        this.retryCounts = this.retryCounts || {};
        this.retryCounts[taskId] = 0;
        
        // 初始化运行任务列表
        this.runningTasks = this.runningTasks || {};
        
        const pollTaskStatus = () => {
            fetch(`/api/task/${taskId}/status`, {
                method: 'GET',
                headers: {'Content-Type': 'application/json'}
            })
            .then(response => {
                if (!response.ok) {
                    throw new Error(`HTTP错误! 状态码: ${response.status}`);
                }
                return response.json();
            })
            .then(data => {
                if (data.status) {
                    // 增强日志记录，便于调试
                    console.log(`任务 ${taskId} 状态:`, data.status);
                    
                    // 更新任务状态显示
                    this.updateTaskStatusDisplay(taskId, data);
                    
                    // 如果任务已完成或失败，停止轮询
                    if (data.status === 'completed' || data.status === 'failed' || data.status === 'canceled') {
                        clearInterval(pollInterval);
                        delete this.runningTasks[taskId];
                        
                        if (data.status === 'completed') {
                            showNotification(`✅ 任务 ${taskId} 已成功完成！`, 'success');
                            // 自动加载任务列表
                            this.loadTasks();
                        } else if (data.status === 'failed') {
                            showNotification(`❌ 任务 ${taskId} 失败: ${data.error || '未知错误'}`, 'error');
                        } else if (data.status === 'canceled') {
                            showNotification(`⏹️ 任务 ${taskId} 已取消`, 'info');
                        }
                    } else {
                        // 添加任务到正在运行的任务列表中
                        this.runningTasks[taskId] = data;
                        
                        // 更新进度信息
                        if (data.progress && data.total) {
                            const progressPercent = Math.floor((data.progress / data.total) * 100);
                            // 避免频繁显示通知，只在进度有明显变化时显示
                            if (progressPercent % 10 === 0 || data.progress === data.total) {
                                showNotification(`⏳ 任务 ${taskId} 进行中: ${progressPercent}%`, 'info');
                            }
                        }
                    }
                }
            })
            .catch(error => {
                console.error(`跟踪任务 ${taskId} 状态失败:`, error);
                
                // 尝试重试几次
                if (this.retryCounts[taskId] < 3) {
                    this.retryCounts[taskId]++;
                    console.log(`第 ${this.retryCounts[taskId]} 次重试跟踪任务 ${taskId}`);
                } else {
                    // 多次重试失败，停止轮询
                    clearInterval(pollInterval);
                    delete this.runningTasks[taskId];
                    delete this.retryCounts[taskId];
                    showNotification(`❌ 多次尝试跟踪任务 ${taskId} 状态均失败`, 'error');
                }
            });
        };
        
        // 立即执行一次轮询
        pollTaskStatus();
        
        // 设置定时轮询，缩短轮询间隔提高响应速度
        const pollInterval = setInterval(pollTaskStatus, 2000); // 每2秒轮询一次
    }

    // 更新任务状态显示
    updateTaskStatusDisplay(taskId, taskData) {
        const taskElement = document.querySelector(`[data-task-id="${taskId}"]`);
        if (taskElement) {
            // 更新状态文本
            const statusElement = taskElement.querySelector('.task-status');
            if (statusElement) {
                statusElement.textContent = this.getStatusText(taskData.status);
                // 更新状态样式类
                statusElement.className = `task-status status-${taskData.status}`;
            }
            
            // 更新进度信息
            if (taskData.progress !== undefined && taskData.total !== undefined) {
                const progressElement = taskElement.querySelector('.task-progress');
                if (progressElement) {
                    const progressPercent = Math.floor((taskData.progress / taskData.total) * 100);
                    progressElement.textContent = `${progressPercent}%`;
                }
            }
        }
    }

    // 获取状态的可读文本
    getStatusText(status) {
        const statusMap = {
            'pending': '等待中',
            'running': '运行中',
            'completed': '已完成',
            'failed': '失败',
            'canceled': '已取消'
        };
        return statusMap[status] || status;
    }

    // 加载任务列表
    loadTasks() {
        this.showLoading('正在加载任务列表...');
        
        fetch('/api/tasks', {
            method: 'GET',
            headers: {'Content-Type': 'application/json'}
        })
        .then(response => {
            // 先检查响应状态
            if (!response.ok) {
                throw new Error(`HTTP错误! 状态码: ${response.status}`);
            }
            // 尝试解析JSON
            return response.text().then(text => {
                try {
                    return JSON.parse(text);
                } catch (e) {
                    // 处理非JSON响应
                    throw new Error('服务器返回非JSON响应');
                }
            });
        })
        .then(data => {
            this.hideLoading();
            
            if (data.tasks && Array.isArray(data.tasks)) {
                // 对任务进行排序，正在运行的任务排在前面
                data.tasks.sort((a, b) => {
                    // 优先显示运行中的任务
                    if (a.status === 'running' && b.status !== 'running') return -1;
                    if (a.status !== 'running' && b.status === 'running') return 1;
                    // 然后按创建时间倒序
                    return new Date(b.created_at) - new Date(a.created_at);
                });
                
                // 检查是否有运行中的24小时采集任务
                const runningTasks = data.tasks.filter(task => task.status === 'running');
                if (runningTasks.length === 0) {
                    // 如果没有运行中的任务，提示用户启动
                    showNotification('💡 当前没有运行中的采集任务，请点击"开始完整采集"启动24小时数据采集', 'info');
                }
                
                this.renderTaskList(data.tasks);
            } else {
                // 如果没有任务数据，显示空任务提示
                this.renderTaskList([]);
                showNotification('💡 当前没有运行中的采集任务，请点击"开始完整采集"启动24小时数据采集', 'info');
            }
            
            // 更新最后刷新时间
            this.updateLastRefreshTime();
        })
        .catch(error => {
            this.hideLoading();
            // 显示友好的错误信息而不是技术错误
            showNotification('⚠️ 当前无法加载任务列表，API服务可能未运行', 'warning');
            // 显示空任务列表，避免页面空白
            const taskListElement = document.getElementById('task-list');
            if (taskListElement) {
                taskListElement.innerHTML = '<p class="no-tasks">暂无任务记录</p>';
            }
        });
    }
    
    // 开始自动轮询
    startPolling() {
        if (this.isPolling) {
            this.stopPolling(); // 先停止已有的轮询
        }
        
        this.isPolling = true;
        this.refreshTimer = setInterval(() => {
            if (this.isPolling) {
                this.loadTasks();
            }
        }, this.refreshInterval);
    }
    
    // 停止自动轮询
    stopPolling() {
        if (this.refreshTimer) {
            clearInterval(this.refreshTimer);
            this.refreshTimer = null;
        }
        this.isPolling = false;
    }

    // 渲染任务列表
    renderTaskList(tasks) {
        const taskListElement = document.getElementById('task-list');
        if (!taskListElement) return;
        
        // 清空现有内容
        taskListElement.innerHTML = '';
        
        if (tasks.length === 0) {
            taskListElement.innerHTML = '<p class="no-tasks">暂无任务记录</p>';
            return;
        }
        
        // 创建任务列表
        tasks.forEach(task => {
            const taskItem = document.createElement('div');
            taskItem.className = 'task-item';
            taskItem.dataset.taskId = task.task_id || task.id;
            
            // 格式化任务创建时间
            const createdAt = new Date(task.created_at).toLocaleString('zh-CN');
            
            // 计算进度百分比
            let progressPercent = 0;
            if (task.progress !== undefined) {
                if (task.total !== undefined && task.total > 0) {
                    progressPercent = Math.min(100, Math.floor((task.progress / task.total) * 100));
                } else {
                    progressPercent = Math.min(100, task.progress);
                }
            }
            
            // 构建任务详情按钮
            const taskIdForButton = task.task_id || task.id;
            const detailButtonHtml = `
                <button class="task-detail-btn" onclick="taskManager.showTaskDetails('${taskIdForButton}')">
                    查看详情
                </button>
            `;
            
            // 构建进度信息
            const progressHtml = task.progress !== undefined ? 
                `<div class="task-progress-info">
                    <div class="task-progress">${progressPercent}%</div>
                    <div class="task-progress-bar">
                        <div class="task-progress-fill" style="width: ${progressPercent}%">
                        </div>
                    </div>
                </div>` : 
                '';
            
            // 构建额外信息（批量任务特有）
            let extraInfoHtml = '';
            if (task.total_symbols !== undefined && task.completed_symbols !== undefined) {
                extraInfoHtml = `<div class="task-extra-info">
                    进度: ${task.completed_symbols}/${task.total_symbols} 个交易对
                </div>`;
            }
            
            taskItem.innerHTML = `
                <div class="task-header">
                    <div class="task-id-wrapper">
                        <span class="task-id">任务 ID: ${task.task_id || task.id}</span>
                        ${detailButtonHtml}
                    </div>
                    <span class="task-status status-${task.status}">${this.getStatusText(task.status)}</span>
                </div>
                <div class="task-info">
                    <div class="task-type">类型: ${task.task_type || '未知'}</div>
                    <div class="task-created">创建时间: ${createdAt}</div>
                    ${extraInfoHtml}
                </div>
                ${progressHtml}
            `;
            
            taskListElement.appendChild(taskItem);
        });
    }

    // 显示加载状态
    showLoading(message) {
        // 创建加载遮罩（如果不存在）
        let loadingOverlay = document.getElementById('loading-overlay');
        if (!loadingOverlay) {
            loadingOverlay = document.createElement('div');
            loadingOverlay.id = 'loading-overlay';
            loadingOverlay.style.position = 'fixed';
            loadingOverlay.style.top = '0';
            loadingOverlay.style.left = '0';
            loadingOverlay.style.width = '100%';
            loadingOverlay.style.height = '100%';
            loadingOverlay.style.backgroundColor = 'rgba(0, 0, 0, 0.5)';
            loadingOverlay.style.display = 'flex';
            loadingOverlay.style.justifyContent = 'center';
            loadingOverlay.style.alignItems = 'center';
            loadingOverlay.style.zIndex = '9999';
            
            const loadingContent = document.createElement('div');
            loadingContent.id = 'loading-content';
            loadingContent.style.backgroundColor = 'white';
            loadingContent.style.padding = '30px';
            loadingContent.style.borderRadius = '10px';
            loadingContent.style.boxShadow = '0 4px 20px rgba(0, 0, 0, 0.3)';
            loadingContent.style.textAlign = 'center';
            
            const spinner = document.createElement('div');
            spinner.id = 'loading-spinner';
            spinner.style.border = '4px solid #f3f3f3';
            spinner.style.borderTop = '4px solid #667eea';
            spinner.style.borderRadius = '50%';
            spinner.style.width = '40px';
            spinner.style.height = '40px';
            spinner.style.animation = 'spin 1s linear infinite';
            spinner.style.margin = '0 auto 15px auto';
            
            const loadingText = document.createElement('p');
            loadingText.id = 'loading-text';
            loadingText.style.margin = '0';
            loadingText.style.fontSize = '16px';
            loadingText.style.color = '#333';
            
            loadingContent.appendChild(spinner);
            loadingContent.appendChild(loadingText);
            loadingOverlay.appendChild(loadingContent);
            document.body.appendChild(loadingOverlay);
            
            // 添加动画样式
            const style = document.createElement('style');
            style.textContent = `
                @keyframes spin {
                    0% { transform: rotate(0deg); }
                    100% { transform: rotate(360deg); }
                }
            `;
            document.head.appendChild(style);
        }
        
        // 更新加载文本
        const loadingText = document.getElementById('loading-text');
        if (loadingText) {
            loadingText.textContent = message || '处理中...';
        }
        
        // 显示加载遮罩
        loadingOverlay.style.display = 'flex';
    }

    // 隐藏加载状态
    hideLoading() {
        const loadingOverlay = document.getElementById('loading-overlay');
        if (loadingOverlay) {
            loadingOverlay.style.display = 'none';
        }
    }
    
    // 显示任务详情
    showTaskDetails(taskId) {
        console.log('尝试加载任务详情，ID:', taskId);
        this.showLoading('正在加载任务详情...');
        
        // 确保taskId不为空且有效
        if (!taskId || taskId === 'undefined' || taskId === 'null') {
            this.hideLoading();
            showNotification('⚠️ 无效的任务ID', 'error');
            return;
        }
        
        // 对任务ID进行编码，确保特殊字符正确处理
        const encodedTaskId = encodeURIComponent(taskId);
        
        // 使用正确的API路径格式
        fetch(`/api/v2/task/${encodedTaskId}`, {
            method: 'GET',
            headers: {'Content-Type': 'application/json'}
        })
        .then(response => {
            console.log('API响应状态:', response.status);
            if (!response.ok) {
                // 尝试获取错误详情
                return response.json().then(errorData => {
                    throw new Error(`HTTP错误! 状态码: ${response.status}, 消息: ${errorData.error || '未知错误'}`);
                }).catch(() => {
                    throw new Error(`HTTP错误! 状态码: ${response.status}`);
                });
            }
            return response.json();
        })
        .then(taskData => {
            console.log('成功获取任务详情:', taskData);
            this.hideLoading();
            this.renderTaskDetails(taskData);
        })
        .catch(error => {
            console.error('加载任务详情失败:', error);
            this.hideLoading();
            // 提供更友好的错误消息
            const errorMessage = error.message.includes('404') 
                ? '⚠️ 未找到该任务（ID: ' + taskId + '）' 
                : `⚠️ 加载任务详情失败: ${error.message}`;
            showNotification(errorMessage, 'error');
        });
    }
    
    // 渲染任务详情
    renderTaskDetails(taskData) {
        // 创建详情模态框（如果不存在）
        let detailModal = document.getElementById('task-detail-modal');
        if (!detailModal) {
            detailModal = document.createElement('div');
            detailModal.id = 'task-detail-modal';
            detailModal.className = 'modal';
            detailModal.innerHTML = `
                <div class="modal-content">
                    <div class="modal-header">
                        <h2>任务详情</h2>
                        <span class="close-button" onclick="taskManager.closeTaskDetails()">&times;</span>
                    </div>
                    <div class="modal-body">
                        <div id="task-detail-content">
                            <!-- 任务详情内容将在这里动态生成 -->
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="close-button" onclick="taskManager.closeTaskDetails()">关闭</button>
                    </div>
                </div>
            `;
            document.body.appendChild(detailModal);
            
            // 添加样式
            const style = document.createElement('style');
            style.textContent = `
                .modal {
                    display: none;
                    position: fixed;
                    z-index: 10000;
                    left: 0;
                    top: 0;
                    width: 100%;
                    height: 100%;
                    overflow: auto;
                    background-color: rgba(0,0,0,0.4);
                }
                
                .modal-content {
                    background-color: #fefefe;
                    margin: 5% auto;
                    padding: 20px;
                    border: 1px solid #888;
                    width: 90%;
                    max-width: 800px;
                    max-height: 80vh;
                    display: flex;
                    flex-direction: column;
                    border-radius: 8px;
                }
                
                .modal-header {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    border-bottom: 1px solid #ddd;
                    padding-bottom: 15px;
                    margin-bottom: 15px;
                }
                
                .modal-header h2 {
                    margin: 0;
                }
                
                .modal-body {
                    flex: 1;
                    overflow-y: auto;
                }
                
                .modal-footer {
                    text-align: right;
                    border-top: 1px solid #ddd;
                    padding-top: 15px;
                    margin-top: 15px;
                }
                
                .close-button {
                    color: #aaa;
                    font-size: 28px;
                    font-weight: bold;
                    background: none;
                    border: none;
                    cursor: pointer;
                }
                
                .close-button:hover, .close-button:focus {
                    color: black;
                    text-decoration: none;
                    cursor: pointer;
                }
                
                .task-info-item {
                    margin-bottom: 10px;
                }
                
                .task-info-label {
                    font-weight: bold;
                    margin-right: 5px;
                }
                
                .task-logs {
                    margin-top: 20px;
                    border: 1px solid #ddd;
                    border-radius: 4px;
                    max-height: 300px;
                    overflow-y: auto;
                    background-color: #f5f5f5;
                }
                
                .task-log-item {
                    padding: 8px 12px;
                    border-bottom: 1px solid #eee;
                    font-family: monospace;
                }
                
                .task-log-item:last-child {
                    border-bottom: none;
                }
                
                .task-detail-btn {
                    background-color: #4CAF50;
                    color: white;
                    border: none;
                    padding: 5px 10px;
                    border-radius: 4px;
                    cursor: pointer;
                    margin-left: 10px;
                }
                
                .task-detail-btn:hover {
                    background-color: #45a049;
                }
                
                .task-id-wrapper {
                    display: flex;
                    align-items: center;
                }
            `;
            document.head.appendChild(style);
        }
        
        // 填充任务详情内容
            const detailContent = document.getElementById('task-detail-content');
            if (detailContent) {
                // 格式化时间
                const createdAt = new Date(taskData.created_at || '').toLocaleString('zh-CN');
                const updatedAt = taskData.updated_at ? new Date(taskData.updated_at).toLocaleString('zh-CN') : '-';
                
                // 获取日志信息
                const logs = [];
                if (taskData.metadata && Array.isArray(taskData.metadata.logs)) {
                    logs.push(...taskData.metadata.logs);
                } else if (Array.isArray(taskData.logs)) {
                    logs.push(...taskData.logs);
                }
                
                // 计算进度
                let progressPercent = 0;
                if (taskData.progress !== undefined) {
                    if (taskData.total !== undefined && taskData.total > 0) {
                        progressPercent = Math.min(100, Math.floor((taskData.progress / taskData.total) * 100));
                    } else {
                        progressPercent = Math.min(100, taskData.progress);
                    }
                }
                
                // 读取后端提供的统计（优先使用result中的metrics/summary）
                const resultObj = taskData.result || {};
                const metrics = resultObj.metrics || taskData.metrics || {};
                const summary = resultObj.summary || taskData.summary || {};
                let durationSecs = summary.duration_secs || taskData.duration_secs || '-';
                if (durationSecs === '-' && taskData.started_at && taskData.updated_at) {
                    try { durationSecs = Math.floor((new Date(taskData.updated_at) - new Date(taskData.started_at)) / 1000); } catch(e){}
                }
                let pairsTotal = metrics.pairs_total || (typeof taskData.total === 'number' ? taskData.total : '-') || '-';
                let pairsProcessed = metrics.pairs_processed || '-';
                let totalAdded = metrics.total_points_added || '-';
                const subtasks = Array.isArray(taskData.subtasks) ? taskData.subtasks : [];
                if (pairsTotal === '-' && subtasks.length > 0) pairsTotal = subtasks.length;
                if (pairsProcessed === '-' && subtasks.length > 0) pairsProcessed = subtasks.filter(s=>s.status==='completed').length;
                const perPair = metrics.per_pair || {};
                let metricsHtml = '';
                metricsHtml = `
                    <h3>采集统计</h3>
                    <div class="task-data-stats">
                        <div class="task-info-item"><span class="task-info-label">时长(秒):</span> ${durationSecs}</div>
                        <div class="task-info-item"><span class="task-info-label">币种总数:</span> ${pairsTotal}</div>
                        <div class="task-info-item"><span class="task-info-label">已处理:</span> ${pairsProcessed}</div>
                        <div class="task-info-item"><span class="task-info-label">新增数据点:</span> ${totalAdded}</div>
                        <div class="symbol-data-list">
                            <h4>各币种详情:</h4>
                            <table class="symbol-data-table">
                                <thead>
                                    <tr>
                                        <th>币种</th>
                                        <th>采集前</th>
                                        <th>采集后</th>
                                        <th>新增</th>
                                        <th>周期</th>
                                        <th>模式</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${Object.keys(perPair).length ? Object.keys(perPair).map(sym => {
                                        const row = perPair[sym] || {};
                                        return `
                                            <tr>
                                                <td>${sym}</td>
                                                <td>${row.before || 0}</td>
                                                <td>${row.after || 0}</td>
                                                <td>${row.added || 0}</td>
                                                <td>${row.timeframe || ''}</td>
                                                <td>${row.update_mode || ''}</td>
                                            </tr>
                                        `;
                                    }).join('') : '<tr><td colspan="6">暂无统计</td></tr>'}
                                </tbody>
                            </table>
                        </div>
                    </div>
                `;
                
                // 构建详情HTML
                detailContent.innerHTML = `
                    <div class="task-info-item">
                        <span class="task-info-label">任务ID:</span> ${taskData.task_id || taskData.id || '-'}
                    </div>
                    <div class="task-info-item">
                        <span class="task-info-label">任务类型:</span> ${taskData.task_type || '-'}
                    </div>
                    <div class="task-info-item">
                        <span class="task-info-label">状态:</span> <span class="status-${taskData.status}">${this.getStatusText(taskData.status)}</span>
                    </div>
                    <div class="task-info-item">
                        <span class="task-info-label">进度:</span> 
                        <div class="progress-bar-container">
                            <div class="progress-bar" style="width: ${progressPercent}%"></div>
                            <span class="progress-text">${progressPercent}%</span>
                        </div>
                    </div>
                    ${taskData.total_symbols !== undefined && taskData.completed_symbols !== undefined ? 
                        `<div class="task-info-item">
                            <span class="task-info-label">批量进度:</span> ${taskData.completed_symbols}/${taskData.total_symbols} 个交易对
                        </div>` : ''
                    }
                    <div class="task-info-item">
                        <span class="task-info-label">当前处理:</span> ${taskData.current_pair || '未知'}
                    </div>
                    <div class="task-info-item">
                        <span class="task-info-label">数据粒度:</span> ${taskData.params?.interval || taskData.params?.timeframe || '未知'}
                    </div>
                    <div class="task-info-item">
                        <span class="task-info-label">创建时间:</span> ${createdAt}
                    </div>
                    <div class="task-info-item">
                        <span class="task-info-label">更新时间:</span> ${updatedAt}
                    </div>
                    ${taskData.error ? 
                        `<div class="task-info-item error-message">
                            <span class="task-info-label">错误信息:</span> ${taskData.error}
                        </div>` : ''
                    }
                    
                    ${metricsHtml}
                    
                    <h3>执行日志:</h3>
                    <div class="task-logs">
                        ${logs.length > 0 ? 
                            logs.map(log => {
                                // 为不同类型的日志添加样式
                                let logClass = 'task-log-item';
                                if (log.includes('错误') || log.includes('失败')) {
                                    logClass += ' error-log';
                                } else if (log.includes('警告')) {
                                    logClass += ' warning-log';
                                } else if (log.includes('成功')) {
                                    logClass += ' success-log';
                                }
                                return `<div class="${logClass}">${log}</div>`;
                            }).join('') : 
                            '<div class="task-log-item">暂无日志信息</div>'
                        }
                    </div>
                `;
        }
        
        // 显示模态框
        detailModal.style.display = 'block';
    }
    
    // 关闭任务详情
    closeTaskDetails() {
        const detailModal = document.getElementById('task-detail-modal');
        if (detailModal) {
            detailModal.style.display = 'none';
        }
    }
}

// 导出单例
window.taskManager = new TaskManager();