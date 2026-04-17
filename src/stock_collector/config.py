"""Configuration helpers for Stock Collector."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from enum import Enum

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "config"
DEFAULT_CONFIG = CONFIG_DIR / "settings.yaml"

# 简单的配置缓存，避免重复读取和解析配置文件
_CONFIG_CACHE: Optional["AppConfig"] = None


class Environment(str, Enum):
    """项目运行环境枚举"""

    PRODUCTION = "production"
    DEVELOPMENT = "development"
    TEST = "test"


class RequestSettings(BaseModel):
    timeout: float = Field(default=10.0, description="HTTP timeout in seconds")
    retries: int = Field(default=3, description="Max retry attempts per request")


class ProxyConfig(BaseModel):
    strategy: str = Field(default="round_robin")
    pool: List[str] = Field(default_factory=list)


class ProviderConfig(BaseModel):
    enabled: List[str] = Field(default_factory=list)


class TaskConfig(BaseModel):
    """任务配置"""

    id: str = Field(description="任务ID")
    name: str = Field(description="任务名称")
    provider: str = Field(description="Provider名称")
    task_name: Optional[str] = Field(default=None, description="具体任务名称，如果为None则执行所有任务")
    enabled: bool = Field(default=True, description="是否启用")
    type: str = Field(description="任务类型: interval/daily/cron/once")
    # 间隔任务参数
    interval_seconds: Optional[int] = Field(default=None, description="间隔秒数")
    interval_minutes: Optional[int] = Field(default=None, description="间隔分钟数")
    interval_hours: Optional[int] = Field(default=None, description="间隔小时数")
    # 每日任务参数
    daily_time: Optional[str] = Field(default=None, description="每日执行时间 (HH:MM:SS)")
    # Cron任务参数
    cron_hour: Optional[str] = Field(default=None, description="Cron小时")
    cron_minute: Optional[str] = Field(default=None, description="Cron分钟")
    cron_second: Optional[str] = Field(default=None, description="Cron秒")
    cron_day_of_week: Optional[str] = Field(default=None, description="Cron星期几")
    # 一次性任务参数
    once_datetime: Optional[str] = Field(default=None, description="一次性任务执行时间 (YYYY-MM-DD HH:MM:SS)")


class MySQLConfig(BaseModel):
    """MySQL数据库配置"""

    host: str = Field(default="localhost", description="MySQL主机地址")
    port: int = Field(default=3306, description="MySQL端口")
    user: str = Field(default="root", description="MySQL用户名")
    password: str = Field(default="", description="MySQL密码")
    database: str = Field(default="stock_db", description="数据库名称")
    charset: str = Field(default="utf8mb4", description="字符集")
    autocommit: bool = Field(default=True, description="是否自动提交")
    pool_size: int = Field(default=5, description="连接池大小")
    max_overflow: int = Field(default=10, description="最大溢出连接数")
    pool_recycle: int = Field(default=3600, description="连接回收时间（秒）")


class SchedulerConfig(BaseModel):
    """调度器配置"""

    enabled: bool = Field(default=False, description="是否启用调度器")
    timezone: str = Field(default="Asia/Shanghai", description="时区")
    tasks: Optional[List[TaskConfig]] = Field(default_factory=list, description="任务列表")


class LogConfig(BaseModel):
    """日志配置"""

    path: str = Field(
        default="logs", description="日志文件存储路径（相对于项目根目录）"
    )
    default_name: str = Field(default="stock_collector", description="默认日志文件名")
    level: Optional[str] = Field(
        default=None,
        description="日志级别 (DEBUG/INFO/WARNING/ERROR/CRITICAL)，如果为 None 则根据环境自动设置",
    )
    stream: bool = Field(default=True, description="是否启用控制台输出")
    file: bool = Field(default=True, description="是否启用文件输出")
    when: str = Field(default="D", description="日志轮转频率 (S/M/H/D/W0-W6)")
    interval: int = Field(default=1, description="日志轮转间隔")
    backup_count: int = Field(default=15, description="保留的日志文件数量")
    encoding: str = Field(default="utf-8", description="日志文件编码")

    def get_level(self, environment: Environment) -> str:
        """
        根据环境获取日志级别.

        Args:
            environment: 项目运行环境

        Returns:
            日志级别字符串
        """
        if self.level is not None:
            return self.level

        # 根据环境自动设置日志级别
        if environment in (Environment.DEVELOPMENT, Environment.TEST):
            return "DEBUG"
        else:  # PRODUCTION
            return "INFO"


class MairuiApiConfig(BaseModel):
    """麦蕊API配置"""

    licence: Optional[str] = Field(
        default=None, description="API许可证，可通过环境变量 MAIRUI_LICENCE 设置"
    )
    storage_type: str = Field(
        default="mysql", description="存储类型: sqlite/mysql/json"
    )
    auto_save: bool = Field(default=True, description="是否自动保存数据")
    use_proxy: bool = Field(
        default=False, description="是否使用代理IP进行请求"
    )
    request_interval_min: float = Field(
        default=0.5, description="请求间隔最小值（秒），用于控制请求频率"
    )
    request_interval_max: float = Field(
        default=2.0, description="请求间隔最大值（秒），用于控制请求频率"
    )


class EastMoneyConfig(BaseModel):
    """东方财富配置"""

    use_proxy: bool = Field(
        default=False, description="是否使用代理IP进行请求"
    )
    request_interval_min: float = Field(
        default=0.3, description="请求间隔最小值（秒），用于控制请求频率"
    )
    request_interval_max: float = Field(
        default=1.0, description="请求间隔最大值（秒），用于控制请求频率"
    )


class AppConfig(BaseSettings):
    """应用配置"""

    mode: Environment = Field(
        default=Environment.DEVELOPMENT,
        description="项目运行模式 (production/prod, development/dev, test)",
    )
    request: RequestSettings = Field(default_factory=RequestSettings)
    proxies: ProxyConfig = Field(default_factory=ProxyConfig)
    providers: ProviderConfig = Field(default_factory=ProviderConfig)
    log: LogConfig = Field(default_factory=LogConfig)
    scheduler: SchedulerConfig = Field(default_factory=SchedulerConfig)
    mysql: MySQLConfig = Field(default_factory=MySQLConfig)
    mairui_api: MairuiApiConfig = Field(default_factory=MairuiApiConfig)
    eastmoney: EastMoneyConfig = Field(default_factory=EastMoneyConfig)

    model_config = SettingsConfigDict(
        env_prefix="STOCK_COLLECTOR_",
        env_nested_delimiter="__",
        extra="ignore",
    )

    @field_validator("mode", mode="before")
    @classmethod
    def validate_mode(cls, v):
        """
        验证并转换模式值，支持简写形式.

        支持的格式:
        - 完整形式: "production", "development", "test"
        - 简写形式: "prod", "dev", "test"
        """
        if isinstance(v, str):
            v = v.lower().strip()
            # 简写映射
            mode_map = {
                "prod": "production",
                "dev": "development",
                "production": "production",
                "development": "development",
                "test": "test",
            }
            if v in mode_map:
                return Environment(mode_map[v])
            else:
                raise ValueError(
                    f"模式必须是 'production'/'prod', 'development'/'dev' 或 'test'，当前值: {v}"
                )
        return v


def load_config(path: Optional[Path] = None) -> AppConfig:
    """
    加载配置（带简单缓存）.

    默认情况下，多次调用会返回同一个 AppConfig 实例，避免重复解析 YAML。
    如果传入自定义 path，则每次都会重新加载（用于特殊场景）。
    """
    global _CONFIG_CACHE

    yaml_path = path or DEFAULT_CONFIG

    # 仅对默认配置路径做缓存
    if path is None and _CONFIG_CACHE is not None:
        return _CONFIG_CACHE

    if not yaml_path.exists():
        config = AppConfig()  # 依赖默认值
    else:
        import yaml

        with yaml_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        config = AppConfig(**data.get("default", {}))

    if path is None:
        _CONFIG_CACHE = config
    return config
