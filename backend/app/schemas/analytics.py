"""Skema Pydantic untuk endpoint ringkasan, arus uang, dan rincian kategori."""

from datetime import date

from pydantic import BaseModel

from app.schemas.common import CategoryType, Granularity


class PeriodMetric(BaseModel):
    current: int
    previous: int
    diff: int
    change_percent: float | None = None


class SummaryResponse(BaseModel):
    start_date: date
    end_date: date
    previous_start_date: date
    previous_end_date: date
    wallet_id: int | None = None
    total_balance: int
    income: PeriodMetric
    expense: PeriodMetric
    net: PeriodMetric


class CashflowPoint(BaseModel):
    label: str
    start_date: date
    end_date: date
    income: int
    expense: int
    net: int
    cumulative_balance: int = 0


class CashflowResponse(BaseModel):
    start_date: date
    end_date: date
    granularity: Granularity
    wallet_id: int | None = None
    points: list[CashflowPoint]


class CategoryBreakdownItem(BaseModel):
    category_id: int | None
    category_name: str
    category_color: str
    amount: int
    percent: float
    previous_amount: int
    change_percent: float | None = None


class CategoryBreakdownResponse(BaseModel):
    start_date: date
    end_date: date
    type: CategoryType
    wallet_id: int | None = None
    total: int
    items: list[CategoryBreakdownItem]


class InsightItem(BaseModel):
    kind: str  # "up" | "down" | "info"
    message: str


class ProjectionInfo(BaseModel):
    days_elapsed: int
    days_remaining: int
    days_in_month: int
    avg_daily_expense: int
    spent_this_month: int
    projected_month_expense: int
    current_balance: int
    projected_end_balance: int


class InsightsResponse(BaseModel):
    insights: list[InsightItem]
    projection: ProjectionInfo
