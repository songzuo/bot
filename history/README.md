# Freqtrade 历史数据服务

一个强大的历史数据采集和管理服务，专为 Freqtrade 交易机器人设计，提供多样化的数据源接入、高效的数据处理、完整的 RESTful API、扩展的币种支持和实时系统健康监控。

## 🌟 核心功能

### 多源数据采集
- **交易所 API 接入**：支持通过 CCXT 库连接 100+ 主流交易所
- **数据聚合平台**：集成多种聚合数据平台，提供高可靠性数据源
- **网页抓取能力**：内置 BeautifulSoup 和 Selenium 两种抓取方式，支持从各种网页获取数据
- **智能数据切换**：当主要数据源不可用时，自动切换到备用数据源
- **数据源统计与监控**：实时跟踪每个数据源的性能指标和健康状态
- **多价格获取器架构**：支持并行获取、故障转移和数据验证的多层级价格获取系统

### 高效数据处理
- **并行数据下载**：使用多线程和异步处理加速数据获取
- **数据清洗转换**：智能处理缺失值、异常值，确保数据质量
- **增量更新机制**：支持只下载新数据，避免重复工作
- **并行批量处理**：优化的多币种并行数据获取机制
- **动态币种发现**：自动发现和验证交易所支持的交易对

### 完整 API 服务
- **RESTful 接口**：提供完整的 API 供 Freqtrade 系统调用
- **Web 管理界面**：直观的仪表盘展示数据采集进度和历史数据
- **实时状态监控**：监控所有数据源的可用性和性能
- **系统健康报告**：提供详细的系统健康状态和数据源性能统计

### 数据质量管理
- **多层级验证**：提供数据真实性、完整性和一致性验证
- **统计分析能力**：内置多种统计分析方法检测异常数据
- **自动修复机制**：对可修复的数据问题进行自动处理
- **高级数据验证**：基于统计模型的数据异常检测和过滤

## 🚀 快速开始

### 系统要求

- Python 3.8 或更高版本
- 推荐配置：4GB+ 内存，多核 CPU
- 可选依赖：Redis（用于缓存和任务队列）

### 一键部署

#### Windows 用户

```bash
# 运行一键安装脚本
install.bat

# 启动服务
start.bat
```

#### Linux/Mac 用户

```bash
# 赋予脚本执行权限
chmod +x install.sh start.sh

# 运行一键安装脚本
./install.sh

# 启动服务
./start.sh
```

### 手动安装

1. **克隆项目**

```bash
git clone <repository-url>
cd freqtrade-2025.10/history
```

2. **安装依赖**

```bash
# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

3. **配置服务**

```bash
# 复制并编辑配置文件
cp config.example.yml config.yml
# 编辑 config.yml 设置您的配置
```

4. **启动服务**

```bash
# 开发模式
python main.py

# 生产模式
pip install gunicorn uvicorn
gunicorn -w 4 -k uvicorn.workers.UvicornWorker "main:create_app()"
```

## ⚙️ 配置说明

服务通过 `config.yml` 文件进行配置，主要配置项包括：

### 数据源管理（重要说明）

> **注意**：本系统的数据来源不仅限于交易所，还包括多种聚合平台和网页抓取数据源。在配置时请全面考虑所有可用的数据源类型，以确保最佳的数据获取能力。

### 数据源类型

系统支持三种类型的数据源：

1. **交易所数据源**：直接连接到加密货币交易所API，获取最准确和实时的数据。
   - 优点：数据准确、延迟低
   - 缺点：API调用限制严格、需要API密钥

2. **聚合平台数据源**：连接到专业的加密货币数据聚合服务。
   - 优点：多交易所数据集成、API限制较宽松
   - 缺点：数据可能有轻微延迟、部分功能付费

3. **网页抓取数据源**：从公开网站抓取数据，不需要API密钥。
   - 优点：无需API密钥、可获取公开数据
   - 缺点：稳定性较低、可能违反网站使用条款、数据更新较慢

### 数据源配置示例

#### 交易所配置

```yaml
exchanges:
  binance:
    apiKey: "your_api_key"
    secret: "your_api_secret"
    enableRateLimit: true
    options:
      defaultType: spot
  coinbasepro:
    apiKey: "your_api_key"
    secret: "your_api_secret"
    password: "your_api_passphrase"
    enableRateLimit: true
  kraken:
    apiKey: "your_api_key"
    secret: "your_api_secret"
    enableRateLimit: true
```

#### 聚合平台配置

```yaml
aggregators:
  cryptocompare:
    apiKey: "your_api_key"
    timeout: 10
    retry_count: 3
  coinmarketcap:
    apiKey: "your_api_key"
    timeout: 10
    retry_count: 3
