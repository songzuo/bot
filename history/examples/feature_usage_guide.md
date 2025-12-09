# 功能使用指南

本指南展示如何使用系统的新功能，特别是扩展的币种支持和健康监控功能。

## 📊 币种支持功能

### 1. 获取支持的币种列表

```python
import requests

# 获取所有支持的币种
response = requests.get('http://localhost:8080/api/currencies')
currencies = response.json()

# 打印支持的币种数量
print(f"支持的币种数量: {len(currencies)}")

# 打印前5个币种
for i, currency in enumerate(currencies[:5], 1):
    print(f"{i}. {currency['symbol']} - {currency['name']} ({currency['category']})")
```

### 2. 发现新交易对

```python
import requests

# 发现新交易对
payload = {
    'exchange': 'binance',  # 指定交易所
    'limit': 50,            # 限制返回数量
    'category': 'spot'      # 交易类别
}

response = requests.post('http://localhost:8080/api/currencies/discover', json=payload)
discovered_pairs = response.json()

print(f"发现的新交易对数量: {len(discovered_pairs)}")
for pair in discovered_pairs[:10]:
    print(f"- {pair['symbol']}")
```

### 3. 更新币种状态

```python
import requests

# 更新币种状态
symbol = 'BTC/USDT'
payload = {
    'status': 'active',     # 设置为活跃状态
    'priority': 1,          # 优先级
    'categories': ['主流加密货币']  # 分类标签
}

response = requests.put(f'http://localhost:8080/api/currencies/{symbol}/status', json=payload)
if response.status_code == 200:
    print(f"成功更新 {symbol} 的状态")
else:
    print(f"更新失败: {response.json()}")
```

### 4. 获取币种详细信息

```python
import requests

# 获取特定币种的详细信息
symbol = 'ETH/USDT'
response = requests.get(f'http://localhost:8080/api/currencies/{symbol}')

if response.status_code == 200:
    currency_info = response.json()
    print(f"币种: {currency_info['symbol']}")
    print(f"名称: {currency_info['name']}")
    print(f"分类: {currency_info['category']}")
    print(f"状态: {currency_info['status']}")
    print(f"优先级: {currency_info['priority']}")
    print(f"支持的交易所: {', '.join(currency_info['supported_exchanges'])}")
    print(f"最后更新时间: {currency_info['last_updated']}")
```

## 🔍 健康监控功能

### 1. 获取系统健康报告

```python
import requests
import json

# 获取系统健康报告
response = requests.get('http://localhost:8080/api/system/health')
health_report = response.json()

# 打印总体健康状态
print(f"总体健康状态: {health_report['overall_status']}")
print(f"总体成功率: {health_report['overall_success_rate']}%")
print(f"运行时间: {health_report['uptime']['formatted']}")

# 打印数据源状态统计
print("\n数据源健康状态统计:")
for status, sources in health_report['sources_by_health_status'].items():
    print(f"  - {status}: {len(sources)} 个数据源")

# 打印关键性能指标
print("\n关键性能指标:")
for source_id, stats in health_report['source_statistics'].items():
    if stats['requests'] > 0:  # 只显示有请求记录的数据源
        print(f"  - {source_id}:")
        print(f"    成功率: {stats['successes']/stats['requests']*100:.1f}%")
        print(f"    平均响应时间: {stats['avg_response_time']*1000:.1f}ms")
```

### 2. 获取数据源统计信息

```python
import requests

# 获取数据源统计信息
response = requests.get('http://localhost:8080/api/system/source-stats')
stats = response.json()

print(f"总请求数: {stats['global_statistics']['total_requests']}")
print(f"总成功数: {stats['global_statistics']['total_successes']}")
print(f"总失败数: {stats['global_statistics']['total_failures']}")
print(f"成功率: {stats['global_statistics']['total_successes']/stats['global_statistics']['total_requests']*100:.1f}%")

print("\n数据源详细统计:")
for source_id, source_stats in stats['source_statistics'].items():
    print(f"  {source_id}:")
    print(f"    请求: {source_stats['requests']}, 成功: {source_stats['successes']}, 失败: {source_stats['failures']}")
    print(f"    健康状态: {source_stats['health_status']}")
```

### 3. 重置统计信息

```python
import requests

# 重置所有统计信息
response = requests.post('http://localhost:8080/api/system/reset-stats')

if response.status_code == 200:
    print("统计信息已成功重置")
else:
    print(f"重置失败: {response.json()}")
```

## 💡 最佳实践示例

### 定期检查健康状态并发送告警

```python
import requests
import time
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# 健康状态检查函数
def check_system_health(threshold=70):
    response = requests.get('http://localhost:8080/api/system/health')
    health = response.json()
    
    # 检查总体成功率是否低于阈值
    if health['overall_success_rate'] < threshold:
        send_alert(health)
    
    # 检查是否有严重状态的数据源
    if health['sources_by_health_status']['critical']:
        critical_sources = health['sources_by_health_status']['critical']
        send_critical_source_alert(critical_sources)

def send_alert(health_data):
    # 实现告警发送逻辑
    print(f"[ALERT] 系统健康状态低于阈值: {health_data['overall_success_rate']}%")
    # 这里可以集成邮件、短信等告警方式

def send_critical_source_alert(critical_sources):
    # 实现严重数据源告警逻辑
    print(f"[CRITICAL] 发现 {len(critical_sources)} 个严重状态的数据源")
    for source in critical_sources:
        print(f"  - {source['source_id']}: 成功率 {source['success_rate']*100:.1f}%")

# 主循环 - 每5分钟检查一次
while True:
    check_system_health()
    time.sleep(300)  # 5分钟
```

