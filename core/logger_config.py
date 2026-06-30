from pathlib import Path
from config.settings import PIPELINE_LOG,LOG_ROTATION,LOG_RETENTION,LOG_LEVEL,LOG_FORMAT
from loguru import logger
import sys

def setup_logger(module_name: str):
    """
    Returns a logger bound to a specific module name.
    All modules write to the same pipeline.log file.
    The module name appears in every log line for easy filtering.

    Usage:
        from config.settings import setup_logger
        logger = setup_logger("PARSER")
        logger.info("PDF Parser started")

    Output:
        2026-06-28 09:30:00 | INFO     | PARSER       | PDF Parser started
    """

    # Remove default loguru handler (stderr) — we control output
    logger.remove()

    # ── File handler — unified pipeline log ──
    logger.add(
        PIPELINE_LOG,
        rotation=LOG_ROTATION,
        retention=LOG_RETENTION,
        level=LOG_LEVEL,
        format=LOG_FORMAT,
        enqueue=True        # thread-safe — important for Streamlit
    )

    # ── Console handler — visible in terminal during dev ──
    logger.add(
        sys.stdout,
        level="INFO",
        format="{time:HH:mm:ss} | {level:<8} | {extra[module]:<12} | {message}",
        colorize=True,
        enqueue=True
    )

    return logger.bind(module=module_name)


