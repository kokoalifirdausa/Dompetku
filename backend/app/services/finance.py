"""Logika bisnis inti Receh: saldo dinamis, transaksi, transfer, dan analitik."""

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.timezone import now_jakarta, today_jakarta
from app.models import Category, Transaction, Wallet
from app.schemas.analytics import (
    CashflowPoint,
    CashflowResponse,
    CategoryBreakdownItem,
    CategoryBreakdownResponse,
    InsightItem,
    InsightsResponse,
    PeriodMetric,
    ProjectionInfo,
    SummaryResponse,
)
from app.schemas.common import CategoryType, Granularity
from app.schemas.entities import TransactionCreate, TransactionUpdate

ADMIN_FEE_CATEGORY_NAME = "Biaya admin"


def _calc_change_percent(current: int, previous: int) -> float | None:
    """Hitung persentase perubahan dibanding periode sebelumnya."""
    if previous == 0:
        return None if current == 0 else 100.0
    return round(((current - previous) / abs(previous)) * 100, 2)


def _get_active_wallet(db: Session, wallet_id: int) -> Wallet:
    wallet = db.get(Wallet, wallet_id)
    if not wallet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dompet dengan ID {wallet_id} tidak ditemukan",
        )
    return wallet


def _validate_category_for_type(db: Session, category_id: int | None, tx_type: str) -> Category | None:
    if category_id is None:
        return None
    if tx_type == "transfer":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transaksi transfer tidak memakai kategori",
        )
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Kategori dengan ID {category_id} tidak ditemukan",
        )
    if category.type != tx_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Kategori '{category.name}' bertipe '{category.type}', tidak cocok untuk transaksi '{tx_type}'",
        )
    return category


def get_or_create_admin_fee_category(db: Session) -> Category:
    """Ambil kategori pengeluaran 'Biaya admin'; buat jika belum ada."""
    category = db.scalar(
        select(Category).where(
            Category.name == ADMIN_FEE_CATEGORY_NAME,
            Category.type == "keluar",
        )
    )
    if not category:
        category = Category(
            name=ADMIN_FEE_CATEGORY_NAME,
            type="keluar",
            color="#ef4444",
            icon="receipt",
            is_default=True,
        )
        db.add(category)
        db.flush()
    return category


def calculate_wallet_balance(db: Session, wallet_id: int) -> int:
    """Hitung saldo dompet dari initial_balance + transaksi aktif (non-deleted)."""
    wallet = _get_active_wallet(db, wallet_id)
    return calculate_all_wallet_balances(db).get(wallet.id, wallet.initial_balance)


def calculate_all_wallet_balances(db: Session) -> dict[int, int]:
    """Hitung saldo seluruh dompet secara efisien dengan query agregasi."""
    wallets = db.scalars(select(Wallet)).all()
    balances: dict[int, int] = {w.id: int(w.initial_balance) for w in wallets}
    if not wallets:
        return balances

    # Agregasi transaksi keluar/masuk/transfer sebagai dompet sumber
    source_rows = db.execute(
        select(Transaction.wallet_id, Transaction.type, func.coalesce(func.sum(Transaction.amount), 0))
        .where(Transaction.deleted_at.is_(None))
        .group_by(Transaction.wallet_id, Transaction.type)
    ).all()

    for w_id, tx_type, total in source_rows:
        if w_id not in balances:
            continue
        amount = int(total)
        if tx_type == "masuk":
            balances[w_id] += amount
        elif tx_type in ("keluar", "transfer"):
            balances[w_id] -= amount

    # Agregasi transfer masuk sebagai dompet tujuan
    dest_rows = db.execute(
        select(Transaction.to_wallet_id, func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.deleted_at.is_(None),
            Transaction.type == "transfer",
            Transaction.to_wallet_id.is_not(None),
        )
        .group_by(Transaction.to_wallet_id)
    ).all()

    for to_w_id, total in dest_rows:
        if to_w_id in balances:
            balances[to_w_id] += int(total)

    return balances


