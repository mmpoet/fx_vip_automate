import logging
import logging.config
from pathlib import Path
from uuid import uuid4


class RunContextFilter(logging.Filter):
    def __init__(self, run_id: str):
        super().__init__()
        self.run_id = run_id

    def filter(self, record: logging.LogRecord) -> bool:
        record.run_id = self.run_id
        return True


def setup_logging(level: str = "INFO") -> str:
    run_id = uuid4().hex[:8]
    log_dir = Path.cwd() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "filters": {
                "run_context": {
                    "()": "fx_vip_automate.log_setup.RunContextFilter",
                    "run_id": run_id,
                }
            },
            "formatters": {
                "standard": {
                    "format": "%(asctime)s %(levelname)s [%(name)s] [run=%(run_id)s] %(message)s",
                    "datefmt": "%Y-%m-%d %H:%M:%S",
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "level": level.upper(),
                    "formatter": "standard",
                    "filters": ["run_context"],
                },
                "file": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "level": "DEBUG",
                    "formatter": "standard",
                    "filters": ["run_context"],
                    "filename": str(log_dir / "fx_vip_automate.log"),
                    "maxBytes": 1048576,
                    "backupCount": 5,
                    "encoding": "utf-8",
                    "delay": True,
                },
            },
            "root": {
                "level": "DEBUG",
                "handlers": ["console", "file"],
            },
        }
    )
    logging.captureWarnings(True)
    return run_id
