# Freqtrade 集成交易系统

一个集成了多数据源、状态同步、风险管理和优雅降级的智能交易系统。

## 🚀 核心特性

### 1. 统一数据获取 (Unified Data Fetcher)
- **多数据源优先级**: Jinse → CMC → CoinGecko → CryptoCompare → 交易所API → 漂移价格
- **智能降级**: 当主要数据源失败时自动切换到备选源
- **价格验证**: 跨源价格对比，检测异常波动（默认12%阈值）
- **批量处理**: 支持多币种同时获取价格

### 2. 状态同步服务 (State Synchronization)
- **内存↔数据库同步**: 定期同步仓位和交易记录，防止数据不一致
- **CSV数据验证**: 验证历史数据文件的完整性和一致性
- **自动恢复**: 检测到数据不一致时自动修复
- **断点续传**: 支持数据同步中断后的恢复

### 3. 风险管理系统
- **滑点控制**: 执行价格偏差检测和控制（默认0.5%阈值）
- **仓位规模管理**: 基于账户余额和风险参数动态计算仓位大小
- **价格保护**: 防止异常价格导致的错误交易
- **黑名单机制**: 记录无效仓位关闭尝试，防止重复操作

### 4. 优雅降级与监控
- **健康检查**: 实时监控系统状态和数据源健康度
- **告警机制**: 数据源失败、系统异常时自动告警
- **降级策略**: 根据系统健康度自动调整功能级别
- **性能监控**: 跟踪系统性能和数据质量指标

## 📋 系统架构

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   前端界面       │    │   API网关       │    │   核心服务       │
│                 │◄──►│                 │◄──►│                 │
│ - 实时行情       │    │ - REST API     │    │ - 交易引擎       │
│ - 仓位管理       │    │ - WebSocket    │    │ - 数据服务       │
│ - 资金流水       │    │ - 健康检查     │    │ - 风险管理       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                              │
                              ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   数据层         │    │   监控层        │    │   外部数据源     │
│                 │    │                 │    │                 │
│ - SQLite数据库   │◄──►│ - 降级监控     │◄──►│ - Jinse财经     │
│ - CSV历史数据   │    │ - 性能监控     │    │ - CoinMarketCap │
│ - 缓存层        │    │ - 告警系统     │    │ - 交易所API     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## 🔧 环境配置

### 基础配置
```bash
# 服务端口
PORT=9000

# 日志级别
LOG_LEVEL=INFO

# 是否启用调试模式
DEBUG=false
```

### 数据源配置
```bash
# 价格数据源优先级 (按顺序)
DATA_SOURCE_PRIORITY=jinse,cmc,coingecko,cryptocompare,binance,okx,huobi

# 启用漂移价格备选
ENABLE_DRIFT_FALLBACK=true

# 价格更新间隔 (秒)
PRICE_UPDATE_INTERVAL=30

# 价格异常检测阈值
PRICE_SPIKE_THRESHOLD_PCT=0.12
CROSS_SOURCE_MAX_DIVERGENCE_PCT=0.08
```

### 状态同步配置
```bash
# 同步间隔 (秒)
STATE_SYNC_INTERVAL=300

# 批处理大小
SYNC_BATCH_SIZE=100

# 启用自动恢复
AUTO_RECOVERY_ENABLED=true

# 启用CSV验证
CSV_VALIDATION_ENABLED=true
```

### 风险管理配置
```bash
# 最大杠杆倍数
MAX_LEVERAGE=5

# 最大仓位数量
MAX_POSITIONS=10

# 止损止盈百分比
STOP_LOSS_PCT=0.02
TAKE_PROFIT_PCT=0.02

# 滑点控制阈值
SLIPPAGE_THRESHOLD_PCT=0.005

# 最大单笔交易风险
MAX_TRADE_RISK_PCT=0.02
```

## 🚀 快速启动

### 1. 环境准备
```bash
# 安装依赖
pip install -r requirements.txt

# 复制环境配置
cp .env.example .env
# 编辑 .env 文件，根据需要修改配置
```

### 2. 启动系统
```bash
# 启动集成服务器
python integrated_server.py

# 或使用环境变量启动
PORT=9000 python integrated_server.py
```

### 3. 验证系统状态
```bash
# 健康检查
curl http://localhost:9000/health

# 系统状态
curl http://localhost:9000/api/v1/system/status

# 数据源状态
curl http://localhost:9000/api/v1/aggregated/prices
```

## 📊 API接口

