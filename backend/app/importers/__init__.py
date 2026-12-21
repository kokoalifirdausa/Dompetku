"""Antarmuka dasar modular dan utilitas umum parser mutasi bank."""

from dataclasses import dataclass
from datetime import date, datetime
import hashlib
import re
from typing import Protocol


@dataclass
class RawStatementRow:
    """Satu baris mutasi bank hasil parsing sebelum ditinjau pengguna."""

    date: date
    description: str
    amount: int  # integer rupiah positif
    tx_type: str  # "masuk" | "keluar"
    raw_line: int


class BankStatementParser(Protocol):
    format_name: str

    def can_parse(self, headers: list[str]) -> bool: ...

    def parse_rows(self, headers: list[str], rows: list[list[str]]) -> list[RawStatementRow]: ...


def compute_import_hash(tx_date: date, amount: int, description: str) -> str:
    """Hash unik (tanggal + nominal + deskripsi normal) untuk deteksi duplikat."""
    norm_desc = re.sub(r"\s+", " ", (description or "").strip().lower())
    payload = f"{tx_date.isoformat()}|{int(amount)}|{norm_desc}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def parse_id_date(raw: str) -> date | None:
    """Parse tanggal format umum mutasi bank Indonesia (DD/MM/YYYY, YYYY-MM-DD, DD-MM-YYYY, dll.)."""
    s = (raw or "").strip().strip('"')
    if not s or s.upper() == "PEND":
        return None
    # Hapus bagian jam jika ada
    s = s.split(" ")[0].strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y", "%d %b %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def parse_rupiah_number(raw: str) -> int | None:
    """Parse nominal angka CSV/Excel Indonesia atau internasional menjadi integer rupiah."""
    if raw is None:
        return None
    s = str(raw).strip().strip('"').upper()
    if not s or s in ("-", "0", "0.00", "0,00"):
        return None
    s = s.replace("RP", "").replace("IDR", "").replace(" ", "")

    # Hilangkan suffix DB/CR jika menempel
    s = re.sub(r"(DB|CR)$", "", s).strip()

    # Format Indonesia: 1.250.000,00 atau Internasional: 1,250,000.00
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").split(",")[0]
        else:
            s = s.replace(",", "").split(".")[0]
    elif "," in s:
        parts = s.split(",")
        if len(parts[-1]) == 2 and len(parts) == 2:
            s = parts[0]
        else:
            s = "".join(parts)
    elif "." in s:
        parts = s.split(".")
        if len(parts[-1]) == 2 and len(parts) == 2:
            s = parts[0]
        else:
            s = "".join(parts)

    s = re.sub(r"[^\d]", "", s)
    if not s:
        return None
    val = int(s)
    return val if val > 0 else None


def find_col(headers: list[str], candidates: tuple[str, ...]) -> int | None:
    low = [h.strip().lower() for h in headers]
    for cand in candidates:
        for idx, h in enumerate(low):
            if cand in h:
                return idx
    return None
