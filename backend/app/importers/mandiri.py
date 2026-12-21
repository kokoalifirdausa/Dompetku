"""Parser mutasi rekening Bank Mandiri (kolom Debit & Kredit terpisah)."""

import re

from app.importers import RawStatementRow, find_col, parse_id_date, parse_rupiah_number


class MandiriParser:
    format_name = "mandiri"

    def can_parse(self, headers: list[str]) -> bool:
        joined = " ".join(h.lower() for h in headers)
        has_debit = "debit" in joined or "debet" in joined
        has_credit = "credit" in joined or "kredit" in joined
        return has_debit and has_credit

    def parse_rows(self, headers: list[str], rows: list[list[str]]) -> list[RawStatementRow]:
        date_idx = find_col(headers, ("posting date", "tanggal", "tgl", "date"))
        desc_idx = find_col(headers, ("remark", "keterangan", "uraian", "deskripsi", "description"))
        debit_idx = find_col(headers, ("debit", "debet"))
        credit_idx = find_col(headers, ("kredit", "credit"))

        if date_idx is None or desc_idx is None or debit_idx is None or credit_idx is None:
            return []

        parsed: list[RawStatementRow] = []
        for line_no, row in enumerate(rows, start=2):
            if max(date_idx, desc_idx, debit_idx, credit_idx) >= len(row):
                continue
            tx_date = parse_id_date(row[date_idx])
            if tx_date is None:
                continue
            desc = re.sub(r"\s+", " ", (row[desc_idx] or "").strip())
            debit = parse_rupiah_number(row[debit_idx])
            credit = parse_rupiah_number(row[credit_idx])

            if credit and not debit:
                parsed.append(
                    RawStatementRow(
                        date=tx_date,
                        description=desc,
                        amount=credit,
                        tx_type="masuk",
                        raw_line=line_no,
                    )
                )
            elif debit:
                parsed.append(
                    RawStatementRow(
                        date=tx_date,
                        description=desc,
                        amount=debit,
                        tx_type="keluar",
                        raw_line=line_no,
                    )
                )
        return parsed
