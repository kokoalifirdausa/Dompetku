"""Handler perintah, pesan natural, inline keyboard, dan foto struk bot Telegram."""

from datetime import timedelta
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from app.bot.alerts import check_budget_alert
from app.bot.parser import parse_message
from app.core.config import RECEIPTS_DIR, get_settings
from app.core.database import SessionLocal
from app.core.timezone import format_rupiah, now_jakarta, today_jakarta
from app.models import AppSetting, Budget, Category, Transaction, Wallet
from app.schemas.entities import TransactionCreate
from app.seed import seed_default_categories, seed_default_wallet
from app.services.backup import create_backup
from app.services.finance import (
    calculate_all_wallet_balances,
    create_transaction_with_rules,
    get_budget_spent_map,
    get_summary,
    restore_transaction,
    soft_delete_transaction,
)

logger = logging.getLogger(__name__)


def is_authorized(update: Update) -> bool:
    """Hanya izinkan TELEGRAM_ALLOWED_USER_ID; pengguna lain diabaikan tanpa balasan."""
    allowed_id = get_settings().telegram_allowed_user_id
    user = update.effective_user
    return bool(allowed_id and user and user.id == allowed_id)


def _get_default_wallet(db: Session) -> Wallet:
    setting = db.get(AppSetting, "default_wallet_id")
    if setting and setting.value.isdigit():
        wallet = db.get(Wallet, int(setting.value))
        if wallet and not wallet.is_archived:
            return wallet
    return seed_default_wallet(db)


def _tx_keyboard(tx: Transaction) -> InlineKeyboardMarkup:
    buttons = []
    if tx.type != "transfer":
        buttons.append(InlineKeyboardButton("Ubah kategori", callback_data=f"catmenu:{tx.id}"))
    buttons.append(InlineKeyboardButton("Ubah dompet", callback_data=f"walmenu:{tx.id}"))
    buttons.append(InlineKeyboardButton("Hapus", callback_data=f"del:{tx.id}"))
    return InlineKeyboardMarkup([buttons])


def _format_tx_confirmation(
    tx: Transaction,
    wallet_name: str,
    to_wallet_name: str | None = None,
    category_name: str | None = None,
    admin_fee_tx: Transaction | None = None,
    has_attachment: bool = False,
) -> str:
    if tx.type == "transfer":
        lines = [
            "🔁 *Transfer tercatat*",
            f"Nominal: *{format_rupiah(tx.amount)}*",
            f"Dari: *{wallet_name}* → *{to_wallet_name or '-'}*",
            f"Tanggal: {tx.date.isoformat()}",
        ]
        if admin_fee_tx:
            lines.append(
                f"Biaya admin: *{format_rupiah(admin_fee_tx.amount)}* (dicatat terpisah sebagai pengeluaran)"
            )
    else:
        icon = "💰" if tx.type == "masuk" else "💸"
        label = "Pemasukan tercatat" if tx.type == "masuk" else "Pengeluaran tercatat"
        lines = [
            f"{icon} *{label}*",
            f"Nominal: *{format_rupiah(tx.amount)}*",
            f"Catatan: {tx.note or '-'}",
            f"Kategori: *{category_name or 'Tanpa kategori'}*",
            f"Dompet: *{wallet_name}*",
            f"Tanggal: {tx.date.isoformat()}",
        ]
    if has_attachment or tx.attachment_path:
        lines.append("Lampiran: 📎 Foto struk tersimpan")
    return "\n".join(lines)


def _load_tx_full(db: Session, tx_id: int) -> Transaction | None:
    return db.scalar(
        select(Transaction)
        .options(
            joinedload(Transaction.wallet),
            joinedload(Transaction.to_wallet),
            joinedload(Transaction.category),
        )
        .where(Transaction.id == tx_id)
    )


async def cmd_start(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update) or not update.message:
        return
    await update.message.reply_text(
        "Halo! Saya *Receh*, pencatat keuangan pribadimu.\n\n"
        "Langsung ketik transaksimu, contoh:\n"
        "• `bakso 18rb`\n"
        "• `parkir kampus 2000`\n"
        "• `gajian 5jt`\n"
        "• `es jeruk 6.500 gopay`\n"
        "• `transfer tunai ke gopay 100rb`\n\n"
        "Ketik /bantuan untuk daftar perintah lengkap.",
        parse_mode=ParseMode.MARKDOWN,
    )


