"""
===================================================
  LOGGER UTILITY
===================================================
Sets up a consistent logger that writes to both
the terminal (console) and a log file simultaneously.
Used by every other module in the project.
"""

import logging
import os
from datetime import datetime
from config.settings import LOG_FILE


def get_logger(name: str) -> logging.Logger:
    """
    Create and return a named logger.
    
    Args:
        name: Usually __name__ from the calling module.
    
    Returns:
        A configured logging.Logger instance.
    """
    # Create output directory if it doesn't exist yet
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

    logger = logging.getLogger(name)

    # Avoid adding duplicate handlers if logger already configured
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    # ── Console handler: shows INFO and above in terminal ──
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_format = logging.Formatter(
        "%(asctime)s  [%(levelname)s]  %(message)s",
        datefmt="%H:%M:%S"
    )
    console_handler.setFormatter(console_format)

    # ── File handler: saves everything (DEBUG+) to log file ──
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_format = logging.Formatter(
        "%(asctime)s  [%(levelname)-8s]  %(name)s  →  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(file_format)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger
