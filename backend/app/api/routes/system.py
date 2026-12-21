"""Endpoint sistem untuk manajemen backup & restore database SQLite."""

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from app.services.backup import (
    create_backup,
    list_backups,
    resolve_backup_file,
    restore_backup,
)

router = APIRouter(prefix="/system", tags=["Sistem & Backup"])


@router.get("/backups")
def get_backups() -> list[dict]:
    return list_backups()


@router.post("/backups", status_code=status.HTTP_201_CREATED)
def trigger_backup() -> dict:
    try:
        path = create_backup()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    stat = path.stat()
    return {
        "filename": path.name,
        "size_bytes": stat.st_size,
        "modified_at": stat.st_mtime,
    }


@router.get("/backups/{filename}/download")
def download_backup(filename: str):
    try:
        target = resolve_backup_file(filename)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return FileResponse(
        path=str(target),
        filename=target.name,
        media_type="application/octet-stream",
    )


@router.post("/backups/{filename}/restore")
def restore_from_backup(filename: str) -> dict[str, str]:
    try:
        safety = restore_backup(filename)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return {
        "status": "restored",
        "restored_from": filename,
        "safety_backup": safety.name,
    }
