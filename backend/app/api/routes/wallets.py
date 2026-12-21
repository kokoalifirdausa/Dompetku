"""Endpoint CRUD dompet (wallets) dengan saldo dinamis."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Wallet
from app.schemas.entities import WalletCreate, WalletOut, WalletUpdate
from app.services.finance import calculate_all_wallet_balances, calculate_wallet_balance

router = APIRouter(prefix="/wallets", tags=["Dompet"])


def _to_wallet_out(wallet: Wallet, balance: int) -> WalletOut:
    return WalletOut(
        id=wallet.id,
        name=wallet.name,
        type=wallet.type,
        initial_balance=wallet.initial_balance,
        balance=balance,
        color=wallet.color,
        icon=wallet.icon,
        is_archived=wallet.is_archived,
        created_at=wallet.created_at,
        updated_at=wallet.updated_at,
    )


@router.get("", response_model=list[WalletOut])
def list_wallets(
    include_archived: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[WalletOut]:
    stmt = select(Wallet).order_by(Wallet.name.asc())
    if not include_archived:
        stmt = stmt.where(Wallet.is_archived.is_(False))
    wallets = db.scalars(stmt).all()
    balances = calculate_all_wallet_balances(db)
    return [_to_wallet_out(w, balances.get(w.id, w.initial_balance)) for w in wallets]


@router.post("", response_model=WalletOut, status_code=status.HTTP_201_CREATED)
def create_wallet(payload: WalletCreate, db: Session = Depends(get_db)) -> WalletOut:
    wallet = Wallet(**payload.model_dump())
    db.add(wallet)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Dompet dengan nama '{payload.name}' sudah ada",
        )
    db.refresh(wallet)
    return _to_wallet_out(wallet, wallet.initial_balance)


@router.get("/{wallet_id}", response_model=WalletOut)
def get_wallet(wallet_id: int, db: Session = Depends(get_db)) -> WalletOut:
    wallet = db.get(Wallet, wallet_id)
    if not wallet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dompet tidak ditemukan")
    balance = calculate_wallet_balance(db, wallet.id)
    return _to_wallet_out(wallet, balance)


@router.patch("/{wallet_id}", response_model=WalletOut)
def update_wallet(
    wallet_id: int,
    payload: WalletUpdate,
    db: Session = Depends(get_db),
) -> WalletOut:
    wallet = db.get(Wallet, wallet_id)
    if not wallet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dompet tidak ditemukan")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(wallet, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Nama dompet sudah digunakan",
        )
    db.refresh(wallet)
    balance = calculate_wallet_balance(db, wallet.id)
    return _to_wallet_out(wallet, balance)


@router.delete("/{wallet_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_wallet(wallet_id: int, db: Session = Depends(get_db)) -> None:
    wallet = db.get(Wallet, wallet_id)
    if not wallet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dompet tidak ditemukan")
    try:
        db.delete(wallet)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Dompet masih dipakai transaksi/rutin. Arsipkan saja sebagai gantinya.",
        )
