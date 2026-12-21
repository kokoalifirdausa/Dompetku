"""Endpoint impor mutasi bank (CSV/Excel BCA & Mandiri, pratinjau, duplikat, saran transfer, revert)."""

from datetime import date as dt_date
import json
import re

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.bot.parser import _guess_category
from app.core.database import get_db
from app.core.timezone import now_jakarta
from app.importers import compute_import_hash
from app.importers.registry import auto_parse_statement, parse_with_mapping
from app.models import Category, ImportBatch, Transaction, Wallet
from app.schemas.entities import ImportBatchCreate, ImportBatchOut

router = APIRouter(prefix="/import-batches", tags=["Impor Mutasi"])


class ImportPreviewRow(BaseModel):
    row_index: int
    date: dt_date
    description: str
    amount: int
    type: str  # masuk | keluar | transfer
    category_id: int | None = None
    category_name: str | None = None
    is_duplicate: bool = False
    duplicate_reason: str | None = None
    import_hash: str
    suggested_transfer_wallet_id: int | None = None
    suggested_transfer_wallet_name: str | None = None


class ImportPreviewResponse(BaseModel):
    filename: str
    detected_format: str
    headers: list[str]
    sample_raw_rows: list[list[str]]
    rows: list[ImportPreviewRow]
    duplicate_count: int
    transfer_suggestion_count: int


class ImportCommitRow(BaseModel):
    date: dt_date
    description: str = ""
    amount: int = Field(..., gt=0, strict=True)
    type: str  # masuk | keluar | transfer
    category_id: int | None = None
    to_wallet_id: int | None = None
    import_hash: str


class ImportCommitRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    bank_format: str = Field(default="lainnya", max_length=40)
    wallet_id: int
    total_rows: int = Field(default=0, ge=0, strict=True)
    rows: list[ImportCommitRow]


def _suggest_transfer_wallet(
    description: str,
    source_wallet_id: int,
    wallets: list[Wallet],
) -> Wallet | None:
    """Deteksi apakah deskripsi mutasi merujuk ke dompet lain milik pengguna."""
    low = (description or "").lower()
    if not low:
        return None
    for w in sorted(wallets, key=lambda x: len(x.name), reverse=True):
        if w.id == source_wallet_id:
            continue
        pattern = re.compile(rf"(?<!\w){re.escape(w.name.lower())}(?!\w)")
        if pattern.search(low):
            return w
    return None


@router.get("", response_model=list[ImportBatchOut])
def list_import_batches(db: Session = Depends(get_db)) -> list[ImportBatchOut]:
    return list(
        db.scalars(select(ImportBatch).order_by(ImportBatch.created_at.desc())).all()
    )


@router.post("", response_model=ImportBatchOut, status_code=status.HTTP_201_CREATED)
def create_import_batch(
    payload: ImportBatchCreate,
    db: Session = Depends(get_db),
) -> ImportBatchOut:
    batch = ImportBatch(**payload.model_dump())
    db.add(batch)
    db.commit()
    db.refresh(batch)
    return batch


