"""Konfigurasi logging aplikasi Receh ke console dan file rotasi."""

import logging
from logging.handlers import RotatingFileHandler

from app.core.config import DATA_DIR


def setup_logging() -> None:
    """Inisialisasi logging terstruktur tanpa mencatat kredensial rahasia."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    log_file = DATA_DIR / "receh.log"

    root = logging.getLogger()
    if getattr(root, "_receh_configured", False):
        return

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=2 * 1024 * 1024,  # 2 MB
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.WARNING)
    file_handler.setFormatter(formatter)

    root.setLevel(logging.INFO)
    root.addHandler(console_handler)
    root.addHandler(file_handler)

    # Kurangi noise log HTTP agar token bot tidak pernah muncul di URL log httpx
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    root._receh_configured = True  # type: ignore[attr-defined]
