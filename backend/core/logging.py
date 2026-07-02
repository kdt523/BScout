"""
B Scout — Structured Logging
JSON-formatted logs with correlation ID support.
"""
from __future__ import annotations

import logging
import sys
import time
import uuid
from contextvars import ContextVar
from typing import Any

import structlog

# ---------------------------------------------------------------------------
# Context variable for correlation IDs
# ---------------------------------------------------------------------------
correlation_id_var: ContextVar[str] = ContextVar("correlation_id", default="")


def get_correlation_id() -> str:
    return correlation_id_var.get() or str(uuid.uuid4())


def set_correlation_id(cid: str) -> None:
    correlation_id_var.set(cid)


# ---------------------------------------------------------------------------
# Structlog processors
# ---------------------------------------------------------------------------
def add_correlation_id(logger: Any, method: str, event_dict: dict) -> dict:  # noqa: ARG001
    event_dict["correlation_id"] = get_correlation_id()
    return event_dict


def add_timestamp(logger: Any, method: str, event_dict: dict) -> dict:  # noqa: ARG001
    event_dict["timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return event_dict


# ---------------------------------------------------------------------------
# Configure structlog
# ---------------------------------------------------------------------------
def configure_logging(debug: bool = False) -> None:
    level = logging.DEBUG if debug else logging.INFO

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
    )

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            add_timestamp,
            add_correlation_id,
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Quiet noisy third-party loggers
    for noisy in [
        "httpx", "httpcore", "asyncio", "multipart",
        "websockets", "websockets.client", "thenvoi_rest",
        # Suppress Band/Thenvoi SDK heartbeat spam
        "thenvoi", "thenvoi.core", "thenvoi.core.client",
        "thenvoi.core.protocol", "thenvoi.core.runtime",
        "band", "phoenix_channels",
    ]:
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str = __name__) -> structlog.stdlib.BoundLogger:
    """Return a named structlog logger."""
    return structlog.get_logger(name)


# Module-level logger
logger = get_logger("bscout")
