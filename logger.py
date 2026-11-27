"""
日志模块
"""

import logging
import os
import sys
from datetime import datetime


def setup_logger(config: dict) -> logging.Logger:
    """设置日志"""
    log_config = config.get("logging", {})
    level_str = log_config.get("level", "INFO")
    level = getattr(logging, level_str, logging.INFO)
    log_file = log_config.get("file", "logs/agent.log")
    console = log_config.get("console", True)

    # 确保日志目录存在
    os.makedirs(os.path.dirname(log_file), exist_ok=True)

    # 创建 logger
    logger = logging.getLogger("zmxy_agent")
    logger.setLevel(level)
    logger.handlers.clear()

    # 日志格式
    fmt = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 文件 handler
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(level)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    # 控制台 handler
    if console:
        ch = logging.StreamHandler(sys.stdout)
        ch.setLevel(level)
        ch.setFormatter(fmt)
        logger.addHandler(ch)

    return logger