async def cmd_bantuan(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update) or not update.message:
        return
    text = (
        "*Daftar Perintah Receh*\n"
        "• /saldo — Lihat saldo semua dompet\n"
        "• /hariini — Ringkasan transaksi hari ini\n"
        "• /minggu — Ringkasan 7 hari terakhir\n"
        "• /bulan — Ringkasan bulan ini\n"
        "• /anggaran — Cek pemakaian anggaran bulanan\n"
        "• /riwayat — 10 transaksi terakhir\n"
        "• /undo — Batalkan (hapus) transaksi terakhir\n"
        "• /backup — Buat & kirim file backup database\n"
        "• /bantuan — Tampilkan pesan ini\n\n"
        "*Cara Input Cepat*\n"
        "• `bakso 18rb` (pengeluaran, dompet default Tunai)\n"
        "• `es jeruk 6.500 gopay` (spesifikasi dompet)\n"
        "• `gajian 5jt` (pemasukan)\n"
        "• `transfer tunai ke gopay 100rb admin 1000`\n"
        "• Kirim *foto struk* dengan caption nominal, atau kirim langsung untuk ditempel ke transaksi terakhir."
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def cmd_saldo(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update) or not update.message:
        return
    with SessionLocal() as db:
        wallets = db.scalars(
            select(Wallet).where(Wallet.is_archived.is_(False)).order_by(Wallet.name.asc())
        ).all()
        balances = calculate_all_wallet_balances(db)
        if not wallets:
            await update.message.reply_text("Belum ada dompet. Tambahkan lewat dashboard atau seed.")
            return
        lines = ["*Saldo Saat Ini*"]
        total = 0
        for w in wallets:
            bal = balances.get(w.id, w.initial_balance)
            total += bal
            lines.append(f"• {w.name} ({w.type}): *{format_rupiah(bal)}*")
        lines.append(f"\nTotal: *{format_rupiah(total)}*")
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)


async def _send_period_summary(
    update: Update,
    title: str,
    start_date,
    end_date,
) -> None:
    if not update.message:
        return
    with SessionLocal() as db:
        summary = get_summary(db, start_date, end_date)
        net_icon = "🟢" if summary.net.current >= 0 else "🔴"
        lines = [
            f"*{title}* ({start_date.isoformat()} s.d. {end_date.isoformat()})",
            f"💰 Pemasukan: *{format_rupiah(summary.income.current)}*",
            f"💸 Pengeluaran: *{format_rupiah(summary.expense.current)}*",
            f"{net_icon} Selisih: *{format_rupiah(summary.net.current)}*",
        ]
        if summary.total_balance is not None:
            lines.append(f"\nTotal saldo saat ini: *{format_rupiah(summary.total_balance)}*")
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)


