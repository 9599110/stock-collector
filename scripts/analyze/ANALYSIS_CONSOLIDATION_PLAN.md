# 秒成交分析文件整合方案

## 现状分析

### 现有分析文件

1. **per_second_flow_segments.py** (核心工具)
   - ✅ 智能分段资金流向分析
   - ✅ 主力操作模式识别（建仓、洗盘、拉升、出货）
   - ✅ 价格与资金流向背离分析
   - ✅ 综合投资建议
   - ✅ 关键时间节点识别
   - **状态**: 保留并优化

2. **stock_trend_predictor.py** (预测模型)
   - ✅ 多维度特征提取
   - ✅ 价格预测（1-5分钟）
   - ✅ 涨跌概率预测
   - ✅ 风险评估
   - **状态**: 保留并优化

3. **compare_daily_data.py** (对比分析)
   - ✅ 昨日vs今日对比
   - ⚠️ 功能可整合到主工具
   - **状态**: 整合到主工具

4. **buy_signal.py** (购买信号)
   - ⚠️ 分时段资金流向（已包含在per_second_flow_segments）
   - ⚠️ 购买信号评分（已包含在investment_advice）
   - **状态**: 删除，功能已整合

5. **stock_pattern.py** (模式识别)
   - ⚠️ 涨停分析（已包含在per_second_flow_segments）
   - ⚠️ 成交量特征（已包含在per_second_flow_segments）
   - **状态**: 删除，功能已整合

## 整合方案

### 核心原则
1. **高确定性优先**: 只保留经过验证、确定性高的分析指标
2. **避免冗余**: 删除功能重复的分析
3. **统一接口**: 提供统一的分析入口
4. **简化输出**: 只输出关键、有决策价值的信息

### 优化后的结构

```
scripts/analyze/
├── per_second_flow_segments.py  (核心分析工具 - 优化)
├── stock_trend_predictor.py     (预测模型 - 保留)
└── unified_analyzer.py           (统一分析入口 - 新建)
```

### 删除的文件
- buy_signal.py (功能已整合)
- stock_pattern.py (功能已整合)
- compare_daily_data.py (功能整合到unified_analyzer)

## 优化重点

### 1. 提高确定性
- 只保留统计显著性高的指标
- 删除主观性强的分析
- 强化量化指标

### 2. 简化输出
- 删除冗余的分段详情（只保留关键分段）
- 合并相似的分析结果
- 突出核心决策信息

### 3. 统一接口
- 创建unified_analyzer.py作为统一入口
- 支持单日分析和多日对比
- 集成预测模型

