"""Layanan backup otomatis harian SQLite (simpan 14 terakhir) dan restore aman."""

import logging
from pathlib import Path
import sqlite3

from app.core.config import BACKUPS_DIR, DEFAULT_DB_PATH, get_settings
from app.core.database import engine
from app.core.timezone import now_jakarta

logger = logging.getLogger(__name__)
MAX_BACKUPS = 14


def get_active_db_path() -> Path:
    """Ambil path file SQLite aktif dari konfigurasi."""
    url = get_settings().resolved_database_url
    if url.startswith("sqlite:///"):
        raw = url.replace("sqlite:///", "", 1)
        if raw != ":memory:":
            return Path(raw)
    return DEFAULT_DB_PATH


def _sqlite_copy(src_path: Path, dst_path: Path) -> None:
    """Salin database SQLite secara konsisten memakai API backup bawaan sqlite3."""
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(str(src_path))
    dst_conn = sqlite3.connect(str(dst_path))
    try:
        src_conn.backup(dst_conn)
    finally:
        # Tutup eksplisit agar handle file dilepas di Windows
        dst_conn.close()
        src_conn.close()


def prune_old_backups(backups_dir: Path = BACKUPS_DIR, keep: int = MAX_BACKUPS) -> int:
    """Hapus backup lama sehingga hanya `keep` file receh_*.db terbaru yang tersimpan."""
    if not backups_dir.exists():
        return 0
    files = sorted(
        backups_dir.glob("receh_*.db"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    removed = 0
    for old_file in files[keep:]:
        try:
            old_file.unlink()
            removed += 1
        except OSError as exc:
            logger.warning("Gagal menghapus backup lama %s: %s", old_file.name, exc)
    return removed


def create_backup(
    db_path: Path | None = None,
    backups_dir: Path = BACKUPS_DIR,
    prefix: str = "receh",
    keep: int = MAX_BACKUPS,
) -> Path:
    """Buat backup baru dari database SQLite aktif dan lakukan rotasi otomatis."""
    source = db_path or get_active_db_path()
    if not source.exists():
        raise FileNotFoundError(f"File database tidak ditemukan: {source}")

    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = now_jakarta().strftime("%Y%m%d_%H%M%S")
    dest = backups_dir / f"{prefix}_{stamp}.db"
    counter = 1
    while dest.exists():
        dest = backups_dir / f"{prefix}_{stamp}_{counter}.db"
        counter += 1

    _sqlite_copy(source, dest)
    if prefix == "receh":
        prune_old_backups(backups_dir=backups_dir, keep=keep)
    logger.info("Backup database berhasil dibuat: %s", dest.name)
    return dest


def list_backups(backups_dir: Path = BACKUPS_DIR) -> list[dict]:
    """Kembalikan daftar file backup di folder backups/ dari yang terbaru."""
    if not backups_dir.exists():
        return []
    items = []
    for path in sorted(backups_dir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True):
        stat = path.stat()
        items.append(
            {
                "filename": path.name,
                "size_bytes": stat.st_size,
                "modified_at": stat.st_mtime,
            }
        )
    return items


def resolve_backup_file(filename: str, backups_dir: Path = BACKUPS_DIR) -> Path:
    """Validasi nama file backup agar aman dari path traversal."""
    if not filename or "/" in filename or "\\" in filename or ".." in filename or not filename.endswith(".db"):
        raise ValueError("Nama file backup tidak valid.")
    target = (backups_dir / filename).resolve()
    if not str(target).startswith(str(backups_dir.resolve())) or not target.is_file():
        raise FileNotFoundError("File backup tidak ditemukan.")
    return target


def restore_backup(
    filename: str,
    db_path: Path | None = None,
    backups_dir: Path = BACKUPS_DIR,
) -> Path:
    """Pulihkan database dari file backup (dengan backup pengaman sebelum overwrite)."""
    backup_file = resolve_backup_file(filename, backups_dir=backups_dir)
    target = db_path or get_active_db_path()

    # Buat cadangan pengaman terlebih dahulu sebelum menimpa DB aktif
    safety: Path | None = None
    if target.exists():
        safety = create_backup(db_path=target, backups_dir=backups_dir, prefix="pre_restore")

    # Tutup pool koneksi aktif agar restore berjalan bersih
    if db_path is None:
        engine.dispose()

    _sqlite_copy(backup_file, target)
    logger.warning("Database dipulihkan dari backup: %s", backup_file.name)
    return safety or backup_file
