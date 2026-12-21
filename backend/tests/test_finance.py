"""Unit test untuk perhitungan saldo, transfer, biaya admin, soft delete, dan API."""

from datetime import date

import pytest
from sqlalchemy import select

from app.core.timezone import format_rupiah
from app.models import Category, Wallet
from app.schemas.entities import TransactionCreate
from app.services.finance import (
    calculate_wallet_balance,
    create_transaction_with_rules,
    get_cashflow_series,
    get_category_breakdown,
    get_summary,
    get_total_balance,
    restore_transaction,
    soft_delete_transaction,
)


def _create_wallet(db, name: str, w_type: str = "bank", initial_balance: int = 0) -> Wallet:
    w = Wallet(name=name, type=w_type, initial_balance=initial_balance)
    db.add(w)
    db.commit()
    db.refresh(w)
    return w


def _cat(db, name: str, c_type: str) -> Category:
    cat = db.scalar(select(Category).where(Category.name == name, Category.type == c_type))
    assert cat is not None
    return cat


def test_format_rupiah():
    assert format_rupiah(4593660) == "Rp 4.593.660"
    assert format_rupiah(0) == "Rp 0"
    assert format_rupiah(-15000) == "-Rp 15.000"


def test_wallet_balance_and_income_expense(db_session):
    bca = _create_wallet(db_session, "BCA", "bank", initial_balance=1_000_000)
    gaji = _cat(db_session, "Gaji", "masuk")
    makan = _cat(db_session, "Makan", "keluar")

    create_transaction_with_rules(
        db_session,
        TransactionCreate(
            date=date(2026, 12, 1),
            type="masuk",
            amount=5_000_000,
            wallet_id=bca.id,
            category_id=gaji.id,
            note="Gaji Desember",
        ),
    )
    create_transaction_with_rules(
        db_session,
        TransactionCreate(
            date=date(2026, 12, 2),
            type="keluar",
            amount=50_000,
            wallet_id=bca.id,
            category_id=makan.id,
            note="Makan siang",
        ),
    )

    assert calculate_wallet_balance(db_session, bca.id) == 5_950_000
    assert get_total_balance(db_session) == 5_950_000


def test_transfer_not_counted_as_income_or_expense(db_session):
    bca = _create_wallet(db_session, "BCA", "bank", initial_balance=1_000_000)
    gopay = _create_wallet(db_session, "GoPay", "e-wallet", initial_balance=100_000)

    tx, admin_tx = create_transaction_with_rules(
        db_session,
        TransactionCreate(
            date=date(2026, 12, 5),
            type="transfer",
            amount=250_000,
            wallet_id=bca.id,
            to_wallet_id=gopay.id,
            note="Top up GoPay",
            admin_fee=0,
        ),
    )

    assert admin_tx is None
    assert tx.type == "transfer"
    assert calculate_wallet_balance(db_session, bca.id) == 750_000
    assert calculate_wallet_balance(db_session, gopay.id) == 350_000
    assert get_total_balance(db_session) == 1_100_000

    summary = get_summary(db_session, date(2026, 12, 1), date(2026, 12, 31))
    assert summary.income.current == 0
    assert summary.expense.current == 0
    assert summary.net.current == 0
    assert summary.total_balance == 1_100_000


def test_transfer_with_admin_fee_recorded_separately(db_session):
    bca = _create_wallet(db_session, "BCA", "bank", initial_balance=500_000)
    ovo = _create_wallet(db_session, "OVO", "e-wallet", initial_balance=50_000)

    tx, admin_tx = create_transaction_with_rules(
        db_session,
        TransactionCreate(
            date=date(2026, 12, 6),
            type="transfer",
            amount=100_000,
            wallet_id=bca.id,
            to_wallet_id=ovo.id,
            note="Top up OVO",
            admin_fee=2_500,
        ),
    )

    assert tx.type == "transfer"
    assert admin_tx is not None
    assert admin_tx.type == "keluar"
    assert admin_tx.amount == 2_500
    assert admin_tx.wallet_id == bca.id
    assert admin_tx.category is not None
    assert admin_tx.category.name == "Biaya admin"

    assert calculate_wallet_balance(db_session, bca.id) == 397_500
    assert calculate_wallet_balance(db_session, ovo.id) == 150_000
    assert get_total_balance(db_session) == 547_500

    summary = get_summary(db_session, date(2026, 12, 1), date(2026, 12, 31))
    assert summary.income.current == 0
    assert summary.expense.current == 2_500
    assert summary.net.current == -2_500


def test_soft_delete_and_restore_undo(db_session):
    tunai = _create_wallet(db_session, "Tunai", "tunai", initial_balance=200_000)
    makan = _cat(db_session, "Makan", "keluar")

    tx, _ = create_transaction_with_rules(
        db_session,
        TransactionCreate(
            date=date(2026, 12, 10),
            type="keluar",
            amount=25_000,
            wallet_id=tunai.id,
            category_id=makan.id,
            note="Bakso",
        ),
    )
    assert calculate_wallet_balance(db_session, tunai.id) == 175_000

    soft_delete_transaction(db_session, tx)
    assert calculate_wallet_balance(db_session, tunai.id) == 200_000
    assert get_summary(db_session, date(2026, 12, 1), date(2026, 12, 31)).expense.current == 0

    restore_transaction(db_session, tx)
    assert calculate_wallet_balance(db_session, tunai.id) == 175_000
    assert get_summary(db_session, date(2026, 12, 1), date(2026, 12, 31)).expense.current == 25_000