def get_total_balance(db: Session, wallet_id: int | None = None) -> int:
    """Hitung total saldo seluruh dompet atau satu dompet tertentu."""
    balances = calculate_all_wallet_balances(db)
    if wallet_id is not None:
        _get_active_wallet(db, wallet_id)
        return balances.get(wallet_id, 0)
    return sum(balances.values())


def create_transaction_with_rules(
    db: Session,
    payload: TransactionCreate,
) -> tuple[Transaction, Transaction | None]:
    """Buat transaksi; jika transfer dengan admin_fee > 0, catat biaya admin terpisah."""
    _get_active_wallet(db, payload.wallet_id)
    if payload.type == "transfer":
        assert payload.to_wallet_id is not None
        _get_active_wallet(db, payload.to_wallet_id)
    else:
        _validate_category_for_type(db, payload.category_id, payload.type)

    tx = Transaction(
        date=payload.date,
        type=payload.type,
        amount=payload.amount,
        wallet_id=payload.wallet_id,
        to_wallet_id=payload.to_wallet_id,
        category_id=payload.category_id,
        note=payload.note.strip(),
        source=payload.source,
    )
    db.add(tx)
    db.flush()

    admin_tx: Transaction | None = None
    if payload.type == "transfer" and payload.admin_fee > 0:
        # Biaya admin dicatat sebagai pengeluaran terpisah di dompet sumber
        admin_cat = get_or_create_admin_fee_category(db)
        note_suffix = f" ({payload.note.strip()})" if payload.note.strip() else ""
        admin_tx = Transaction(
            date=payload.date,
            type="keluar",
            amount=payload.admin_fee,
            wallet_id=payload.wallet_id,
            to_wallet_id=None,
            category_id=admin_cat.id,
            note=f"Biaya admin transfer #{tx.id}{note_suffix}",
            source=payload.source,
        )
        db.add(admin_tx)

    db.commit()
    db.refresh(tx)
    if admin_tx is not None:
        db.refresh(admin_tx)
    return tx, admin_tx


def update_transaction_with_rules(
    db: Session,
    tx: Transaction,
    payload: TransactionUpdate,
) -> Transaction:
    """Perbarui transaksi dengan validasi konsistensi jenis, dompet, dan kategori."""
    updates = payload.model_dump(exclude_unset=True)
    new_type = updates.get("type", tx.type)
    new_wallet_id = updates.get("wallet_id", tx.wallet_id)
    new_to_wallet_id = updates.get("to_wallet_id", tx.to_wallet_id)
    new_category_id = updates.get("category_id", tx.category_id)

    _get_active_wallet(db, new_wallet_id)

    if new_type == "transfer":
        if new_to_wallet_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Dompet tujuan wajib diisi untuk transaksi transfer",
            )
        if new_to_wallet_id == new_wallet_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Dompet asal dan tujuan tidak boleh sama",
            )
        _get_active_wallet(db, new_to_wallet_id)
        new_category_id = None
    else:
        new_to_wallet_id = None
        _validate_category_for_type(db, new_category_id, new_type)

    tx.type = new_type
    tx.wallet_id = new_wallet_id
    tx.to_wallet_id = new_to_wallet_id
    tx.category_id = new_category_id
    if "date" in updates and updates["date"] is not None:
        tx.date = updates["date"]
    if "amount" in updates and updates["amount"] is not None:
        tx.amount = updates["amount"]
    if "note" in updates and updates["note"] is not None:
        tx.note = updates["note"].strip()

    db.commit()
    db.refresh(tx)
    return tx


def soft_delete_transaction(db: Session, tx: Transaction) -> Transaction:
    tx.deleted_at = now_jakarta()
    db.commit()
    db.refresh(tx)
    return tx


def restore_transaction(db: Session, tx: Transaction) -> Transaction:
    tx.deleted_at = None
    db.commit()
    db.refresh(tx)
    return tx


