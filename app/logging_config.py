import logging
import re
import sys
from functools import cache
from pathlib import Path
from traceback import walk_tb

import structlog
from structlog.typing import EventDict, WrappedLogger

_SENSITIVE_FIELDS = {"password", "token", "api_key", "authorization", "secret"}
_SAFE_IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,64}")


def is_safe_identifier(value: str) -> bool:
    return _SAFE_IDENTIFIER.fullmatch(value) is not None


def safe_device_id(device_id: str | None) -> str:
    return device_id if device_id is not None and is_safe_identifier(device_id) else "***"


def redact_sensitive_fields(
    _logger: WrappedLogger, _method_name: str, event_dict: EventDict
) -> EventDict:
    for name in event_dict:
        if name.casefold() in _SENSITIVE_FIELDS:
            event_dict[name] = "***"
    return event_dict


def _format_safe_exception(
    _logger: WrappedLogger, _method_name: str, event_dict: EventDict
) -> EventDict:
    exc_info = event_dict.pop("exc_info", None)
    if not exc_info:
        return event_dict

    if isinstance(exc_info, BaseException):
        exception_type, traceback = type(exc_info), exc_info.__traceback__
    elif isinstance(exc_info, tuple):
        exception_type, _, traceback = exc_info
    else:
        exception_type, _, traceback = sys.exc_info()

    if exception_type is not None:
        event_dict["error_type"] = exception_type.__name__
        # Walk frames without rendering exception messages, source code, or locals.
        event_dict["stack_trace"] = [
            {
                "file": Path(frame.f_code.co_filename).name,
                "function": frame.f_code.co_name,
                "line": line,
            }
            for frame, line in walk_tb(traceback)
        ]
    return event_dict


class _StdoutHandler(logging.StreamHandler):
    def emit(self, record: logging.LogRecord) -> None:
        self.stream = sys.stdout
        super().emit(record)


@cache
def configure_logging() -> None:
    logger = logging.getLogger("netpulse")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    handler = _StdoutHandler()
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.contextvars.merge_contextvars,
                structlog.stdlib.add_log_level,
                structlog.processors.TimeStamper(fmt="iso", utc=True),
                _format_safe_exception,
                redact_sensitive_fields,
                structlog.processors.JSONRenderer(),
            ],
        )
    )
    logger.addHandler(handler)

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=logging.getLogger,
        wrapper_class=structlog.stdlib.BoundLogger,
    )