### 动态更新交易对列表

```python
import requests
import schedule
import time

def update_trading_pairs():
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 开始更新交易对列表")
    
    # 从多个交易所发现新交易对
    exchanges = ['binance', 'coinbasepro', 'kraken', 'huobi', 'okx']
    
    for exchange in exchanges:
        try:
            print(f"  从 {exchange} 发现交易对...")
            response = requests.post('http://localhost:8080/api/currencies/discover', 
                                   json={'exchange': exchange, 'limit': 100})
            
            if response.status_code == 200:
                discovered = response.json()
                print(f"    发现 {len(discovered)} 个新交易对")
            else:
                print(f"    发现失败: {response.json()}")
                
        except Exception as e:
            print(f"    从 {exchange} 发现交易对时出错: {str(e)}")
    
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 交易对更新完成")

# 设置定时任务 - 每天凌晨2点执行
schedule.every().day.at("02:00").do(update_trading_pairs)

# 立即执行一次
update_trading_pairs()

# 主循环
while True:
    schedule.run_pending()
    time.sleep(60)
```

## 🔄 多价格获取器使用示例

```python
from src.core.comprehensive_price_fetcher import ComprehensivePriceFetcher
import config
import time

# 初始化价格获取器
price_fetcher = ComprehensivePriceFetcher(config)

# 获取单一价格 - 带故障转移
def get_reliable_price(symbol, max_retries=3):
    for attempt in range(max_retries):
        try:
            # 使用新的获取器获取价格
            price_data = price_fetcher.fetch_price(symbol)
            print(f"成功获取 {symbol} 价格: {price_data['price']}")
            print(f"使用数据源: {price_data['source']}")
            print(f"响应时间: {price_data['response_time']*1000:.1f}ms")
            return price_data
        except Exception as e:
            print(f"获取价格失败 (尝试 {attempt+1}/{max_retries}): {str(e)}")
            if attempt < max_retries - 1:
                time.sleep(1)  # 重试前等待
    return None

# 批量获取价格
def get_multiple_prices(symbols):
    try:
        results = price_fetcher.fetch_multiple_prices(symbols)
        print(f"批量获取完成: {len(results['success'])} 成功, {len(results['failed'])} 失败")
        
        # 打印成功获取的价格
        for symbol, data in results['success'].items():
            print(f"  {symbol}: {data['price']} (来源: {data['source']})")
            
        # 打印失败的情况
        if results['failed']:
            print("\n获取失败的交易对:")
            for symbol, error in results['failed'].items():
                print(f"  {symbol}: {error}")
                
        return results
    except Exception as e:
        print(f"批量获取价格时出错: {str(e)}")
        return None

# 获取系统健康报告
def get_health_status():
    report = price_fetcher.get_system_health_report()
    print(f"\n系统健康状态: {report['overall_status']}")
    print(f"总体成功率: {report['overall_success_rate']}%")
    print(f"运行时间: {report['uptime']['formatted']}")
    
    # 打印数据源状态
    print("\n数据源状态:")
    for status, sources in report['sources'].items():
        print(f"  {status}: {len(sources)} 个数据源")

# 示例使用
symbols_to_fetch = ['BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'AVAX/USDT', 'ARB/USDT']

# 获取单一价格
single_price = get_reliable_price('BTC/USDT')

# 批量获取价格
batch_results = get_multiple_prices(symbols_to_fetch)

# 检查系统健康状态
get_health_status()
```

---

## 📋 常见问题解答

### 问: 如何添加新的自定义交易对?
答: 有三种方式:
1. 直接在配置文件的 `SUPPORTED_PAIRS` 列表中添加
2. 使用 `POST /api/currencies/discover` API 自动发现
3. 使用 `PUT /api/currencies/{symbol}/status` API 手动添加

### 问: 系统健康状态为"警告"时应该做什么?
答: 当系统显示"警告"状态时:
1. 检查成功率低于90%的数据源
2. 考虑调整数据源优先级
3. 检查网络连接和API限制
4. 如果问题持续，考虑重置统计并监控新的趋势

### 问: 如何查看特定数据源的性能详情?
答: 使用 `GET /api/system/source-stats` API，然后查找特定数据源ID的详细统计信息。

### 问: 币种分类有什么作用?
答: 币种分类帮助您组织和管理不同类型的加密货币，可以用于:
1. 按类别过滤交易对
2. 为不同类别设置不同的处理优先级
3. 针对特定类别实施自定义的风险管理策略

---

请根据您的具体需求调整这些示例代码。如需更多帮助，请参考完整API文档或联系系统管理员。