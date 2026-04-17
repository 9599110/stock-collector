# 东方财富 API 接口说明文档 - 002905
生成时间: 2026-01-10 01:20:25
共 36 个接口

---

## K线数据

### 1. K线数据 - get

**描述**: 东方财富 K线数据 接口

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/kline/get`

**完整URL**: `https://push2his.eastmoney.com/api/qt/stock/kline/get?cb=jQuery35102003712499728182_1767979202688&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&fields1=f1%2Cf2%2Cf3%2Cf4%2Cf5%2Cf6&fields2=f51%2Cf52%2Cf53%2Cf54%2Cf55%2Cf56%2Cf57%2Cf58%2Cf59%2Cf60%2Cf61&klt=101&fqt=1&beg=0&end=20500101&smplmt=460&lmt=1000000&_=1767979202689`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202688` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| fields1 | string (comma-separated) | 是 | 字段组1 | `f1,f2,f3,f4,f5,f6` |
| fields2 | string (comma-separated) | 是 | 字段组2 | `f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61` |
| klt | string (numeric) | 是 | K线周期（101=日，102=周，103=月） | `101` |
| fqt | string (numeric) | 是 | 复权类型（0=不复权，1=前复权，2=后复权） | `1` |
| beg | string (numeric) | 是 | 开始日期（格式：YYYYMMDD） | `0` |
| end | string (numeric) | 是 | 结束日期（格式：YYYYMMDD） | `20500101` |
| smplmt | string (numeric) | 是 | 未知参数 | `460` |
| lmt | string (numeric) | 是 | 未知参数 | `1000000` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202689` |

#### 请求示例

```http
GET https://push2his.eastmoney.com/api/qt/stock/kline/get?cb=jQuery35102003712499728182_1767979202688&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&fields1=f1%2Cf2%2Cf3%2Cf4%2Cf5%2Cf6&fields2=f51%2Cf52%2Cf53%2Cf54%2Cf55%2Cf56%2Cf57%2Cf58%2Cf59%2Cf60%2Cf61&klt=101&fqt=1&beg=0&end=20500101&smplmt=460&lmt=1000000&_=1767979202689

参数:
  cb = jQuery35102003712499728182_1767979202688
  secid = 0.002905
  ut = fa5fd1943c7b386f172d6893dbfba10b
  fields1 = f1,f2,f3,f4,f5,f6
  fields2 = f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61
  klt = 101
  fqt = 1
  beg = 0
  end = 20500101
  smplmt = 460
  lmt = 1000000
  _ = 1767979202689
```

---

### 2. K线数据 - get

**描述**: 东方财富 K线数据 接口

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/kline/get`

**完整URL**: `https://push2his.eastmoney.com/api/qt/stock/kline/get?cb=jQuery35102003712499728182_1767979202696&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&fields1=f1%2Cf2%2Cf3%2Cf4%2Cf5%2Cf6&fields2=f51%2Cf52%2Cf53%2Cf54%2Cf55%2Cf56%2Cf57%2Cf58%2Cf59%2Cf60%2Cf61&klt=101&fqt=1&end=20500101&lmt=120&_=1767979202710`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202696` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| fields1 | string (comma-separated) | 是 | 字段组1 | `f1,f2,f3,f4,f5,f6` |
| fields2 | string (comma-separated) | 是 | 字段组2 | `f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61` |
| klt | string (numeric) | 是 | K线周期（101=日，102=周，103=月） | `101` |
| fqt | string (numeric) | 是 | 复权类型（0=不复权，1=前复权，2=后复权） | `1` |
| end | string (numeric) | 是 | 结束日期（格式：YYYYMMDD） | `20500101` |
| lmt | string (numeric) | 是 | 未知参数 | `120` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202710` |

#### 请求示例

```http
GET https://push2his.eastmoney.com/api/qt/stock/kline/get?cb=jQuery35102003712499728182_1767979202696&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&fields1=f1%2Cf2%2Cf3%2Cf4%2Cf5%2Cf6&fields2=f51%2Cf52%2Cf53%2Cf54%2Cf55%2Cf56%2Cf57%2Cf58%2Cf59%2Cf60%2Cf61&klt=101&fqt=1&end=20500101&lmt=120&_=1767979202710

参数:
  cb = jQuery35102003712499728182_1767979202696
  secid = 0.002905
  ut = fa5fd1943c7b386f172d6893dbfba10b
  fields1 = f1,f2,f3,f4,f5,f6
  fields2 = f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61
  klt = 101
  fqt = 1
  end = 20500101
  lmt = 120
  _ = 1767979202710
```

---

## 分时数据

### 1. 分时数据 - sse

**描述**: 东方财富 分时数据 接口

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/trends2/sse`

**完整URL**: `https://99.push2.eastmoney.com/api/qt/stock/trends2/sse?fields1=f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13,f17&fields2=f51,f52,f53,f54,f55,f56,f57,f58&mpi=1000&ut=fa5fd1943c7b386f172d6893dbfba10b&secid=0.002905&ndays=1&iscr=0&iscca=0&wbp2u=|0|0|0|web`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| fields1 | string (comma-separated) | 是 | 字段组1 | `f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13,f17` |
| fields2 | string (comma-separated) | 是 | 字段组2 | `f51,f52,f53,f54,f55,f56,f57,f58` |
| mpi | string (numeric) | 是 | 未知参数 | `1000` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| ndays | string (numeric) | 是 | 未知参数 | `1` |
| iscr | string (numeric) | 是 | 未知参数 | `0` |
| iscca | string (numeric) | 是 | 未知参数 | `0` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |

#### 请求示例

```http
GET https://99.push2.eastmoney.com/api/qt/stock/trends2/sse?fields1=f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13,f17&fields2=f51,f52,f53,f54,f55,f56,f57,f58&mpi=1000&ut=fa5fd1943c7b386f172d6893dbfba10b&secid=0.002905&ndays=1&iscr=0&iscca=0&wbp2u=|0|0|0|web

参数:
  fields1 = f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13,f17
  fields2 = f51,f52,f53,f54,f55,f56,f57,f58
  mpi = 1000
  ut = fa5fd1943c7b386f172d6893dbfba10b
  secid = 0.002905
  ndays = 1
  iscr = 0
  iscca = 0
  wbp2u = |0|0|0|web
```

---

## 实时行情

### 1. 实时行情 - get

**描述**: 东方财富 实时行情 接口，可自定义字段

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/stock/get?invt=2&fltt=1&cb=jQuery35102003712499728182_1767979202653&fields=f58%2Cf734%2Cf107%2Cf57%2Cf43%2Cf59%2Cf169%2Cf301%2Cf60%2Cf170%2Cf152%2Cf177%2Cf111%2Cf46%2Cf44%2Cf45%2Cf47%2Cf260%2Cf48%2Cf261%2Cf279%2Cf277%2Cf278%2Cf288%2Cf19%2Cf17%2Cf531%2Cf15%2Cf13%2Cf11%2Cf20%2Cf18%2Cf16%2Cf14%2Cf12%2Cf39%2Cf37%2Cf35%2Cf33%2Cf31%2Cf40%2Cf38%2Cf36%2Cf34%2Cf32%2Cf211%2Cf212%2Cf213%2Cf214%2Cf215%2Cf210%2Cf209%2Cf208%2Cf207%2Cf206%2Cf161%2Cf49%2Cf171%2Cf50%2Cf86%2Cf84%2Cf85%2Cf168%2Cf108%2Cf116%2Cf167%2Cf164%2Cf162%2Cf163%2Cf92%2Cf71%2Cf117%2Cf292%2Cf51%2Cf52%2Cf191%2Cf192%2Cf262%2Cf294%2Cf181%2Cf295%2Cf269%2Cf270%2Cf256%2Cf257%2Cf285%2Cf286%2Cf748%2Cf747&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&dect=1&_=1767979202654`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| invt | string (numeric) | 是 | 投资类型（2=股票） | `2` |
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `1` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202653` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f58,f734,f107,f57,f43,f59,f169,f301,f60,f170,f152,` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| dect | string (numeric) | 是 | 未知参数 | `1` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202654` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f58 | 未知字段 | 字段 f58（具体含义需查看API文档） |
| f734 | 未知字段 | 字段 f734（具体含义需查看API文档） |
| f107 | 未知字段 | 字段 f107（具体含义需查看API文档） |
| f57 | 上市日期 | 上市日期 |
| f43 | 未知字段 | 字段 f43（具体含义需查看API文档） |
| f59 | 未知字段 | 字段 f59（具体含义需查看API文档） |
| f169 | 未知字段 | 字段 f169（具体含义需查看API文档） |
| f301 | 未知字段 | 字段 f301（具体含义需查看API文档） |
| f60 | 未知字段 | 字段 f60（具体含义需查看API文档） |
| f170 | 未知字段 | 字段 f170（具体含义需查看API文档） |
| f152 | 未知字段 | 字段 f152（具体含义需查看API文档） |
| f177 | 未知字段 | 字段 f177（具体含义需查看API文档） |
| f111 | 未知字段 | 字段 f111（具体含义需查看API文档） |
| f46 | 营业利润 | 营业利润 |
| f44 | 未知字段 | 字段 f44（具体含义需查看API文档） |
| f45 | 营业收入 | 营业收入 |
| f47 | 未知字段 | 字段 f47（具体含义需查看API文档） |
| f260 | 未知字段 | 字段 f260（具体含义需查看API文档） |
| f48 | 每股收益 | 每股收益 |
| f261 | 未知字段 | 字段 f261（具体含义需查看API文档） |
| f279 | 未知字段 | 字段 f279（具体含义需查看API文档） |
| f277 | 未知字段 | 字段 f277（具体含义需查看API文档） |
| f278 | 未知字段 | 字段 f278（具体含义需查看API文档） |
| f288 | 未知字段 | 字段 f288（具体含义需查看API文档） |
| f19 | 未知字段 | 字段 f19（具体含义需查看API文档） |
| f17 | 今开 | 今开 |
| f531 | 未知字段 | 字段 f531（具体含义需查看API文档） |
| f15 | 最高 | 最高 |
| f13 | 未知字段 | 字段 f13（具体含义需查看API文档） |
| f11 | 未知字段 | 字段 f11（具体含义需查看API文档） |
| f20 | 总市值 | 总市值 |
| f18 | 昨收 | 昨收 |
| f16 | 最低 | 最低 |
| f14 | 名称 | 名称 |
| f12 | 代码 | 代码 |
| f39 | 总资产 | 总资产 |
| f37 | ROE | ROE |
| f35 | 未知字段 | 字段 f35（具体含义需查看API文档） |
| f33 | 未知字段 | 字段 f33（具体含义需查看API文档） |
| f31 | 未知字段 | 字段 f31（具体含义需查看API文档） |
| f40 | 净资产 | 净资产 |
| f38 | ROA | ROA |
| f36 | 未知字段 | 字段 f36（具体含义需查看API文档） |
| f34 | 未知字段 | 字段 f34（具体含义需查看API文档） |
| f32 | 未知字段 | 字段 f32（具体含义需查看API文档） |
| f211 | 未知字段 | 字段 f211（具体含义需查看API文档） |
| f212 | 未知字段 | 字段 f212（具体含义需查看API文档） |
| f213 | 未知字段 | 字段 f213（具体含义需查看API文档） |
| f214 | 未知字段 | 字段 f214（具体含义需查看API文档） |
| f215 | 未知字段 | 字段 f215（具体含义需查看API文档） |
| f210 | 未知字段 | 字段 f210（具体含义需查看API文档） |
| f209 | 未知字段 | 字段 f209（具体含义需查看API文档） |
| f208 | 未知字段 | 字段 f208（具体含义需查看API文档） |
| f207 | 未知字段 | 字段 f207（具体含义需查看API文档） |
| f206 | 未知字段 | 字段 f206（具体含义需查看API文档） |
| f161 | 未知字段 | 字段 f161（具体含义需查看API文档） |
| f49 | 每股净资产 | 每股净资产 |
| f171 | 未知字段 | 字段 f171（具体含义需查看API文档） |
| f50 | 未知字段 | 字段 f50（具体含义需查看API文档） |
| f86 | 未知字段 | 字段 f86（具体含义需查看API文档） |
| f84 | 未知字段 | 字段 f84（具体含义需查看API文档） |
| f85 | 未知字段 | 字段 f85（具体含义需查看API文档） |
| f168 | 未知字段 | 字段 f168（具体含义需查看API文档） |
| f108 | 未知字段 | 字段 f108（具体含义需查看API文档） |
| f116 | 未知字段 | 字段 f116（具体含义需查看API文档） |
| f167 | 未知字段 | 字段 f167（具体含义需查看API文档） |
| f164 | 未知字段 | 字段 f164（具体含义需查看API文档） |
| f162 | 未知字段 | 字段 f162（具体含义需查看API文档） |
| f163 | 未知字段 | 字段 f163（具体含义需查看API文档） |
| f92 | 未知字段 | 字段 f92（具体含义需查看API文档） |
| f71 | 未知字段 | 字段 f71（具体含义需查看API文档） |
| f117 | 未知字段 | 字段 f117（具体含义需查看API文档） |
| f292 | 未知字段 | 字段 f292（具体含义需查看API文档） |
| f51 | 未知字段 | 字段 f51（具体含义需查看API文档） |
| f52 | 未知字段 | 字段 f52（具体含义需查看API文档） |
| f191 | 未知字段 | 字段 f191（具体含义需查看API文档） |
| f192 | 未知字段 | 字段 f192（具体含义需查看API文档） |
| f262 | 未知字段 | 字段 f262（具体含义需查看API文档） |
| f294 | 未知字段 | 字段 f294（具体含义需查看API文档） |
| f181 | 未知字段 | 字段 f181（具体含义需查看API文档） |
| f295 | 未知字段 | 字段 f295（具体含义需查看API文档） |
| f269 | 未知字段 | 字段 f269（具体含义需查看API文档） |
| f270 | 未知字段 | 字段 f270（具体含义需查看API文档） |
| f256 | 未知字段 | 字段 f256（具体含义需查看API文档） |
| f257 | 未知字段 | 字段 f257（具体含义需查看API文档） |
| f285 | 未知字段 | 字段 f285（具体含义需查看API文档） |
| f286 | 未知字段 | 字段 f286（具体含义需查看API文档） |
| f748 | 未知字段 | 字段 f748（具体含义需查看API文档） |
| f747 | 未知字段 | 字段 f747（具体含义需查看API文档） |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/stock/get?invt=2&fltt=1&cb=jQuery35102003712499728182_1767979202653&fields=f58%2Cf734%2Cf107%2Cf57%2Cf43%2Cf59%2Cf169%2Cf301%2Cf60%2Cf170%2Cf152%2Cf177%2Cf111%2Cf46%2Cf44%2Cf45%2Cf47%2Cf260%2Cf48%2Cf261%2Cf279%2Cf277%2Cf278%2Cf288%2Cf19%2Cf17%2Cf531%2Cf15%2Cf13%2Cf11%2Cf20%2Cf18%2Cf16%2Cf14%2Cf12%2Cf39%2Cf37%2Cf35%2Cf33%2Cf31%2Cf40%2Cf38%2Cf36%2Cf34%2Cf32%2Cf211%2Cf212%2Cf213%2Cf214%2Cf215%2Cf210%2Cf209%2Cf208%2Cf207%2Cf206%2Cf161%2Cf49%2Cf171%2Cf50%2Cf86%2Cf84%2Cf85%2Cf168%2Cf108%2Cf116%2Cf167%2Cf164%2Cf162%2Cf163%2Cf92%2Cf71%2Cf117%2Cf292%2Cf51%2Cf52%2Cf191%2Cf192%2Cf262%2Cf294%2Cf181%2Cf295%2Cf269%2Cf270%2Cf256%2Cf257%2Cf285%2Cf286%2Cf748%2Cf747&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&dect=1&_=1767979202654