def get_previous_period_bounds(start_date: date, end_date: date) -> tuple[date, date]:
    """Periode sebelumnya dengan jumlah hari yang sama persis."""
    span_days = (end_date - start_date).days + 1
    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)
    return prev_start, prev_end


def _sum_income_expense(
    db: Session,
    start_date: date,
    end_date: date,
    wallet_id: int | None = None,
) -> tuple[int, int]:
    """Jumlah pemasukan & pengeluaran; transfer dikecualikan."""
    stmt = (
        select(Transaction.type, func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.deleted_at.is_(None),
            Transaction.date >= start_date,
            Transaction.date <= end_date,
            Transaction.type.in_(["masuk", "keluar"]),
        )
        .group_by(Transaction.type)
    )
    if wallet_id is not None:
        stmt = stmt.where(Transaction.wallet_id == wallet_id)

    rows = db.execute(stmt).all()
    income = 0
    expense = 0
    for tx_type, total in rows:
        if tx_type == "masuk":
            income = int(total)
        elif tx_type == "keluar":
            expense = int(total)
    return income, expense


def get_summary(
    db: Session,
    start_date: date,
    end_date: date,
    wallet_id: int | None = None,
) -> SummaryResponse:
    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date tidak boleh lebih besar dari end_date",
        )
    if wallet_id is not None:
        _get_active_wallet(db, wallet_id)

    prev_start, prev_end = get_previous_period_bounds(start_date, end_date)
    cur_income, cur_expense = _sum_income_expense(db, start_date, end_date, wallet_id)
    prev_income, prev_expense = _sum_income_expense(db, prev_start, prev_end, wallet_id)
    cur_net = cur_income - cur_expense
    prev_net = prev_income - prev_expense

    return SummaryResponse(
        start_date=start_date,
        end_date=end_date,
        previous_start_date=prev_start,
        previous_end_date=prev_end,
        wallet_id=wallet_id,
        total_balance=get_total_balance(db, wallet_id),
        income=PeriodMetric(
            current=cur_income,
            previous=prev_income,
            diff=cur_income - prev_income,
            change_percent=_calc_change_percent(cur_income, prev_income),
        ),
        expense=PeriodMetric(
            current=cur_expense,
            previous=prev_expense,
            diff=cur_expense - prev_expense,
            change_percent=_calc_change_percent(cur_expense, prev_expense),
        ),
        net=PeriodMetric(
            current=cur_net,
            previous=prev_net,
            diff=cur_net - prev_net,
            change_percent=_calc_change_percent(cur_net, prev_net),
        ),
    )


def _bucket_for_date(d: date, granularity: Granularity) -> tuple[str, date, date]:
    if granularity == "harian":
        return d.isoformat(), d, d
    if granularity == "mingguan":
        week_start = d - timedelta(days=d.weekday())
        week_end = week_start + timedelta(days=6)
        return f"{d.isocalendar().year}-W{d.isocalendar().week:02d}", week_start, week_end
    if granularity == "bulanan":
        month_start = d.replace(day=1)
        if d.month == 12:
            next_month = d.replace(year=d.year + 1, month=1, day=1)
        else:
            next_month = d.replace(month=d.month + 1, day=1)
        month_end = next_month - timedelta(days=1)
        return f"{d.year}-{d.month:02d}", month_start, month_end
    # tahunan
    return str(d.year), date(d.year, 1, 1), date(d.year, 12, 31)


