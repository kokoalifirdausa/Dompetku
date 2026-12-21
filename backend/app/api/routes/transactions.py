"""Endpoint CRUD transaksi, pencarian/filter, soft delete, dan undo/restore."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models import Category, Transaction, Wallet
from app.schemas.common import TransactionType
from app.schemas.entities import (
    TransactionCreate,
    TransactionCreateResult,
    TransactionListResponse,
    TransactionOut,
    TransactionUpdate,
)
from app.services.export import (
    build_transactions_csv,
    build_transactions_pdf,
    build_transactions_xlsx,
)
from app.services.finance import (
    create_transaction_with_rules,
    restore_transaction,
    soft_delete_transaction,
    update_transaction_with_rules,
)

router = APIRouter(prefix="/transactions", tags=["Transaksi"])


def _serialize_tx(tx: Transaction) -> TransactionOut:
    return TransactionOut(
        id=tx.id,
        date=tx.date,
        type=tx.type,
        amount=tx.amount,
        wallet_id=tx.wallet_id,
        wallet_name=tx.wallet.name if tx.wallet else None,
        to_wallet_id=tx.to_wallet_id,
        to_wallet_name=tx.to_wallet.name if tx.to_wallet else None,
        category_id=tx.category_id,
        category_name=tx.category.name if tx.category else None,
        category_color=tx.category.color if tx.category else None,
        note=tx.note,
        source=tx.source,
        attachment_path=tx.attachment_path,
        import_batch_id=tx.import_batch_id,
        created_at=tx.created_at,
        updated_at=tx.updated_at,
        deleted_at=tx.deleted_at,
    )


def _load_tx(db: Session, tx_id: int) -> Transaction | None:
    return db.scalar(
        select(Transaction)
        .options(
            joinedload(Transaction.wallet),
            joinedload(Transaction.to_wallet),
            joinedload(Transaction.category),
        )
        .where(Transaction.id == tx_id)
    )


def _build_filters(
    q: str | None = None,
    type: TransactionType | None = None,
    category_id: int | None = None,
    wallet_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    min_amount: int | None = None,
    max_amount: int | None = None,
    include_deleted: bool = False,
) -> list:
    filters = []
    if not include_deleted:
        filters.append(Transaction.deleted_at.is_(None))
    if type is not None:
        filters.append(Transaction.type == type)
    if category_id is not None:
        filters.append(Transaction.category_id == category_id)
    if wallet_id is not None:
        filters.append(or_(Transaction.wallet_id == wallet_id, Transaction.to_wallet_id == wallet_id))
    if start_date is not None:
        filters.append(Transaction.date >= start_date)
    if end_date is not None:
        filters.append(Transaction.date <= end_date)
    if min_amount is not None:
        filters.append(Transaction.amount >= min_amount)
    if max_amount is not None:
        filters.append(Transaction.amount <= max_amount)
    if q and q.strip():
        like = f"%{q.strip()}%"
        # Cari pada catatan, nama kategori, atau nama dompet sumber
        filters.append(
            or_(
                Transaction.note.ilike(like),
                Transaction.category.has(Category.name.ilike(like)),
                Transaction.wallet.has(Wallet.name.ilike(like)),
            )
        )
    return filters


@router.get("", response_model=TransactionListResponse)
def list_transactions(
    q: str | None = Query(default=None, description="Cari teks pada catatan/kategori/dompet"),
    type: TransactionType | None = Query(default=None),
    category_id: int | None = Query(default=None),
    wallet_id: int | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    min_amount: int | None = Query(default=None, ge=0),
    max_amount: int | None = Query(default=None, ge=0),
    include_deleted: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> TransactionListResponse:
    filters = _build_filters(
        q=q,
        type=type,
        category_id=category_id,
        wallet_id=wallet_id,
        start_date=start_date,
        end_date=end_date,
        min_amount=min_amount,
        max_amount=max_amount,
        include_deleted=include_deleted,
    )

    total = int(db.scalar(select(func.count(Transaction.id)).where(*filters)) or 0)
    stmt = (
        select(Transaction)
        .options(
            joinedload(Transaction.wallet),
            joinedload(Transaction.to_wallet),
            joinedload(Transaction.category),
        )
        .where(*filters)
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .limit(limit)
        .offset(offset)
    )
    items = [_serialize_tx(tx) for tx in db.scalars(stmt).all()]
    return TransactionListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/export/{fmt}")
def export_transactions(
    fmt: str,
    q: str | None = Query(default=None),
    type: TransactionType | None = Query(default=None),
    category_id: int | None = Query(default=None),
    wallet_id: int | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    min_amount: int | None = Query(default=None, ge=0),
    max_amount: int | None = Query(default=None, ge=0),
    db: Session = Depends(get_db),
) -> Response:
    fmt_low = fmt.lower()
    if fmt_low not in ("csv", "xlsx", "pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Format ekspor tidak didukung. Gunakan csv, xlsx, atau pdf.",
        )
    filters = _build_filters(
        q=q,
        type=type,
        category_id=category_id,
        wallet_id=wallet_id,
        start_date=start_date,
        end_date=end_date,
        min_amount=min_amount,
        max_amount=max_amount,
        include_deleted=False,
    )
    txs = list(
        db.scalars(
            select(Transaction)
            .options(
                joinedload(Transaction.wallet),
                joinedload(Transaction.to_wallet),
                joinedload(Transaction.category),
            )
            .where(*filters)
            .order_by(Transaction.date.desc(), Transaction.id.desc())
        ).all()
    )

    if fmt_low == "csv":
        return Response(
            content=build_transactions_csv(txs),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="receh-transaksi.csv"'},
        )
    if fmt_low == "xlsx":
        return Response(
            content=build_transactions_xlsx(txs),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="receh-transaksi.xlsx"'},
        )
    return Response(
        content=build_transactions_pdf(txs),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="receh-transaksi.pdf"'},
    )


@router.post("", response_model=TransactionCreateResult, status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreate,
    db: Session = Depends(get_db),
) -> TransactionCreateResult:
    tx, admin_tx = create_transaction_with_rules(db, payload)
    loaded_tx = _load_tx(db, tx.id)
    loaded_admin = _load_tx(db, admin_tx.id) if admin_tx else None
    assert loaded_tx is not None
    return TransactionCreateResult(
        transaction=_serialize_tx(loaded_tx),
        admin_fee_transaction=_serialize_tx(loaded_admin) if loaded_admin else None,
    )


@router.get("/{tx_id}", response_model=TransactionOut)
def get_transaction(tx_id: int, db: Session = Depends(get_db)) -> TransactionOut:
    tx = _load_tx(db, tx_id)
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaksi tidak ditemukan")
    return _serialize_tx(tx)


@router.patch("/{tx_id}", response_model=TransactionOut)
def update_transaction(
    tx_id: int,
    payload: TransactionUpdate,
    db: Session = Depends(get_db),
) -> TransactionOut:
    tx = db.get(Transaction, tx_id)
    if not tx or tx.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaksi tidak ditemukan")
    update_transaction_with_rules(db, tx, payload)
    loaded = _load_tx(db, tx.id)
    assert loaded is not None
    return _serialize_tx(loaded)


@router.delete("/{tx_id}", response_model=TransactionOut)
def delete_transaction(tx_id: int, db: Session = Depends(get_db)) -> TransactionOut:
    """Soft delete transaksi agar bisa di-undo lewat endpoint /restore."""
    tx = db.get(Transaction, tx_id)
    if not tx or tx.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaksi tidak ditemukan")
    soft_delete_transaction(db, tx)
    loaded = _load_tx(db, tx.id)
    assert loaded is not None
    return _serialize_tx(loaded)


@router.post("/{tx_id}/restore", response_model=TransactionOut)
def restore_deleted_transaction(tx_id: int, db: Session = Depends(get_db)) -> TransactionOut:
    """Mengembalikan transaksi yang sudah di-soft-delete."""
    tx = db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaksi tidak ditemukan")
    restore_transaction(db, tx)
    loaded = _load_tx(db, tx.id)
    assert loaded is not None
    return _serialize_tx(loaded)
