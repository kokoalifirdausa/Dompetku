"""Endpoint CRUD target tabungan (savings_goals)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import SavingsGoal
from app.schemas.entities import SavingsGoalCreate, SavingsGoalOut, SavingsGoalUpdate

router = APIRouter(prefix="/savings-goals", tags=["Target Tabungan"])


def _serialize_goal(goal: SavingsGoal) -> SavingsGoalOut:
    percent = (
        round(min((goal.current_amount / goal.target_amount) * 100, 100.0), 2)
        if goal.target_amount > 0
        else 0.0
    )
    return SavingsGoalOut(
        id=goal.id,
        name=goal.name,
        target_amount=goal.target_amount,
        current_amount=goal.current_amount,
        deadline=goal.deadline,
        color=goal.color,
        icon=goal.icon,
        percent=percent,
        created_at=goal.created_at,
        updated_at=goal.updated_at,
    )


@router.get("", response_model=list[SavingsGoalOut])
def list_savings_goals(db: Session = Depends(get_db)) -> list[SavingsGoalOut]:
    goals = db.scalars(select(SavingsGoal).order_by(SavingsGoal.id.asc())).all()
    return [_serialize_goal(g) for g in goals]


@router.post("", response_model=SavingsGoalOut, status_code=status.HTTP_201_CREATED)
def create_savings_goal(
    payload: SavingsGoalCreate,
    db: Session = Depends(get_db),
) -> SavingsGoalOut:
    goal = SavingsGoal(**payload.model_dump())
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return _serialize_goal(goal)


@router.patch("/{goal_id}", response_model=SavingsGoalOut)
def update_savings_goal(
    goal_id: int,
    payload: SavingsGoalUpdate,
    db: Session = Depends(get_db),
) -> SavingsGoalOut:
    goal = db.get(SavingsGoal, goal_id)
    if not goal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Target tabungan tidak ditemukan"
        )
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(goal, key, value)
    db.commit()
    db.refresh(goal)
    return _serialize_goal(goal)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_savings_goal(goal_id: int, db: Session = Depends(get_db)) -> None:
    goal = db.get(SavingsGoal, goal_id)
    if not goal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Target tabungan tidak ditemukan"
        )
    db.delete(goal)
    db.commit()
