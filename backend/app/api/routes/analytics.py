"""Endpoint ringkasan keuangan, arus uang, dan rincian per kategori."""

from calendar import monthrange
from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.timezone import today_jakarta
from app.models import Transaction
from app.schemas.analytics import (
    CashflowResponse,
    CategoryBreakdownResponse,
    InsightsResponse,
    SummaryResponse,
)
from app.schemas.common import CategoryType, Granularity
from app.services.export import build_transactions_pdf
from app.services.finance import (
    default_month_bounds,
    get_cashflow_series,
    get_category_breakdown,
    get_insights,
    get_summary,
)

router = APIRouter(prefix="/analytics", tags=["Analitik"])


@router.get("/summary", response_model=SummaryResponse)
def summary(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    wallet_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> SummaryResponse:
    default_start, default_end = default_month_bounds()
    return get_summary(db, start_date or default_start, end_date or default_end, wallet_id)


@router.get("/cashflow", response_model=CashflowResponse)
def cashflow(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    granularity: Granularity = Query(default="harian"),
    wallet_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> CashflowResponse:
    default_start, default_end = default_month_bounds()
    return get_cashflow_series(
        db,
        start_date or default_start,
        end_date or default_end,
        granularity,
        wallet_id,
    )


@router.get("/categories", response_model=CategoryBreakdownResponse)
def category_breakdown(
    type: CategoryType = Query(default="keluar"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    wallet_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> CategoryBreakdownResponse:
    default_start, default_end = default_month_bounds()
    return get_category_breakdown(
        db,
        start_date or default_start,
        end_date or default_end,
        type,
        wallet_id,
    )


@router.get("/insights", response_model=InsightsResponse)
def insights(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    wallet_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> InsightsResponse:
    default_start, default_end = default_month_bounds()
    return get_insights(
        db,
        start_date or default_start,
        end_date or default_end,
        wallet_id,
    )


@router.get("/monthly-report/pdf")
def monthly_report_pdf(
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
) -> Response:
    today = today_jakarta()
    y = year or today.year
    m = month or today.month
    last_day = monthrange(y, m)[1]
    start = date(y, m, 1)
    end = date(y, m, last_day)
    txs = list(
        db.scalars(
            select(Transaction)
            .options(
                joinedload(Transaction.wallet),
                joinedload(Transaction.to_wallet),
                joinedload(Transaction.category),
            )
            .where(
                Transaction.deleted_at.is_(None),
                Transaction.date >= start,
                Transaction.date <= end,
            )
            .order_by(Transaction.date.asc(), Transaction.id.asc())
        ).all()
    )
    title = f"Laporan Bulanan Receh — {y}-{m:02d}"
    return Response(
        content=build_transactions_pdf(txs, title=title),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="receh-laporan-{y}-{m:02d}.pdf"'},
    )