def get_cashflow_series(
    db: Session,
    start_date: date,
    end_date: date,
    granularity: Granularity,
    wallet_id: int | None = None,
) -> CashflowResponse:
    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date tidak boleh lebih besar dari end_date",
        )
    if wallet_id is not None:
        _get_active_wallet(db, wallet_id)

    stmt = select(Transaction.date, Transaction.type, Transaction.amount).where(
        Transaction.deleted_at.is_(None),
        Transaction.date >= start_date,
        Transaction.date <= end_date,
        Transaction.type.in_(["masuk", "keluar"]),
    )
    if wallet_id is not None:
        stmt = stmt.where(Transaction.wallet_id == wallet_id)

    buckets: dict[str, dict] = {}
    # Pre-populate bucket kosong dalam rentang agar grafik konsisten
    cursor = start_date
    while cursor <= end_date:
        label, b_start, b_end = _bucket_for_date(cursor, granularity)
        if label not in buckets:
            buckets[label] = {
                "label": label,
                "start_date": max(b_start, start_date),
                "end_date": min(b_end, end_date),
                "income": 0,
                "expense": 0,
            }
        cursor = b_end + timedelta(days=1)

    for tx_date, tx_type, amount in db.execute(stmt).all():
        label, b_start, b_end = _bucket_for_date(tx_date, granularity)
        if label not in buckets:
            buckets[label] = {
                "label": label,
                "start_date": max(b_start, start_date),
                "end_date": min(b_end, end_date),
                "income": 0,
                "expense": 0,
            }
        if tx_type == "masuk":
            buckets[label]["income"] += int(amount)
        elif tx_type == "keluar":
            buckets[label]["expense"] += int(amount)

    running = 0
    points: list[CashflowPoint] = []
    for _, item in sorted(buckets.items(), key=lambda kv: kv[1]["start_date"]):
        net = item["income"] - item["expense"]
        running += net
        points.append(
            CashflowPoint(
                label=item["label"],
                start_date=item["start_date"],
                end_date=item["end_date"],
                income=item["income"],
                expense=item["expense"],
                net=net,
                cumulative_balance=running,
            )
        )
    return CashflowResponse(
        start_date=start_date,
        end_date=end_date,
        granularity=granularity,
        wallet_id=wallet_id,
        points=points,
    )


def get_category_breakdown(
    db: Session,
    start_date: date,
    end_date: date,
    tx_type: CategoryType,
    wallet_id: int | None = None,
) -> CategoryBreakdownResponse:
    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date tidak boleh lebih besar dari end_date",
        )
    if wallet_id is not None:
        _get_active_wallet(db, wallet_id)

    def _query_by_cat(d_start: date, d_end: date) -> dict[int | None, int]:
        stmt = (
            select(Transaction.category_id, func.coalesce(func.sum(Transaction.amount), 0))
            .where(
                Transaction.deleted_at.is_(None),
                Transaction.date >= d_start,
                Transaction.date <= d_end,
                Transaction.type == tx_type,
            )
            .group_by(Transaction.category_id)
        )
        if wallet_id is not None:
            stmt = stmt.where(Transaction.wallet_id == wallet_id)
        return {cat_id: int(total) for cat_id, total in db.execute(stmt).all()}

    prev_start, prev_end = get_previous_period_bounds(start_date, end_date)
    current_map = _query_by_cat(start_date, end_date)
    prev_map = _query_by_cat(prev_start, prev_end)

    all_cat_ids = {cid for cid in current_map.keys() if cid is not None} | {
        cid for cid in prev_map.keys() if cid is not None
    }
    categories = {
        c.id: c
        for c in db.scalars(select(Category).where(Category.id.in_(all_cat_ids))).all()
    } if all_cat_ids else {}

    total_current = sum(current_map.values())
    items: list[CategoryBreakdownItem] = []

    for cat_id, amount in sorted(current_map.items(), key=lambda kv: kv[1], reverse=True):
        cat = categories.get(cat_id) if cat_id is not None else None
        prev_amount = prev_map.get(cat_id, 0)
        percent = round((amount / total_current) * 100, 2) if total_current > 0 else 0.0
        items.append(
            CategoryBreakdownItem(
                category_id=cat_id,
                category_name=cat.name if cat else "Tanpa kategori",
                category_color=cat.color if cat else "#64748b",
                amount=amount,
                percent=percent,
                previous_amount=prev_amount,
                change_percent=_calc_change_percent(amount, prev_amount),
            )
        )

    return CategoryBreakdownResponse(
        start_date=start_date,
        end_date=end_date,
        type=tx_type,
        wallet_id=wallet_id,
        total=total_current,
        items=items,
    )