```

#### 网页抓取配置

```yaml
scrapers:
  coingecko:
    user_agent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    timeout: 15
    retry_count: 3
    rate_limit_delay: 2  # 每次请求间隔秒数
  coinmarketcap:
    user_agent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    timeout: 15
    retry_count: 3
    rate_limit_delay: 2  # 每次请求间隔秒数
```

### 数据源优先级设置

定义不同数据类型的数据源优先级顺序，影响自动切换机制：

```yaml
source_priorities:
  ohlcv:
    - exchanges:binance
    - aggregators:cryptocompare
    - scrapers:coingecko
  trades:
    - exchanges:binance
    - exchanges:coinbasepro
    - exchanges:kraken
  markets:
    - exchanges:binance
    - aggregators:cryptocompare
    - aggregators:coinmarketcap
```

### 故障转移配置

系统提供智能故障转移机制，确保数据获取的高可用性：

```yaml
source_failover:
  strategy: "priority"  # 可选值: priority, round_robin, load_balance
  health_check_interval: 60  # 健康检查间隔(秒)
  degraded_threshold: 20  # 性能下降阈值(%)
  retry_timeout: 5  # 重试超时(秒)
  consecutive_failures: 3  # 连续失败次数阈值
```

### 数据源选择建议

- **实时交易**：优先使用交易所API，确保数据实时性和准确性
- **历史数据研究**：可使用聚合平台，数据更完整且限制较少
- **快速原型开发**：网页抓取可作为备选，无需配置API密钥

### 健康状态监控

数据源的健康状态分为三种：

- **健康**：数据源响应正常，性能符合预期
- **性能下降**：数据源可用但性能下降，响应时间延长
- **不健康**：数据源不可用或频繁返回错误

系统会定期检查数据源健康状态，并据此调整请求分配。

### 其他配置
- **API 设置**：配置 API 服务的主机、端口和认证
- **Web 服务**：设置 Web 界面的参数
- **数据处理**：配置数据清洗、验证和存储参数
- **缓存设置**：配置 Redis 缓存参数（如果使用）
- **日志设置**：配置日志级别和输出位置
- **告警设置**：配置数据源状态变更和异常情况的告警方式
- **币种支持配置**：自定义支持的交易对列表和币种信息

## 🌐 API 接口

服务提供完整的 RESTful API 供 Freqtrade 系统调用，主要接口包括：

### 币种支持
- `GET /api/currencies` - 获取所有支持的币种
- `GET /api/currencies/{symbol}` - 获取特定币种信息
- `POST /api/currencies/discover` - 发现并添加新交易对
- `PUT /api/currencies/{symbol}/status` - 更新币种状态

### 健康检查
- `GET /api/health` - 检查服务健康状态

### 数据采集
- `POST /api/data/fetch` - 启动数据采集任务
- `GET /api/data/history` - 获取历史数据
- `GET /api/data/status/{task_id}` - 查询任务状态

### 任务管理
- `GET /api/tasks` - 获取所有任务列表
- `GET /api/tasks/{task_id}` - 获取任务详情
- `DELETE /api/tasks/{task_id}` - 取消任务

### 数据源管理
- `GET /api/sources` - 获取所有可用数据源
- `GET /api/sources/{source_id}` - 获取数据源详情
- `PUT /api/sources/{source_id}` - 更新数据源配置

### 数据查询
- `GET /api/markets` - 获取所有可交易市场
- `GET /api/candles` - 获取 OHLCV 数据
- `GET /api/trades` - 获取交易历史

### 系统管理
- `GET /api/system/stats` - 获取系统统计信息
- `GET /api/system/health` - 获取详细系统健康报告
- `GET /api/system/source-stats` - 获取数据源统计信息
- `POST /api/system/reset-stats` - 重置统计信息
- `PUT /api/system/config` - 更新系统配置
- `POST /api/system/restart` - 重启服务

## 📊 Web 界面

服务提供直观的 Web 界面，访问 `http://localhost:8080` 可查看：

- **仪表盘**：系统状态、任务进度和关键指标
- **数据查询**：浏览和搜索历史数据
- **任务管理**：查看和控制数据采集任务
- **数据源管理**：配置和监控所有数据源
- **健康监控**：实时监控系统和数据源健康状态
- **币种管理**：查看和管理支持的币种和交易对

## 🔧 功能扩展指南

### 币种支持扩展

系统支持丰富的加密货币和交易对。您可以通过以下方式扩展币种支持：

1. **配置文件扩展**：在配置文件中直接添加新的交易对到 `SUPPORTED_PAIRS` 列表
2. **动态发现**：使用系统提供的发现机制自动获取交易所支持的交易对
3. **手动添加**：通过 API 或管理界面手动添加新的交易对

