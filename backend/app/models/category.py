"""Model tabel categories (kategori pemasukan dan pengeluaran)."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.timezone import now_jakarta


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("name", "type", name="uq_categories_name_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    # masuk | keluar
    type: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    color: Mapped[str] = mapped_column(String(20), nullable=False, default="#64748b")
    icon: Mapped[str] = mapped_column(String(40), nullable=False, default="tag")
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_jakarta
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=now_jakarta,
        onupdate=now_jakarta,
    )
