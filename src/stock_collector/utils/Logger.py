"""自定义日志处理器，支持文件和控制台双重输出."""

from __future__ import annotations

import logging
import sys
import threading
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Optional

from ..config import PROJECT_ROOT, AppConfig, LogConfig, load_config

# 日志格式常量
DEFAULT_LOG_FORMAT = (
    "%(asctime)s %(filename)s[line:%(lineno)d] %(levelname)s %(message)s"
)
DEFAULT_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# 日志级别映射（模块级常量，提高性能）
_LOG_LEVEL_MAP = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}

# 配置缓存（懒加载，线程安全）
_app_config_cache: Optional[AppConfig] = None
_config_lock = threading.Lock()

# 默认日志对象缓存（线程安全）
_dlog: Optional[logging.Logger] = None
_dlog_lock = threading.Lock()


def _get_log_level(level_str: str) -> int:
    """
    将字符串日志级别转换为 logging 常量.

    Args:
        level_str: 日志级别字符串 (DEBUG/INFO/WARNING/ERROR/CRITICAL)

    Returns:
        对应的 logging 级别常量
    """
    return _LOG_LEVEL_MAP.get(level_str.upper(), logging.INFO)


def _get_app_config() -> AppConfig:
    """
    获取应用配置（懒加载，线程安全）.

    Returns:
        应用配置对象
    """
    global _app_config_cache
    if _app_config_cache is None:
        with _config_lock:
            # 双重检查锁定模式
            if _app_config_cache is None:
                try:
                    _app_config_cache = load_config()
                except (FileNotFoundError, ValueError, AttributeError) as e:
                    # 配置加载失败，使用默认配置
                    logging.warning(f"配置加载失败，使用默认配置: {e}")
                    from ..config import AppConfig

                    _app_config_cache = AppConfig()
                except Exception as e:
                    # 其他未知错误
                    logging.error(f"配置加载时发生未知错误: {e}")
                    from ..config import AppConfig

                    _app_config_cache = AppConfig()
    return _app_config_cache


def _get_log_config() -> LogConfig:
    """
    获取日志配置（懒加载）.

    Returns:
        日志配置对象
    """
    return _get_app_config().log


def _create_formatter() -> logging.Formatter:
    """
    创建日志格式化器.

    Returns:
        配置好的日志格式化器
    """
    return logging.Formatter(DEFAULT_LOG_FORMAT, datefmt=DEFAULT_DATE_FORMAT)


def _create_fallback_logger() -> logging.Logger:
    """
    创建后备日志记录器（当配置加载失败时使用）.

    Returns:
        基本的日志记录器对象
    """
    app_config = _get_app_config()
    log_config = app_config.log
    level_str = log_config.get_level(app_config.mode)
    logger = logging.getLogger(log_config.default_name)
    logger.setLevel(_get_log_level(level_str))
    # 使用 stdout 而不是默认的 stderr，避免在终端中显示为红色
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_create_formatter())
    logger.addHandler(handler)
    return logger


def _has_same_handlers(logger: logging.Logger, stream: bool, file: bool) -> bool:
    """
    检查日志记录器是否已有相同类型的处理器.

    Args:
        logger: 日志记录器对象
        stream: 是否需要控制台处理器
        file: 是否需要文件处理器

    Returns:
        如果已有相同类型的处理器返回 True，否则返回 False
    """
    has_stream = any(isinstance(h, logging.StreamHandler) for h in logger.handlers)
    has_file = any(
        isinstance(h, TimedRotatingFileHandler) for h in logger.handlers
    )

    # 如果需要的处理器类型都已存在，则认为配置相同
    stream_match = not stream or has_stream
    file_match = not file or has_file

    return stream_match and file_match


