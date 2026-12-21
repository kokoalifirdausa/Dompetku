"""Parser mutasi rekening BCA (CSV/Excel KlikBCA & myBCA)."""

import re

from app.importers import RawStatementRow, find_col, parse_id_date, parse_rupiah_number


class BCAParser:
    format_name = "bca"

    def can_parse(self, headers: list[str]) -> bool:
        joined = " ".join(h.lower() for h in headers)
        return "keterangan" in joined and ("jumlah" in joined or "mutasi" in joined)

    def parse_rows(self, headers: list[str], rows: list[list[str]]) -> list[RawStatementRow]:
        date_idx = find_col(headers, ("tanggal", "tgl"))
        desc_idx = find_col(headers, ("keterangan", "deskripsi", "uraian"))
        amount_idx = find_col(headers, ("jumlah", "mutasi", "nominal"))
        type_idx = find_col(headers, ("db/cr", "cr/db", "jenis", "tipe"))

        if date_idx is None or desc_idx is None or amount_idx is None:
            return []

        parsed: list[RawStatementRow] = []
        for line_no, row in enumerate(rows, start=2):
            if max(date_idx, desc_idx, amount_idx) >= len(row):
                continue
            tx_date = parse_id_date(row[date_idx])
            if tx_date is None:
                continue
            desc = re.sub(r"\s+", " ", (row[desc_idx] or "").strip())
            raw_amt = str(row[amount_idx] or "").strip()
            amount = parse_rupiah_number(raw_amt)
            if not amount:
                continue

            # Deteksi DB (keluar) vs CR (masuk)
            marker = ""
            if type_idx is not None and type_idx < len(row):
                marker = str(row[type_idx] or "").upper()
            combined = f"{raw_amt.upper()} {marker}"
            tx_type = "masuk" if "CR" in combined or "KREDIT" in combined else "keluar"

            parsed.append(
                RawStatementRow(
                    date=tx_date,
                    description=desc,
                    amount=amount,
                    tx_type=tx_type,
                    raw_line=line_no,
                )
            )
        return parsed
