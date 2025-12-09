/**
 * Freqtrade工具模块前端JavaScript库
 * 提供工具函数的可视化操作界面
 */

// ========== 工具类 ==========

class ToolManager {
    constructor() {
        this.apiBase = '/api/v1/tools';
        this.cache = new Map();
    }

    /**
     * API请求封装
     */
    async apiRequest(endpoint, options = {}) {
        try {
            const response = await fetch(`${this.apiBase}${endpoint}`, {
                headers: {
                    'Content-Type': 'application/json',
                },
                ...options
            });

            const data = await response.json();

            if (!data.success) {
                throw new Error(data.message || data.error);
            }

            return data.data;
        } catch (error) {
            console.error(`API请求失败: ${endpoint}`, error);
            throw error;
        }
    }

    /**
     * 缓存管理
     */
    setCache(key, data) {
        this.cache.set(key, {
            data,
            timestamp: Date.now()
        });
    }

    getCache(key, maxAge = 60000) {
        const cached = this.cache.get(key);
        if (cached && Date.now() - cached.timestamp < maxAge) {
            return cached.data;
        }
        this.cache.delete(key);
        return null;
    }
}

// ========== 数据格式化工具 ==========

class FormatTools {
    constructor(toolManager) {
        this.tm = toolManager;
    }

    /**
     * 格式化加密货币数值
     */
    async formatCoin(value, symbol = '', style = 'coin', decimals = 8) {
        try {
            const cacheKey = `formatCoin_${value}_${symbol}_${style}_${decimals}`;
            let result = this.tm.getCache(cacheKey);

            if (!result) {
                result = await this.tm.apiRequest('/format/coin', {
                    method: 'POST',
                    body: JSON.stringify({ value, symbol, style, decimals })
                });
                this.tm.setCache(cacheKey, result);
            }

            return result;
        } catch (error) {
            console.error('格式化货币错误:', error);
            throw error;
        }
    }

    /**
     * 格式化时长
     */
    async formatDuration(seconds) {
        try {
            const cacheKey = `formatDuration_${seconds}`;
            let result = this.tm.getCache(cacheKey);

            if (!result) {
                result = await this.tm.apiRequest('/format/duration', {
                    method: 'POST',
                    body: JSON.stringify({ seconds })
                });
                this.tm.setCache(cacheKey, result);
            }

            return result;
        } catch (error) {
            console.error('格式化时长错误:', error);
            throw error;
        }
    }

    /**
     * 批量格式化
     */
    async batchFormat(items) {
        try {
            const result = await this.tm.apiRequest('/batch/format', {
                method: 'POST',
                body: JSON.stringify({ items })
            });
            return result;
        } catch (error) {
            console.error('批量格式化错误:', error);
            throw error;
        }
    }
}

// ========== 时间处理工具 ==========

class TimeTools {
    constructor(toolManager) {
        this.tm = toolManager;
    }

    /**
     * 获取当前时间
     */
    async getCurrentTime() {
        try {
            const result = await this.tm.apiRequest('/time/now');
            return result;
        } catch (error) {
            console.error('获取时间错误:', error);
            throw error;
        }
    }

    /**
     * 转换时间格式
     */
    async convertTime(timestamp = null, formatType = 'human') {
        try {
            const result = await this.tm.apiRequest('/time/convert', {
                method: 'POST',
                body: JSON.stringify({ timestamp, format_type: formatType })
            });
            return result;
        } catch (error) {
            console.error('转换时间错误:', error);
            throw error;
        }
    }

    /**
     * 格式化时间差
     */
    humanizeTimeDiff(seconds) {
        if (seconds < 60) {
            return `${Math.floor(seconds)}秒前`;
        } else if (seconds < 3600) {
            return `${Math.floor(seconds / 60)}分钟前`;
        } else if (seconds < 86400) {
            return `${Math.floor(seconds / 3600)}小时前`;
        } else {
            return `${Math.floor(seconds / 86400)}天前`;
        }
    }
}

// ========== 计算工具 ==========

class CalculationTools {
    constructor(toolManager) {
        this.tm = toolManager;
    }

