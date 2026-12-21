"""Model tabel wallets (dompet tunai, bank, e-wallet)."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.timezone import now_jakarta


class Wallet(Base):
    __tablename__ = "wallets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    # tunai | bank | e-wallet
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    # Saldo awal disimpan sebagai integer rupiah; saldo akhir selalu dihitung dinamis
    initial_balance: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    color: Mapped[str] = mapped_column(String(20), nullable=False, default="#38bdf8")
    icon: Mapped[str] = mapped_column(String(40), nullable=False, default="wallet")
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_jakarta
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=now_jakarta,
        onupdate=now_jakarta,
    )
