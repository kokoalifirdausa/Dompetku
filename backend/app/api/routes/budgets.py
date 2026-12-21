"""Endpoint CRUD anggaran bulanan (budgets)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.timezone import today_jakarta
from app.models import Budget, Category
from app.schemas.entities import BudgetCreate, BudgetOut, BudgetUpdate
from app.services.finance import get_budget_spent_map

router = APIRouter(prefix="/budgets", tags=["Anggaran"])


def _serialize_budget(budget: Budget, spent: int) -> BudgetOut:
    percent = round((spent / budget.monthly_limit) * 100, 2) if budget.monthly_limit > 0 else 0.0
    return BudgetOut(
        id=budget.id,
        category_id=budget.category_id,
        category_name=budget.category.name if budget.category else None,
        category_color=budget.category.color if budget.category else None,
        monthly_limit=budget.monthly_limit,
        spent=spent,
        percent=percent,
        created_at=budget.created_at,
        updated_at=budget.updated_at,
    )


@router.get("", response_model=list[BudgetOut])
def list_budgets(
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
) -> list[BudgetOut]:
    today = today_jakarta()
    target_year = year or today.year
    target_month = month or today.month
    spent_map = get_budget_spent_map(db, target_year, target_month)
    budgets = db.scalars(select(Budget).options(joinedload(Budget.category))).all()
    return [_serialize_budget(b, spent_map.get(b.category_id, 0)) for b in budgets]


@router.post("", response_model=BudgetOut, status_code=status.HTTP_201_CREATED)
def create_budget(payload: BudgetCreate, db: Session = Depends(get_db)) -> BudgetOut:
    cat = db.get(Category, payload.category_id)
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kategori tidak ditemukan")
    if cat.type != "keluar":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Anggaran hanya dapat dipasang pada kategori pengeluaran",
        )
    budget = Budget(category_id=payload.category_id, monthly_limit=payload.monthly_limit)
    db.add(budget)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Anggaran untuk kategori ini sudah ada",
        )
    db.refresh(budget)
    today = today_jakarta()
    spent = get_budget_spent_map(db, today.year, today.month).get(budget.category_id, 0)
    loaded = db.scalar(
        select(Budget).options(joinedload(Budget.category)).where(Budget.id == budget.id)
    )
    assert loaded is not None
    return _serialize_budget(loaded, spent)


@router.patch("/{budget_id}", response_model=BudgetOut)
def update_budget(
    budget_id: int,
    payload: BudgetUpdate,
    db: Session = Depends(get_db),
) -> BudgetOut:
    budget = db.scalar(
        select(Budget).options(joinedload(Budget.category)).where(Budget.id == budget_id)
    )
    if not budget:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Anggaran tidak ditemukan")
    budget.monthly_limit = payload.monthly_limit
    db.commit()
    db.refresh(budget)
    today = today_jakarta()
    spent = get_budget_spent_map(db, today.year, today.month).get(budget.category_id, 0)
    return _serialize_budget(budget, spent)


@router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(budget_id: int, db: Session = Depends(get_db)) -> None:
    budget = db.get(Budget, budget_id)
    if not budget:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Anggaran tidak ditemukan")
    db.delete(budget)
    db.commit()
