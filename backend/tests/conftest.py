"""Fixture pytest menggunakan SQLite in-memory terisolasi per test."""

import asyncio

import httpx
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import require_auth
from app.core.database import Base, get_db
from app.main import app
from app.seed import seed_default_categories


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    session = TestingSessionLocal()
    seed_default_categories(session)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def api_request(db_session):
    """Helper request ASGI sinkron tanpa ketergantungan socketpair TestClient."""

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[require_auth] = lambda: None

    def _request(method: str, path: str, **kwargs):
        async def _call():
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                return await client.request(method, path, **kwargs)

        return asyncio.run(_call())

    try:
        yield _request
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def raw_api_session(db_session):
    """Helper ASGI tanpa override require_auth, dengan cookie jar persisten."""

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db

    async def _run(callback):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await callback(client)

    try:
        yield lambda cb: asyncio.run(_run(cb))
    finally:
        app.dependency_overrides.clear()