    /**
     * 高精度计算
     */
    async calculate(a, b, operator) {
        try {
            const result = await this.tm.apiRequest('/calculate', {
                method: 'POST',
                body: JSON.stringify({ a, b, operator })
            });
            return result;
        } catch (error) {
            console.error('计算错误:', error);
            throw error;
        }
    }

    /**
     * 计算止损价格
     */
    async calculateStoploss(openStake, openRate, stoploss = 0.02) {
        try {
            const result = await this.tm.apiRequest('/calculate/stoploss', {
                method: 'POST',
                body: JSON.stringify({ open_stake: openStake, open_rate: openRate, stoploss })
            });
            return result;
        } catch (error) {
            console.error('计算止损失误:', error);
            throw error;
        }
    }
}

// ========== 验证工具 ==========

class ValidationTools {
    constructor(toolManager) {
        this.tm = toolManager;
    }

    /**
     * 验证交易对
     */
    async validateSymbol(symbol) {
        try {
            const result = await this.tm.apiRequest('/validate/symbol', {
                method: 'POST',
                body: JSON.stringify({ symbol })
            });
            return result;
        } catch (error) {
            console.error('验证交易对错误:', error);
            throw error;
        }
    }

    /**
     * 验证时间框架
     */
    async validateTimeframe(timeframe) {
        try {
            const result = await this.tm.apiRequest('/validate/timeframe', {
                method: 'POST',
                body: JSON.stringify({ timeframe })
            });
            return result;
        } catch (error) {
            console.error('验证时间框架错误:', error);
            throw error;
        }
    }

    /**
     * 验证数值
     */
    async validateNumber(value, minVal = null, maxVal = null) {
        try {
            const result = await this.tm.apiRequest('/validate/number', {
                method: 'POST',
                body: JSON.stringify({ value, min_val: minVal, max_val: maxVal })
            });
            return result;
        } catch (error) {
            console.error('验证数值错误:', error);
            throw error;
        }
    }
}

// ========== 配置工具 ==========

class ConfigTools {
    constructor(toolManager) {
        this.tm = toolManager;
    }

    /**
     * 清理配置敏感信息
     */
    async sanitizeConfig(config) {
        try {
            const result = await this.tm.apiRequest('/config/sanitize', {
                method: 'POST',
                body: JSON.stringify(config)
            });
            return result;
        } catch (error) {
            console.error('清理配置错误:', error);
            throw error;
        }
    }
}

// ========== 数据处理工具 ==========

class DataTools {
    constructor(toolManager) {
        this.tm = toolManager;
    }

    /**
     * 深度合并数据
     */
    async mergeData(dict1, dict2) {
        try {
            const result = await this.tm.apiRequest('/data/merge', {
                method: 'POST',
                body: JSON.stringify({ dict1, dict2 })
            });
            return result;
        } catch (error) {
            console.error('合并数据错误:', error);
            throw error;
        }
    }

    /**
     * 安全获取值
     */
    async safeFallback(value, fallback = null) {
        try {
            const result = await this.tm.apiRequest('/data/safe-fallback', {
                method: 'POST',
                body: JSON.stringify({ value, fallback })
            });
            return result;
        } catch (error) {
            console.error('安全获取值错误:', error);
            throw error;
        }
    }
}

// ========== 主工具管理器 ==========

class FreqtradeTools {
    constructor() {
        this.tm = new ToolManager();
        this.format = new FormatTools(this.tm);
        this.time = new TimeTools(this.tm);
        this.calc = new CalculationTools(this.tm);
        this.validate = new ValidationTools(this.tm);
        this.config = new ConfigTools(this.tm);
        this.data = new DataTools(this.tm);
    }

    /**
     * 获取工具信息
     */
    async getToolsInfo() {
        try {
            const result = await this.tm.apiRequest('/info');
            return result;
        } catch (error) {
            console.error('获取工具信息错误:', error);
            throw error;
        }
    }
}

// ========== UI组件 ==========

class ToolUI {
    constructor(tools) {
        this.tools = tools;
        this.init();
    }

    init() {
        console.log('Freqtrade工具UI已初始化');
    }