def test_summary_comparison_cashflow_and_breakdown(db_session):
    bca = _create_wallet(db_session, "BCA", "bank", initial_balance=0)
    gaji = _cat(db_session, "Gaji", "masuk")
    makan = _cat(db_session, "Makan", "keluar")
    minum = _cat(db_session, "Minum", "keluar")

    # Periode sebelumnya: 1–7 Des
    create_transaction_with_rules(
        db_session,
        TransactionCreate(date=date(2026, 12, 2), type="keluar", amount=100_000, wallet_id=bca.id, category_id=makan.id),
    )
    # Periode sekarang: 8–14 Des
    create_transaction_with_rules(
        db_session,
        TransactionCreate(date=date(2026, 12, 8), type="masuk", amount=500_000, wallet_id=bca.id, category_id=gaji.id),
    )
    create_transaction_with_rules(
        db_session,
        TransactionCreate(date=date(2026, 12, 9), type="keluar", amount=120_000, wallet_id=bca.id, category_id=makan.id),
    )
    create_transaction_with_rules(
        db_session,
        TransactionCreate(date=date(2026, 12, 10), type="keluar", amount=30_000, wallet_id=bca.id, category_id=minum.id),
    )

    summary = get_summary(db_session, date(2026, 12, 8), date(2026, 12, 14))
    assert summary.income.current == 500_000
    assert summary.expense.current == 150_000
    assert summary.expense.previous == 100_000
    assert summary.expense.change_percent == 50.0
    assert summary.net.current == 350_000

    cf = get_cashflow_series(db_session, date(2026, 12, 8), date(2026, 12, 14), "harian")
    assert len(cf.points) == 7
    assert sum(p.income for p in cf.points) == 500_000
    assert sum(p.expense for p in cf.points) == 150_000

    bd = get_category_breakdown(db_session, date(2026, 12, 8), date(2026, 12, 14), "keluar")
    assert bd.total == 150_000
    assert bd.items[0].category_name == "Makan"
    assert bd.items[0].percent == 80.0
    assert bd.items[0].change_percent == 20.0
    assert bd.items[1].category_name == "Minum"
    assert bd.items[1].percent == 20.0


def test_api_crud_filter_and_validation(api_request):
    r_w1 = api_request("POST", "/api/wallets", json={"name": "BCA", "type": "bank", "initial_balance": 1000000})
    r_w2 = api_request("POST", "/api/wallets", json={"name": "GoPay", "type": "e-wallet", "initial_balance": 0})
    assert r_w1.status_code == 201
    assert r_w2.status_code == 201
    w1_id = r_w1.json()["id"]
    w2_id = r_w2.json()["id"]

    cats = api_request("GET", "/api/categories", params={"type": "keluar"}).json()
    makan_id = next(c["id"] for c in cats if c["name"] == "Makan")

    # Validasi: transfer ke dompet sama ditolak
    bad_transfer = api_request(
        "POST",
        "/api/transactions",
        json={"date": "2026-12-15", "type": "transfer", "amount": 10000, "wallet_id": w1_id, "to_wallet_id": w1_id},
    )
    assert bad_transfer.status_code == 422

    # Validasi: nominal float ditolak
    bad_float = api_request(
        "POST",
        "/api/transactions",
        json={"date": "2026-12-15", "type": "keluar", "amount": 1500.5, "wallet_id": w1_id, "category_id": makan_id},
    )
    assert bad_float.status_code == 422

    # Buat transaksi pengeluaran & transfer dengan biaya admin
    r_tx = api_request(
        "POST",
        "/api/transactions",
        json={
            "date": "2026-12-15",
            "type": "keluar",
            "amount": 18000,
            "wallet_id": w1_id,
            "category_id": makan_id,
            "note": "Bakso urat",
            "source": "telegram",
        },
    )
    assert r_tx.status_code == 201
    tx_id = r_tx.json()["transaction"]["id"]

    r_tr = api_request(
        "POST",
        "/api/transactions",
        json={
            "date": "2026-12-15",
            "type": "transfer",
            "amount": 100000,
            "wallet_id": w1_id,
            "to_wallet_id": w2_id,
            "note": "Isi GoPay",
            "admin_fee": 1000,
        },
    )
    assert r_tr.status_code == 201
    assert r_tr.json()["admin_fee_transaction"]["amount"] == 1000

    # Pencarian teks
    search = api_request("GET", "/api/transactions", params={"q": "bakso"}).json()
    assert search["total"] == 1
    assert search["items"][0]["id"] == tx_id

    # Soft delete + restore
    del_resp = api_request("DELETE", f"/api/transactions/{tx_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted_at"] is not None

    assert api_request("GET", "/api/transactions", params={"q": "bakso"}).json()["total"] == 0

    res_resp = api_request("POST", f"/api/transactions/{tx_id}/restore")
    assert res_resp.status_code == 200
    assert res_resp.json()["deleted_at"] is None
    assert api_request("GET", "/api/transactions", params={"q": "bakso"}).json()["total"] == 1

    # Cek saldo akhir dompet lewat API
    assert api_request("GET", f"/api/wallets/{w1_id}").json()["balance"] == 881000
    assert api_request("GET", f"/api/wallets/{w2_id}").json()["balance"] == 100000