def get_logger(
    name: Optional[str] = None,
    level: Optional[int] = None,
    stream: Optional[bool] = None,
    file: Optional[bool] = None,
    log_path: Optional[Path] = None,
    force_reconfigure: bool = False,
) -> logging.Logger:
    """
    获取配置好的日志记录器.

    这是推荐的创建日志记录器的方式，符合 Python logging 模块的最佳实践。

    Args:
        name: 日志记录器名称，如果为 None 则使用配置中的默认名称
        level: 日志级别，如果为 None 则使用配置中的默认级别
        stream: 是否启用控制台输出，如果为 None 则使用配置中的设置
        file: 是否启用文件输出，如果为 None 则使用配置中的设置
        log_path: 日志文件存储路径，如果为 None 则使用配置中的路径
        force_reconfigure: 是否强制重新配置，即使记录器已有处理器

    Returns:
        配置好的日志记录器对象

    Raises:
        OSError: 如果无法创建日志目录或文件

    Example:
        >>> from stock_collector.utils.Logger import get_logger
        >>> log = get_logger('my_app')
        >>> log.info('这是一条日志消息')
    """
    # 获取配置
    app_config = _get_app_config()
    log_config = app_config.log

    # 使用参数或配置中的默认值
    logger_name = name or log_config.default_name
    # 如果 level 参数未指定，则根据环境模式自动设置
    if level is not None:
        log_level = level
    else:
        # 根据环境模式自动获取日志级别
        level_str = log_config.get_level(app_config.mode)
        log_level = _get_log_level(level_str)
    logger_path = log_path or (PROJECT_ROOT / log_config.path)
    enable_stream = stream if stream is not None else log_config.stream
    enable_file = file if file is not None else log_config.file

    # 获取日志记录器（使用标准 logging 模块）
    logger = logging.getLogger(logger_name)
    logger.setLevel(log_level)

    # 特殊处理: 任务类日志使用独立的 "task" logger，不向上层传播
    # 这样任务日志只会出现在 task.log 和控制台，不会重复出现在默认日志文件中
    if logger_name == "task":
        logger.propagate = False

    # 检查是否已有相同类型的处理器
    if not force_reconfigure and _has_same_handlers(logger, enable_stream, enable_file):
        # 如果已有相同类型的处理器，只更新级别
        logger.setLevel(log_level)
        for handler in logger.handlers:
            handler.setLevel(log_level)
        return logger

    # 如果需要重新配置，先清除现有处理器
    if force_reconfigure:
        logger.handlers.clear()

    # 确保日志目录存在
    if enable_file:
        try:
            logger_path.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            logging.error(f"无法创建日志目录 {logger_path}: {e}")
            raise

    # 设置处理器
    if enable_stream:
        _add_stream_handler(logger, log_level)

    if enable_file:
        _add_file_handler(logger, logger_name, logger_path, log_level, log_config)

    return logger


def _add_stream_handler(logger: logging.Logger, level: int) -> None:
    """
    添加控制台日志处理器.

    Args:
        logger: 日志记录器对象
        level: 日志级别
    """
    try:
        # 使用 stdout 而不是默认的 stderr，避免在终端中显示为红色
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setLevel(level)
        stream_handler.setFormatter(_create_formatter())
        logger.addHandler(stream_handler)
    except Exception as e:
        logging.error(f"设置控制台日志处理器时发生错误: {e}")


def _add_file_handler(
    logger: logging.Logger,
    name: str,
    log_path: Path,
    level: int,
    config: LogConfig,
) -> None:
    """
    添加文件日志处理器.

    Args:
        logger: 日志记录器对象
        name: 日志记录器名称
        log_path: 日志文件存储路径
        level: 日志级别
        config: 日志配置对象

    Raises:
        OSError: 如果无法创建日志文件
    """
    try:
        file_name = log_path / f"{name}.log"

        # 创建按天轮转的文件处理器
        file_handler = TimedRotatingFileHandler(
            filename=str(file_name),
            when=config.when,
            interval=config.interval,
            backupCount=config.backup_count,
            encoding=config.encoding,
        )

        # 设置轮转文件的后缀格式
        file_handler.suffix = "%Y%m%d.log"
        file_handler.setLevel(level)
        file_handler.setFormatter(_create_formatter())

        logger.addHandler(file_handler)

    except OSError as e:
        # 如果文件日志创建失败，记录错误但不中断程序
        logging.error(f"创建文件日志处理器失败: {e}")
        # 可以选择只使用控制台输出
    except Exception as e:
        logging.error(f"设置文件日志处理器时发生未知错误: {e}")


