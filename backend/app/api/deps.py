"""Dependency autentikasi sesi cookie untuk memproteksi endpoint /api."""

from fastapi import HTTPException, Request, status

from app.core.security import SESSION_COOKIE_NAME, verify_session_token


def require_auth(request: Request) -> None:
    """Pastikan request memiliki cookie sesi yang valid."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token or not verify_session_token(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Silakan masuk menggunakan PIN terlebih dahulu.",
        )
