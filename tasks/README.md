# 任务文件目录

此目录用于存放任务定义文件，支持定时任务、每日任务、Cron任务等。

## 文件格式

任务文件支持以下格式：
- **YAML** (`.yaml` 或 `.yml`) - 推荐格式
- **JSON** (`.json`)

## 任务文件结构

每个任务文件应包含一个任务配置对象，格式与 `config/settings.yaml` 中的 `scheduler.tasks` 一致：

```yaml
# 示例：tasks/daily_mairui.yaml
id: "mairuiapi_daily"
name: "麦蕊API每日采集"
provider: "mairuiapi"
task_name: null  # null表示执行所有任务
enabled: true
type: "daily"
daily_time: "09:30:00"
```

## 任务类型

### 1. 间隔任务 (interval)
```yaml
type: "interval"
interval_seconds: 60    # 可选：秒数
interval_minutes: 30   # 可选：分钟数
interval_hours: 1      # 可选：小时数
```

### 2. 每日任务 (daily)
```yaml
type: "daily"
daily_time: "09:30:00"  # 格式: HH:MM:SS
```

### 3. Cron任务 (cron)
```yaml
type: "cron"
cron_hour: "10"
cron_minute: "0"
cron_second: "0"
cron_day_of_week: "mon-fri"  # mon, tue, wed, thu, fri, sat, sun 或 mon-fri
```

### 4. 一次性任务 (once)
```yaml
type: "once"
once_datetime: "2024-12-31 23:59:59"  # 格式: YYYY-MM-DD HH:MM:SS
```

## 使用方式

任务文件可以通过以下方式加载：

1. **自动加载**：将任务文件放在此目录，系统会自动扫描并加载
2. **手动加载**：在代码中指定任务文件路径

## 示例文件

- `example_interval.yaml` - 间隔任务示例
- `example_daily.yaml` - 每日任务示例
- `example_cron.yaml` - Cron任务示例

## 注意事项

- 任务文件中的 `id` 必须唯一
- 如果任务文件中的 `enabled: false`，该任务将被忽略
- 任务文件中的配置会覆盖 `config/settings.yaml` 中的默认配置
