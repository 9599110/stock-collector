"""Auto-configure `src/` on sys.path for local runs.

This enables running commands like:
- `python3 -c "import stock_collector"`
from the repository root without manually exporting PYTHONPATH.

Python imports `sitecustomize` automatically (if found on sys.path) during startup.
"""

from __future__ import annotations

import sys
from pathlib import Path


def _ensure_src_on_syspath() -> None:
    repo_root = Path(__file__).resolve().parent
    src = repo_root / "src"
    if src.is_dir() and str(src) not in sys.path:
        sys.path.insert(0, str(src))


_ensure_src_on_syspath()

