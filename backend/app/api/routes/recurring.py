"""Endpoint CRUD transaksi berulang (recurring)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models import RecurringTransaction, Transaction
from app.scheduler.jobs import advance_next_run_date
from app.schemas.entities import RecurringCreate, RecurringOut, RecurringUpdate

router = APIRouter(prefix="/recurring", tags=["Transaksi Berulang"])


def _serialize(item: RecurringTransaction) -> RecurringOut:
    return RecurringOut(
        id=item.id,
        name=item.name,
        type=item.type,
        amount=item.amount,
        wallet_id=item.wallet_id,
        wallet_name=item.wallet.name if item.wallet else None,
        to_wallet_id=item.to_wallet_id,
        to_wallet_name=item.to_wallet.name if item.to_wallet else None,
        category_id=item.category_id,
        category_name=item.category.name if item.category else None,
        frequency=item.frequency,
        interval_value=item.interval_value,
        next_run_date=item.next_run_date,
        is_active=item.is_active,
        note=item.note,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


@router.get("", response_model=list[RecurringOut])
def list_recurring(db: Session = Depends(get_db)) -> list[RecurringOut]:
    rows = db.scalars(
        select(RecurringTransaction)
        .options(
            joinedload(RecurringTransaction.wallet),
            joinedload(RecurringTransaction.to_wallet),
            joinedload(RecurringTransaction.category),
        )
        .order_by(RecurringTransaction.next_run_date.asc())
    ).all()
    return [_serialize(r) for r in rows]


@router.post("", response_model=RecurringOut, status_code=status.HTTP_201_CREATED)
def create_recurring(payload: RecurringCreate, db: Session = Depends(get_db)) -> RecurringOut:
    item = RecurringTransaction(**payload.model_dump())
    db.add(item)
    db.commit()
    loaded = db.scalar(
        select(RecurringTransaction)
        .options(
            joinedload(RecurringTransaction.wallet),
            joinedload(RecurringTransaction.to_wallet),
            joinedload(RecurringTransaction.category),
        )
        .where(RecurringTransaction.id == item.id)
    )
    assert loaded is not None
    return _serialize(loaded)


@router.patch("/{recurring_id}", response_model=RecurringOut)
def update_recurring(
    recurring_id: int,
    payload: RecurringUpdate,
    db: Session = Depends(get_db),
) -> RecurringOut:
    item = db.get(RecurringTransaction, recurring_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Transaksi berulang tidak ditemukan"
        )
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    db.commit()
    loaded = db.scalar(
        select(RecurringTransaction)
        .options(
            joinedload(RecurringTransaction.wallet),
            joinedload(RecurringTransaction.to_wallet),
            joinedload(RecurringTransaction.category),
        )
        .where(RecurringTransaction.id == item.id)
    )
    assert loaded is not None
    return _serialize(loaded)


@router.post("/{recurring_id}/pay", response_model=RecurringOut)
def pay_recurring_now(
    recurring_id: int,
    db: Session = Depends(get_db),
) -> RecurringOut:
    """Catat pembayaran tagihan langganan sekarang & majukan tanggal jatuh tempo berikutnya."""
    item = db.get(RecurringTransaction, recurring_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tagihan berulang tidak ditemukan"
        )
    tx = Transaction(
        date=item.next_run_date,
        type=item.type,
        amount=item.amount,
        wallet_id=item.wallet_id,
        to_wallet_id=item.to_wallet_id if item.type == "transfer" else None,
        category_id=None if item.type == "transfer" else item.category_id,
        note=item.note or f"Tagihan: {item.name}",
        source="rutin",
    )
    db.add(tx)
    item.next_run_date = advance_next_run_date(
        item.next_run_date, item.frequency, item.interval_value
    )
    db.commit()
    loaded = db.scalar(
        select(RecurringTransaction)
        .options(
            joinedload(RecurringTransaction.wallet),
            joinedload(RecurringTransaction.to_wallet),
            joinedload(RecurringTransaction.category),
        )
        .where(RecurringTransaction.id == item.id)
    )
    assert loaded is not None
    return _serialize(loaded)


@router.delete("/{recurring_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recurring(recurring_id: int, db: Session = Depends(get_db)) -> None:
    item = db.get(RecurringTransaction, recurring_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Transaksi berulang tidak ditemukan"
        )
    db.delete(item)
    db.commit()
