"""Logika peringatan anggaran (80% / 100%) dan pengingat transaksi berulang."""

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.timezone import format_rupiah, today_jakarta
from app.models import Budget, RecurringTransaction
from app.services.finance import get_budget_spent_map


def check_budget_alert(db: Session, category_id: int | None) -> str | None:
    """Kembalikan pesan peringatan jika pengeluaran kategori mencapai >=80% atau >=100%."""
    if category_id is None:
        return None
    budget = db.scalar(
        select(Budget)
        .options(joinedload(Budget.category))
        .where(Budget.category_id == category_id)
    )
    if not budget or budget.monthly_limit <= 0:
        return None

    today = today_jakarta()
    spent = get_budget_spent_map(db, today.year, today.month).get(category_id, 0)
    percent = (spent / budget.monthly_limit) * 100
    cat_name = budget.category.name if budget.category else "Kategori"

    if percent >= 100:
        return (
            f"🚨 *Peringatan Anggaran (100%+)*\n"
            f"Kategori *{cat_name}* sudah mencapai *{percent:.0f}%*!\n"
            f"Terpakai: {format_rupiah(spent)} / {format_rupiah(budget.monthly_limit)}"
        )
    if percent >= 80:
        return (
            f"⚠️ *Peringatan Anggaran (80%+)*\n"
            f"Kategori *{cat_name}* sudah mencapai *{percent:.0f}%*.\n"
            f"Terpakai: {format_rupiah(spent)} / {format_rupiah(budget.monthly_limit)}"
        )
    return None


def get_due_recurring_message(db: Session) -> str | None:
    """Bangun pesan pengingat untuk transaksi berulang yang jatuh tempo hari ini/lewat."""
    today = today_jakarta()
    due_items = db.scalars(
        select(RecurringTransaction)
        .options(
            joinedload(RecurringTransaction.wallet),
            joinedload(RecurringTransaction.category),
        )
        .where(
            RecurringTransaction.is_active.is_(True),
            RecurringTransaction.next_run_date <= today,
        )
        .order_by(RecurringTransaction.next_run_date.asc())
    ).all()

    if not due_items:
        return None

    lines = ["⏰ *Pengingat Transaksi Berulang Jatuh Tempo*"]
    for item in due_items:
        wallet_name = item.wallet.name if item.wallet else "-"
        lines.append(
            f"• *{item.name}* — {format_rupiah(item.amount)} ({item.type}, {wallet_name}) "
            f"[jatuh tempo: {item.next_run_date.isoformat()}]"
        )
    return "\n".join(lines)
