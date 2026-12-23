"""Unit test backup harian (rotasi 14 file), restore aman, dan scheduler transaksi berulang."""

from datetime import date
import os
import sqlite3
import time

import pytest
from sqlalchemy import select

from app.models import RecurringTransaction, Transaction, Wallet
from app.scheduler.jobs import advance_next_run_date, process_due_recurring
from app.services.backup import (
    create_backup,
    list_backups,
    prune_old_backups,
    resolve_backup_file,
    restore_backup,
)


def test_backup_rotation_and_restore(tmp_path):
    db_file = tmp_path / "receh.db"
    backup_dir = tmp_path / "backups"

    conn = sqlite3.connect(str(db_file))
    try:
        conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)")
        conn.execute("INSERT INTO notes (body) VALUES ('awal')")
        conn.commit()
    finally:
        conn.close()

    # Buat 16 backup dengan timestamp berurutan; pastikan rotasi hanya menyisakan 14 terbaru
    base_time = time.time() - 100
    for i in range(16):
        b = create_backup(db_path=db_file, backups_dir=backup_dir, keep=99)
        os.utime(b, (base_time + i, base_time + i))

    removed = prune_old_backups(backups_dir=backup_dir, keep=14)
    assert removed == 2
    listed = list_backups(backups_dir=backup_dir)
    assert len(listed) == 14
    latest_name = listed[0]["filename"]

    # Ubah DB aktif lalu restore dari backup
    conn = sqlite3.connect(str(db_file))
    try:
        conn.execute("UPDATE notes SET body = 'berubah'")
        conn.commit()
    finally:
        conn.close()

    restore_backup(latest_name, db_path=db_file, backups_dir=backup_dir)

    conn = sqlite3.connect(str(db_file))
    try:
        body = conn.execute("SELECT body FROM notes WHERE id = 1").fetchone()[0]
    finally:
        conn.close()
    assert body == "awal"

    # Cegah path traversal
    with pytest.raises(ValueError):
        resolve_backup_file("../receh.db", backups_dir=backup_dir)


def test_advance_next_run_date_and_process_due_recurring(db_session):
    assert advance_next_run_date(date(2026, 1, 31), "bulanan", 1) == date(2026, 2, 28)
    assert advance_next_run_date(date(2026, 12, 1), "harian", 3) == date(2026, 12, 4)
    assert advance_next_run_date(date(2026, 12, 1), "mingguan", 2) == date(2026, 12, 15)
    assert advance_next_run_date(date(2024, 2, 29), "tahunan", 1) == date(2025, 2, 28)

    w = Wallet(name="BCA", type="bank", initial_balance=1_000_000)
    db_session.add(w)
    db_session.commit()
    db_session.refresh(w)

    rec = RecurringTransaction(
        name="Internet Rumah",
        type="keluar",
        amount=300_000,
        wallet_id=w.id,
        frequency="bulanan",
        interval_value=1,
        next_run_date=date(2026, 11, 1),
        is_active=True,
    )
    db_session.add(rec)
    db_session.commit()

    created = process_due_recurring(db_session, ref_date=date(2026, 12, 15))
    assert created == 2  # 1 Nov dan 1 Des
    db_session.refresh(rec)
    assert rec.next_run_date == date(2027, 1, 1)

    txs = db_session.scalars(select(Transaction).where(Transaction.source == "rutin")).all()
    assert len(txs) == 2


def test_pay_recurring_endpoint(api_request):
    w_id = api_request("POST", "/api/wallets", json={"name": "BCA", "type": "bank", "initial_balance": 1_000_000}).json()["id"]
    rec_resp = api_request(
        "POST",
        "/api/recurring",
        json={
            "name": "IndiHome",
            "type": "keluar",
            "amount": 330_000,
            "wallet_id": w_id,
            "frequency": "bulanan",
            "interval_value": 1,
            "next_run_date": "2026-12-23",
            "is_active": True,
        },
    )
    assert rec_resp.status_code == 201
    rec_id = rec_resp.json()["id"]

    pay_resp = api_request("POST", f"/api/recurring/{rec_id}/pay")
    assert pay_resp.status_code == 200
    assert pay_resp.json()["next_run_date"] == "2027-01-23"
    assert api_request("GET", f"/api/wallets/{w_id}").json()["balance"] == 670_000
