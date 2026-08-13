"""Structured logging setup for Nexora Platform."""

import logging
import sys
from app.core.config import settings

def setup_logging() -> logging.Logger:
    """Configures structured logger for application execution."""
    logger = logging.getLogger("nexora")
    logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
    
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        
    return logger

logger = setup_logging()
