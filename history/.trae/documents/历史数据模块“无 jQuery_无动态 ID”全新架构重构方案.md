## 目标
- 采用与现有实现完全不同的方式：去除对 jQuery/DataTables 的依赖、避免任何动态 ID 选择器；以服务端渲染为主、前端仅做轻量增强。
- 前后端契约简洁稳定，可观测性强；历史数据仅基于真实来源；并发严格受控，任务队列可轮询或流式订阅。

## 后端设计（全新）
- 路由
  - `GET /historyv2`：服务端渲染页面（首屏直接带数据），参数：`symbol, interval, start_time, end_time, page, page_size`
  - `GET /api/v2/history`：REST，分页返回；时间统一为 epoch 秒；错误码枚举；不读 CSV 时区混乱，统一在服务端归一
  - `POST /api/v2/collect`：异步任务，仅入队；返回 `task_id`；不直接执行采集
  - `GET /api/v2/task/<id>`：任务状态与进度；`status/progress/logs/current_pair`
  - `GET /api/v2/symbols`：稳定列表，`meta:{cache,source_count}`；健康检查失败自动降级
  - `GET /api/v2/tasks/stream`：Server-Sent Events 流式进度（可选）
- 数据模型
  - `symbol_slug = symbol.replace(/[^A-Za-z0-9_-]/g, '_')` 仅用于文件名与URL；业务保留原始 `symbol_raw`
  - 建立轻量索引（SQLite）存储 `symbol_raw,symbol_slug,last_ts,file_path,rows`，查询不直接扫目录
- 采集队列
  - `TaskQueue`（线程池）：最大并发 3，超过统一“排队等待”策略（不抢占）
  - 任务流：`created→queued→running→completed/failed/cancelled`；状态写入 SQLite；增量采集读取 `last_ts` 防重
- 错误码与日志
  - 错误码：`invalid_param,file_missing,filtered_empty,collect_queued,datasource_unavailable`
  - 结构化日志：`task_id,symbol,interval,duration,event`

## 前端设计（全新）
- 页面：`templates/history_v2.html`
  - 服务端渲染首屏表格与图表，不依赖前端框架；表单查询直接 `GET /historyv2?...` 刷新整个页面
  - 列表与标签：使用 `data-symbol="BTC/USDT"` 与 `data-slug="BTC_USDT"` 标识；全部用 `data-*` 做选择器，不使用 `#id`
  - 表格：默认原生 `<table>`；可选轻量增强（排序/筛选）通过极简 JS（不引入 DataTables）
  - 交互：
    - 查询按钮只触发表单提交；提交期间禁用按钮；无回车监听
    - 空数据显示原因，并提供“入队采集”按钮；点击后展示任务进度（轮询或SSE）
- JS 规范
  - 仅使用原生 `querySelector([data-slug=...])` 与事件委托；不使用 `$` 或第三方库
  - 提供 `normalizeSymbol()/slugify()` 工具；所有 DOM 选择器基于 `data-*`

## 数据格式与时间
- CSV 列统一：`timestamp,open,high,low,close,volume,symbol`；写入 ISO（无时区），接口返回 epoch秒
- 服务端过滤全部在无时区下进行，避免时区问题

## 可观测性
- 任务状态轮询：前端每 2s 查询 `GET /api/v2/task/<id>`；或启用 `SSE /api/v2/tasks/stream`
- 页面顶部状态栏显示：健康源数量、缓存命中、队列长度等

## 冗余清理（仅历史数据功能）
- 清理旧版历史数据页面脚本与路由（仅与历史数据强耦合的文件）：
  - 旧 `templates/data.html` 中使用 jQuery/DataTables 的实现及相关绑定片段
  - 旧版 `/api/collect` 同步采集触发与不规范错误返回分支
  - 保留共用样式与通用组件，其他功能不受影响

## 实施步骤
1. 新建 `history_v2` 后端模块与路由；实现 REST v2 接口与分页
2. 新建 `templates/history_v2.html`，迁移到服务端渲染与 `data-*` 选择器方案
3. 引入 `TaskQueue` 并发控制；改为统一排队
4. 健康检查与交易对缓存；错误码枚举化
5. 验证与联调；切换导航入口到 `historyv2`
6. 清理旧历史数据功能文件（仅重复/过时实现）

确认后我将开始编码，按上述步骤交付并在完成后提供清理清单。