    /**
     * 创建格式化工具界面
     */
    createFormatToolUI(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;

        container.innerHTML = `
            <div class="tool-section">
                <h4>💰 数据格式化工具</h4>
                <div class="format-tool">
                    <div class="input-group">
                        <label>数值</label>
                        <input type="number" id="format-value" placeholder="输入数值">
                    </div>
                    <div class="input-group">
                        <label>货币符号</label>
                        <input type="text" id="format-symbol" placeholder="如 USDT, BTC">
                    </div>
                    <div class="input-group">
                        <label>格式化方式</label>
                        <select id="format-style">
                            <option value="coin">简化格式 (1.23M)</option>
                            <option value="coin2">千分位格式 (1,234.56)</option>
                        </select>
                    </div>
                    <button class="btn btn-primary" onclick="window.toolUI.formatCoin()">
                        🔄 格式化
                    </button>
                    <div id="format-result" class="result-display"></div>
                </div>
            </div>
        `;
    }

    /**
     * 格式化货币
     */
    async formatCoin() {
        try {
            const value = parseFloat(document.getElementById('format-value').value);
            const symbol = document.getElementById('format-symbol').value;
            const style = document.getElementById('format-style').value;

            if (!value) {
                showNotification('请输入数值', 'error');
                return;
            }

            showNotification('正在格式化...', 'info');

            const result = await this.tools.format.formatCoin(value, symbol, style);

            document.getElementById('format-result').innerHTML = `
                <div class="success-message">
                    <strong>格式化结果:</strong> ${result.formatted}
                </div>
            `;

            showNotification('格式化成功', 'success');

        } catch (error) {
            console.error('格式化错误:', error);
            showNotification('格式化失败: ' + error.message, 'error');
        }
    }

    /**
     * 创建时间工具界面
     */
    createTimeToolUI(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;

        container.innerHTML = `
            <div class="tool-section">
                <h4>⏰ 时间处理工具</h4>
                <div class="time-tool">
                    <button class="btn btn-primary" onclick="window.toolUI.getCurrentTime()">
                        🕐 获取当前时间
                    </button>
                    <div class="input-group">
                        <label>时间戳 (可选)</label>
                        <input type="number" id="time-timestamp" placeholder="输入时间戳">
                    </div>
                    <div class="input-group">
                        <label>格式化方式</label>
                        <select id="time-format">
                            <option value="human">人性化 (如: 2小时前)</option>
                            <option value="date">日期 (2025-11-05)</option>
                            <option value="ms">毫秒 (2025-11-05 14:30:00)</option>
                            <option value="datetime">完整日期时间</option>
                        </select>
                    </div>
                    <button class="btn btn-secondary" onclick="window.toolUI.convertTime()">
                        🔄 转换时间
                    </button>
                    <div id="time-result" class="result-display"></div>
                </div>
            </div>
        `;
    }

    /**
     * 获取当前时间
     */
    async getCurrentTime() {
        try {
            showNotification('正在获取时间...', 'info');

            const result = await this.tools.time.getCurrentTime();

            document.getElementById('time-result').innerHTML = `
                <div class="success-message">
                    <strong>当前时间:</strong><br>
                    日期时间: ${result.datetime}<br>
                    时间戳: ${result.timestamp}<br>
                    格式化: ${result.formatted}
                </div>
            `;

            showNotification('时间获取成功', 'success');

        } catch (error) {
            console.error('获取时间错误:', error);
            showNotification('获取时间失败: ' + error.message, 'error');
        }
    }

    /**
     * 转换时间
     */
    async convertTime() {
        try {
            const timestamp = document.getElementById('time-timestamp').value;
            const formatType = document.getElementById('time-format').value;

            showNotification('正在转换时间...', 'info');

            const result = await this.tools.time.convertTime(
                timestamp ? parseFloat(timestamp) : null,
                formatType
            );

            document.getElementById('time-result').innerHTML = `
                <div class="success-message">
                    <strong>转换结果:</strong> ${result.result}
                </div>
            `;

            showNotification('时间转换成功', 'success');

        } catch (error) {
            console.error('转换时间错误:', error);
            showNotification('时间转换失败: ' + error.message, 'error');
        }
    }