@router.post("/preview", response_model=ImportPreviewResponse)
async def preview_import(
    file: UploadFile = File(...),
    wallet_id: int = Form(...),
    bank_format: str = Form("auto"),
    column_mapping: str | None = Form(None),
    db: Session = Depends(get_db),
) -> ImportPreviewResponse:
    wallet = db.get(Wallet, wallet_id)
    if not wallet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dompet tidak ditemukan")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File kosong.")

    filename = file.filename or "mutasi.csv"
    detected_format, headers, raw_rows, parsed_rows = auto_parse_statement(
        filename, content, preferred_format=bank_format
    )

    # Jika pengguna mengirim pemetaan kolom kustom, gunakan itu
    if column_mapping:
        try:
            mapping = json.loads(column_mapping)
            parsed_rows = parse_with_mapping(
                raw_rows,
                date_col=int(mapping["date_col"]),
                desc_col=int(mapping["desc_col"]),
                amount_col=int(mapping["amount_col"]) if mapping.get("amount_col") is not None else None,
                type_col=int(mapping["type_col"]) if mapping.get("type_col") is not None else None,
                debit_col=int(mapping["debit_col"]) if mapping.get("debit_col") is not None else None,
                credit_col=int(mapping["credit_col"]) if mapping.get("credit_col") is not None else None,
            )
            detected_format = "kustom"
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Pemetaan kolom tidak valid: {exc}",
            )

    wallets = list(db.scalars(select(Wallet).where(Wallet.is_archived.is_(False))).all())
    categories = list(db.scalars(select(Category)).all())
    existing_hashes = {
        h
        for h in db.scalars(
            select(Transaction.import_hash).where(
                Transaction.deleted_at.is_(None),
                Transaction.import_hash.is_not(None),
            )
        ).all()
        if h
    }

    seen_in_file: set[str] = set()
    preview_rows: list[ImportPreviewRow] = []
    duplicate_count = 0
    transfer_suggestion_count = 0

    for idx, row in enumerate(parsed_rows):
        h = compute_import_hash(row.date, row.amount, row.description)
        is_dup = False
        dup_reason = None
        if h in existing_hashes:
            is_dup = True
            dup_reason = "Sudah ada di database"
            duplicate_count += 1
        elif h in seen_in_file:
            is_dup = True
            dup_reason = "Duplikat di dalam file"
            duplicate_count += 1
        seen_in_file.add(h)

        cat = _guess_category(db, row.description, row.tx_type, categories)
        suggested_wallet = _suggest_transfer_wallet(row.description, wallet.id, wallets)
        if suggested_wallet is not None:
            transfer_suggestion_count += 1

        preview_rows.append(
            ImportPreviewRow(
                row_index=idx,
                date=row.date,
                description=row.description,
                amount=row.amount,
                type=row.tx_type,
                category_id=cat.id if cat else None,
                category_name=cat.name if cat else None,
                is_duplicate=is_dup,
                duplicate_reason=dup_reason,
                import_hash=h,
                suggested_transfer_wallet_id=suggested_wallet.id if suggested_wallet else None,
                suggested_transfer_wallet_name=suggested_wallet.name if suggested_wallet else None,
            )
        )

    return ImportPreviewResponse(
        filename=filename,
        detected_format=detected_format,
        headers=headers,
        sample_raw_rows=raw_rows[:5],
        rows=preview_rows,
        duplicate_count=duplicate_count,
        transfer_suggestion_count=transfer_suggestion_count,
    )


@router.post("/commit", response_model=ImportBatchOut, status_code=status.HTTP_201_CREATED)
def commit_import(
    payload: ImportCommitRequest,
    db: Session = Depends(get_db),
) -> ImportBatchOut:
    wallet = db.get(Wallet, payload.wallet_id)
    if not wallet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dompet tidak ditemukan")

    if not payload.rows:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tidak ada baris yang dipilih untuk diimpor.")

    batch = ImportBatch(
        filename=payload.filename,
        bank_format=payload.bank_format,
        total_rows=payload.total_rows or len(payload.rows),
        imported_rows=0,
        skipped_rows=max((payload.total_rows or len(payload.rows)) - len(payload.rows), 0),
        status="completed",
    )
    db.add(batch)
    db.flush()

    imported = 0
    for row in payload.rows:
        if row.type not in ("masuk", "keluar", "transfer"):
            continue
        to_wallet_id = row.to_wallet_id if row.type == "transfer" else None
        category_id = None if row.type == "transfer" else row.category_id
        if row.type == "transfer" and (not to_wallet_id or to_wallet_id == wallet.id):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Transaksi transfer wajib memiliki dompet tujuan berbeda.",
            )
        tx = Transaction(
            date=row.date,
            type=row.type,
            amount=row.amount,
            wallet_id=wallet.id,
            to_wallet_id=to_wallet_id,
            category_id=category_id,
            note=row.description.strip(),
            source="impor",
            import_batch_id=batch.id,
            import_hash=row.import_hash,
        )
        db.add(tx)
        imported += 1

    batch.imported_rows = imported
    db.commit()
    db.refresh(batch)
    return batch


@router.post("/{batch_id}/revert", response_model=ImportBatchOut)
def revert_import_batch(batch_id: int, db: Session = Depends(get_db)) -> ImportBatchOut:
    """Membatalkan seluruh transaksi dalam satu batch impor via soft delete."""
    batch = db.get(ImportBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch impor tidak ditemukan")
    if batch.status == "reverted":
        return batch
    now = now_jakarta()
    txs = db.scalars(
        select(Transaction).where(
            Transaction.import_batch_id == batch.id,
            Transaction.deleted_at.is_(None),
        )
    ).all()
    for tx in txs:
        tx.deleted_at = now
    batch.status = "reverted"
    batch.reverted_at = now
    db.commit()
    db.refresh(batch)
    return batch
