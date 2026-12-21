"""Endpoint CRUD aturan kata kunci -> kategori (category_rules)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models import Category, CategoryRule
from app.schemas.entities import CategoryRuleCreate, CategoryRuleOut, CategoryRuleUpdate

router = APIRouter(prefix="/category-rules", tags=["Aturan Kategori"])


def _serialize(rule: CategoryRule) -> CategoryRuleOut:
    return CategoryRuleOut(
        id=rule.id,
        keyword=rule.keyword,
        category_id=rule.category_id,
        category_name=rule.category.name if rule.category else None,
        category_type=rule.category.type if rule.category else None,
        priority=rule.priority,
        created_at=rule.created_at,
        updated_at=rule.updated_at,
    )


@router.get("", response_model=list[CategoryRuleOut])
def list_rules(db: Session = Depends(get_db)) -> list[CategoryRuleOut]:
    rows = db.scalars(
        select(CategoryRule)
        .options(joinedload(CategoryRule.category))
        .order_by(CategoryRule.priority.desc(), CategoryRule.keyword.asc())
    ).all()
    return [_serialize(r) for r in rows]


@router.post("", response_model=CategoryRuleOut, status_code=status.HTTP_201_CREATED)
def create_rule(payload: CategoryRuleCreate, db: Session = Depends(get_db)) -> CategoryRuleOut:
    if not db.get(Category, payload.category_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kategori tidak ditemukan")
    rule = CategoryRule(**payload.model_dump())
    db.add(rule)
    db.commit()
    loaded = db.scalar(
        select(CategoryRule)
        .options(joinedload(CategoryRule.category))
        .where(CategoryRule.id == rule.id)
    )
    assert loaded is not None
    return _serialize(loaded)


@router.patch("/{rule_id}", response_model=CategoryRuleOut)
def update_rule(
    rule_id: int,
    payload: CategoryRuleUpdate,
    db: Session = Depends(get_db),
) -> CategoryRuleOut:
    rule = db.get(CategoryRule, rule_id)
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aturan tidak ditemukan")
    updates = payload.model_dump(exclude_unset=True)
    if "category_id" in updates and not db.get(Category, updates["category_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kategori tidak ditemukan")
    for key, value in updates.items():
        setattr(rule, key, value)
    db.commit()
    loaded = db.scalar(
        select(CategoryRule)
        .options(joinedload(CategoryRule.category))
        .where(CategoryRule.id == rule.id)
    )
    assert loaded is not None
    return _serialize(loaded)


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: int, db: Session = Depends(get_db)) -> None:
    rule = db.get(CategoryRule, rule_id)
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aturan tidak ditemukan")
    db.delete(rule)
    db.commit()
