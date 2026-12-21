"""Unit test autentikasi PIN, rate limit 5x/5 menit, proteksi /api, dan insights."""

from datetime import date

from app.api.routes.auth import reset_rate_limit_state
from app.core.config import get_settings
from app.core.timezone import today_jakarta
from app.models import Category, Wallet
from app.schemas.entities import TransactionCreate
from app.services.finance import create_transaction_with_rules, get_cashflow_series, get_insights
from sqlalchemy import select


def test_api_requires_auth_and_login_flow(raw_api_session, monkeypatch):
    reset_rate_limit_state()
    settings = get_settings()
    monkeypatch.setattr(settings, "web_pin", "998877")

    async def _scenario(client):
        r_unauth = await client.get("/api/wallets")
        assert r_unauth.status_code == 401

        r_bad = await client.post("/api/auth/login", json={"pin": "000000"})
        assert r_bad.status_code == 401

        r_ok = await client.post("/api/auth/login", json={"pin": "998877"})
        assert r_ok.status_code == 200
        assert r_ok.json() == {"authenticated": True}
        assert "httponly" in r_ok.headers.get("set-cookie", "").lower()

        r_me = await client.get("/api/auth/me")
        assert r_me.status_code == 200

        r_wallets = await client.get("/api/wallets")
        assert r_wallets.status_code == 200

        r_out = await client.post("/api/auth/logout")
        assert r_out.status_code == 200

        r_after = await client.get("/api/wallets")
        assert r_after.status_code == 401

    raw_api_session(_scenario)
    reset_rate_limit_state()


def test_login_rate_limit_locks_after_5_failures(raw_api_session, monkeypatch):
    reset_rate_limit_state()
    settings = get_settings()
    monkeypatch.setattr(settings, "web_pin", "998877")

    async def _scenario(client):
        for _ in range(4):
            r = await client.post("/api/auth/login", json={"pin": "wrong"})
            assert r.status_code == 401

        r5 = await client.post("/api/auth/login", json={"pin": "wrong"})
        assert r5.status_code == 429

        # Walau PIN benar, tetap terkunci selama masa lockout
        r6 = await client.post("/api/auth/login", json={"pin": "998877"})
        assert r6.status_code == 429

    raw_api_session(_scenario)
    reset_rate_limit_state()


def test_insights_and_cumulative_cashflow(db_session):
    w = Wallet(name="Tunai", type="tunai", initial_balance=500_000)
    db_session.add(w)
    db_session.commit()
    db_session.refresh(w)

    gaji = db_session.scalar(select(Category).where(Category.name == "Gaji", Category.type == "masuk"))
    makan = db_session.scalar(select(Category).where(Category.name == "Makan", Category.type == "keluar"))
    assert gaji and makan

    today = today_jakarta()
    create_transaction_with_rules(
        db_session,
        TransactionCreate(date=today, type="masuk", amount=200_000, wallet_id=w.id, category_id=gaji.id),
    )
    create_transaction_with_rules(
        db_session,
        TransactionCreate(date=today, type="keluar", amount=50_000, wallet_id=w.id, category_id=makan.id),
    )

    cf = get_cashflow_series(db_session, today, today, "harian")
    assert len(cf.points) == 1
    assert cf.points[0].cumulative_balance == 150_000

    res = get_insights(db_session, today.replace(day=1), today)
    assert res.projection.current_balance == 650_000
    assert res.projection.spent_this_month == 50_000
    assert len(res.insights) >= 1
