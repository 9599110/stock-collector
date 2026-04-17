"""核心模块."""

from .http_client import HttpClient, create_http_client
from .provider import BaseProvider
# 延迟导入 scheduler，避免在不需要时触发 apscheduler 依赖
try:
    from .scheduler import TaskScheduler
except ImportError:
    TaskScheduler = None  # 如果 apscheduler 未安装，设置为 None
from .task_executor import TaskExecutor, get_executor
# 延迟导入 task_manager，避免在不需要时触发 scheduler 依赖
try:
    from .task_manager import TaskManager
except ImportError:
    TaskManager = None  # 如果依赖未安装，设置为 None
from .storage import DataStorage, SQLiteStorage, MySQLStorage, JSONStorage, create_storage
from .mysql_db import MySQLDB
from .thread_pool_executor import (
    ThreadPoolTaskExecutor,
    get_thread_pool_executor,
    shutdown_thread_pool_executor,
)

__all__ = [
    "HttpClient",
    "create_http_client",
    "BaseProvider",
    "TaskScheduler",
    "TaskExecutor",
    "get_executor",
    "TaskManager",
    "DataStorage",
    "SQLiteStorage",
    "MySQLStorage",
    "JSONStorage",
    "create_storage",
    "MySQLDB",
    "ThreadPoolTaskExecutor",
    "get_thread_pool_executor",
    "shutdown_thread_pool_executor",
]

