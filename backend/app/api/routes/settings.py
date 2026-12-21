"""Endpoint pengaturan ringan satu pengguna (app_settings)."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import AppSetting
from app.schemas.entities import SettingOut, SettingUpdate

router = APIRouter(prefix="/settings", tags=["Pengaturan"])


@router.get("", response_model=list[SettingOut])
def list_settings(db: Session = Depends(get_db)) -> list[SettingOut]:
    return list(db.scalars(select(AppSetting).order_by(AppSetting.key.asc())).all())


@router.put("/{key}", response_model=SettingOut)
def upsert_setting(
    key: str,
    payload: SettingUpdate,
    db: Session = Depends(get_db),
) -> SettingOut:
    setting = db.get(AppSetting, key)
    if not setting:
        setting = AppSetting(key=key, value=payload.value)
        db.add(setting)
    else:
        setting.value = payload.value
    db.commit()
    db.refresh(setting)
    return setting