class Logger:
    """
    日志记录器包装类（向后兼容）.

    注意: 这个类是为了保持向后兼容性而保留的。
    推荐使用 get_logger() 函数来创建日志记录器。

    功能特点:
    - 支持控制台和文件双重输出
    - 文件日志按天自动轮转
    - 自动保留最近15天的日志文件
    - 跨平台支持（包括Windows）
    - 通过配置文件设置日志参数

    示例:
        >>> from stock_collector.utils.Logger import Logger
        >>> log = Logger('my_app')
        >>> log.info('这是一条日志消息')
    """

    def __init__(
        self,
        name: Optional[str] = None,
        level: Optional[int] = None,
        stream: Optional[bool] = None,
        file: Optional[bool] = None,
        log_path: Optional[Path] = None,
    ) -> None:
        """
        初始化日志记录器.

        Args:
            name: 日志记录器名称（用于文件命名），如果为 None 则使用配置中的默认名称
            level: 日志级别，如果为 None 则使用配置中的默认级别
            stream: 是否启用控制台输出，如果为 None 则使用配置中的设置
            file: 是否启用文件输出，如果为 None 则使用配置中的设置
            log_path: 日志文件存储路径，如果为 None 则使用配置中的路径

        Raises:
            OSError: 如果无法创建日志目录或文件
        """
        self._logger = get_logger(
            name=name,
            level=level,
            stream=stream,
            file=file,
            log_path=log_path,
        )

    def __getattr__(self, name: str):
        """委托所有属性访问到底层日志记录器."""
        return getattr(self._logger, name)

    def set_level(self, level: int) -> None:
        """
        设置日志级别.

        Args:
            level: 日志级别（如 logging.INFO, logging.DEBUG 等）
        """
        self._logger.setLevel(level)
        # 同时更新所有处理器的级别
        for handler in self._logger.handlers:
            handler.setLevel(level)


def get_default_logger() -> logging.Logger:
    """
    获取默认日志对象（懒加载，线程安全）.

    Returns:
        默认日志记录器对象
    """
    global _dlog
    if _dlog is None:
        with _dlog_lock:
            # 双重检查锁定模式
            if _dlog is None:
                try:
                    _dlog = get_logger()
                except Exception as e:
                    # 如果默认日志对象创建失败，使用标准日志记录器作为后备
                    logging.warning(f"无法创建默认日志对象，使用标准日志记录器: {e}")
                    _dlog = _create_fallback_logger()
    return _dlog


# 向后兼容：创建模块级别的 dlog 对象（代理类，懒加载）
class _DefaultLoggerProxy:
    """默认日志对象的代理类（懒加载）."""

    def __getattr__(self, name: str):
        """委托所有属性访问到底层日志记录器."""
        return getattr(get_default_logger(), name)


# 创建 dlog 代理对象
dlog = _DefaultLoggerProxy()


# 测试代码
if __name__ == "__main__":
    # 测试 get_logger 函数（推荐方式）
    print("=== 测试 get_logger 函数 ===")
    log1 = get_logger("test")
    log1.debug("这是一条调试信息")
    log1.info("这是一条一般信息")
    log1.warning("这是一条警告信息")
    log1.error("这是一条错误信息")
    log1.critical("这是一条严重错误信息")

    # 测试 Logger 类（向后兼容）
    print("\n=== 测试 Logger 类 ===")
    log2 = Logger("test2")
    log2.info("这是来自 Logger 类的消息")

    # 测试默认日志对象
    print("\n=== 测试默认日志对象 ===")
    dlog.info("这是来自默认日志对象的消息")
