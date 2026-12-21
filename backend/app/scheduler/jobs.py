"""Scheduler ringan untuk backup harian otomatis & eksekusi transaksi berulang."""

import asyncio
from calendar import monthrange
from datetime import date, timedelta
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.timezone import now_jakarta, today_jakarta
from app.models import RecurringTransaction, Transaction
from app.services.backup import create_backup

logger = logging.getLogger(__name__)


def advance_next_run_date(current: date, frequency: str, interval: int = 1) -> date:
    """Hitung tanggal jatuh tempo berikutnya dengan penanganan aman akhir bulan."""
    step = max(interval, 1)
    if frequency == "harian":
        return current + timedelta(days=step)
    if frequency == "mingguan":
        return current + timedelta(weeks=step)
    if frequency == "bulanan":
        total_month = (current.month - 1) + step
        new_year = current.year + (total_month // 12)
        new_month = (total_month % 12) + 1
        max_day = monthrange(new_year, new_month)[1]
        return date(new_year, new_month, min(current.day, max_day))
    if frequency == "tahunan":
        new_year = current.year + step
        max_day = monthrange(new_year, current.month)[1]
        return date(new_year, current.month, min(current.day, max_day))
    return current + timedelta(days=step)


def process_due_recurring(db: Session, ref_date: date | None = None) -> int:
    """Eksekusi semua transaksi berulang yang aktif dan jatuh tempo <= hari ini."""
    today = ref_date or today_jakarta()
    due_items = db.scalars(
        select(RecurringTransaction).where(
            RecurringTransaction.is_active.is_(True),
            RecurringTransaction.next_run_date <= today,
        )
    ).all()

    created_count = 0
    for item in due_items:
        # Cegah loop tak berujung jika tanggal sangat lama di masa lalu (maks 12 siklus/run)
        cycles = 0
        while item.next_run_date <= today and cycles < 12:
            tx = Transaction(
                date=item.next_run_date,
                type=item.type,
                amount=item.amount,
                wallet_id=item.wallet_id,
                to_wallet_id=item.to_wallet_id if item.type == "transfer" else None,
                category_id=None if item.type == "transfer" else item.category_id,
                note=item.note or f"Otomatis: {item.name}",
                source="rutin",
            )
            db.add(tx)
            item.next_run_date = advance_next_run_date(
                item.next_run_date, item.frequency, item.interval_value
            )
            created_count += 1
            cycles += 1

    if created_count:
        db.commit()
        logger.info("Scheduler menjalankan %d transaksi berulang.", created_count)
    return created_count


async def run_scheduler_loop(stop_event: asyncio.Event) -> None:
    """Jalankan pengecekan transaksi berulang & backup harian otomatis di background."""
    last_backup_date: date | None = None

    while not stop_event.is_set():
        today = today_jakarta()
        try:
            with SessionLocal() as db:
                process_due_recurring(db, ref_date=today)
        except Exception as exc:  # noqa: BLE001
            logger.error("Error saat memproses transaksi berulang: %s", exc)

        # Buat backup harian otomatis sekali per hari
        if last_backup_date != today:
            try:
                create_backup()
                last_backup_date = today
            except Exception as exc:  # noqa: BLE001
                logger.error("Error saat backup otomatis harian: %s", exc)

        try:
            # Cek ulang setiap 6 jam
            await asyncio.wait_for(stop_event.wait(), timeout=6 * 60 * 60)
        except asyncio.TimeoutError:
            continue
        except asyncio.CancelledError:
            break