参数:
  invt = 2
  fltt = 1
  cb = jQuery35102003712499728182_1767979202653
  fields = f58,f734,f107,f57,f43,f59,f169,f301,f60,f170,f152,f177,f111,f46,f44,f45,f47,f260,f48,f261,f279,f277,f278,f288,f19,f17,f531,f15,f13,f11,f20,f18,f16,f14,f12,f39,f37,f35,f33,f31,f40,f38,f36,f34,f32,f211,f212,f213,f214,f215,f210,f209,f208,f207,f206,f161,f49,f171,f50,f86,f84,f85,f168,f108,f116,f167,f164,f162,f163,f92,f71,f117,f292,f51,f52,f191,f192,f262,f294,f181,f295,f269,f270,f256,f257,f285,f286,f748,f747
  secid = 0.002905
  ut = fa5fd1943c7b386f172d6893dbfba10b
  wbp2u = |0|0|0|web
  dect = 1
  _ = 1767979202654
```

---

### 2. 实时行情 - get

**描述**: 东方财富 实时行情 接口，可自定义字段

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/stock/get?invt=2&fltt=1&cb=jQuery35102003712499728182_1767979202673&fields=f138%2Cf139%2Cf141%2Cf142%2Cf144%2Cf145%2Cf147%2Cf148%2Cf137%2Cf193%2Cf152%2Cf140%2Cf194%2Cf143%2Cf195%2Cf146%2Cf196%2Cf149%2Cf197&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&dect=1&_=1767979202674`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| invt | string (numeric) | 是 | 投资类型（2=股票） | `2` |
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `1` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202673` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f138,f139,f141,f142,f144,f145,f147,f148,f137,f193,` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| dect | string (numeric) | 是 | 未知参数 | `1` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202674` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f138 | 未知字段 | 字段 f138（具体含义需查看API文档） |
| f139 | 未知字段 | 字段 f139（具体含义需查看API文档） |
| f141 | 未知字段 | 字段 f141（具体含义需查看API文档） |
| f142 | 未知字段 | 字段 f142（具体含义需查看API文档） |
| f144 | 未知字段 | 字段 f144（具体含义需查看API文档） |
| f145 | 未知字段 | 字段 f145（具体含义需查看API文档） |
| f147 | 未知字段 | 字段 f147（具体含义需查看API文档） |
| f148 | 未知字段 | 字段 f148（具体含义需查看API文档） |
| f137 | 未知字段 | 字段 f137（具体含义需查看API文档） |
| f193 | 未知字段 | 字段 f193（具体含义需查看API文档） |
| f152 | 未知字段 | 字段 f152（具体含义需查看API文档） |
| f140 | 未知字段 | 字段 f140（具体含义需查看API文档） |
| f194 | 未知字段 | 字段 f194（具体含义需查看API文档） |
| f143 | 未知字段 | 字段 f143（具体含义需查看API文档） |
| f195 | 未知字段 | 字段 f195（具体含义需查看API文档） |
| f146 | 未知字段 | 字段 f146（具体含义需查看API文档） |
| f196 | 未知字段 | 字段 f196（具体含义需查看API文档） |
| f149 | 未知字段 | 字段 f149（具体含义需查看API文档） |
| f197 | 未知字段 | 字段 f197（具体含义需查看API文档） |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/stock/get?invt=2&fltt=1&cb=jQuery35102003712499728182_1767979202673&fields=f138%2Cf139%2Cf141%2Cf142%2Cf144%2Cf145%2Cf147%2Cf148%2Cf137%2Cf193%2Cf152%2Cf140%2Cf194%2Cf143%2Cf195%2Cf146%2Cf196%2Cf149%2Cf197&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&dect=1&_=1767979202674

参数:
  invt = 2
  fltt = 1
  cb = jQuery35102003712499728182_1767979202673
  fields = f138,f139,f141,f142,f144,f145,f147,f148,f137,f193,f152,f140,f194,f143,f195,f146,f196,f149,f197
  secid = 0.002905
  ut = fa5fd1943c7b386f172d6893dbfba10b
  wbp2u = |0|0|0|web
  dect = 1
  _ = 1767979202674
```

---

### 3. 实时行情 - get

**描述**: 东方财富 实时行情 接口，可自定义字段

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/stock/get?invt=2&fltt=1&cb=jQuery35102003712499728182_1767979202679&fields=f262%2Cf263%2Cf286%2Cf285%2Cf257%2Cf256%2Cf270%2Cf269%2Cf748%2Cf747&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&dect=1&_=1767979202680`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| invt | string (numeric) | 是 | 投资类型（2=股票） | `2` |
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `1` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202679` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f262,f263,f286,f285,f257,f256,f270,f269,f748,f747` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| dect | string (numeric) | 是 | 未知参数 | `1` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202680` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f262 | 未知字段 | 字段 f262（具体含义需查看API文档） |
| f263 | 未知字段 | 字段 f263（具体含义需查看API文档） |
| f286 | 未知字段 | 字段 f286（具体含义需查看API文档） |
| f285 | 未知字段 | 字段 f285（具体含义需查看API文档） |
| f257 | 未知字段 | 字段 f257（具体含义需查看API文档） |
| f256 | 未知字段 | 字段 f256（具体含义需查看API文档） |
| f270 | 未知字段 | 字段 f270（具体含义需查看API文档） |
| f269 | 未知字段 | 字段 f269（具体含义需查看API文档） |
| f748 | 未知字段 | 字段 f748（具体含义需查看API文档） |
| f747 | 未知字段 | 字段 f747（具体含义需查看API文档） |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/stock/get?invt=2&fltt=1&cb=jQuery35102003712499728182_1767979202679&fields=f262%2Cf263%2Cf286%2Cf285%2Cf257%2Cf256%2Cf270%2Cf269%2Cf748%2Cf747&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&dect=1&_=1767979202680

参数:
  invt = 2
  fltt = 1
  cb = jQuery35102003712499728182_1767979202679
  fields = f262,f263,f286,f285,f257,f256,f270,f269,f748,f747
  secid = 0.002905
  ut = fa5fd1943c7b386f172d6893dbfba10b
  wbp2u = |0|0|0|web
  dect = 1
  _ = 1767979202680
