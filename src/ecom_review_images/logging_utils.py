"""日志工具。"""

from __future__ import annotations

import logging


def setup_logging(verbose: bool = False) -> None:
    """初始化中文友好的控制台日志。"""

    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