### 市场数据接口
- `GET /api/v1/market/prices` - 获取所有市场价格
- `GET /api/v1/market/stats` - 获取市场统计信息
- `GET /api/v1/aggregated/prices` - 获取聚合价格数据
- `GET /api/v1/market/refresh` - 强制刷新市场数据

### 交易接口
- `POST /api/v1/positions/open` - 开仓
- `POST /api/v1/trading/close-position` - 平仓
- `GET /api/v1/positions` - 获取当前仓位
- `GET /api/v1/positions/prices` - 获取仓位价格信息

### 账户接口
- `GET /api/v1/account/balance` - 获取账户余额
- `POST /api/v1/account/deposit` - 入金
- `POST /api/v1/account/withdraw` - 出金
- `GET /api/v1/account/transactions` - 获取交易记录

### 系统管理接口
- `GET /api/v1/system/status` - 系统状态
- `GET /api/v1/system/config` - 系统配置
- `GET /api/v1/health` - 健康检查
- `POST /admin/reset` - 系统重置
- `POST /admin/reconcile` - 数据对齐

### 状态同步接口
- `POST /api/v1/sync/trigger` - 手动触发同步
- `GET /api/v1/sync/status` - 获取同步状态
- `POST /api/v1/validation/csv` - CSV数据验证
- `GET /api/v1/validation/database` - 数据库验证

## 🔍 监控与调试

### 健康检查
```bash
# 基础健康检查
curl http://localhost:9000/health

# 详细系统状态
curl http://localhost:9000/api/v1/system/status

# 数据源健康度
curl http://localhost:9000/api/v1/system/config
```

### 日志查看
```bash
# 实时查看日志
tail -f integrated_server.log

# 按级别过滤日志
grep "ERROR" integrated_server.log
```

### 性能监控
```bash
# 获取性能指标
curl http://localhost:9000/api/v1/system/status | jq '.data.metrics'

# 检查数据源响应时间
curl http://localhost:9000/api/v1/aggregated/prices | jq '.data.sources'
```

## ⚠️ 故障排除

### 常见问题

1. **数据源连接失败**
   - 检查网络连接
   - 验证API密钥配置
   - 查看降级监控日志

2. **价格显示为0**
   - 检查数据源优先级配置
   - 验证外部API密钥
   - 查看统一数据获取器状态

3. **仓位数据不一致**
   - 手动触发状态同步: `POST /api/v1/sync/trigger`
   - 检查数据库完整性: `GET /api/v1/validation/database`
   - 查看同步服务日志

4. **系统性能问题**
   - 调整批处理大小: `SYNC_BATCH_SIZE`
   - 优化同步间隔: `STATE_SYNC_INTERVAL`
   - 检查数据库性能

### 降级模式

系统根据健康度自动进入不同模式：
- **健康模式** (health_score ≥ 70): 全部功能正常
- **降级模式** (30 ≤ health_score < 70): 部分功能受限，使用备选数据源
- **严重模式** (health_score < 30): 仅核心功能，依赖漂移价格

## 🔧 高级配置

### 自定义数据源
可以在 `unified_data_fetcher.py` 中添加新的数据源：

```python
class CustomDataSource(BaseDataSource):
    def fetch_price(self, symbol: str, region: str = None) -> Optional[float]:
        # 实现自定义数据获取逻辑
        pass
```

### 扩展风险管理
在 `trading_engine.py` 中添加自定义风险控制：

```python
def custom_risk_check(self, signal, current_price):
    # 自定义风险检查逻辑
    return RiskAssessment(
        approved=True,
        reason="Custom risk check passed",
        slippage=0.001
    )
```

## 📈 性能优化

### 批量处理
- 调整 `BATCH_SIZE` 参数优化批量操作
- 使用多线程处理大量数据同步
- 启用缓存减少重复计算

### 数据库优化
- 定期清理历史数据
- 优化索引提高查询性能
- 使用连接池减少数据库开销

### 内存管理
- 监控内存使用情况
- 及时清理无用对象
- 优化数据结构减少内存占用

## 🔐 安全考虑

### API密钥管理
- 使用环境变量存储敏感密钥
- 定期轮换API密钥
- 限制密钥权限范围

### 数据保护
- 加密敏感数据存储
- 实施访问控制
- 定期备份重要数据

### 系统安全
- 及时更新依赖包
- 监控异常访问模式
- 实施输入验证和清理

## 📞 支持与联系

如有问题或建议，请通过以下方式联系：
- 提交Issue到项目仓库
- 查看系统日志获取详细信息
- 使用健康检查API诊断问题

---

**注意**: 本系统为演示版本，实际使用前请充分测试并根据需求调整配置。