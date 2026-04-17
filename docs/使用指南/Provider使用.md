# Provider使用指南

## 概述

本项目提供了两个网站的采集模块：
- **MairuiApiProvider**: 麦蕊API采集模块 (https://www.mairuiapi.com)
- **EastMoneyProvider**: 东方财富采集模块 (https://www.eastmoney.com)

每个模块都支持30个不同的采集任务。

## 快速开始

### 1. 基本使用

```python
from stock_collector.providers import get_provider, list_providers

# 查看所有可用的Provider
print(list_providers())  # ['mairuiapi', 'eastmoney']

# 创建Provider实例
mairui_provider = get_provider("mairuiapi")
eastmoney_provider = get_provider("eastmoney")
```

### 2. 执行单个任务

```python
from stock_collector.providers import get_provider

# 创建Provider
provider = get_provider("mairuiapi")

# 获取所有任务
tasks = provider.get_tasks()
print(f"共有 {len(tasks)} 个任务")

# 执行第一个任务
result = provider.collect(tasks[0])
print(result)
```

### 3. 执行所有任务

```python
from stock_collector.providers import get_provider

# 创建Provider
provider = get_provider("eastmoney")

# 执行所有任务
results = provider.collect_all()

# 统计结果
success_count = sum(1 for r in results if r.get("success", False))
print(f"成功: {success_count}/{len(results)}")
```

### 4. 使用代理和自定义配置

```python
from stock_collector.providers import get_provider
from stock_collector.core import HttpClient

# 创建带代理的HTTP客户端
http_client = HttpClient(
    proxy="192.168.1.1:8080",
    delay_range=(1.0, 3.0),
    max_retries=3,
)

# 创建Provider并传入HTTP客户端
provider = get_provider("mairuiapi", http_client=http_client)

# 执行采集
results = provider.collect_all()
```

### 5. 使用上下文管理器

```python
from stock_collector.providers import get_provider

# 使用上下文管理器自动关闭资源
with get_provider("eastmoney") as provider:
    results = provider.collect_all()
    # 处理结果
    for result in results:
        if result.get("success"):
            print(f"任务: {result['task']['name']}")
            print(f"数据: {result['data']}")
```

## MairuiApiProvider 任务列表

麦蕊API模块支持以下30个采集任务：

1. **股票列表** - 获取股票列表
2. **实时行情** - 获取实时行情数据
3. **K线数据-日线** - 获取日K线数据
4. **K线数据-周线** - 获取周K线数据
5. **K线数据-月线** - 获取月K线数据
6. **财务数据** - 获取财务数据
7. **公司信息** - 获取公司基本信息
8. **资金流向** - 获取资金流向数据
9. **龙虎榜** - 获取龙虎榜数据
10. **新闻资讯** - 获取新闻资讯
11. **公告信息** - 获取公告信息
12. **研报数据** - 获取研报数据
13. **行业数据** - 获取行业数据
14. **概念板块** - 获取概念板块数据
15. **涨跌幅排行** - 获取涨跌幅排行
16. **成交量排行** - 获取成交量排行
17. **市值排行** - 获取市值排行
18. **换手率排行** - 获取换手率排行
19. **融资融券** - 获取融资融券数据
20. **股东信息** - 获取股东信息
21. **机构持仓** - 获取机构持仓数据
22. **大宗交易** - 获取大宗交易数据
23. **限售股解禁** - 获取限售股解禁数据
24. **分红送股** - 获取分红送股数据
25. **业绩预告** - 获取业绩预告
26. **业绩快报** - 获取业绩快报
27. **业绩报告** - 获取业绩报告
28. **行业对比** - 获取行业对比数据
29. **估值数据** - 获取估值数据
30. **技术指标** - 获取技术指标数据

## EastMoneyProvider 任务列表

东方财富模块支持以下30个采集任务：

1. **实时行情** - 获取实时行情数据
2. **个股详情** - 获取个股详细信息
3. **K线数据-日线** - 获取日K线数据
4. **K线数据-周线** - 获取周K线数据
5. **K线数据-月线** - 获取月K线数据
6. **资金流向-个股** - 获取个股资金流向
7. **资金流向-行业** - 获取行业资金流向
8. **涨跌幅排行** - 获取涨跌幅排行
9. **成交量排行** - 获取成交量排行
10. **换手率排行** - 获取换手率排行
11. **市值排行** - 获取市值排行
12. **财务数据** - 获取财务数据
13. **公司信息** - 获取公司基本信息
14. **股东信息** - 获取股东信息
15. **机构持仓** - 获取机构持仓数据
16. **龙虎榜** - 获取龙虎榜数据
17. **新闻资讯** - 获取新闻资讯
18. **公告信息** - 获取公告信息
19. **研报数据** - 获取研报数据
20. **行业数据** - 获取行业数据
21. **概念板块** - 获取概念板块数据
22. **融资融券** - 获取融资融券数据
23. **大宗交易** - 获取大宗交易数据
24. **限售股解禁** - 获取限售股解禁数据
25. **分红送股** - 获取分红送股数据
26. **业绩预告** - 获取业绩预告
27. **业绩快报** - 获取业绩快报
28. **业绩报告** - 获取业绩报告
29. **行业对比** - 获取行业对比数据
30. **技术指标** - 获取技术指标数据

## 自定义任务

你可以通过继承 `BaseProvider` 来创建自定义的Provider：

```python
from stock_collector.core import BaseProvider

class MyCustomProvider(BaseProvider):
    def get_tasks(self):
        return [
            {
                "name": "自定义任务",
                "endpoint": "/api/custom",
                "method": "GET",
                "params": {"key": "value"},
            }
        ]
    
    def build_request(self, task):
        # 实现请求构建逻辑
        pass
    
    def parse_response(self, response, task):
        # 实现响应解析逻辑
        pass
```

## 错误处理

```python
from stock_collector.providers import get_provider

provider = get_provider("mairuiapi")
results = provider.collect_all()

for result in results:
    if result.get("success"):
        print(f"✓ {result['task']['name']}: 成功")
        print(f"  数据: {result['data']}")
    else:
        print(f"✗ {result['task']['name']}: 失败")
        print(f"  错误: {result.get('error', 'Unknown error')}")
```

## 批量处理

```python
from stock_collector.providers import get_provider, list_providers

# 处理所有Provider
for provider_name in list_providers():
    print(f"\n处理 {provider_name}...")
    provider = get_provider(provider_name)
    results = provider.collect_all()
    
    success_count = sum(1 for r in results if r.get("success", False))
    print(f"完成: {success_count}/{len(results)} 个任务成功")
```

## 注意事项

1. **API密钥**: 如果使用麦蕊API，可能需要提供API密钥：
   ```python
   provider = get_provider("mairuiapi", api_key="your_api_key")
   ```

2. **请求频率**: 建议使用适当的延迟配置，避免请求过快：
   ```python
   http_client = HttpClient(delay_range=(1.0, 3.0))
   provider = get_provider("eastmoney", http_client=http_client)
   ```

3. **代理使用**: 对于需要大量请求的场景，建议使用代理：
   ```python
   http_client = HttpClient(load_proxies_from_file=True)
   provider = get_provider("mairuiapi", http_client=http_client)
   ```

4. **资源清理**: 使用完毕后记得关闭Provider：
   ```python
   provider = get_provider("eastmoney")
   try:
       results = provider.collect_all()
   finally:
       provider.close()
   ```

## 示例脚本

完整的使用示例：

```python
#!/usr/bin/env python3
"""采集示例脚本."""

from stock_collector.providers import get_provider, list_providers
from stock_collector.core import HttpClient

def main():
    # 创建HTTP客户端（使用代理）
    http_client = HttpClient(
        load_proxies_from_file=True,
        delay_range=(1.0, 2.0),
        max_retries=3,
    )
    
    # 处理所有Provider
    for provider_name in list_providers():
        print(f"\n{'='*60}")
        print(f"开始处理: {provider_name}")
        print(f"{'='*60}")
        
        try:
            # 创建Provider
            provider = get_provider(provider_name, http_client=http_client)
            
            # 获取任务列表
            tasks = provider.get_tasks()
            print(f"任务数量: {len(tasks)}")
            
            # 执行所有任务
            results = provider.collect_all()
            
            # 统计结果
            success_count = sum(1 for r in results if r.get("success", False))
            fail_count = len(results) - success_count
            
            print(f"\n结果统计:")
            print(f"  成功: {success_count}")
            print(f"  失败: {fail_count}")
            
            # 显示失败的任务
            if fail_count > 0:
                print(f"\n失败的任务:")
                for result in results:
                    if not result.get("success"):
                        print(f"  - {result['task']['name']}: {result.get('error', 'Unknown')}")
        
        except Exception as e:
            print(f"处理 {provider_name} 时出错: {e}")
    
    # 关闭HTTP客户端
    http_client.close()

if __name__ == "__main__":
    main()
```