    /**
     * 创建计算工具界面
     */
    createCalcToolUI(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;

        container.innerHTML = `
            <div class="tool-section">
                <h4>🎯 高精度计算工具</h4>
                <div class="calc-tool">
                    <div class="calc-inputs">
                        <div class="input-group">
                            <label>数值 A</label>
                            <input type="text" id="calc-a" placeholder="输入数值A">
                        </div>
                        <div class="input-group">
                            <label>操作符</label>
                            <select id="calc-operator">
                                <option value="+">+ (加法)</option>
                                <option value="-">- (减法)</option>
                                <option value="*">* (乘法)</option>
                                <option value="/">/ (除法)</option>
                            </select>
                        </div>
                        <div class="input-group">
                            <label>数值 B</label>
                            <input type="text" id="calc-b" placeholder="输入数值B">
                        </div>
                    </div>
                    <button class="btn btn-primary" onclick="window.toolUI.calculate()">
                        🧮 计算
                    </button>
                    <div id="calc-result" class="result-display"></div>
                </div>

                <div class="calc-stoploss">
                    <h5>💹 止损价格计算</h5>
                    <div class="input-group">
                        <label>开仓金额</label>
                        <input type="number" id="sl-stake" placeholder="1000">
                    </div>
                    <div class="input-group">
                        <label>开仓价格</label>
                        <input type="number" id="sl-rate" placeholder="50000">
                    </div>
                    <div class="input-group">
                        <label>止损比例</label>
                        <input type="number" id="sl-ratio" value="0.02" step="0.01">
                    </div>
                    <button class="btn btn-warning" onclick="window.toolUI.calculateStoploss()">
                        📊 计算止损
                    </button>
                    <div id="sl-result" class="result-display"></div>
                </div>
            </div>
        `;
    }

    /**
     * 执行计算
     */
    async calculate() {
        try {
            const a = document.getElementById('calc-a').value;
            const b = document.getElementById('calc-b').value;
            const operator = document.getElementById('calc-operator').value;

            if (!a || !b) {
                showNotification('请输入计算数值', 'error');
                return;
            }

            showNotification('正在计算...', 'info');

            const result = await this.tools.calc.calculate(a, b, operator);

            document.getElementById('calc-result').innerHTML = `
                <div class="success-message">
                    <strong>计算结果:</strong><br>
                    ${a} ${operator} ${b} = <span class="highlight">${result.result}</span><br>
                    浮点值: ${result.result_float}
                </div>
            `;

            showNotification('计算完成', 'success');

        } catch (error) {
            console.error('计算错误:', error);
            showNotification('计算失败: ' + error.message, 'error');
        }
    }

    /**
     * 计算止损价格
     */
    async calculateStoploss() {
        try {
            const openStake = parseFloat(document.getElementById('sl-stake').value);
            const openRate = parseFloat(document.getElementById('sl-rate').value);
            const stoploss = parseFloat(document.getElementById('sl-ratio').value);

            if (!openStake || !openRate) {
                showNotification('请输入开仓金额和价格', 'error');
                return;
            }

            showNotification('正在计算止损...', 'info');

            const result = await this.tools.calc.calculateStoploss(openStake, openRate, stoploss);

            document.getElementById('sl-result').innerHTML = `
                <div class="success-message">
                    <strong>止损计算结果:</strong><br>
                    止损价格: <span class="highlight">${result.stop_price.toFixed(2)}</span><br>
                    止损金额: $${result.loss_amount.toFixed(2)}<br>
                    开仓价格: ${openRate}<br>
                    止损比例: ${(stoploss * 100).toFixed(2)}%
                </div>
            `;

            showNotification('止损计算完成', 'success');

        } catch (error) {
            console.error('计算止损错误:', error);
            showNotification('止损计算失败: ' + error.message, 'error');
        }
    }