```

---

### 4. 实时行情 - get

**描述**: 东方财富 实时行情 接口，可自定义字段

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/stock/get?invt=2&fltt=1&cb=jQuery35102003712499728182_1767979202681&fields=f57%2Cf107%2Cf162%2Cf152%2Cf167%2Cf92%2Cf59%2Cf183%2Cf184%2Cf105%2Cf185%2Cf186%2Cf187%2Cf173%2Cf188%2Cf84%2Cf116%2Cf85%2Cf117%2Cf190%2Cf189%2Cf62%2Cf55&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&dect=1&_=1767979202682`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| invt | string (numeric) | 是 | 投资类型（2=股票） | `2` |
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `1` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202681` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f57,f107,f162,f152,f167,f92,f59,f183,f184,f105,f18` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| dect | string (numeric) | 是 | 未知参数 | `1` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202682` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f57 | 上市日期 | 上市日期 |
| f107 | 未知字段 | 字段 f107（具体含义需查看API文档） |
| f162 | 未知字段 | 字段 f162（具体含义需查看API文档） |
| f152 | 未知字段 | 字段 f152（具体含义需查看API文档） |
| f167 | 未知字段 | 字段 f167（具体含义需查看API文档） |
| f92 | 未知字段 | 字段 f92（具体含义需查看API文档） |
| f59 | 未知字段 | 字段 f59（具体含义需查看API文档） |
| f183 | 未知字段 | 字段 f183（具体含义需查看API文档） |
| f184 | 未知字段 | 字段 f184（具体含义需查看API文档） |
| f105 | 未知字段 | 字段 f105（具体含义需查看API文档） |
| f185 | 未知字段 | 字段 f185（具体含义需查看API文档） |
| f186 | 未知字段 | 字段 f186（具体含义需查看API文档） |
| f187 | 未知字段 | 字段 f187（具体含义需查看API文档） |
| f173 | 未知字段 | 字段 f173（具体含义需查看API文档） |
| f188 | 未知字段 | 字段 f188（具体含义需查看API文档） |
| f84 | 未知字段 | 字段 f84（具体含义需查看API文档） |
| f116 | 未知字段 | 字段 f116（具体含义需查看API文档） |
| f85 | 未知字段 | 字段 f85（具体含义需查看API文档） |
| f117 | 未知字段 | 字段 f117（具体含义需查看API文档） |
| f190 | 未知字段 | 字段 f190（具体含义需查看API文档） |
| f189 | 未知字段 | 字段 f189（具体含义需查看API文档） |
| f62 | 未知字段 | 字段 f62（具体含义需查看API文档） |
| f55 | 未知字段 | 字段 f55（具体含义需查看API文档） |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/stock/get?invt=2&fltt=1&cb=jQuery35102003712499728182_1767979202681&fields=f57%2Cf107%2Cf162%2Cf152%2Cf167%2Cf92%2Cf59%2Cf183%2Cf184%2Cf105%2Cf185%2Cf186%2Cf187%2Cf173%2Cf188%2Cf84%2Cf116%2Cf85%2Cf117%2Cf190%2Cf189%2Cf62%2Cf55&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&dect=1&_=1767979202682

参数:
  invt = 2
  fltt = 1
  cb = jQuery35102003712499728182_1767979202681
  fields = f57,f107,f162,f152,f167,f92,f59,f183,f184,f105,f185,f186,f187,f173,f188,f84,f116,f85,f117,f190,f189,f62,f55
  secid = 0.002905
  ut = fa5fd1943c7b386f172d6893dbfba10b
  wbp2u = |0|0|0|web
  dect = 1
  _ = 1767979202682
```

---

### 5. 实时行情 - get

**描述**: 东方财富 实时行情 接口，可自定义字段

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/stock/get?ut=fa5fd1943c7b386f172d6893dbfba10b&invt=2&fltt=2&fields=f138,f139,f141,f142,f144,f145,f147,f148&secid=0.002905&cb=jQuery35102003712499728182_1767979202704&_=1767979202705`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| invt | string (numeric) | 是 | 投资类型（2=股票） | `2` |
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `2` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f138,f139,f141,f142,f144,f145,f147,f148` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202704` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202705` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f138 | 未知字段 | 字段 f138（具体含义需查看API文档） |
| f139 | 未知字段 | 字段 f139（具体含义需查看API文档） |
| f141 | 未知字段 | 字段 f141（具体含义需查看API文档） |
| f142 | 未知字段 | 字段 f142（具体含义需查看API文档） |
| f144 | 未知字段 | 字段 f144（具体含义需查看API文档） |
| f145 | 未知字段 | 字段 f145（具体含义需查看API文档） |
| f147 | 未知字段 | 字段 f147（具体含义需查看API文档） |
| f148 | 未知字段 | 字段 f148（具体含义需查看API文档） |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/stock/get?ut=fa5fd1943c7b386f172d6893dbfba10b&invt=2&fltt=2&fields=f138,f139,f141,f142,f144,f145,f147,f148&secid=0.002905&cb=jQuery35102003712499728182_1767979202704&_=1767979202705

参数:
  ut = fa5fd1943c7b386f172d6893dbfba10b
  invt = 2
  fltt = 2
  fields = f138,f139,f141,f142,f144,f145,f147,f148
  secid = 0.002905
  cb = jQuery35102003712499728182_1767979202704
  _ = 1767979202705
```

---

### 6. 实时行情 - get

**描述**: 东方财富 实时行情 接口

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/stock/get?cb=quotedelaytip0`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| cb | string | 是 | 未知参数 | `quotedelaytip0` |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/stock/get?cb=quotedelaytip0

参数:
  cb = quotedelaytip0
```

---

### 7. 实时行情 - get

**描述**: 东方财富 实时行情 接口

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/stock/get?cb=jQuery35102003712499728182_1767979202708&ut=bd1d9ddb04089700cf9c27f6f7426281&_=1767979202711`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202708` |
| ut | string | 是 | 用户令牌（固定值） | `bd1d9ddb04089700cf9c27f6f7426281` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202711` |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/stock/get?cb=jQuery35102003712499728182_1767979202708&ut=bd1d9ddb04089700cf9c27f6f7426281&_=1767979202711

参数:
  cb = jQuery35102003712499728182_1767979202708
  ut = bd1d9ddb04089700cf9c27f6f7426281
  _ = 1767979202711
```

---

## 数据接口

### 1. 数据接口 - get

**描述**: 东方财富 数据接口 接口

**请求方法**: `GET`

**接口路径**: `/api/data/v1/get`

**完整URL**: `https://datacenter-web.eastmoney.com/api/data/v1/get?callback=jQuery35102003712499728182_1767979202657&reportName=RPT_IPO_ABSTOCK&columns=SECURITY_CODE%2CCHANGE_DATE%2CCHANGE_AFTER_FN%2CCHANGE_AFTER_AB%2CTRADE_MARKET_TYPE%2CRANK%2CSECUCODE&quoteColumns=&filter=(SECUCODE%3D%22002905.SZ%22)&pageNumber=1&pageSize=100&sortTypes=1&sortColumns=CHANGE_DATE&source=QuoteWeb&client=WEB&_=1767979202658`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| callback | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202657` |
| reportName | string | 是 | 未知参数 | `RPT_IPO_ABSTOCK` |
| columns | string (comma-separated) | 是 | 未知参数 | `SECURITY_CODE,CHANGE_DATE,CHANGE_AFTER_FN,CHANGE_A` |
| quoteColumns | string | 是 | 未知参数 | `` |
| filter | string | 是 | 未知参数 | `(SECUCODE="002905.SZ")` |
| pageNumber | string (numeric) | 是 | 未知参数 | `1` |
| pageSize | string (numeric) | 是 | 未知参数 | `100` |
| sortTypes | string (numeric) | 是 | 未知参数 | `1` |
| sortColumns | string | 是 | 未知参数 | `CHANGE_DATE` |
| source | string | 是 | 未知参数 | `QuoteWeb` |
| client | string | 是 | 未知参数 | `WEB` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202658` |

#### 请求示例

```http
GET https://datacenter-web.eastmoney.com/api/data/v1/get?callback=jQuery35102003712499728182_1767979202657&reportName=RPT_IPO_ABSTOCK&columns=SECURITY_CODE%2CCHANGE_DATE%2CCHANGE_AFTER_FN%2CCHANGE_AFTER_AB%2CTRADE_MARKET_TYPE%2CRANK%2CSECUCODE&quoteColumns=&filter=(SECUCODE%3D%22002905.SZ%22)&pageNumber=1&pageSize=100&sortTypes=1&sortColumns=CHANGE_DATE&source=QuoteWeb&client=WEB&_=1767979202658

参数:
  callback = jQuery35102003712499728182_1767979202657
  reportName = RPT_IPO_ABSTOCK
  columns = SECURITY_CODE,CHANGE_DATE,CHANGE_AFTER_FN,CHANGE_AFTER_AB,TRADE_MARKET_TYPE,RANK,SECUCODE
  quoteColumns = 
  filter = (SECUCODE="002905.SZ")
  pageNumber = 1
  pageSize = 100
  sortTypes = 1
  sortColumns = CHANGE_DATE
  source = QuoteWeb
  client = WEB
  _ = 1767979202658
```

---

### 2. 数据接口 - get

**描述**: 东方财富 数据接口 接口

**请求方法**: `GET`

**接口路径**: `/api/data/v1/get`

**完整URL**: `https://datacenter-web.eastmoney.com/api/data/v1/get?callback=jQuery35102003712499728182_1767979202659&reportName=RPT_STOCKCALENDAR&columns=SECUCODE%2CSECURITY_CODE%2CSECURITY_INNER_CODE%2CORG_CODE%2CNOTICE_DATE%2CINFO_CODE%2CEVENT_TYPE%2CEVENT_TYPE_CODE%2CLEVEL1_CONTENT%2CCHANGE_RATE%2CCLOSE_PRICE&quoteColumns=&filter=(SECURITY_CODE%3D%22002905%22)(EVENT_TYPE_CODE%20in%20(%22023%22%2C%22012%22%2C%22002%22%2C%22019%22%2C%22020%22%2C%22005%22%2C%22016%22%2C%22017%22%2C%22026%22%2C%22011%22%2C%22006%22%2C%22025%22%2C%22010%22%2C%22007%22%2C%22003%22%2C%22024%22%2C%22004%22%2C%22021%22%2C%22009%22%2C%22013%22%2C%22008%22%2C%22001%22%2C%22014%22%2C%22015%22%2C%22022%22%2C%22018%22))(NOTICE_DATE%3C%3D%272026-04-10%27)&pageNumber=&pageSize=4&sortTypes=-1&sortColumns=NOTICE_DATE%20&source=QuoteWeb&client=WEB&_=1767979202660`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| callback | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202659` |
| reportName | string | 是 | 未知参数 | `RPT_STOCKCALENDAR` |
| columns | string (comma-separated) | 是 | 未知参数 | `SECUCODE,SECURITY_CODE,SECURITY_INNER_CODE,ORG_COD` |
| quoteColumns | string | 是 | 未知参数 | `` |
| filter | string (comma-separated) | 是 | 未知参数 | `(SECURITY_CODE="002905")(EVENT_TYPE_CODE in ("023"` |
| pageNumber | string | 是 | 未知参数 | `` |
| pageSize | string (numeric) | 是 | 未知参数 | `4` |
| sortTypes | string | 是 | 未知参数 | `-1` |
| sortColumns | string | 是 | 未知参数 | `NOTICE_DATE ` |
| source | string | 是 | 未知参数 | `QuoteWeb` |
| client | string | 是 | 未知参数 | `WEB` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202660` |

#### 请求示例

```http
GET https://datacenter-web.eastmoney.com/api/data/v1/get?callback=jQuery35102003712499728182_1767979202659&reportName=RPT_STOCKCALENDAR&columns=SECUCODE%2CSECURITY_CODE%2CSECURITY_INNER_CODE%2CORG_CODE%2CNOTICE_DATE%2CINFO_CODE%2CEVENT_TYPE%2CEVENT_TYPE_CODE%2CLEVEL1_CONTENT%2CCHANGE_RATE%2CCLOSE_PRICE&quoteColumns=&filter=(SECURITY_CODE%3D%22002905%22)(EVENT_TYPE_CODE%20in%20(%22023%22%2C%22012%22%2C%22002%22%2C%22019%22%2C%22020%22%2C%22005%22%2C%22016%22%2C%22017%22%2C%22026%22%2C%22011%22%2C%22006%22%2C%22025%22%2C%22010%22%2C%22007%22%2C%22003%22%2C%22024%22%2C%22004%22%2C%22021%22%2C%22009%22%2C%22013%22%2C%22008%22%2C%22001%22%2C%22014%22%2C%22015%22%2C%22022%22%2C%22018%22))(NOTICE_DATE%3C%3D%272026-04-10%27)&pageNumber=&pageSize=4&sortTypes=-1&sortColumns=NOTICE_DATE%20&source=QuoteWeb&client=WEB&_=1767979202660

