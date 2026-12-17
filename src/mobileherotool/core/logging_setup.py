"""Logging configuration with sensitive identifier masking and safe shutdown."""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

from mobileherotool import APP_NAME

_IMEI_PATTERN = re.compile(r"\b(\d{4})\d{7,8}(\d{3,4})\b")
_SECRET_KV_PATTERN = re.compile(
    r"(?i)\b(password|passwd|token|secret|api_key|apikey)\s*([=:])\s*([^\s,;]+)"
)


def mask_sensitive_text(text: str) -> str:
    """Mask sensitive identifiers (IMEI-like numbers, tokens, passwords) in text."""
    masked = _IMEI_PATTERN.sub(r"\1*******\2", text)
    masked = _SECRET_KV_PATTERN.sub(r"\1\2***", masked)
    return masked


class SensitiveDataFilter(logging.Filter):
    """Logging filter that masks sensitive identifiers before records are emitted."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = mask_sensitive_text(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    mask_sensitive_text(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: mask_sensitive_text(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def setup_logging(
    log_dir: Path,
    *,
    log_level: str = "INFO",
    console: bool = True,
    logger_name: str = "mobileherotool",
) -> logging.Logger:
    """Configure rotating file and optional console logging."""
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"{APP_NAME.lower()}.log"

    logger = logging.getLogger(logger_name)
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    logger.propagate = False

    # Close any pre-existing handlers to avoid duplicate logs or stale file locks
    for handler in list(logger.handlers):
        handler.flush()
        handler.close()
        logger.removeHandler(handler)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    sensitive_filter = SensitiveDataFilter()

    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(sensitive_filter)
    logger.addHandler(file_handler)

    if console:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.addFilter(sensitive_filter)
        logger.addHandler(console_handler)

    return logger


def shutdown_logging(logger_name: str = "mobileherotool") -> None:
    """Flush and close all handlers attached to the application logger."""
    logger = logging.getLogger(logger_name)
    for handler in list(logger.handlers):
        try:
            handler.flush()
            handler.close()
        finally:
            logger.removeHandler(handler)
