"""Central logging. Errors are remembered so you can ask: 'what went wrong?'"""
import logging, logging.handlers
from . import config

log = logging.getLogger("jarvis")
state = {"last_error": ""}


class _Remember(logging.Handler):
    def emit(self, record):
        if record.levelno >= logging.ERROR:
            state["last_error"] = record.getMessage()


if not log.handlers:
    log.setLevel(logging.INFO)
    fh = logging.handlers.RotatingFileHandler(config.LOG_DIR / "jarvis.log", maxBytes=500_000,
                                              backupCount=3, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(fh)
    log.addHandler(_Remember())