参数:
  callback = jQuery35102003712499728182_1767979202659
  reportName = RPT_STOCKCALENDAR
  columns = SECUCODE,SECURITY_CODE,SECURITY_INNER_CODE,ORG_CODE,NOTICE_DATE,INFO_CODE,EVENT_TYPE,EVENT_TYPE_CODE,LEVEL1_CONTENT,CHANGE_RATE,CLOSE_PRICE
  quoteColumns = 
  filter = (SECURITY_CODE="002905")(EVENT_TYPE_CODE in ("023","012","002","019","020","005","016","017","026","011","006","025","010","007","003","024","004","021","009","013","008","001","014","015","022","018"))(NOTICE_DATE<='2026-04-10')
  pageNumber = 
  pageSize = 4
  sortTypes = -1
  sortColumns = NOTICE_DATE 
  source = QuoteWeb
  client = WEB
  _ = 1767979202660
```

---

### 3. 数据接口 - get

**描述**: 东方财富 数据接口 接口

**请求方法**: `GET`

**接口路径**: `/api/data/v1/get`

**完整URL**: `https://datacenter-web.eastmoney.com/api/data/v1/get?callback=jQuery35102003712499728182_1767979202661&reportName=RPT_F10_EH_HOLDERNUM&columns=SECUCODE%2CSECURITY_CODE%2CEND_DATE%2CHOLDER_TOTAL_NUM%2CTOTAL_NUM_RATIO&filter=(SECUCODE%3D%22002905.SZ%22)&pageNumber=1&pageSize=2&sortTypes=-1&sortColumns=END_DATE&source=QuoteWeb&client=WEB&_=1767979202662`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| callback | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202661` |
| reportName | string | 是 | 未知参数 | `RPT_F10_EH_HOLDERNUM` |
| columns | string (comma-separated) | 是 | 未知参数 | `SECUCODE,SECURITY_CODE,END_DATE,HOLDER_TOTAL_NUM,T` |
| filter | string | 是 | 未知参数 | `(SECUCODE="002905.SZ")` |
| pageNumber | string (numeric) | 是 | 未知参数 | `1` |
| pageSize | string (numeric) | 是 | 未知参数 | `2` |
| sortTypes | string | 是 | 未知参数 | `-1` |
| sortColumns | string | 是 | 未知参数 | `END_DATE` |
| source | string | 是 | 未知参数 | `QuoteWeb` |
| client | string | 是 | 未知参数 | `WEB` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202662` |

#### 请求示例

```http
GET https://datacenter-web.eastmoney.com/api/data/v1/get?callback=jQuery35102003712499728182_1767979202661&reportName=RPT_F10_EH_HOLDERNUM&columns=SECUCODE%2CSECURITY_CODE%2CEND_DATE%2CHOLDER_TOTAL_NUM%2CTOTAL_NUM_RATIO&filter=(SECUCODE%3D%22002905.SZ%22)&pageNumber=1&pageSize=2&sortTypes=-1&sortColumns=END_DATE&source=QuoteWeb&client=WEB&_=1767979202662

参数:
  callback = jQuery35102003712499728182_1767979202661
  reportName = RPT_F10_EH_HOLDERNUM
  columns = SECUCODE,SECURITY_CODE,END_DATE,HOLDER_TOTAL_NUM,TOTAL_NUM_RATIO
  filter = (SECUCODE="002905.SZ")
  pageNumber = 1
  pageSize = 2
  sortTypes = -1
  sortColumns = END_DATE
  source = QuoteWeb
  client = WEB
  _ = 1767979202662
```

---

### 4. 数据接口 - get

**描述**: 东方财富 数据接口 接口

**请求方法**: `GET`

**接口路径**: `/api/data/v1/get`

**完整URL**: `https://datacenter-web.eastmoney.com/api/data/v1/get?callback=jQuery35102003712499728182_1767979202663&reportName=RPT_F10_HOLDERORGNUM&columns=SECUCODE%2CEND_DATE%2CORG_CODE%2CHOLDER_PUBLIC_NUM%2CHOLDER_PUBLIC_NUMMM%2CHOLDER_PRIVATE_NUM%2CHOLDER_PRIVATE_NUMMM%2CHOLDER_SOCIAL_NUM%2CHOLDER_SOCIAL_NUMMM%2CHOLDER_QFII_NUM%2CHOLDER_QFII_NUMMM&filter=(SECUCODE%3D%22002905.SZ%22)&pageNumber=1&pageSize=2&sortTypes=-1&sortColumns=END_DATE&source=QuoteWeb&client=WEB&_=1767979202664`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| callback | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202663` |
| reportName | string | 是 | 未知参数 | `RPT_F10_HOLDERORGNUM` |
| columns | string (comma-separated) | 是 | 未知参数 | `SECUCODE,END_DATE,ORG_CODE,HOLDER_PUBLIC_NUM,HOLDE` |
| filter | string | 是 | 未知参数 | `(SECUCODE="002905.SZ")` |
| pageNumber | string (numeric) | 是 | 未知参数 | `1` |
| pageSize | string (numeric) | 是 | 未知参数 | `2` |
| sortTypes | string | 是 | 未知参数 | `-1` |
| sortColumns | string | 是 | 未知参数 | `END_DATE` |
| source | string | 是 | 未知参数 | `QuoteWeb` |
| client | string | 是 | 未知参数 | `WEB` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202664` |

#### 请求示例

```http
GET https://datacenter-web.eastmoney.com/api/data/v1/get?callback=jQuery35102003712499728182_1767979202663&reportName=RPT_F10_HOLDERORGNUM&columns=SECUCODE%2CEND_DATE%2CORG_CODE%2CHOLDER_PUBLIC_NUM%2CHOLDER_PUBLIC_NUMMM%2CHOLDER_PRIVATE_NUM%2CHOLDER_PRIVATE_NUMMM%2CHOLDER_SOCIAL_NUM%2CHOLDER_SOCIAL_NUMMM%2CHOLDER_QFII_NUM%2CHOLDER_QFII_NUMMM&filter=(SECUCODE%3D%22002905.SZ%22)&pageNumber=1&pageSize=2&sortTypes=-1&sortColumns=END_DATE&source=QuoteWeb&client=WEB&_=1767979202664

参数:
  callback = jQuery35102003712499728182_1767979202663
  reportName = RPT_F10_HOLDERORGNUM
  columns = SECUCODE,END_DATE,ORG_CODE,HOLDER_PUBLIC_NUM,HOLDER_PUBLIC_NUMMM,HOLDER_PRIVATE_NUM,HOLDER_PRIVATE_NUMMM,HOLDER_SOCIAL_NUM,HOLDER_SOCIAL_NUMMM,HOLDER_QFII_NUM,HOLDER_QFII_NUMMM
  filter = (SECUCODE="002905.SZ")
  pageNumber = 1
  pageSize = 2
  sortTypes = -1
  sortColumns = END_DATE
  source = QuoteWeb
  client = WEB
  _ = 1767979202664
```

---

### 5. 数据接口 - get

**描述**: 东方财富 数据接口 接口

**请求方法**: `GET`

**接口路径**: `/api/data/v1/get`

**完整URL**: `https://datacenter-web.eastmoney.com/api/data/v1/get?callback=jQuery35102003712499728182_1767979202684&reportName=RPT_STOCKCALENDAR&columns=SECUCODE%2CSECURITY_CODE%2CSECURITY_INNER_CODE%2CORG_CODE%2CNOTICE_DATE%2CINFO_CODE%2CEVENT_TYPE%2CEVENT_TYPE_CODE%2CLEVEL1_CONTENT%2CCHANGE_RATE%2CCLOSE_PRICE&quoteColumns=&filter=(SECURITY_CODE%3D%22002905%22)(EVENT_TYPE_CODE%20in%20(%22023%22%2C%22012%22%2C%22002%22%2C%22019%22%2C%22020%22%2C%22005%22%2C%22016%22%2C%22017%22%2C%22026%22%2C%22011%22%2C%22006%22%2C%22025%22%2C%22010%22%2C%22007%22%2C%22003%22%2C%22024%22%2C%22004%22%2C%22021%22%2C%22009%22%2C%22013%22%2C%22008%22%2C%22001%22%2C%22014%22%2C%22015%22%2C%22022%22%2C%22018%22))(NOTICE_DATE%3C%3D%272026-04-10%27)&pageNumber=&pageSize=10&sortTypes=-1&sortColumns=NOTICE_DATE%20&source=QuoteWeb&client=WEB&_=1767979202685`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| callback | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202684` |
| reportName | string | 是 | 未知参数 | `RPT_STOCKCALENDAR` |
| columns | string (comma-separated) | 是 | 未知参数 | `SECUCODE,SECURITY_CODE,SECURITY_INNER_CODE,ORG_COD` |
| quoteColumns | string | 是 | 未知参数 | `` |
| filter | string (comma-separated) | 是 | 未知参数 | `(SECURITY_CODE="002905")(EVENT_TYPE_CODE in ("023"` |
| pageNumber | string | 是 | 未知参数 | `` |
| pageSize | string (numeric) | 是 | 未知参数 | `10` |
| sortTypes | string | 是 | 未知参数 | `-1` |
| sortColumns | string | 是 | 未知参数 | `NOTICE_DATE ` |
| source | string | 是 | 未知参数 | `QuoteWeb` |
| client | string | 是 | 未知参数 | `WEB` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202685` |

#### 请求示例

```http
GET https://datacenter-web.eastmoney.com/api/data/v1/get?callback=jQuery35102003712499728182_1767979202684&reportName=RPT_STOCKCALENDAR&columns=SECUCODE%2CSECURITY_CODE%2CSECURITY_INNER_CODE%2CORG_CODE%2CNOTICE_DATE%2CINFO_CODE%2CEVENT_TYPE%2CEVENT_TYPE_CODE%2CLEVEL1_CONTENT%2CCHANGE_RATE%2CCLOSE_PRICE&quoteColumns=&filter=(SECURITY_CODE%3D%22002905%22)(EVENT_TYPE_CODE%20in%20(%22023%22%2C%22012%22%2C%22002%22%2C%22019%22%2C%22020%22%2C%22005%22%2C%22016%22%2C%22017%22%2C%22026%22%2C%22011%22%2C%22006%22%2C%22025%22%2C%22010%22%2C%22007%22%2C%22003%22%2C%22024%22%2C%22004%22%2C%22021%22%2C%22009%22%2C%22013%22%2C%22008%22%2C%22001%22%2C%22014%22%2C%22015%22%2C%22022%22%2C%22018%22))(NOTICE_DATE%3C%3D%272026-04-10%27)&pageNumber=&pageSize=10&sortTypes=-1&sortColumns=NOTICE_DATE%20&source=QuoteWeb&client=WEB&_=1767979202685

