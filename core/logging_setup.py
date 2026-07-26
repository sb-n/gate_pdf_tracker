"""
Rotating file logger under ~/.gate_pdf_tracker/logs/app.log, mirrored to
stderr for WARNING and above (so running `python main.py` from a
terminal still surfaces problems immediately).

This matters specifically because a `--windowed` PyInstaller build has
no visible console at all -- without a log file, an unhandled exception
in a packaged build would just make the app silently vanish with zero
way to diagnose it. See main.py's global excepthook, which logs here
before showing a dialog.
"""

import logging
import logging.handlers
from pathlib import Path

LOG_DIR = Path.home() / ".gate_pdf_tracker" / "logs"
LOG_PATH = LOG_DIR / "app.log"

_configured = False


def setup_logging(log_path: Path = None) -> logging.Logger:
    global _configured
    logger = logging.getLogger("gate_pyq_viewer")

    if _configured:
        return logger

    log_path = log_path or LOG_PATH
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.handlers.RotatingFileHandler(
            log_path, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        logger.addHandler(file_handler)
    except OSError:
        pass  # e.g. read-only filesystem -- fall back to console-only below

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    logger.addHandler(console_handler)

    logger.setLevel(logging.INFO)
    _configured = True
    return logger
