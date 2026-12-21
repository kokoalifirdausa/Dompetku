"""Model tabel transactions dengan dukungan soft delete & transfer."""

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.timezone import now_jakarta


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_transactions_amount_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    # masuk | keluar | transfer
    type: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    # Nominal wajib integer rupiah positif (tanpa float)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    wallet_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("wallets.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    to_wallet_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("wallets.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    category_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # telegram | web | impor | rutin
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="web")
    attachment_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    import_batch_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("import_batches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    import_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_jakarta
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=now_jakarta,
        onupdate=now_jakarta,
    )
    # Soft delete: terisi jika dihapus agar bisa di-undo
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    wallet = relationship("Wallet", foreign_keys=[wallet_id])
    to_wallet = relationship("Wallet", foreign_keys=[to_wallet_id])
    category = relationship("Category", foreign_keys=[category_id])
    import_batch = relationship("ImportBatch", foreign_keys=[import_batch_id])