async def cmd_hariini(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    today = today_jakarta()
    await _send_period_summary(update, "Ringkasan Hari Ini", today, today)


async def cmd_minggu(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    today = today_jakarta()
    await _send_period_summary(update, "Ringkasan 7 Hari Terakhir", today - timedelta(days=6), today)


async def cmd_bulan(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    today = today_jakarta()
    await _send_period_summary(update, "Ringkasan Bulan Ini", today.replace(day=1), today)


async def cmd_anggaran(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update) or not update.message:
        return
    today = today_jakarta()
    with SessionLocal() as db:
        budgets = db.scalars(select(Budget).options(joinedload(Budget.category))).all()
        if not budgets:
            await update.message.reply_text("Belum ada anggaran bulanan yang diatur.")
            return
        spent_map = get_budget_spent_map(db, today.year, today.month)
        lines = [f"*Anggaran Bulan {today.year}-{today.month:02d}*"]
        for b in budgets:
            spent = spent_map.get(b.category_id, 0)
            pct = (spent / b.monthly_limit) * 100 if b.monthly_limit > 0 else 0
            badge = "🚨" if pct >= 100 else ("⚠️" if pct >= 80 else "✅")
            cat_name = b.category.name if b.category else "Kategori"
            lines.append(
                f"{badge} *{cat_name}*: {format_rupiah(spent)} / {format_rupiah(b.monthly_limit)} ({pct:.0f}%)"
            )
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)


async def cmd_riwayat(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update) or not update.message:
        return
    with SessionLocal() as db:
        txs = db.scalars(
            select(Transaction)
            .options(
                joinedload(Transaction.wallet),
                joinedload(Transaction.to_wallet),
                joinedload(Transaction.category),
            )
            .where(Transaction.deleted_at.is_(None))
            .order_by(Transaction.date.desc(), Transaction.id.desc())
            .limit(10)
        ).all()
        if not txs:
            await update.message.reply_text("Belum ada transaksi yang tercatat.")
            return
        lines = ["*10 Transaksi Terakhir*"]
        for tx in txs:
            if tx.type == "transfer":
                dst = tx.to_wallet.name if tx.to_wallet else "-"
                lines.append(
                    f"• `{tx.date.isoformat()}` 🔁 {format_rupiah(tx.amount)} ({tx.wallet.name} → {dst})"
                )
            else:
                icon = "💰" if tx.type == "masuk" else "💸"
                cat = tx.category.name if tx.category else "-"
                lines.append(
                    f"• `{tx.date.isoformat()}` {icon} {format_rupiah(tx.amount)} — {tx.note or cat} ({cat}, {tx.wallet.name})"
                )
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)


async def cmd_undo(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update) or not update.message:
        return
    with SessionLocal() as db:
        last_tx = db.scalar(
            select(Transaction)
            .where(Transaction.deleted_at.is_(None))
            .order_by(Transaction.id.desc())
            .limit(1)
        )
        if not last_tx:
            await update.message.reply_text("Tidak ada transaksi aktif yang bisa dibatalkan.")
            return
        soft_delete_transaction(db, last_tx)
        kb = InlineKeyboardMarkup(
            [[InlineKeyboardButton("Pulihkan", callback_data=f"restore:{last_tx.id}")]]
        )
        await update.message.reply_text(
            f"🗑️ Transaksi terakhir dibatalkan: *{format_rupiah(last_tx.amount)}* — {last_tx.note or last_tx.type}.",
            reply_markup=kb,
            parse_mode=ParseMode.MARKDOWN,
        )


async def cmd_backup(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    """Buat backup SQLite terbaru dan kirimkan filenya ke user Telegram."""
    if not is_authorized(update) or not update.message:
        return
    try:
        backup_path = create_backup()
        with open(backup_path, "rb") as f:
            await update.message.reply_document(
                document=f,
                filename=backup_path.name,
                caption=f"💾 Backup database Receh berhasil dibuat: `{backup_path.name}`",
                parse_mode=ParseMode.MARKDOWN,
            )
    except Exception as exc:  # noqa: BLE001
        logger.error("Gagal membuat/mengirim backup via Telegram: %s", exc)
        await update.message.reply_text("Maaf, gagal membuat backup database saat ini.")


async def _record_from_text(
    update: Update,
    text: str,
    attachment_path: str | None = None,
) -> None:
    if not update.message:
        return
    with SessionLocal() as db:
        seed_default_categories(db)
        default_wallet = _get_default_wallet(db)
        parsed = parse_message(db, text, default_wallet)

        if parsed.is_ambiguous:
            await update.message.reply_text(
                parsed.question or "Pesan kurang jelas. Contoh: `bakso 18rb`.",
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        assert parsed.type is not None and parsed.amount is not None and parsed.wallet_id is not None
        payload = TransactionCreate(
            date=today_jakarta(),
            type=parsed.type,
            amount=parsed.amount,
            wallet_id=parsed.wallet_id,
            to_wallet_id=parsed.to_wallet_id,
            category_id=parsed.category_id,
            note=parsed.note,
            source="telegram",
            admin_fee=parsed.admin_fee,
        )
        tx, admin_tx = create_transaction_with_rules(db, payload)
        if attachment_path:
            tx.attachment_path = attachment_path
            db.commit()
            db.refresh(tx)

        loaded = _load_tx_full(db, tx.id)
        assert loaded is not None
        msg = _format_tx_confirmation(
            loaded,
            wallet_name=loaded.wallet.name if loaded.wallet else "-",
            to_wallet_name=loaded.to_wallet.name if loaded.to_wallet else None,
            category_name=loaded.category.name if loaded.category else None,
            admin_fee_tx=admin_tx,
            has_attachment=bool(attachment_path),
        )
        await update.message.reply_text(
            msg,
            reply_markup=_tx_keyboard(loaded),
            parse_mode=ParseMode.MARKDOWN,
        )

        # Peringatan anggaran 80% / 100% untuk transaksi keluar (termasuk biaya admin)
        checked_cats: set[int] = set()
        for target_tx in (tx, admin_tx):
            if target_tx and target_tx.type == "keluar" and target_tx.category_id:
                if target_tx.category_id in checked_cats:
                    continue
                checked_cats.add(target_tx.category_id)
                alert = check_budget_alert(db, target_tx.category_id)
                if alert:
                    await update.message.reply_text(alert, parse_mode=ParseMode.MARKDOWN)


async def handle_text(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update) or not update.message or not update.message.text:
        return
    await _record_from_text(update, update.message.text)


async def handle_photo(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    """Simpan foto struk ke data/receipts/ dan lampirkan ke transaksi."""
    if not is_authorized(update) or not update.message or not update.message.photo:
        return

    RECEIPTS_DIR.mkdir(parents=True, exist_ok=True)
    largest_photo = update.message.photo[-1]
    tg_file = await largest_photo.get_file()
    stamp = now_jakarta().strftime("%Y%m%d_%H%M%S")
    filename = f"struk_{stamp}_{largest_photo.file_unique_id}.jpg"
    dest_path: Path = RECEIPTS_DIR / filename
    await tg_file.download_to_drive(custom_path=str(dest_path))
    rel_path = f"data/receipts/{filename}"

    caption = (update.message.caption or "").strip()
    if caption:
        await _record_from_text(update, caption, attachment_path=rel_path)
        return

    # Tanpa caption: tempelkan ke transaksi aktif terakhir (dalam 10 menit terakhir)
    with SessionLocal() as db:
        last_tx = db.scalar(
            select(Transaction)
            .where(Transaction.deleted_at.is_(None))
            .order_by(Transaction.id.desc())
            .limit(1)
        )
        if last_tx and (now_jakarta() - last_tx.created_at.replace(tzinfo=now_jakarta().tzinfo)) <= timedelta(minutes=10):
            last_tx.attachment_path = rel_path
            db.commit()
            await update.message.reply_text(
                f"📎 Foto struk disimpan & dilampirkan ke transaksi terakhir (*{format_rupiah(last_tx.amount)}* — {last_tx.note or last_tx.type}).",
                parse_mode=ParseMode.MARKDOWN,
            )
            return

    await update.message.reply_text(
        "📎 Foto struk sudah disimpan. Untuk mencatat transaksinya sekaligus, kirim foto dengan caption seperti `bakso 18rb`.",
        parse_mode=ParseMode.MARKDOWN,
    )


async def handle_callback(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update) or not update.callback_query:
        return
    query = update.callback_query
    await query.answer()
    data = query.data or ""
    parts = data.split(":")
    action = parts[0]

    with SessionLocal() as db:
        if action == "catmenu" and len(parts) == 2:
            tx = db.get(Transaction, int(parts[1]))
            if not tx or tx.deleted_at is not None or tx.type == "transfer":
                await query.edit_message_text("Transaksi tidak ditemukan atau sudah dihapus.")
                return
            cats = db.scalars(
                select(Category).where(Category.type == tx.type).order_by(Category.name.asc())
            ).all()
            rows = []
            for i in range(0, len(cats), 2):
                rows.append(
                    [
                        InlineKeyboardButton(c.name, callback_data=f"setcat:{tx.id}:{c.id}")
                        for c in cats[i : i + 2]
                    ]
                )
            rows.append([InlineKeyboardButton("⬅️ Kembali", callback_data=f"back:{tx.id}")])
            await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(rows))
            return

        if action == "setcat" and len(parts) == 3:
            tx = db.get(Transaction, int(parts[1]))
            cat = db.get(Category, int(parts[2]))
            if not tx or tx.deleted_at is not None or not cat:
                await query.edit_message_text("Transaksi atau kategori tidak ditemukan.")
                return
            tx.category_id = cat.id
            db.commit()
            loaded = _load_tx_full(db, tx.id)
            assert loaded is not None
            await query.edit_message_text(
                _format_tx_confirmation(
                    loaded,
                    wallet_name=loaded.wallet.name if loaded.wallet else "-",
                    category_name=loaded.category.name if loaded.category else None,
                ),
                reply_markup=_tx_keyboard(loaded),
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        if action == "walmenu" and len(parts) == 2:
            tx = db.get(Transaction, int(parts[1]))
            if not tx or tx.deleted_at is not None:
                await query.edit_message_text("Transaksi tidak ditemukan atau sudah dihapus.")
                return
            wallets = db.scalars(
                select(Wallet).where(Wallet.is_archived.is_(False)).order_by(Wallet.name.asc())
            ).all()
            rows = [
                [InlineKeyboardButton(w.name, callback_data=f"setwal:{tx.id}:{w.id}")]
                for w in wallets
            ]
            rows.append([InlineKeyboardButton("⬅️ Kembali", callback_data=f"back:{tx.id}")])
            await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(rows))
            return

        if action == "setwal" and len(parts) == 3:
            tx = db.get(Transaction, int(parts[1]))
            wallet = db.get(Wallet, int(parts[2]))
            if not tx or tx.deleted_at is not None or not wallet:
                await query.edit_message_text("Transaksi atau dompet tidak ditemukan.")
                return
            tx.wallet_id = wallet.id
            db.commit()
            loaded = _load_tx_full(db, tx.id)
            assert loaded is not None
            await query.edit_message_text(
                _format_tx_confirmation(
                    loaded,
                    wallet_name=loaded.wallet.name if loaded.wallet else "-",
                    to_wallet_name=loaded.to_wallet.name if loaded.to_wallet else None,
                    category_name=loaded.category.name if loaded.category else None,
                ),
                reply_markup=_tx_keyboard(loaded),
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        if action == "del" and len(parts) == 2:
            tx = db.get(Transaction, int(parts[1]))
            if not tx or tx.deleted_at is not None:
                await query.edit_message_text("Transaksi sudah dihapus sebelumnya.")
                return
            soft_delete_transaction(db, tx)
            kb = InlineKeyboardMarkup(
                [[InlineKeyboardButton("Pulihkan", callback_data=f"restore:{tx.id}")]]
            )
            await query.edit_message_text(
                f"🗑️ Transaksi dihapus: *{format_rupiah(tx.amount)}* — {tx.note or tx.type}.",
                reply_markup=kb,
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        if action == "restore" and len(parts) == 2:
            tx = db.get(Transaction, int(parts[1]))
            if not tx:
                await query.edit_message_text("Transaksi tidak ditemukan.")
                return
            restore_transaction(db, tx)
            loaded = _load_tx_full(db, tx.id)
            assert loaded is not None
            await query.edit_message_text(
                "↩️ Transaksi dipulihkan!\n\n"
                + _format_tx_confirmation(
                    loaded,
                    wallet_name=loaded.wallet.name if loaded.wallet else "-",
                    to_wallet_name=loaded.to_wallet.name if loaded.to_wallet else None,
                    category_name=loaded.category.name if loaded.category else None,
                ),
                reply_markup=_tx_keyboard(loaded),
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        if action == "back" and len(parts) == 2:
            loaded = _load_tx_full(db, int(parts[1]))
            if not loaded or loaded.deleted_at is not None:
                await query.edit_message_text("Transaksi tidak ditemukan atau sudah dihapus.")
                return
            await query.edit_message_reply_markup(reply_markup=_tx_keyboard(loaded))
