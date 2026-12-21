"""Utilitas ekspor transaksi ke CSV, Excel (.xlsx), dan PDF berbahasa Indonesia."""

import csv
import io

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.timezone import format_rupiah, today_jakarta
from app.models import Transaction

HEADERS = ["Tanggal", "Jenis", "Kategori", "Dompet", "Dompet Tujuan", "Nominal (Rp)", "Catatan", "Sumber"]


def _type_label(tx_type: str) -> str:
    if tx_type == "masuk":
        return "Pemasukan"
    if tx_type == "keluar":
        return "Pengeluaran"
    return "Transfer"


def _tx_to_row(tx: Transaction) -> list:
    return [
        tx.date.isoformat(),
        _type_label(tx.type),
        tx.category.name if tx.category else "-",
        tx.wallet.name if tx.wallet else "-",
        tx.to_wallet.name if tx.to_wallet else "-",
        int(tx.amount),
        tx.note or "",
        tx.source,
    ]


def build_transactions_csv(transactions: list[Transaction]) -> bytes:
    """Bangun file CSV dengan UTF-8 BOM agar dibuka rapi di Microsoft Excel."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADERS)
    for tx in transactions:
        writer.writerow(_tx_to_row(tx))
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def build_transactions_xlsx(transactions: list[Transaction]) -> bytes:
    """Bangun file Excel (.xlsx) dengan header bergaya dan format angka ribuan."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Riwayat Transaksi"

    ws.append(HEADERS)
    header_fill = PatternFill(start_color="173326", end_color="173326", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for col_idx in range(1, len(HEADERS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for tx in transactions:
        ws.append(_tx_to_row(tx))
        ws.cell(row=ws.max_row, column=6).number_format = "#,##0"

    widths = [13, 14, 18, 16, 16, 16, 36, 12]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[chr(64 + idx)].width = width

    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()


def build_transactions_pdf(transactions: list[Transaction], title: str = "Riwayat Transaksi Receh") -> bytes:
    """Bangun file PDF lanskap berisi tabel transaksi dan ringkasan total."""
    output = io.BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=landscape(A4),
        leftMargin=28,
        rightMargin=28,
        topMargin=28,
        bottomMargin=28,
    )
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b>{title}</b>", styles["Title"]),
        Paragraph(f"Dicetak: {today_jakarta().isoformat()} (Asia/Jakarta) — Total {len(transactions)} transaksi", styles["Normal"]),
        Spacer(1, 12),
    ]

    total_in = sum(int(t.amount) for t in transactions if t.type == "masuk")
    total_out = sum(int(t.amount) for t in transactions if t.type == "keluar")
    elements.append(
        Paragraph(
            f"Total Pemasukan: <b>{format_rupiah(total_in)}</b> &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"Total Pengeluaran: <b>{format_rupiah(total_out)}</b> &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"Selisih: <b>{format_rupiah(total_in - total_out)}</b>",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 10))

    data = [HEADERS]
    for tx in transactions:
        row = _tx_to_row(tx)
        row[5] = format_rupiah(tx.amount)
        data.append(row)

    table = Table(data, repeatRows=1, colWidths=[68, 72, 90, 82, 82, 88, 220, 58])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173326")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (5, 1), (5, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6f4")]),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5d0")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    return output.getvalue()