参数:
  callback = jQuery35102003712499728182_1767979202684
  reportName = RPT_STOCKCALENDAR
  columns = SECUCODE,SECURITY_CODE,SECURITY_INNER_CODE,ORG_CODE,NOTICE_DATE,INFO_CODE,EVENT_TYPE,EVENT_TYPE_CODE,LEVEL1_CONTENT,CHANGE_RATE,CLOSE_PRICE
  quoteColumns = 
  filter = (SECURITY_CODE="002905")(EVENT_TYPE_CODE in ("023","012","002","019","020","005","016","017","026","011","006","025","010","007","003","024","004","021","009","013","008","001","014","015","022","018"))(NOTICE_DATE<='2026-04-10')
  pageNumber = 
  pageSize = 10
  sortTypes = -1
  sortColumns = NOTICE_DATE 
  source = QuoteWeb
  client = WEB
  _ = 1767979202685
```

---

### 6. 数据接口 - get

**描述**: 东方财富 数据接口 接口

**请求方法**: `GET`

**接口路径**: `/api/data/v1/get`

**完整URL**: `https://datacenter-web.eastmoney.com/api/data/v1/get?callback=jQuery1124011937823263921965_1767979203460&reportName=RPT_F10_FN_QUARTER&columns=SECURITY_CODE%2CREPORT_DATE%2CNET_PROFIT_Q&source=QuoteWeb&client=WEB&sortColumns=REPORT_DATE&filter=(SECUCODE%3D%22002905.SZ%22)&sortTypes=-1&pageSize=12&_=1767979203461`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| callback | string | 是 | 未知参数 | `jQuery1124011937823263921965_1767979203460` |
| reportName | string | 是 | 未知参数 | `RPT_F10_FN_QUARTER` |
| columns | string (comma-separated) | 是 | 未知参数 | `SECURITY_CODE,REPORT_DATE,NET_PROFIT_Q` |
| source | string | 是 | 未知参数 | `QuoteWeb` |
| client | string | 是 | 未知参数 | `WEB` |
| sortColumns | string | 是 | 未知参数 | `REPORT_DATE` |
| filter | string | 是 | 未知参数 | `(SECUCODE="002905.SZ")` |
| sortTypes | string | 是 | 未知参数 | `-1` |
| pageSize | string (numeric) | 是 | 未知参数 | `12` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979203461` |

#### 请求示例

```http
GET https://datacenter-web.eastmoney.com/api/data/v1/get?callback=jQuery1124011937823263921965_1767979203460&reportName=RPT_F10_FN_QUARTER&columns=SECURITY_CODE%2CREPORT_DATE%2CNET_PROFIT_Q&source=QuoteWeb&client=WEB&sortColumns=REPORT_DATE&filter=(SECUCODE%3D%22002905.SZ%22)&sortTypes=-1&pageSize=12&_=1767979203461

参数:
  callback = jQuery1124011937823263921965_1767979203460
  reportName = RPT_F10_FN_QUARTER
  columns = SECURITY_CODE,REPORT_DATE,NET_PROFIT_Q
  source = QuoteWeb
  client = WEB
  sortColumns = REPORT_DATE
  filter = (SECUCODE="002905.SZ")
  sortTypes = -1
  pageSize = 12
  _ = 1767979203461
```

---

## 未知接口

### 1. 未知接口 - get

**描述**: 东方财富 未知接口 接口

**请求方法**: `GET`

**接口路径**: `/api/qt/kamt/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/kamt/get?fields1=f1,f2,f3,f4&fields2=f51,f52,f53,f54,f56,f62,f63,f65,f66&cb=jQuery35102003712499728182_1767979202655&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202656`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| fields1 | string (comma-separated) | 是 | 字段组1 | `f1,f2,f3,f4` |
| fields2 | string (comma-separated) | 是 | 字段组2 | `f51,f52,f53,f54,f56,f62,f63,f65,f66` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202655` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202656` |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/kamt/get?fields1=f1,f2,f3,f4&fields2=f51,f52,f53,f54,f56,f62,f63,f65,f66&cb=jQuery35102003712499728182_1767979202655&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202656

参数:
  fields1 = f1,f2,f3,f4
  fields2 = f51,f52,f53,f54,f56,f62,f63,f65,f66
  cb = jQuery35102003712499728182_1767979202655
  ut = fa5fd1943c7b386f172d6893dbfba10b
  wbp2u = |0|0|0|web
  _ = 1767979202656
```

---

### 2. 未知接口 - get

**描述**: 东方财富 未知接口 接口，可自定义字段

**请求方法**: `GET`

**接口路径**: `/api/qt/slist/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/slist/get?fltt=1&invt=2&cb=jQuery35102003712499728182_1767979202665&fields=f12%2Cf13%2Cf14%2Cf3%2Cf152%2Cf4%2Cf1%2Cf2&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&pi=0&po=1&np=1&fid=f3&pz=6&spt=4&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202666`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `1` |
| invt | string (numeric) | 是 | 投资类型（2=股票） | `2` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202665` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f12,f13,f14,f3,f152,f4,f1,f2` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| pi | string (numeric) | 是 | 未知参数 | `0` |
| po | string (numeric) | 是 | 排序方向（1=降序，0=升序） | `1` |
| np | string (numeric) | 是 | 未知参数，通常为1 | `1` |
| fid | string | 是 | 排序字段：f3（涨跌幅） | `f3` |
| pz | string (numeric) | 是 | 每页大小 | `6` |
| spt | string (numeric) | 是 | 未知参数 | `4` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202666` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f12 | 代码 | 代码 |
| f13 | 未知字段 | 字段 f13（具体含义需查看API文档） |
| f14 | 名称 | 名称 |
| f3 | 涨跌幅 | 涨跌幅 |
| f152 | 未知字段 | 字段 f152（具体含义需查看API文档） |
| f4 | 涨跌额 | 涨跌额 |
| f1 | 未知字段 | 字段 f1（具体含义需查看API文档） |
| f2 | 最新价 | 最新价 |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/slist/get?fltt=1&invt=2&cb=jQuery35102003712499728182_1767979202665&fields=f12%2Cf13%2Cf14%2Cf3%2Cf152%2Cf4%2Cf1%2Cf2&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&pi=0&po=1&np=1&fid=f3&pz=6&spt=4&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202666

参数:
  fltt = 1
  invt = 2
  cb = jQuery35102003712499728182_1767979202665
  fields = f12,f13,f14,f3,f152,f4,f1,f2
  secid = 0.002905
  ut = fa5fd1943c7b386f172d6893dbfba10b
  pi = 0
  po = 1
  np = 1
  fid = f3
  pz = 6
  spt = 4
  wbp2u = |0|0|0|web
  _ = 1767979202666
```

---

### 3. 未知接口 - get

**描述**: 东方财富 未知接口 接口，可自定义字段

**请求方法**: `GET`

**接口路径**: `/api/qt/pkyd/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/pkyd/get?&cb=jQuery35102003712499728182_1767979202667&fields=f1%2Cf2%2Cf3%2Cf4%2Cf5%2Cf6%2Cf7&lmt=5&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202668`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202667` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f1,f2,f3,f4,f5,f6,f7` |
| lmt | string (numeric) | 是 | 未知参数 | `5` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202668` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f1 | 未知字段 | 字段 f1（具体含义需查看API文档） |
| f2 | 最新价 | 最新价 |
| f3 | 涨跌幅 | 涨跌幅 |
| f4 | 涨跌额 | 涨跌额 |
| f5 | 成交量 | 成交量 |
| f6 | 成交额 | 成交额 |
| f7 | 振幅 | 振幅 |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/pkyd/get?&cb=jQuery35102003712499728182_1767979202667&fields=f1%2Cf2%2Cf3%2Cf4%2Cf5%2Cf6%2Cf7&lmt=5&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202668

参数:
  cb = jQuery35102003712499728182_1767979202667
  fields = f1,f2,f3,f4,f5,f6,f7
  lmt = 5
  ut = fa5fd1943c7b386f172d6893dbfba10b
  wbp2u = |0|0|0|web
  _ = 1767979202668
```

---

### 4. 未知接口 - get

**描述**: 东方财富 未知接口 接口，可自定义字段

**请求方法**: `GET`

**接口路径**: `/api/qt/slist/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/slist/get?fltt=1&invt=2&cb=jQuery35102003712499728182_1767979202669&fields=f14%2Cf12%2Cf13%2Cf3%2Cf152%2Cf4%2Cf128%2Cf140%2Cf141&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&pi=0&po=1&np=1&pz=5&spt=3&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202670`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `1` |
| invt | string (numeric) | 是 | 投资类型（2=股票） | `2` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202669` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f14,f12,f13,f3,f152,f4,f128,f140,f141` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| pi | string (numeric) | 是 | 未知参数 | `0` |
| po | string (numeric) | 是 | 排序方向（1=降序，0=升序） | `1` |
| np | string (numeric) | 是 | 未知参数，通常为1 | `1` |
| pz | string (numeric) | 是 | 每页大小 | `5` |
| spt | string (numeric) | 是 | 未知参数 | `3` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202670` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f14 | 名称 | 名称 |
| f12 | 代码 | 代码 |
| f13 | 未知字段 | 字段 f13（具体含义需查看API文档） |
| f3 | 涨跌幅 | 涨跌幅 |
| f152 | 未知字段 | 字段 f152（具体含义需查看API文档） |
| f4 | 涨跌额 | 涨跌额 |
| f128 | 未知字段 | 字段 f128（具体含义需查看API文档） |
| f140 | 未知字段 | 字段 f140（具体含义需查看API文档） |
| f141 | 未知字段 | 字段 f141（具体含义需查看API文档） |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/slist/get?fltt=1&invt=2&cb=jQuery35102003712499728182_1767979202669&fields=f14%2Cf12%2Cf13%2Cf3%2Cf152%2Cf4%2Cf128%2Cf140%2Cf141&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&pi=0&po=1&np=1&pz=5&spt=3&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202670

参数:
  fltt = 1
  invt = 2
  cb = jQuery35102003712499728182_1767979202669
  fields = f14,f12,f13,f3,f152,f4,f128,f140,f141
  secid = 0.002905
  ut = fa5fd1943c7b386f172d6893dbfba10b
  pi = 0
  po = 1
  np = 1
  pz = 5
  spt = 3
  wbp2u = |0|0|0|web
  _ = 1767979202670
```

---

### 5. 未知接口 - get

**描述**: 东方财富 未知接口 接口，可自定义字段，支持分页

**请求方法**: `GET`

