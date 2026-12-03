import logging
import sys
from logging.handlers import RotatingFileHandler
from threading import Lock

from app.core.config import get_settings

_lock = Lock()


def get_logger(name, filename):
    logger = logging.getLogger(name)
    with _lock:
        if not any(isinstance(handler, RotatingFileHandler) for handler in logger.handlers):
            directory = get_settings().LOG_DIR
            directory.mkdir(parents=True, exist_ok=True)
            handlers = [
                RotatingFileHandler(
                    directory / filename, maxBytes=10 * 1024**2, backupCount=5, encoding="utf-8"
                ),
                logging.StreamHandler(sys.stdout),
            ]
            for handler in handlers:
                handler.setFormatter(
                    logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
                )
                logger.addHandler(handler)
            logger.setLevel(logging.INFO)
            logger.propagate = False
    return logger
