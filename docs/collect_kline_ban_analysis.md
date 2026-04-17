# 日K线采集被封禁原因分析与修复

## 一、采集链路概览

| 环节 | 文件/位置 | 说明 |
|------|------------|------|
| 入口脚本 | `scripts/collect/collect_kline_from_stock_list.py` | 从 `market_overview` 读股票列表，逐只调用 `collect_history_market_trends`，用 `Interval` 控制每只之间的间隔 |
| 采集服务 | `src/stock_collector/providers/eastmoney/collectors/history_market_trends.py` | 单只股票一次调用 `daily_market_trends`（单次 HTTP 请求） |
| API 封装 | `src/stock_collector/providers/eastmoney/api/daily_market_trends.py` | 请求 `https://push2his.eastmoney.com/api/qt/stock/kline/get`，参数含 secid/beg/end 等 |
| HTTP 客户端 | `src/stock_collector/core/http_client.py` | 随机 UA、Referer/Origin、代理轮换、403/429 后延迟与轮换、连接被关闭时 `Connection: close` 重试 |

每只股票**只发 1 次** K 线请求，不存在单只股票内短时间多请求的情况。

---

## 二、已确认导致/加剧封禁的原因

### 1. User-Agent 拼接错误（已修复）

**位置**：`src/stock_collector/constants.py` 中 `DEFAULT_USER_AGENTS` 列表。

**问题**：第 14 行末尾缺少逗号，导致相邻两个字符串被拼成一条：

```python
"Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:96.0) Gecko/20100101 Firefox/96.0"
"Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/535.1 (KHTML, like Gecko) Chrome/14.0.835.163 Safari/535.1",
```

实际效果相当于一条超长 UA，同时包含 Firefox 和 Chrome 的标识，形如：

`...Firefox/96.0Mozilla/5.0 (Windows NT 6.1...Chrome/14.0...`  

这类 UA 明显异常，容易被东方财富识别为脚本并触发限流/封禁。

**修复**：在两行之间补上逗号，使两条 UA 独立成两个列表元素，随机时只会选到其中一条正常 UA。

---

### 2. 请求频率与间隔

- **脚本层**：每只股票之间使用 `Interval(base_interval=args.interval, variance=args.interval_variance)`，默认 `--interval` 为 1.0 秒，即约 1±variance 秒/只。
- **HttpClient 层**：每次请求前 `_random_delay()`，默认 `delay_range=(1.0, 3.0)`，即再增加 1～3 秒。
- **综合**：无代理时，同一 IP 大约 15～30 只/分钟；东方财富若对单 IP 有 QPM 限制，长时间全市场跑仍可能触发 403/限流。

**建议**：若仍被限流，可适当加大间隔，例如：

```bash
python scripts/collect/collect_kline_from_stock_list.py --interval 2.0 --interval-variance 0.5
```

或使用代理（`use_proxy=True` 且配置可用代理列表）分散请求。

---

### 3. 403/429/503 与连接被关闭的处理

- **HttpClient** 已在 403/429/503 时轮换代理并做递增延迟（`_retry_interval`），但**当前请求不会自动重试**，调用方会拿到非 200 或空数据。
- **连接被关闭**（如 `Connection aborted` / `Remote end closed connection without response`）时，会设置 `Connection: close` 并重试一次，并轮换代理（若有）。

因此一旦返回 403/限流，本只股票会失败，后续股票换代理/延迟后继续；若代理池小或间隔偏紧，仍可能反复触发限流。

---

### 4. Referer / Origin

东方财富 K 线接口为 `push2his.eastmoney.com`，`http_client` 中通过 `"push2.eastmoney.com" in url` 识别并添加：

- `Referer: https://quote.eastmoney.com/center/gridlist.html`
- `Origin: https://quote.eastmoney.com`
- 以及 `Sec-Fetch-Dest` / `Sec-Fetch-Mode` / `Sec-Fetch-Site`

当前逻辑正确，无需改。

---

## 三、修复项汇总

| 项目 | 状态 | 说明 |
|------|------|------|
| UA 列表缺少逗号导致拼接 | ✅ 已修复 | `constants.py` 中补逗号，避免出现“双浏览器”UA |
| 请求间隔 | 可选调参 | 默认 1s+1~3s；遇限流可增大 `--interval` 或使用代理 |
| 403/429 后不重试当次请求 | 保持现状 | 由上层重试或断点续传；避免单 IP 反复重试加重封禁 |

---

## 四、验证建议

1. **单只测试**（不压频）：  
   ```bash
   python scripts/collect/collect_kline_from_stock_list.py --limit 1 --no-proxy
   ```  
   确认能正常返回 K 线且无 403。

2. **小批量 + 加大间隔**：  
   ```bash
   python scripts/collect/collect_kline_from_stock_list.py --limit 20 --interval 2.5 --interval-variance 0.4
   ```  
   观察是否仍出现 403 或空数据。

3. **有代理时**：去掉 `--no-proxy`，确认代理可用且脚本中 `use_proxy=True`，观察封禁是否减轻。

修复 UA 后，再配合合理间隔（及可选代理），可显著降低日 K 线采集被东方财富封禁的概率。