    /**
     * 创建验证工具界面
     */
    createValidateToolUI(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;

        container.innerHTML = `
            <div class="tool-section">
                <h4>✅ 验证工具</h4>
                <div class="validate-tool">
                    <div class="input-group">
                        <label>交易对</label>
                        <input type="text" id="validate-symbol" placeholder="如 BTC/USDT">
                        <button class="btn btn-sm btn-secondary" onclick="window.toolUI.validateSymbol()">
                            验证
                        </button>
                    </div>
                    <div id="symbol-validation" class="validation-result"></div>

                    <div class="input-group">
                        <label>时间框架</label>
                        <select id="validate-timeframe">
                            <option value="1m">1分钟</option>
                            <option value="5m">5分钟</option>
                            <option value="15m">15分钟</option>
                            <option value="1h">1小时</option>
                            <option value="4h">4小时</option>
                            <option value="1d">1天</option>
                        </select>
                        <button class="btn btn-sm btn-secondary" onclick="window.toolUI.validateTimeframe()">
                            验证
                        </button>
                    </div>
                    <div id="timeframe-validation" class="validation-result"></div>

                    <div class="input-group">
                        <label>数值范围验证</label>
                        <input type="number" id="validate-number" placeholder="输入数值">
                        <div style="display: flex; gap: 10px; margin-top: 5px;">
                            <input type="number" id="validate-min" placeholder="最小值">
                            <input type="number" id="validate-max" placeholder="最大值">
                        </div>
                        <button class="btn btn-sm btn-secondary" onclick="window.toolUI.validateNumber()">
                            验证
                        </button>
                    </div>
                    <div id="number-validation" class="validation-result"></div>
                </div>
            </div>
        `;
    }

    /**
     * 验证交易对
     */
    async validateSymbol() {
        try {
            const symbol = document.getElementById('validate-symbol').value;

            if (!symbol) {
                showNotification('请输入交易对', 'error');
                return;
            }

            const result = await this.tools.validate.validateSymbol(symbol);

            const status = result.valid ? 'success' : 'error';
            const message = result.valid ? '✅ 有效交易对' : '❌ 无效交易对';

            document.getElementById('symbol-validation').innerHTML = `
                <div class="${status}-message">
                    ${message}
                </div>
            `;

            if (!result.valid) {
                showNotification('交易对格式无效', 'warning');
            }

        } catch (error) {
            console.error('验证交易对错误:', error);
            showNotification('验证失败: ' + error.message, 'error');
        }
    }

    /**
     * 验证时间框架
     */
    async validateTimeframe() {
        try {
            const timeframe = document.getElementById('validate-timeframe').value;

            const result = await this.tools.validate.validateTimeframe(timeframe);

            const status = result.valid ? 'success' : 'error';
            const message = result.valid ? '✅ 有效时间框架' : '❌ 无效时间框架';

            document.getElementById('timeframe-validation').innerHTML = `
                <div class="${status}-message">
                    ${message}
                </div>
            `;

        } catch (error) {
            console.error('验证时间框架错误:', error);
            showNotification('验证失败: ' + error.message, 'error');
        }
    }

    /**
     * 验证数值
     */
    async validateNumber() {
        try {
            const value = parseFloat(document.getElementById('validate-number').value);
            const min = document.getElementById('validate-min').value;
            const max = document.getElementById('validate-max').value;

            if (!value && value !== 0) {
                showNotification('请输入数值', 'error');
                return;
            }

            const result = await this.tools.validate.validateNumber(
                value,
                min ? parseFloat(min) : null,
                max ? parseFloat(max) : null
            );

            const status = result.valid ? 'success' : 'error';
            const message = result.valid ? '✅ 数值在有效范围内' : '❌ 数值超出范围';

            document.getElementById('number-validation').innerHTML = `
                <div class="${status}-message">
                    ${message}
                </div>
            `;

        } catch (error) {
            console.error('验证数值错误:', error);
            showNotification('验证失败: ' + error.message, 'error');
        }
    }
}

// ========== 全局实例 ==========

// 初始化工具实例
window.freqtradeTools = new FreqtradeTools();
window.toolUI = new ToolUI(window.freqtradeTools);

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    console.log('Freqtrade工具库已加载');
});

// ========== 通知系统 ==========

function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.textContent = message;

    document.body.appendChild(notification);

    setTimeout(() => {
        notification.classList.add('show');
    }, 100);

    setTimeout(() => {
        notification.classList.remove('show');
        setTimeout(() => notification.remove(), 300);
    }, 3000);
}

// ========== 导出 ==========

if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        FreqtradeTools,
        ToolUI,
        FormatTools,
        TimeTools,
        CalculationTools,
        ValidationTools,
        ConfigTools,
        DataTools
    };
}
