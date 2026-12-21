"""Entry point utama FastAPI untuk aplikasi Receh."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.deps import require_auth
from app.api.routes import (
    analytics,
    auth,
    budgets,
    categories,
    category_rules,
    import_batches,
    recurring,
    savings_goals,
    settings as settings_route,
    system,
    transactions,
    wallets,
)
from app.bot.runner import build_application, start_bot, stop_bot
from app.core.config import ROOT_DIR, get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.logging import setup_logging
from app.scheduler.jobs import run_scheduler_loop
from app.seed import seed_default_categories, seed_default_wallet


@asynccontextmanager
async def lifespan(_app: FastAPI):
    setup_logging()
    # Pastikan tabel tersedia saat dev cepat & seed data default idempotent
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_default_categories(db)
        seed_default_wallet(db)

    stop_event = asyncio.Event()
    scheduler_task = asyncio.create_task(run_scheduler_loop(stop_event))

    tg_app = build_application()
    if tg_app is not None:
        try:
            await start_bot(tg_app)
        except Exception:  # noqa: BLE001
            tg_app = None
    try:
        yield
    finally:
        stop_event.set()
        scheduler_task.cancel()
        if tg_app is not None:
            await stop_bot(tg_app)


app_settings = get_settings()

app = FastAPI(
    title="Receh API",
    description="API pencatat keuangan pribadi satu pengguna (Rupiah, Asia/Jakarta).",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=app_settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_PREFIX = "/api"
# Endpoint autentikasi terbuka (diproteksi rate limit PIN)
app.include_router(auth.router, prefix=API_PREFIX)

# Seluruh endpoint data diproteksi cookie sesi httpOnly
_auth_deps = [Depends(require_auth)]
app.include_router(wallets.router, prefix=API_PREFIX, dependencies=_auth_deps)
app.include_router(categories.router, prefix=API_PREFIX, dependencies=_auth_deps)
app.include_router(transactions.router, prefix=API_PREFIX, dependencies=_auth_deps)
app.include_router(budgets.router, prefix=API_PREFIX, dependencies=_auth_deps)
app.include_router(savings_goals.router, prefix=API_PREFIX, dependencies=_auth_deps)
app.include_router(recurring.router, prefix=API_PREFIX, dependencies=_auth_deps)
app.include_router(category_rules.router, prefix=API_PREFIX, dependencies=_auth_deps)
app.include_router(import_batches.router, prefix=API_PREFIX, dependencies=_auth_deps)
app.include_router(settings_route.router, prefix=API_PREFIX, dependencies=_auth_deps)
app.include_router(analytics.router, prefix=API_PREFIX, dependencies=_auth_deps)
app.include_router(system.router, prefix=API_PREFIX, dependencies=_auth_deps)


@app.get("/health", tags=["Sistem"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "app": "Receh", "timezone": app_settings.timezone}


# Sajikan hasil build frontend (produksi: cukup satu perintah uvicorn)
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        candidate = (FRONTEND_DIST / full_path).resolve()
        if (
            full_path
            and str(candidate).startswith(str(FRONTEND_DIST.resolve()))
            and candidate.is_file()
        ):
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
