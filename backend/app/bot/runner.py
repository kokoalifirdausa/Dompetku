"""Inisialisasi dan lifecycle polling bot Telegram dalam proses FastAPI."""

import asyncio
import logging

from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from app.bot.alerts import get_due_recurring_message
from app.bot.handlers import (
    cmd_anggaran,
    cmd_backup,
    cmd_bantuan,
    cmd_bulan,
    cmd_hariini,
    cmd_minggu,
    cmd_riwayat,
    cmd_saldo,
    cmd_start,
    cmd_undo,
    handle_callback,
    handle_photo,
    handle_text,
)
from app.core.config import get_settings
from app.core.database import SessionLocal

logger = logging.getLogger(__name__)


def build_application() -> Application | None:
    """Bangun Application python-telegram-bot; kembalikan None jika token belum diatur."""
    settings = get_settings()
    token = (settings.telegram_bot_token or "").strip()
    if not token or token == "your_telegram_bot_token_here":
        logger.warning("TELEGRAM_BOT_TOKEN belum dikonfigurasi; bot Telegram tidak dijalankan.")
        return None
    if not settings.telegram_allowed_user_id:
        logger.warning("TELEGRAM_ALLOWED_USER_ID belum diatur; bot akan mengabaikan semua pesan.")

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("bantuan", cmd_bantuan))
    app.add_handler(CommandHandler("saldo", cmd_saldo))
    app.add_handler(CommandHandler("hariini", cmd_hariini))
    app.add_handler(CommandHandler("minggu", cmd_minggu))
    app.add_handler(CommandHandler("bulan", cmd_bulan))
    app.add_handler(CommandHandler("anggaran", cmd_anggaran))
    app.add_handler(CommandHandler("riwayat", cmd_riwayat))
    app.add_handler(CommandHandler("undo", cmd_undo))
    app.add_handler(CommandHandler("backup", cmd_backup))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    return app


async def _send_due_recurring_reminder(tg_app: Application) -> None:
    allowed_id = get_settings().telegram_allowed_user_id
    if not allowed_id:
        return
    with SessionLocal() as db:
        msg = get_due_recurring_message(db)
    if msg:
        try:
            await tg_app.bot.send_message(chat_id=allowed_id, text=msg, parse_mode="Markdown")
        except Exception as exc:  # noqa: BLE001
            logger.error("Gagal mengirim pengingat transaksi berulang: %s", exc)


async def start_bot(tg_app: Application) -> None:
    """Mulai bot mode polling non-blocking untuk berjalan bersama uvicorn."""
    await tg_app.initialize()
    await tg_app.start()
    if tg_app.updater is not None:
        await tg_app.updater.start_polling(
            allowed_updates=Update.ALL_TYPES,
            drop_pending_updates=False,
        )
    logger.info("Bot Telegram Receh aktif (mode polling).")
    # Kirim pengingat transaksi berulang jatuh tempo saat startup (tanpa memblokir)
    asyncio.create_task(_send_due_recurring_reminder(tg_app))


async def stop_bot(tg_app: Application) -> None:
    """Hentikan polling bot dengan rapi saat server FastAPI mati."""
    try:
        if tg_app.updater is not None and tg_app.updater.running:
            await tg_app.updater.stop()
        if tg_app.running:
            await tg_app.stop()
        await tg_app.shutdown()
        logger.info("Bot Telegram Receh dihentikan.")
    except Exception as exc:  # noqa: BLE001
        logger.error("Gagal menghentikan bot Telegram: %s", exc)
