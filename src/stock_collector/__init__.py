"""Stock Collector package."""

from importlib import metadata

from . import constants

__all__ = ["__version__", "constants"]

try:
    __version__ = metadata.version("stock-collector")
except metadata.PackageNotFoundError:  # pragma: no cover
    __version__ = "0.0.0"