def get_budget_spent_map(db: Session, year: int, month: int) -> dict[int, int]:
    """Hitung realisasi pengeluaran per kategori untuk bulan tertentu."""
    start = date(year, month, 1)
    if month == 12:
        end = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        end = date(year, month + 1, 1) - timedelta(days=1)

    rows = db.execute(
        select(Transaction.category_id, func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.deleted_at.is_(None),
            Transaction.type == "keluar",
            Transaction.date >= start,
            Transaction.date <= end,
            Transaction.category_id.is_not(None),
        )
        .group_by(Transaction.category_id)
    ).all()
    return {int(cid): int(total) for cid, total in rows if cid is not None}


def default_month_bounds() -> tuple[date, date]:
    today = today_jakarta()
    start = today.replace(day=1)
    return start, today


def get_insights(
    db: Session,
    start_date: date,
    end_date: date,
    wallet_id: int | None = None,
) -> InsightsResponse:
    """Bangun insight otomatis dari perbandingan kategori & proyeksi saldo akhir bulan."""
    insights: list[InsightItem] = []
    breakdown = get_category_breakdown(db, start_date, end_date, "keluar", wallet_id)
    summary = get_summary(db, start_date, end_date, wallet_id)

    # Cari kategori dengan kenaikan/penurunan signifikan dibanding periode sebelumnya
    changed = [
        item
        for item in breakdown.items
        if item.previous_amount > 0 and item.change_percent is not None and abs(item.change_percent) >= 5
    ]
    changed.sort(key=lambda x: abs(x.change_percent or 0), reverse=True)
    for item in changed[:2]:
        pct = item.change_percent or 0
        if pct > 0:
            insights.append(
                InsightItem(
                    kind="up",
                    message=f"Pengeluaran {item.category_name} naik {abs(pct):.0f}% dibanding periode sebelumnya.",
                )
            )
        else:
            insights.append(
                InsightItem(
                    kind="down",
                    message=f"Pengeluaran {item.category_name} turun {abs(pct):.0f}% dibanding periode sebelumnya.",
                )
            )

    if not insights and breakdown.items:
        top = breakdown.items[0]
        insights.append(
            InsightItem(
                kind="info",
                message=f"Pengeluaran terbesar periode ini adalah {top.category_name} ({top.percent:.0f}%).",
            )
        )

    if summary.net.current > 0:
        insights.append(
            InsightItem(kind="down", message="Arus kas periode ini surplus. Pertahankan!")
        )
    elif summary.net.current < 0:
        insights.append(
            InsightItem(
                kind="up",
                message="Pengeluaran melebihi pemasukan pada periode ini (defisit).",
            )
        )

    # Proyeksi sampai akhir bulan berjalan berdasarkan rata-rata pengeluaran harian
    today = today_jakarta()
    days_in_month = monthrange(today.year, today.month)[1]
    days_elapsed = max(today.day, 1)
    days_remaining = max(days_in_month - today.day, 0)
    month_start = today.replace(day=1)
    _, spent_this_month = _sum_income_expense(db, month_start, today, wallet_id)
    avg_daily_expense = spent_this_month // days_elapsed
    projected_month_expense = spent_this_month + (avg_daily_expense * days_remaining)
    current_balance = get_total_balance(db, wallet_id)
    projected_end_balance = current_balance - (avg_daily_expense * days_remaining)

    return InsightsResponse(
        insights=insights[:3],
        projection=ProjectionInfo(
            days_elapsed=days_elapsed,
            days_remaining=days_remaining,
            days_in_month=days_in_month,
            avg_daily_expense=avg_daily_expense,
            spent_this_month=spent_this_month,
            projected_month_expense=projected_month_expense,
            current_balance=current_balance,
            projected_end_balance=projected_end_balance,
        ),
    )