**接口路径**: `/api/qt/ulist/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/ulist/get?fltt=1&invt=2&cb=jQuery35102003712499728182_1767979202675&fields=f12%2Cf13%2Cf14%2Cf1%2Cf2%2Cf4%2Cf3%2Cf152%2Cf6%2Cf104%2Cf105%2Cf106&secids=1.000001%2C0.399001&ut=fa5fd1943c7b386f172d6893dbfba10b&pn=1&np=1&pz=20&dect=1&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202676`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `1` |
| invt | string (numeric) | 是 | 投资类型（2=股票） | `2` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202675` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f12,f13,f14,f1,f2,f4,f3,f152,f6,f104,f105,f106` |
| secids | string (comma-separated) | 是 | 证券ID（上海证券交易所），格式：1.股票代码 | `1.000001,0.399001` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| pn | string (numeric) | 是 | 页码（从1开始） | `1` |
| np | string (numeric) | 是 | 未知参数，通常为1 | `1` |
| pz | string (numeric) | 是 | 每页大小 | `20` |
| dect | string (numeric) | 是 | 未知参数 | `1` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202676` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f12 | 代码 | 代码 |
| f13 | 未知字段 | 字段 f13（具体含义需查看API文档） |
| f14 | 名称 | 名称 |
| f1 | 未知字段 | 字段 f1（具体含义需查看API文档） |
| f2 | 最新价 | 最新价 |
| f4 | 涨跌额 | 涨跌额 |
| f3 | 涨跌幅 | 涨跌幅 |
| f152 | 未知字段 | 字段 f152（具体含义需查看API文档） |
| f6 | 成交额 | 成交额 |
| f104 | 未知字段 | 字段 f104（具体含义需查看API文档） |
| f105 | 未知字段 | 字段 f105（具体含义需查看API文档） |
| f106 | 未知字段 | 字段 f106（具体含义需查看API文档） |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/ulist/get?fltt=1&invt=2&cb=jQuery35102003712499728182_1767979202675&fields=f12%2Cf13%2Cf14%2Cf1%2Cf2%2Cf4%2Cf3%2Cf152%2Cf6%2Cf104%2Cf105%2Cf106&secids=1.000001%2C0.399001&ut=fa5fd1943c7b386f172d6893dbfba10b&pn=1&np=1&pz=20&dect=1&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202676

参数:
  fltt = 1
  invt = 2
  cb = jQuery35102003712499728182_1767979202675
  fields = f12,f13,f14,f1,f2,f4,f3,f152,f6,f104,f105,f106
  secids = 1.000001,0.399001
  ut = fa5fd1943c7b386f172d6893dbfba10b
  pn = 1
  np = 1
  pz = 20
  dect = 1
  wbp2u = |0|0|0|web
  _ = 1767979202676
```

---

### 6. 未知接口 - getbubble

**描述**: 东方财富 未知接口 接口

**请求方法**: `GET`

**接口路径**: `/api/suggest/getbubble`

**完整URL**: `https://searchadapter.eastmoney.com/api/suggest/getbubble?cb=jQuery35102003712499728182_1767979202677&token=D43BF722C8E33BDC906FB84D85E326E8&_=1767979202678`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202677` |
| token | string | 是 | 未知参数 | `D43BF722C8E33BDC906FB84D85E326E8` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202678` |

#### 请求示例

```http
GET https://searchadapter.eastmoney.com/api/suggest/getbubble?cb=jQuery35102003712499728182_1767979202677&token=D43BF722C8E33BDC906FB84D85E326E8&_=1767979202678

参数:
  cb = jQuery35102003712499728182_1767979202677
  token = D43BF722C8E33BDC906FB84D85E326E8
  _ = 1767979202678
```

---

### 7. 未知接口 - get

**描述**: 东方财富 未知接口 接口，可自定义字段

**请求方法**: `GET`

**接口路径**: `/api/qt/pkyd/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/pkyd/get?&cb=jQuery35102003712499728182_1767979202686&fields=f1%2Cf2%2Cf3%2Cf4%2Cf5%2Cf6%2Cf7&secids=0.002905&lmt=40&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202687`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202686` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f1,f2,f3,f4,f5,f6,f7` |
| secids | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| lmt | string (numeric) | 是 | 未知参数 | `40` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202687` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f1 | 未知字段 | 字段 f1（具体含义需查看API文档） |
| f2 | 最新价 | 最新价 |
| f3 | 涨跌幅 | 涨跌幅 |
| f4 | 涨跌额 | 涨跌额 |
| f5 | 成交量 | 成交量 |
| f6 | 成交额 | 成交额 |
| f7 | 振幅 | 振幅 |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/pkyd/get?&cb=jQuery35102003712499728182_1767979202686&fields=f1%2Cf2%2Cf3%2Cf4%2Cf5%2Cf6%2Cf7&secids=0.002905&lmt=40&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202687

参数:
  cb = jQuery35102003712499728182_1767979202686
  fields = f1,f2,f3,f4,f5,f6,f7
  secids = 0.002905
  lmt = 40
  ut = fa5fd1943c7b386f172d6893dbfba10b
  wbp2u = |0|0|0|web
  _ = 1767979202687
```

---

### 8. 未知接口 - get

**描述**: 东方财富 未知接口 接口，可自定义字段

**请求方法**: `GET`

**接口路径**: `/api/qt/slist/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/slist/get?fltt=1&invt=2&cb=jQuery35102003712499728182_1767979202690&fields=f12%2Cf13%2Cf14%2Cf20%2Cf58%2Cf45%2Cf132%2Cf9%2Cf152%2Cf23%2Cf49%2Cf131%2Cf137%2Cf133%2Cf134%2Cf135%2Cf129%2Cf37%2Cf1000%2Cf3000%2Cf2000&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&pn=1&np=1&spt=1&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202691`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `1` |
| invt | string (numeric) | 是 | 投资类型（2=股票） | `2` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202690` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f12,f13,f14,f20,f58,f45,f132,f9,f152,f23,f49,f131,` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| pn | string (numeric) | 是 | 页码（从1开始） | `1` |
| np | string (numeric) | 是 | 未知参数，通常为1 | `1` |
| spt | string (numeric) | 是 | 未知参数 | `1` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202691` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f12 | 代码 | 代码 |
| f13 | 未知字段 | 字段 f13（具体含义需查看API文档） |
| f14 | 名称 | 名称 |
| f20 | 总市值 | 总市值 |
| f58 | 未知字段 | 字段 f58（具体含义需查看API文档） |
| f45 | 营业收入 | 营业收入 |
| f132 | 未知字段 | 字段 f132（具体含义需查看API文档） |
| f9 | 市盈率 | 市盈率 |
| f152 | 未知字段 | 字段 f152（具体含义需查看API文档） |
| f23 | 涨速比 | 涨速比 |
| f49 | 每股净资产 | 每股净资产 |
| f131 | 未知字段 | 字段 f131（具体含义需查看API文档） |
| f137 | 未知字段 | 字段 f137（具体含义需查看API文档） |
| f133 | 未知字段 | 字段 f133（具体含义需查看API文档） |
| f134 | 未知字段 | 字段 f134（具体含义需查看API文档） |
| f135 | 未知字段 | 字段 f135（具体含义需查看API文档） |
| f129 | 未知字段 | 字段 f129（具体含义需查看API文档） |
| f37 | ROE | ROE |
| f1000 | 未知字段 | 字段 f1000（具体含义需查看API文档） |
| f3000 | 未知字段 | 字段 f3000（具体含义需查看API文档） |
| f2000 | 未知字段 | 字段 f2000（具体含义需查看API文档） |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/slist/get?fltt=1&invt=2&cb=jQuery35102003712499728182_1767979202690&fields=f12%2Cf13%2Cf14%2Cf20%2Cf58%2Cf45%2Cf132%2Cf9%2Cf152%2Cf23%2Cf49%2Cf131%2Cf137%2Cf133%2Cf134%2Cf135%2Cf129%2Cf37%2Cf1000%2Cf3000%2Cf2000&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&pn=1&np=1&spt=1&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202691

参数:
  fltt = 1
  invt = 2
  cb = jQuery35102003712499728182_1767979202690
  fields = f12,f13,f14,f20,f58,f45,f132,f9,f152,f23,f49,f131,f137,f133,f134,f135,f129,f37,f1000,f3000,f2000
  secid = 0.002905
  ut = fa5fd1943c7b386f172d6893dbfba10b
  pn = 1
  np = 1
  spt = 1
  wbp2u = |0|0|0|web
  _ = 1767979202691
```

---

### 9. 未知接口 - get

**描述**: 东方财富 未知接口 接口

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/details/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/stock/details/get?fields1=f1,f2,f3,f4&fields2=f51,f52,f53,f54,f55&fltt=2&cb=jQuery35102003712499728182_1767979202692&pos=-11&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202693`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| fields1 | string (comma-separated) | 是 | 字段组1 | `f1,f2,f3,f4` |
| fields2 | string (comma-separated) | 是 | 字段组2 | `f51,f52,f53,f54,f55` |
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `2` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202692` |
| pos | string | 是 | 未知参数 | `-11` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202693` |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/stock/details/get?fields1=f1,f2,f3,f4&fields2=f51,f52,f53,f54,f55&fltt=2&cb=jQuery35102003712499728182_1767979202692&pos=-11&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202693

参数:
  fields1 = f1,f2,f3,f4
  fields2 = f51,f52,f53,f54,f55
  fltt = 2
  cb = jQuery35102003712499728182_1767979202692
  pos = -11
  secid = 0.002905
  ut = fa5fd1943c7b386f172d6893dbfba10b
  wbp2u = |0|0|0|web
  _ = 1767979202693
```

---

### 10. 未知接口 - ann

**描述**: 东方财富 未知接口 接口

**请求方法**: `GET`

**接口路径**: `/api/security/ann`

**完整URL**: `https://np-anotice-stock.eastmoney.com/api/security/ann?cb=jQuery35102003712499728182_1767979202696&page_size=5&page_index=1&market_code=0&stock_list=002905&client_source=web&_=1767979202697`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202696` |
| page_size | string (numeric) | 是 | 未知参数 | `5` |
| page_index | string (numeric) | 是 | 未知参数 | `1` |
| market_code | string (numeric) | 是 | 未知参数 | `0` |
| stock_list | string (numeric) | 是 | 未知参数 | `002905` |
| client_source | string | 是 | 未知参数 | `web` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202697` |

#### 请求示例

```http
GET https://np-anotice-stock.eastmoney.com/api/security/ann?cb=jQuery35102003712499728182_1767979202696&page_size=5&page_index=1&market_code=0&stock_list=002905&client_source=web&_=1767979202697

参数:
  cb = jQuery35102003712499728182_1767979202696
  page_size = 5
  page_index = 1
  market_code = 0
  stock_list = 002905
  client_source = web
  _ = 1767979202697
```

---

### 11. 未知接口 - GetOrganizationArticleByIds

**描述**: 东方财富 未知接口 接口

**请求方法**: `GET`

**接口路径**: `/api/organization/GetOrganizationArticleByIds`

**完整URL**: `https://cmsdataapi.eastmoney.com/api/organization/GetOrganizationArticleByIds?cb=jQuery35102003712499728182_1767979202700&channelIds=9&pageIndex=1&pageSize=5&_=1767979202701`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202700` |
| channelIds | string (numeric) | 是 | 未知参数 | `9` |
| pageIndex | string (numeric) | 是 | 未知参数 | `1` |
| pageSize | string (numeric) | 是 | 未知参数 | `5` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202701` |

#### 请求示例

```http
GET https://cmsdataapi.eastmoney.com/api/organization/GetOrganizationArticleByIds?cb=jQuery35102003712499728182_1767979202700&channelIds=9&pageIndex=1&pageSize=5&_=1767979202701

参数:
  cb = jQuery35102003712499728182_1767979202700
  channelIds = 9
  pageIndex = 1
  pageSize = 5
  _ = 1767979202701
```

---

### 12. 未知接口 - GetAuthorArticleByIds

**描述**: 东方财富 未知接口 接口

**请求方法**: `GET`

