"""
StartupLens — Structured JSON logger factory (RISK-07).

All logs are emitted as JSON for SIEM ingestion.
Log files are written to the configured log directory.
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path


class JSONFormatter(logging.Formatter):
    """Format log records as single-line JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj: dict = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
        }

        # If the message is already a dict, merge it; otherwise use as string
        if isinstance(record.msg, dict):
            log_obj.update(record.msg)
        else:
            log_obj["message"] = self.formatMessage(record)

        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_obj, ensure_ascii=False)


def setup_logger(name: str, log_dir: str) -> logging.Logger:
    """
    Create a structured JSON logger writing to both stdout and a rotating file.

    Args:
        name: Logger name (e.g. "startuplens.main")
        log_dir: Directory for log files

    Returns:
        Configured Logger instance
    """
    Path(log_dir).mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    if logger.handlers:
        return logger  # Already configured

    formatter = JSONFormatter()

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler — one log file per service
    log_file = os.path.join(log_dir, f"{name.replace('.', '_')}.log")
    file_handler = logging.FileHandler(log_file)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
