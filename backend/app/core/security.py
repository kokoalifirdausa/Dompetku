"""Utilitas verifikasi PIN dan penandatanganan sesi cookie (untuk Fase 3)."""

import hmac

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import get_settings

SESSION_COOKIE_NAME = "receh_session"
SESSION_MAX_AGE_SECONDS = 60 * 60 * 24 * 7  # 7 hari


def verify_pin(candidate_pin: str) -> bool:
    """Bandingkan PIN input dengan WEB_PIN secara constant-time."""
    expected = get_settings().web_pin
    if not expected:
        return False
    return hmac.compare_digest(candidate_pin.encode("utf-8"), expected.encode("utf-8"))


def create_session_token() -> str:
    serializer = URLSafeTimedSerializer(get_settings().secret_key)
    return serializer.dumps({"auth": True})


def verify_session_token(token: str) -> bool:
    serializer = URLSafeTimedSerializer(get_settings().secret_key)
    try:
        data = serializer.loads(token, max_age=SESSION_MAX_AGE_SECONDS)
        return bool(data.get("auth"))
    except (BadSignature, SignatureExpired):
        return False