**接口路径**: `/api/author/GetAuthorArticleByIds`

**完整URL**: `https://cmsdataapi.eastmoney.com/api/author/GetAuthorArticleByIds?cb=jQuery35102003712499728182_1767979202702&channelIds=9&pageIndex=1&pageSize=20&_=1767979202703`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202702` |
| channelIds | string (numeric) | 是 | 未知参数 | `9` |
| pageIndex | string (numeric) | 是 | 未知参数 | `1` |
| pageSize | string (numeric) | 是 | 未知参数 | `20` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202703` |

#### 请求示例

```http
GET https://cmsdataapi.eastmoney.com/api/author/GetAuthorArticleByIds?cb=jQuery35102003712499728182_1767979202702&channelIds=9&pageIndex=1&pageSize=20&_=1767979202703

参数:
  cb = jQuery35102003712499728182_1767979202702
  channelIds = 9
  pageIndex = 1
  pageSize = 20
  _ = 1767979202703
```

---

### 13. 未知接口 - get

**描述**: 东方财富 未知接口 接口

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/fflow/kline/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/stock/fflow/kline/get?lmt=0&klt=1&secid=0.002905&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56&ut=fa5fd1943c7b386f172d6893dbfba10b&cb=jQuery35102003712499728182_1767979202706&_=1767979202707`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| lmt | string (numeric) | 是 | 未知参数 | `0` |
| klt | string (numeric) | 是 | K线周期（101=日，102=周，103=月） | `1` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| fields1 | string (comma-separated) | 是 | 字段组1 | `f1,f2,f3,f7` |
| fields2 | string (comma-separated) | 是 | 字段组2 | `f51,f52,f53,f54,f55,f56` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202706` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202707` |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/stock/fflow/kline/get?lmt=0&klt=1&secid=0.002905&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56&ut=fa5fd1943c7b386f172d6893dbfba10b&cb=jQuery35102003712499728182_1767979202706&_=1767979202707

参数:
  lmt = 0
  klt = 1
  secid = 0.002905
  fields1 = f1,f2,f3,f7
  fields2 = f51,f52,f53,f54,f55,f56
  ut = fa5fd1943c7b386f172d6893dbfba10b
  cb = jQuery35102003712499728182_1767979202706
  _ = 1767979202707
```

---

### 14. 未知接口 - sse

**描述**: 东方财富 未知接口 接口，可自定义字段

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/sse`

**完整URL**: `https://99.push2.eastmoney.com/api/qt/stock/sse?fields=f58,f734,f107,f57,f43,f59,f169,f301,f60,f170,f152,f177,f111,f46,f44,f45,f47,f260,f48,f261,f279,f277,f278,f288,f19,f17,f531,f15,f13,f11,f20,f18,f16,f14,f12,f39,f37,f35,f33,f31,f40,f38,f36,f34,f32,f211,f212,f213,f214,f215,f210,f209,f208,f207,f206,f161,f49,f171,f50,f86,f84,f85,f168,f108,f116,f167,f164,f162,f163,f92,f71,f117,f292,f51,f52,f191,f192,f262,f294,f181,f295,f269,f270,f256,f257,f285,f286,f748,f747&mpi=1000&invt=2&fltt=1&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&dect=1&wbp2u=|0|0|0|web`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f58,f734,f107,f57,f43,f59,f169,f301,f60,f170,f152,` |
| mpi | string (numeric) | 是 | 未知参数 | `1000` |
| invt | string (numeric) | 是 | 投资类型（2=股票） | `2` |
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `1` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| dect | string (numeric) | 是 | 未知参数 | `1` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f58 | 未知字段 | 字段 f58（具体含义需查看API文档） |
| f734 | 未知字段 | 字段 f734（具体含义需查看API文档） |
| f107 | 未知字段 | 字段 f107（具体含义需查看API文档） |
| f57 | 上市日期 | 上市日期 |
| f43 | 未知字段 | 字段 f43（具体含义需查看API文档） |
| f59 | 未知字段 | 字段 f59（具体含义需查看API文档） |
| f169 | 未知字段 | 字段 f169（具体含义需查看API文档） |
| f301 | 未知字段 | 字段 f301（具体含义需查看API文档） |
| f60 | 未知字段 | 字段 f60（具体含义需查看API文档） |
| f170 | 未知字段 | 字段 f170（具体含义需查看API文档） |
| f152 | 未知字段 | 字段 f152（具体含义需查看API文档） |
| f177 | 未知字段 | 字段 f177（具体含义需查看API文档） |
| f111 | 未知字段 | 字段 f111（具体含义需查看API文档） |
| f46 | 营业利润 | 营业利润 |
| f44 | 未知字段 | 字段 f44（具体含义需查看API文档） |
| f45 | 营业收入 | 营业收入 |
| f47 | 未知字段 | 字段 f47（具体含义需查看API文档） |
| f260 | 未知字段 | 字段 f260（具体含义需查看API文档） |
| f48 | 每股收益 | 每股收益 |
| f261 | 未知字段 | 字段 f261（具体含义需查看API文档） |
| f279 | 未知字段 | 字段 f279（具体含义需查看API文档） |
| f277 | 未知字段 | 字段 f277（具体含义需查看API文档） |
| f278 | 未知字段 | 字段 f278（具体含义需查看API文档） |
| f288 | 未知字段 | 字段 f288（具体含义需查看API文档） |
| f19 | 未知字段 | 字段 f19（具体含义需查看API文档） |
| f17 | 今开 | 今开 |
| f531 | 未知字段 | 字段 f531（具体含义需查看API文档） |
| f15 | 最高 | 最高 |
| f13 | 未知字段 | 字段 f13（具体含义需查看API文档） |
| f11 | 未知字段 | 字段 f11（具体含义需查看API文档） |
| f20 | 总市值 | 总市值 |
| f18 | 昨收 | 昨收 |
| f16 | 最低 | 最低 |
| f14 | 名称 | 名称 |
| f12 | 代码 | 代码 |
| f39 | 总资产 | 总资产 |
| f37 | ROE | ROE |
| f35 | 未知字段 | 字段 f35（具体含义需查看API文档） |
| f33 | 未知字段 | 字段 f33（具体含义需查看API文档） |
| f31 | 未知字段 | 字段 f31（具体含义需查看API文档） |
| f40 | 净资产 | 净资产 |
| f38 | ROA | ROA |
| f36 | 未知字段 | 字段 f36（具体含义需查看API文档） |
| f34 | 未知字段 | 字段 f34（具体含义需查看API文档） |
| f32 | 未知字段 | 字段 f32（具体含义需查看API文档） |
| f211 | 未知字段 | 字段 f211（具体含义需查看API文档） |
| f212 | 未知字段 | 字段 f212（具体含义需查看API文档） |
| f213 | 未知字段 | 字段 f213（具体含义需查看API文档） |
| f214 | 未知字段 | 字段 f214（具体含义需查看API文档） |
| f215 | 未知字段 | 字段 f215（具体含义需查看API文档） |
| f210 | 未知字段 | 字段 f210（具体含义需查看API文档） |
| f209 | 未知字段 | 字段 f209（具体含义需查看API文档） |
| f208 | 未知字段 | 字段 f208（具体含义需查看API文档） |
| f207 | 未知字段 | 字段 f207（具体含义需查看API文档） |
| f206 | 未知字段 | 字段 f206（具体含义需查看API文档） |
| f161 | 未知字段 | 字段 f161（具体含义需查看API文档） |
| f49 | 每股净资产 | 每股净资产 |
| f171 | 未知字段 | 字段 f171（具体含义需查看API文档） |
| f50 | 未知字段 | 字段 f50（具体含义需查看API文档） |
| f86 | 未知字段 | 字段 f86（具体含义需查看API文档） |
| f84 | 未知字段 | 字段 f84（具体含义需查看API文档） |
| f85 | 未知字段 | 字段 f85（具体含义需查看API文档） |
| f168 | 未知字段 | 字段 f168（具体含义需查看API文档） |
| f108 | 未知字段 | 字段 f108（具体含义需查看API文档） |
| f116 | 未知字段 | 字段 f116（具体含义需查看API文档） |
| f167 | 未知字段 | 字段 f167（具体含义需查看API文档） |
| f164 | 未知字段 | 字段 f164（具体含义需查看API文档） |
| f162 | 未知字段 | 字段 f162（具体含义需查看API文档） |
| f163 | 未知字段 | 字段 f163（具体含义需查看API文档） |
| f92 | 未知字段 | 字段 f92（具体含义需查看API文档） |
| f71 | 未知字段 | 字段 f71（具体含义需查看API文档） |
| f117 | 未知字段 | 字段 f117（具体含义需查看API文档） |
| f292 | 未知字段 | 字段 f292（具体含义需查看API文档） |
| f51 | 未知字段 | 字段 f51（具体含义需查看API文档） |
| f52 | 未知字段 | 字段 f52（具体含义需查看API文档） |
| f191 | 未知字段 | 字段 f191（具体含义需查看API文档） |
| f192 | 未知字段 | 字段 f192（具体含义需查看API文档） |
| f262 | 未知字段 | 字段 f262（具体含义需查看API文档） |
| f294 | 未知字段 | 字段 f294（具体含义需查看API文档） |
| f181 | 未知字段 | 字段 f181（具体含义需查看API文档） |
| f295 | 未知字段 | 字段 f295（具体含义需查看API文档） |
| f269 | 未知字段 | 字段 f269（具体含义需查看API文档） |
| f270 | 未知字段 | 字段 f270（具体含义需查看API文档） |
| f256 | 未知字段 | 字段 f256（具体含义需查看API文档） |
| f257 | 未知字段 | 字段 f257（具体含义需查看API文档） |
| f285 | 未知字段 | 字段 f285（具体含义需查看API文档） |
| f286 | 未知字段 | 字段 f286（具体含义需查看API文档） |
| f748 | 未知字段 | 字段 f748（具体含义需查看API文档） |
| f747 | 未知字段 | 字段 f747（具体含义需查看API文档） |

#### 请求示例

```http
GET https://99.push2.eastmoney.com/api/qt/stock/sse?fields=f58,f734,f107,f57,f43,f59,f169,f301,f60,f170,f152,f177,f111,f46,f44,f45,f47,f260,f48,f261,f279,f277,f278,f288,f19,f17,f531,f15,f13,f11,f20,f18,f16,f14,f12,f39,f37,f35,f33,f31,f40,f38,f36,f34,f32,f211,f212,f213,f214,f215,f210,f209,f208,f207,f206,f161,f49,f171,f50,f86,f84,f85,f168,f108,f116,f167,f164,f162,f163,f92,f71,f117,f292,f51,f52,f191,f192,f262,f294,f181,f295,f269,f270,f256,f257,f285,f286,f748,f747&mpi=1000&invt=2&fltt=1&secid=0.002905&ut=fa5fd1943c7b386f172d6893dbfba10b&dect=1&wbp2u=|0|0|0|web

参数:
  fields = f58,f734,f107,f57,f43,f59,f169,f301,f60,f170,f152,f177,f111,f46,f44,f45,f47,f260,f48,f261,f279,f277,f278,f288,f19,f17,f531,f15,f13,f11,f20,f18,f16,f14,f12,f39,f37,f35,f33,f31,f40,f38,f36,f34,f32,f211,f212,f213,f214,f215,f210,f209,f208,f207,f206,f161,f49,f171,f50,f86,f84,f85,f168,f108,f116,f167,f164,f162,f163,f92,f71,f117,f292,f51,f52,f191,f192,f262,f294,f181,f295,f269,f270,f256,f257,f285,f286,f748,f747
  mpi = 1000
  invt = 2
  fltt = 1
  secid = 0.002905
  ut = fa5fd1943c7b386f172d6893dbfba10b
  dect = 1
  wbp2u = |0|0|0|web
```

