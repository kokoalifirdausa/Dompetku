"""Utilitas zona waktu Asia/Jakarta dan pemformatan Rupiah."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

JAKARTA_TZ = ZoneInfo("Asia/Jakarta")


def now_jakarta() -> datetime:
    """Mengembalikan waktu saat ini di zona waktu Asia/Jakarta."""
    return datetime.now(JAKARTA_TZ)


def today_jakarta() -> date:
    """Mengembalikan tanggal hari ini di zona waktu Asia/Jakarta."""
    return now_jakarta().date()


def format_rupiah(amount: int) -> str:
    """Memformat integer rupiah menjadi 'Rp 4.593.660' tanpa desimal."""
    sign = "-" if amount < 0 else ""
    formatted = f"{abs(int(amount)):,}".replace(",", ".")
    return f"{sign}Rp {formatted}"
