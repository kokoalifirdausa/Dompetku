"""Unit test untuk parser bahasa natural bot Telegram, peringatan anggaran, & pengingat rutin."""

from datetime import date, timedelta

from app.bot.alerts import check_budget_alert, get_due_recurring_message
from app.bot.parser import parse_message
from app.core.timezone import today_jakarta
from app.models import Budget, Category, CategoryRule, RecurringTransaction, Wallet
from app.schemas.entities import TransactionCreate
from app.seed import seed_default_wallet
from app.services.finance import create_transaction_with_rules
from sqlalchemy import select


def _setup_wallets(db):
    tunai = seed_default_wallet(db)
    gopay = Wallet(name="GoPay", type="e-wallet", initial_balance=0)
    bca = Wallet(name="BCA", type="bank", initial_balance=1_000_000)
    db.add_all([gopay, bca])
    db.commit()
    db.refresh(gopay)
    db.refresh(bca)
    return tunai, gopay, bca


def test_parse_expense_variants(db_session):
    tunai, gopay, _ = _setup_wallets(db_session)

    p1 = parse_message(db_session, "bakso 18rb", tunai)
    assert not p1.is_ambiguous
    assert p1.type == "keluar"
    assert p1.amount == 18_000
    assert p1.wallet_id == tunai.id
    assert p1.category_name == "Makan"

    p2 = parse_message(db_session, "parkir kampus 2000", tunai)
    assert not p2.is_ambiguous
    assert p2.type == "keluar"
    assert p2.amount == 2_000
    assert p2.category_name == "Transportasi"

    p3 = parse_message(db_session, "es jeruk 6.500 gopay", tunai)
    assert not p3.is_ambiguous
    assert p3.type == "keluar"
    assert p3.amount == 6_500
    assert p3.wallet_id == gopay.id
    assert p3.category_name == "Minum"

    p4 = parse_message(db_session, "kopi susu 15k", tunai)
    assert not p4.is_ambiguous
    assert p4.amount == 15_000
    assert p4.category_name == "Minum"


def test_parse_income_and_decimals(db_session):
    tunai, _, _ = _setup_wallets(db_session)

    p1 = parse_message(db_session, "gajian 5jt", tunai)
    assert not p1.is_ambiguous
    assert p1.type == "masuk"
    assert p1.amount == 5_000_000
    assert p1.category_name == "Gaji"

    p2 = parse_message(db_session, "bonus proyek 1,5 juta", tunai)
    assert not p2.is_ambiguous
    assert p2.type == "masuk"
    assert p2.amount == 1_500_000
    assert p2.category_name == "Bonus"

    p3 = parse_message(db_session, "makan siang 2,5 ribu", tunai)
    assert not p3.is_ambiguous
    assert p3.amount == 2_500


def test_parse_transfer_and_admin_fee(db_session):
    tunai, gopay, _ = _setup_wallets(db_session)

    p1 = parse_message(db_session, "transfer tunai ke gopay 100rb", tunai)
    assert not p1.is_ambiguous
    assert p1.type == "transfer"
    assert p1.amount == 100_000
    assert p1.wallet_id == tunai.id
    assert p1.to_wallet_id == gopay.id
    assert p1.admin_fee == 0

    p2 = parse_message(db_session, "transfer tunai ke gopay 100rb admin 2.500", tunai)
    assert not p2.is_ambiguous
    assert p2.type == "transfer"
    assert p2.amount == 100_000
    assert p2.admin_fee == 2_500


def test_parse_category_rules_priority(db_session):
    tunai, _, _ = _setup_wallets(db_session)
    hiburan = db_session.scalar(select(Category).where(Category.name == "Hiburan", Category.type == "keluar"))
    assert hiburan is not None
    db_session.add(CategoryRule(keyword="bakso", category_id=hiburan.id, priority=10))
    db_session.commit()

    p = parse_message(db_session, "bakso 20rb", tunai)
    assert not p.is_ambiguous
    assert p.category_id == hiburan.id


def test_parse_ambiguous_messages_ask_back(db_session):
    tunai, _, _ = _setup_wallets(db_session)

    p1 = parse_message(db_session, "makan siang", tunai)
    assert p1.is_ambiguous and p1.amount is None

    p2 = parse_message(db_session, "makan 15rb minum 5rb", tunai)
    assert p2.is_ambiguous and p2.amount is None

    p3 = parse_message(db_session, "transfer ke ovo 50rb", tunai)
    assert p3.is_ambiguous

    p4 = parse_message(db_session, "transfer 50rb", tunai)
    assert p4.is_ambiguous


def test_budget_alert_80_and_100_percent(db_session):
    tunai, _, _ = _setup_wallets(db_session)
    makan = db_session.scalar(select(Category).where(Category.name == "Makan", Category.type == "keluar"))
    assert makan is not None
    db_session.add(Budget(category_id=makan.id, monthly_limit=100_000))
    db_session.commit()

    today = today_jakarta()
    create_transaction_with_rules(
        db_session,
        TransactionCreate(date=today, type="keluar", amount=50_000, wallet_id=tunai.id, category_id=makan.id),
    )
    assert check_budget_alert(db_session, makan.id) is None

    create_transaction_with_rules(
        db_session,
        TransactionCreate(date=today, type="keluar", amount=30_000, wallet_id=tunai.id, category_id=makan.id),
    )
    alert_80 = check_budget_alert(db_session, makan.id)
    assert alert_80 is not None and "80%" in alert_80

    create_transaction_with_rules(
        db_session,
        TransactionCreate(date=today, type="keluar", amount=25_000, wallet_id=tunai.id, category_id=makan.id),
    )
    alert_100 = check_budget_alert(db_session, makan.id)
    assert alert_100 is not None and "100%" in alert_100


def test_due_recurring_message(db_session):
    tunai, _, _ = _setup_wallets(db_session)
    assert get_due_recurring_message(db_session) is None

    today = today_jakarta()
    db_session.add(
        RecurringTransaction(
            name="Listrik Bulanan",
            type="keluar",
            amount=250_000,
            wallet_id=tunai.id,
            frequency="bulanan",
            interval_value=1,
            next_run_date=today - timedelta(days=1),
            is_active=True,
        )
    )
    db_session.commit()

    msg = get_due_recurring_message(db_session)
    assert msg is not None
    assert "Listrik Bulanan" in msg
    assert "Rp 250.000" in msg