**币种分类体系**：
- **主流加密货币**：BTC、ETH、SOL 等市值靠前的币种
- **二层解决方案**：Arbitrum、Optimism、Polygon 等二层网络代币
- **DeFi 代币**：Uniswap、Aave、MakerDAO 等去中心化金融协议代币
- **跨链资产**：Chainlink、Polkadot、Cosmos 等跨链协议代币
- **稳定币**：USDT、USDC、DAI 等稳定价值代币

### 数据源扩展

### 开发新数据源

要添加新的数据源，请遵循以下步骤：

1. 在 `src/exchanges/` 目录下创建新的数据源类
2. 实现必要的接口方法（fetch_ohlcv, fetch_trades 等）
3. 在 `src/core/source_manager.py` 中注册新数据源
4. 在配置文件中添加相应的配置项

### 扩展开发指南

#### 交易所数据源开发

1. 继承 `BaseExchange` 基类
2. 实现 `_fetch_ohlcv`, `_fetch_trades`, `_fetch_markets` 等方法
3. 处理交易所特有的数据格式和API限制

#### 聚合平台数据源开发

1. 继承 `BaseAggregator` 基类
2. 实现数据获取和格式转换方法
3. 处理API密钥验证和请求限制

#### 网页抓取数据源开发

1. 继承 `BaseScraper` 基类
2. 实现页面解析和数据提取逻辑
3. 添加适当的错误处理和重试机制
4. 实现速率限制以避免被目标网站屏蔽

## 🛡️ 安全注意事项

- 请妥善保管 API 密钥，建议使用环境变量或加密存储
- 生产环境中应设置强密码和访问限制
- 定期更新依赖包以修复潜在的安全漏洞
- 考虑使用 HTTPS 和反向代理增强安全性

## 🤝 贡献指南

欢迎贡献代码！请遵循以下步骤：

1. Fork 项目仓库
2. 创建您的特性分支 (`git checkout -b feature/amazing-feature`)
3. 提交您的更改 (`git commit -m 'Add some amazing feature'`)
4. 推送到分支 (`git push origin feature/amazing-feature`)
5. 打开 Pull Request

### 新功能贡献重点

特别欢迎以下方面的贡献：

- **新数据源集成**：添加更多交易所、聚合平台或网页抓取数据源
- **币种支持扩展**：增强对新兴币种和交易对的支持
- **性能优化**：改进数据获取和处理性能
- **监控增强**：增强系统监控和告警功能

## 📝 许可证

本项目采用 MIT 许可证 - 详见 LICENSE 文件

## 📞 支持

如果您遇到任何问题或有建议，请：

- 提交 GitHub Issue
- 加入 Freqtrade 社区讨论
- 参考文档获取更多信息

## 📈 数据源统计与健康监控

### 数据源统计指标

系统实时跟踪每个数据源的关键性能指标：

- **请求统计**：请求总数、成功次数、失败次数
- **响应时间**：平均响应时间、响应时间分布
- **错误跟踪**：错误码统计、连续失败次数
- **健康状态**：健康、警告、严重、未知

### 健康状态判断标准

数据源健康状态基于以下规则判断：

- **健康**：成功率 > 90%，无连续失败或连续失败 < 3 次
- **警告**：成功率在 70%-90% 之间，或连续失败 3-5 次
- **严重**：成功率 < 70%，或连续失败 > 5 次
- **未知**：尚未有足够数据进行判断

### 系统健康报告

系统提供全面的健康状态报告，包括：

- **整体状态**：系统整体健康状况和成功率
- **数据源状态**：按健康状态分组的数据源列表
- **性能指标**：平均响应时间、可用性统计
- **运行时间**：系统运行时长统计
- **错误分析**：常见错误码和模式分析

## 📌 最佳实践

### 币种支持最佳实践

1. **分层配置**：根据交易策略重要性分层配置交易对
2. **定期更新**：定期使用动态发现功能更新支持的交易对
3. **分类管理**：使用币种分类功能对交易对进行有效管理
4. **状态监控**：定期检查交易对的可用性状态

### 系统监控最佳实践

1. **定期检查**：定期查看系统健康报告
2. **阈值设置**：设置合理的告警阈值
3. **统计重置**：定期重置统计数据以保持数据时效性
4. **多源备份**：确保每个重要交易对都有多个数据源支持

---

> **重要提醒**：数据来源多样化是本系统的核心优势之一。当使用本系统时，请全面利用交易所 API、聚合平台和网页抓取等多种数据源，以确保在各种情况下都能获取到高质量的历史数据。

> **建议**：为获得最佳性能和可靠性，请合理配置数据源优先级，并定期检查各数据源的健康状态。对于重要的交易策略，建议至少配置两个以上的备用数据源，以应对主数据源不可用的情况。

> **新功能提示**：系统现已支持扩展的币种支持和实时健康监控功能。通过 API 或 Web 界面，您可以轻松管理交易对和监控系统状态，确保数据获取的可靠性和完整性。