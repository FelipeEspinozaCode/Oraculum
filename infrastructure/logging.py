from __future__ import annotations

import logging
from typing import Optional


def _redact_query(value):
    if isinstance(value, str) and "?" in value:
        path, _ = value.split("?", 1)
        return f"{path}?<redacted>"
    return value


class QueryStringRedactionFilter(logging.Filter):
    """Elimina la query string de los registros de acceso HTTP."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(_redact_query(arg) for arg in record.args)
        elif isinstance(record.args, dict):
            record.args = {
                key: _redact_query(value) for key, value in record.args.items()
            }
        if isinstance(record.msg, str) and "?" in record.msg:
            record.msg = _redact_query(record.msg)
        return True


def install_access_log_redaction() -> None:
    """Instala la redacción en el logger de acceso de Uvicorn (idempotente)."""
    access_logger = logging.getLogger("uvicorn.access")
    if not any(
        isinstance(existing, QueryStringRedactionFilter)
        for existing in access_logger.filters
    ):
        access_logger.addFilter(QueryStringRedactionFilter())


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    Devuelve un logger configurado de forma estándar para todo el sistema.
    Evita fallos en runtime por imports inexistentes y centraliza el formato.
    """
    logger_name = name or "oraculum"
    logger = logging.getLogger(logger_name)

    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "[%(asctime)s] [%(levelname)s] %(name)s - %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger
