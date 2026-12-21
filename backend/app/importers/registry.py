"""Registry parser modular & pembaca file CSV/Excel mutasi bank."""

import csv
import io
import re

from openpyxl import load_workbook

from app.importers import BankStatementParser, RawStatementRow, parse_id_date, parse_rupiah_number
from app.importers.bca import BCAParser
from app.importers.mandiri import MandiriParser

# Tambah parser bank baru cukup mendaftarkannya di daftar ini
PARSERS: list[BankStatementParser] = [
    MandiriParser(),
    BCAParser(),
]


def read_tabular_file(filename: str, content: bytes) -> tuple[list[str], list[list[str]]]:
    """Baca CSV atau Excel (.xlsx) menjadi (headers, rows)."""
    low_name = (filename or "").lower()
    if low_name.endswith(".xlsx") or low_name.endswith(".xlsm"):
        wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
        ws = wb.active
        all_rows = [
            ["" if cell is None else str(cell) for cell in row]
            for row in ws.iter_rows(values_only=True)
        ]
        wb.close()
    else:
        text = content.decode("utf-8-sig", errors="replace")
        # Deteksi delimiter koma atau titik koma otomatis
        sample = text[:2048]
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        all_rows = list(reader)

    # Buang baris kosong di awal sampai menemukan baris header (minimal 3 kolom terisi)
    header_idx = 0
    for idx, row in enumerate(all_rows):
        non_empty = [c.strip() for c in row if str(c).strip()]
        if len(non_empty) >= 3:
            header_idx = idx
            break

    if not all_rows:
        return [], []

    headers = [str(c).strip() for c in all_rows[header_idx]]
    data_rows = [
        [str(c) for c in r]
        for r in all_rows[header_idx + 1 :]
        if any(str(c).strip() for c in r)
    ]
    return headers, data_rows


def parse_with_mapping(
    rows: list[list[str]],
    date_col: int,
    desc_col: int,
    amount_col: int | None = None,
    type_col: int | None = None,
    debit_col: int | None = None,
    credit_col: int | None = None,
) -> list[RawStatementRow]:
    """Parse baris dengan pemetaan kolom kustom dari pengguna."""
    parsed: list[RawStatementRow] = []
    for line_no, row in enumerate(rows, start=2):
        if date_col >= len(row) or desc_col >= len(row):
            continue
        tx_date = parse_id_date(row[date_col])
        if tx_date is None:
            continue
        desc = re.sub(r"\s+", " ", str(row[desc_col] or "").strip())

        if debit_col is not None and credit_col is not None:
            debit = parse_rupiah_number(row[debit_col]) if debit_col < len(row) else None
            credit = parse_rupiah_number(row[credit_col]) if credit_col < len(row) else None
            if credit and not debit:
                parsed.append(RawStatementRow(tx_date, desc, credit, "masuk", line_no))
            elif debit:
                parsed.append(RawStatementRow(tx_date, desc, debit, "keluar", line_no))
            continue

        if amount_col is None or amount_col >= len(row):
            continue
        raw_amt = str(row[amount_col] or "")
        amount = parse_rupiah_number(raw_amt)
        if not amount:
            continue
        marker = str(row[type_col] or "").upper() if (type_col is not None and type_col < len(row)) else ""
        combined = f"{raw_amt.upper()} {marker}"
        tx_type = "masuk" if "CR" in combined or "KREDIT" in combined or "+" in raw_amt else "keluar"
        parsed.append(RawStatementRow(tx_date, desc, amount, tx_type, line_no))
    return parsed


def auto_parse_statement(
    filename: str,
    content: bytes,
    preferred_format: str = "auto",
) -> tuple[str, list[str], list[list[str]], list[RawStatementRow]]:
    """Deteksi format bank otomatis (atau sesuai pilihan) lalu parse baris mutasi."""
    headers, rows = read_tabular_file(filename, content)
    if not headers:
        return "lainnya", [], [], []

    selected: BankStatementParser | None = None
    if preferred_format in ("bca", "mandiri"):
        selected = next((p for p in PARSERS if p.format_name == preferred_format), None)
    if selected is None:
        selected = next((p for p in PARSERS if p.can_parse(headers)), None)

    if selected is not None:
        return selected.format_name, headers, rows, selected.parse_rows(headers, rows)

    return "lainnya", headers, rows, []