---

### 15. 未知接口 - sse

**描述**: 东方财富 未知接口 接口

**请求方法**: `GET`

**接口路径**: `/api/qt/stock/details/sse`

**完整URL**: `https://99.push2.eastmoney.com/api/qt/stock/details/sse?fields1=f1,f2,f3,f4&fields2=f51,f52,f53,f54,f55&mpi=1000&dect=1&ut=bd1d9ddb04089700cf9c27f6f7426281&fltt=2&pos=-11&secid=0.002905&wbp2u=|0|0|0|web`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| fields1 | string (comma-separated) | 是 | 字段组1 | `f1,f2,f3,f4` |
| fields2 | string (comma-separated) | 是 | 字段组2 | `f51,f52,f53,f54,f55` |
| mpi | string (numeric) | 是 | 未知参数 | `1000` |
| dect | string (numeric) | 是 | 未知参数 | `1` |
| ut | string | 是 | 用户令牌（固定值） | `bd1d9ddb04089700cf9c27f6f7426281` |
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `2` |
| pos | string | 是 | 未知参数 | `-11` |
| secid | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.002905` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |

#### 请求示例

```http
GET https://99.push2.eastmoney.com/api/qt/stock/details/sse?fields1=f1,f2,f3,f4&fields2=f51,f52,f53,f54,f55&mpi=1000&dect=1&ut=bd1d9ddb04089700cf9c27f6f7426281&fltt=2&pos=-11&secid=0.002905&wbp2u=|0|0|0|web

参数:
  fields1 = f1,f2,f3,f4
  fields2 = f51,f52,f53,f54,f55
  mpi = 1000
  dect = 1
  ut = bd1d9ddb04089700cf9c27f6f7426281
  fltt = 2
  pos = -11
  secid = 0.002905
  wbp2u = |0|0|0|web
```

---

### 16. 未知接口 - Articlelist

**描述**: 东方财富 未知接口 接口

**请求方法**: `GET`

**接口路径**: `/webarticlelist/api/Article/Articlelist`

**完整URL**: `https://gbapi.eastmoney.com/webarticlelist/api/Article/Articlelist?code=002905&sorttype=1&ps=36&from=CommonBaPost&deviceid=quoteweb&version=200&product=Guba&plat=Web&needzd=true&callback=jsonp_1767979203516_1wxgirmumod`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| code | string (numeric) | 是 | 未知参数 | `002905` |
| sorttype | string (numeric) | 是 | 未知参数 | `1` |
| ps | string (numeric) | 是 | 未知参数 | `36` |
| from | string | 是 | 未知参数 | `CommonBaPost` |
| deviceid | string | 是 | 未知参数 | `quoteweb` |
| version | string (numeric) | 是 | 未知参数 | `200` |
| product | string | 是 | 未知参数 | `Guba` |
| plat | string | 是 | 未知参数 | `Web` |
| needzd | string | 是 | 未知参数 | `true` |
| callback | string | 是 | 未知参数 | `jsonp_1767979203516_1wxgirmumod` |

#### 请求示例

```http
GET https://gbapi.eastmoney.com/webarticlelist/api/Article/Articlelist?code=002905&sorttype=1&ps=36&from=CommonBaPost&deviceid=quoteweb&version=200&product=Guba&plat=Web&needzd=true&callback=jsonp_1767979203516_1wxgirmumod

参数:
  code = 002905
  sorttype = 1
  ps = 36
  from = CommonBaPost
  deviceid = quoteweb
  version = 200
  product = Guba
  plat = Web
  needzd = true
  callback = jsonp_1767979203516_1wxgirmumod
```

---

### 17. 未知接口 - checkuser

**描述**: 东方财富 未知接口 接口

**请求方法**: `GET`

**接口路径**: `/websitecaptcha/api/checkuser`

**完整URL**: `https://i.eastmoney.com/websitecaptcha/api/checkuser?callback=wsc_checkuser`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| callback | string | 是 | 未知参数 | `wsc_checkuser` |

#### 请求示例

```http
GET https://i.eastmoney.com/websitecaptcha/api/checkuser?callback=wsc_checkuser

参数:
  callback = wsc_checkuser
```

---

### 18. 未知接口 - webreport

**描述**: 东方财富 未知接口 接口

**请求方法**: `POST`

**接口路径**: `/backend/api/webreport`

**完整URL**: `https://anonflow2.eastmoney.com/backend/api/webreport`

#### 请求示例

```http
POST https://anonflow2.eastmoney.com/backend/api/webreport

请求体:
  {
  "osPlatform": "Windows",
  "sourceType": "WEB",
  "osversion": "Windows 10.0",
  "language": "zh-CN",
  "timezone": "Asia/Shanghai",
  "webDeviceInfo": {
    "screenResolution": "1920X1080",
    "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "canvasKey": "a97faa86b0bc11b295e54640a7e025a2",
    "webglKey": "db63a51cd51a7cb1c394c215b5d30746",
    "fontKey": "",
    "audioKey": "aff2630af7c89df88a25b5d00d6815f4"
  }
}
```

---

### 19. 未知接口 - get

**描述**: 东方财富 未知接口 接口，可自定义字段，支持分页

**请求方法**: `GET`

**接口路径**: `/api/qt/ulist/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/ulist/get?fltt=1&invt=2&cb=jQuery35102003712499728182_1767979202708&fields=f14%2Cf12%2Cf13%2Cf1%2Cf2%2Cf4%2Cf3%2Cf152%2Cf124&secids=0.300059&ut=fa5fd1943c7b386f172d6893dbfba10b&pn=1&np=1&pz=20&dect=1&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202712`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `1` |
| invt | string (numeric) | 是 | 投资类型（2=股票） | `2` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202708` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f14,f12,f13,f1,f2,f4,f3,f152,f124` |
| secids | string | 是 | 证券ID（深圳证券交易所），格式：0.股票代码 | `0.300059` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| pn | string (numeric) | 是 | 页码（从1开始） | `1` |
| np | string (numeric) | 是 | 未知参数，通常为1 | `1` |
| pz | string (numeric) | 是 | 每页大小 | `20` |
| dect | string (numeric) | 是 | 未知参数 | `1` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202712` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f14 | 名称 | 名称 |
| f12 | 代码 | 代码 |
| f13 | 未知字段 | 字段 f13（具体含义需查看API文档） |
| f1 | 未知字段 | 字段 f1（具体含义需查看API文档） |
| f2 | 最新价 | 最新价 |
| f4 | 涨跌额 | 涨跌额 |
| f3 | 涨跌幅 | 涨跌幅 |
| f152 | 未知字段 | 字段 f152（具体含义需查看API文档） |
| f124 | 未知字段 | 字段 f124（具体含义需查看API文档） |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/ulist/get?fltt=1&invt=2&cb=jQuery35102003712499728182_1767979202708&fields=f14%2Cf12%2Cf13%2Cf1%2Cf2%2Cf4%2Cf3%2Cf152%2Cf124&secids=0.300059&ut=fa5fd1943c7b386f172d6893dbfba10b&pn=1&np=1&pz=20&dect=1&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202712

参数:
  fltt = 1
  invt = 2
  cb = jQuery35102003712499728182_1767979202708
  fields = f14,f12,f13,f1,f2,f4,f3,f152,f124
  secids = 0.300059
  ut = fa5fd1943c7b386f172d6893dbfba10b
  pn = 1
  np = 1
  pz = 20
  dect = 1
  wbp2u = |0|0|0|web
  _ = 1767979202712
```

---

## 行情列表

### 1. 行情列表 - get

**描述**: 东方财富 行情列表 接口，支持市场筛选，可自定义字段，支持分页

**请求方法**: `GET`

**接口路径**: `/api/qt/clist/get`

**完整URL**: `https://push2.eastmoney.com/api/qt/clist/get?np=1&fltt=1&invt=2&cb=jQuery35102003712499728182_1767979202671&fs=b%3ABK0486%2Bf%3A!18&fields=f12%2Cf13%2Cf14%2Cf1%2Cf2%2Cf4%2Cf3%2Cf152&fid=f3&pn=1&pz=5&po=1&ut=fa5fd1943c7b386f172d6893dbfba10b&dect=1&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202672`

#### 请求参数

| 参数名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| np | string (numeric) | 是 | 未知参数，通常为1 | `1` |
| fltt | string (numeric) | 是 | 浮点数格式（1=整数，2=小数） | `1` |
| invt | string (numeric) | 是 | 投资类型（2=股票） | `2` |
| cb | string | 是 | 未知参数 | `jQuery35102003712499728182_1767979202671` |
| fs | string | 是 | 证券过滤器 - b:BK0486+f:!18: 未知 | `b:BK0486+f:!18` |
| fields | string (comma-separated) | 是 | 字段列表（逗号分隔的f字段） | `f12,f13,f14,f1,f2,f4,f3,f152` |
| fid | string | 是 | 排序字段：f3（涨跌幅） | `f3` |
| pn | string (numeric) | 是 | 页码（从1开始） | `1` |
| pz | string (numeric) | 是 | 每页大小 | `5` |
| po | string (numeric) | 是 | 排序方向（1=降序，0=升序） | `1` |
| ut | string | 是 | 用户令牌（固定值） | `fa5fd1943c7b386f172d6893dbfba10b` |
| dect | string (numeric) | 是 | 未知参数 | `1` |
| wbp2u | string | 是 | 未知参数 | `|0|0|0|web` |
| _ | string (numeric) | 是 | 时间戳（毫秒，用于防止缓存） | `1767979202672` |

#### 字段说明

| 字段 | 名称 | 说明 |
|------|------|------|
| f12 | 代码 | 代码 |
| f13 | 未知字段 | 字段 f13（具体含义需查看API文档） |
| f14 | 名称 | 名称 |
| f1 | 未知字段 | 字段 f1（具体含义需查看API文档） |
| f2 | 最新价 | 最新价 |
| f4 | 涨跌额 | 涨跌额 |
| f3 | 涨跌幅 | 涨跌幅 |
| f152 | 未知字段 | 字段 f152（具体含义需查看API文档） |

#### 请求示例

```http
GET https://push2.eastmoney.com/api/qt/clist/get?np=1&fltt=1&invt=2&cb=jQuery35102003712499728182_1767979202671&fs=b%3ABK0486%2Bf%3A!18&fields=f12%2Cf13%2Cf14%2Cf1%2Cf2%2Cf4%2Cf3%2Cf152&fid=f3&pn=1&pz=5&po=1&ut=fa5fd1943c7b386f172d6893dbfba10b&dect=1&wbp2u=%7C0%7C0%7C0%7Cweb&_=1767979202672

参数:
  np = 1
  fltt = 1
  invt = 2
  cb = jQuery35102003712499728182_1767979202671
  fs = b:BK0486+f:!18
  fields = f12,f13,f14,f1,f2,f4,f3,f152
  fid = f3
  pn = 1
  pz = 5
  po = 1
  ut = fa5fd1943c7b386f172d6893dbfba10b
  dect = 1
  wbp2u = |0|0|0|web
  _ = 1767979202672
```

---

