"""Endpoint autentikasi PIN dengan pembatasan percobaan gagal (rate limit)."""

import time
from threading import Lock

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.security import (
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE_SECONDS,
    create_session_token,
    verify_pin,
    verify_session_token,
)

router = APIRouter(prefix="/auth", tags=["Autentikasi"])

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 5 * 60  # 5 menit

_rate_lock = Lock()
# key: ip -> (failed_count, lockout_until_timestamp)
_failed_attempts: dict[str, tuple[int, float]] = {}


class PinLoginRequest(BaseModel):
    pin: str = Field(..., min_length=1, max_length=32)


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def reset_rate_limit_state() -> None:
    """Helper untuk membersihkan state rate limit (dipakai di unit test)."""
    with _rate_lock:
        _failed_attempts.clear()


@router.post("/login")
def login(payload: PinLoginRequest, request: Request, response: Response) -> dict[str, bool]:
    key = _client_key(request)
    now = time.monotonic()

    with _rate_lock:
        count, locked_until = _failed_attempts.get(key, (0, 0.0))
        if locked_until > now:
            remaining = int(locked_until - now) + 1
            minutes = max(1, (remaining + 59) // 60)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Terlalu banyak percobaan PIN salah. Silakan tunggu sekitar {minutes} menit.",
            )

    if not verify_pin(payload.pin):
        with _rate_lock:
            count, locked_until = _failed_attempts.get(key, (0, 0.0))
            if locked_until and locked_until <= now:
                count = 0
            count += 1
            if count >= MAX_FAILED_ATTEMPTS:
                _failed_attempts[key] = (count, now + LOCKOUT_SECONDS)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Terlalu banyak percobaan PIN salah (5x). Akun dikunci selama 5 menit.",
                )
            _failed_attempts[key] = (count, 0.0)
            sisa = MAX_FAILED_ATTEMPTS - count
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"PIN salah. Sisa percobaan: {sisa} kali.",
        )

    with _rate_lock:
        _failed_attempts.pop(key, None)

    token = create_session_token()
    is_prod = get_settings().app_env.lower() == "production"
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        path="/",
    )
    return {"authenticated": True}


@router.post("/logout")
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"authenticated": False}


@router.get("/me")
def check_session(request: Request) -> dict[str, bool]:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token or not verify_session_token(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Belum masuk.",
        )
    return {"authenticated": True}
