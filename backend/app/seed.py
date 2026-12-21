"""Seed data awal (kategori default) untuk database Receh."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models import AppSetting, Category, Wallet

DEFAULT_WALLET_NAME = "Tunai"
DEFAULT_CATEGORIES: list[dict[str, str]] = [
    # Pengeluaran
    {"name": "Makan", "type": "keluar", "color": "#f97316", "icon": "utensils"},
    {"name": "Transportasi", "type": "keluar", "color": "#38bdf8", "icon": "car"},
    {"name": "Hiburan", "type": "keluar", "color": "#a855f7", "icon": "gamepad-2"},
    {"name": "Minum", "type": "keluar", "color": "#06b6d4", "icon": "coffee"},
    {"name": "Listrik", "type": "keluar", "color": "#eab308", "icon": "zap"},
    {"name": "Biaya admin", "type": "keluar", "color": "#ef4444", "icon": "receipt"},
    {"name": "Lainnya", "type": "keluar", "color": "#64748b", "icon": "more-horizontal"},
    # Pemasukan
    {"name": "Gaji", "type": "masuk", "color": "#22c55e", "icon": "briefcase"},
    {"name": "Bonus", "type": "masuk", "color": "#10b981", "icon": "gift"},
    {"name": "Lainnya", "type": "masuk", "color": "#64748b", "icon": "more-horizontal"},
]


def seed_default_categories(db: Session) -> int:
    """Menambahkan kategori default jika belum ada. Mengembalikan jumlah baris baru."""
    created = 0
    for item in DEFAULT_CATEGORIES:
        exists = db.scalar(
            select(Category).where(
                Category.name == item["name"],
                Category.type == item["type"],
            )
        )
        if not exists:
            db.add(
                Category(
                    name=item["name"],
                    type=item["type"],
                    color=item["color"],
                    icon=item["icon"],
                    is_default=True,
                )
            )
            created += 1
    if created:
        db.commit()
    return created


def seed_default_wallet(db: Session) -> Wallet:
    """Pastikan dompet default 'Tunai' ada dan tercatat di app_settings."""
    wallet = db.scalar(select(Wallet).where(Wallet.name == DEFAULT_WALLET_NAME))
    if not wallet:
        wallet = Wallet(
            name=DEFAULT_WALLET_NAME,
            type="tunai",
            initial_balance=0,
            color="#22c55e",
            icon="banknote",
            is_archived=False,
        )
        db.add(wallet)
        db.flush()

    setting = db.get(AppSetting, "default_wallet_id")
    if not setting:
        db.add(AppSetting(key="default_wallet_id", value=str(wallet.id)))
    db.commit()
    db.refresh(wallet)
    return wallet


if __name__ == "__main__":
    with SessionLocal() as session:
        total = seed_default_categories(session)
        wallet = seed_default_wallet(session)
        print(f"Seed selesai. Kategori baru: {total}. Dompet default: {wallet.name} (ID {wallet.id})")
