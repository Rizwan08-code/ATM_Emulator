"""
logger.py
=========
Centralised logging configuration for the ATM Simulation System.

Every module in the project uses get_logger() so that log records
are formatted uniformly and written both to the console (for developers)
and to a rotating file located inside logs/atm.log.

The rotating handler keeps the last five files of 512 KB each, which is
more than enough for the demo but demonstrates a real production
practice: never let log files grow unboundedly.
"""

import logging
import os
from logging.handlers import RotatingFileHandler

# Project root directory
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Logs directory
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)

# Log file path
LOG_FILE = os.path.join(LOG_DIR, "atm.log")

# Logging format
LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)-15s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def get_logger(name: str) -> logging.Logger:
    """
    Return a configured logger instance.

    The logger is configured only once. Subsequent calls with the same
    name return the existing logger.
    """
    logger = logging.getLogger(name)

    # Prevent duplicate handlers
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    formatter = logging.Formatter(
        fmt=LOG_FORMAT,
        datefmt=DATE_FORMAT
    )

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    # Rotating file handler
    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=512 * 1024,   # 512 KB
        backupCount=5,
        encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    logger.propagate = False

    return logger
