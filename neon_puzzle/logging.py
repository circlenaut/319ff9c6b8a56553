"""Session-based structured logging with structlog."""

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import structlog


def setup_logging(log_dir: str = "logs") -> Path:
    """Configure structlog with both console and file output.

    Returns the path to the session log file.
    """
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    session_file = log_path / f"session_{timestamp}.jsonl"

    file_handle = open(session_file, "a")

    def file_writer_factory():
        return file_handle

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.dev.ConsoleRenderer()
            if sys.stderr.isatty()
            else structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            int(os.environ.get("LOG_LEVEL", "0"))
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Also write JSON lines to the session file
    _file_logger = structlog.PrintLoggerFactory(file=file_handle)

    return session_file, file_handle


def get_file_logger(file_handle):
    """Get a logger that writes JSON to the session file."""
    return structlog.wrap_logger(
        structlog.PrintLogger(file=file_handle),
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
    )
