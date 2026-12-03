"""Централизованная настройка логирования проекта."""

import logging
from pathlib import Path

from configs import settings

_LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
_configured = False


def setup_logging() -> None:
    """Настраивает корневой логгер по параметрам из configs/settings.py.

    Повторные вызовы безопасны: обработчики добавляются только один раз.
    """
    global _configured
    if _configured:
        return

    level_name = str(settings.LOG_CONFIG.get("level", "INFO")).upper()
    level = getattr(logging, level_name, logging.INFO)

    log_path = Path(settings.LOG_CONFIG.get("path", "./logs/app.log"))
    log_path.parent.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(_LOG_FORMAT)

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(stream_handler)

    _configured = True


def get_logger(name: str) -> logging.Logger:
    """Возвращает логгер модуля, при необходимости инициализируя логирование."""
    setup_logging()
    return logging.getLogger(name)
