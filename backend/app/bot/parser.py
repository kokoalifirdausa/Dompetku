"""Parser bahasa natural Bahasa Indonesia untuk input transaksi bot Telegram."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category, CategoryRule, Wallet

# Kata kunci umum bawaan sebagai fallback setelah category_rules di database
INCOME_KEYWORDS = (
    "gajian",
    "gaji",
    "bonus",
    "thr",
    "refund",
    "cashback",
    "dividen",
    "honor",
    "komisi",
    "pemasukan",
    "terima",
    "dapat",
    "uang saku",
    "bunga bank",
)

DEFAULT_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    # Keluar
    "Makan": (
        "bakso", "nasi", "ayam", "mie", "soto", "sate", "burger", "pizza",
        "makan", "sarapan", "warteg", "padang", "geprek", "seblak", "roti",
        "martabak", "rendang", "bubur", "pecel", "kfc", "mcd", "hokben",
        "snack", "jajan", "gorengan", "somay", "siomay", "cimol", "dimsum",
    ),
    "Minum": (
        "kopi", "coffee", "es jeruk", "es teh", "teh", "boba", "matcha",
        "jus", "air mineral", "aqua", "minum", "susu", "starbucks", "janji jiwa",
        "kenangan", "chatime", "mixue", "haus", "fore",
    ),
    "Transportasi": (
        "parkir", "bensin", "pertalite", "pertamax", "ojol", "gojek", "goride",
        "gocar", "grab", "maxim", "indrive", "kereta", "krl", "mrt", "lrt",
        "busway", "transjakarta", "tj", "tol", "etoll", "e-toll", "angko",
        "angkot", "servis", "oli", "tambal ban", "taksi", "bluebird",
    ),
    "Hiburan": (
        "nonton", "bioskop", "cgv", "xxi", "netflix", "spotify", "youtube",
        "game", "steam", "topup game", "mlbb", "valorant", "konser", "tiket",
        "liburan", "karaoke", "biliar", "healing", "wisata", "buku",
    ),
    "Listrik": (
        "listrik", "pln", "token", "tagihan listrik", "wifi", "indihome",
        "biznet", "air pdam", "pdam", "pulsa", "kuota", "paket data", "telkomsel",
    ),
    "Biaya admin": (
        "biaya admin", "admin bank", "biaya transfer", "biaya topup", "fee",
    ),
    # Masuk
    "Gaji": ("gaji", "gajian", "honor", "upah", "uang saku"),
    "Bonus": ("bonus", "thr", "komisi", "cashback", "hadiah", "dividen", "refund"),
}

# Pola nominal: opsional "rp", angka (mendukung titik ribuan atau koma/titik desimal), opsional satuan
_AMOUNT_PATTERN = re.compile(
    r"(?i)(?<![\w])(?:rp\.?\s*)?(\d{1,3}(?:\.\d{3})+|\d+(?:[.,]\d+)?)\s*(jt|juta|rb|ribu|k)?(?![\w])"
)

_ADMIN_FEE_PATTERN = re.compile(
    r"(?i)(?:\b(?:admin|biaya|fee)\b)\s*(?:rp\.?\s*)?(\d{1,3}(?:\.\d{3})+|\d+(?:[.,]\d+)?)\s*(jt|juta|rb|ribu|k)?"
)

_TRANSFER_PATTERN = re.compile(
    r"(?i)\b(?:transfer|tf)\b\s+(.+?)\s+\bke\b\s+([^\d]+?)(?=\s+(?:rp\.?\s*)?\d|\s*$)"
)


@dataclass
class ParsedTransaction:
    is_ambiguous: bool = False
    question: str | None = None
    type: str | None = None  # masuk | keluar | transfer
    amount: int | None = None
    admin_fee: int = 0
    wallet_id: int | None = None
    wallet_name: str | None = None
    to_wallet_id: int | None = None
    to_wallet_name: str | None = None
    category_id: int | None = None
    category_name: str | None = None
    note: str = ""


def _parse_amount_token(num_str: str, unit: str | None) -> int | None:
    """Konversi token nominal bahasa Indonesia ke integer rupiah."""
    unit_norm = (unit or "").lower()
    if unit_norm in ("jt", "juta"):
        normalized = num_str.replace(",", ".")
        try:
            value = Decimal(normalized) * Decimal(1_000_000)
        except InvalidOperation:
            return None
        return int(value) if value == int(value) and value > 0 else None

    if unit_norm in ("rb", "ribu", "k"):
        normalized = num_str.replace(",", ".")
        try:
            value = Decimal(normalized) * Decimal(1_000)
        except InvalidOperation:
            return None
        return int(value) if value == int(value) and value > 0 else None

    # Tanpa satuan: dukung titik ribuan seperti "6.500" atau "1.250.000"
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", num_str):
        val = int(num_str.replace(".", ""))
        return val if val > 0 else None

    # Tolak angka desimal tanpa satuan (mis. "12.5") agar tidak menebak
    if "." in num_str or "," in num_str:
        return None

    val = int(num_str)
    return val if val > 0 else None


def extract_amounts(text: str) -> list[tuple[int, int, int]]:
    """Kembalikan daftar (nominal, start, end) yang ditemukan dalam teks."""
    results: list[tuple[int, int, int]] = []
    for match in _AMOUNT_PATTERN.finditer(text):
        amount = _parse_amount_token(match.group(1), match.group(2))
        if amount is not None:
            results.append((amount, match.start(), match.end()))
    return results


def _match_wallet(text_fragment: str, wallets: list[Wallet]) -> Wallet | None:
    """Cocokkan nama dompet terpanjang secara case-insensitive pada potongan teks."""
    low = text_fragment.strip().lower()
    if not low:
        return None
    for w in sorted(wallets, key=lambda x: len(x.name), reverse=True):
        pattern = re.compile(rf"(?<!\w){re.escape(w.name.lower())}(?!\w)")
        if pattern.search(low):
            return w
    return None


def _guess_category(
    db: Session,
    text: str,
    tx_type: str,
    categories: list[Category],
) -> Category | None:
    """Tebak kategori dari category_rules DB lalu kamus kata kunci umum."""
    low = text.lower()
    cat_by_id = {c.id: c for c in categories if c.type == tx_type}
    cat_by_name = {c.name.lower(): c for c in categories if c.type == tx_type}

    # 1. Prioritas utama: aturan kata kunci buatan pengguna di category_rules
    rules = db.scalars(
        select(CategoryRule).order_by(CategoryRule.priority.desc(), CategoryRule.id.asc())
    ).all()
    for rule in rules:
        if rule.category_id in cat_by_id and rule.keyword in low:
            return cat_by_id[rule.category_id]

    # 2. Fallback: kata kunci umum bawaan
    for cat_name, keywords in DEFAULT_CATEGORY_KEYWORDS.items():
        cat = cat_by_name.get(cat_name.lower())
        if not cat:
            continue
        for kw in keywords:
            if kw in low:
                return cat

    # 3. Default terakhir: 'Lainnya'
    return cat_by_name.get("lainnya")


def parse_message(
    db: Session,
    text: str,
    default_wallet: Wallet,
) -> ParsedTransaction:
    """Parse teks input pengguna menjadi transaksi terstruktur atau pertanyaan klarifikasi."""
    raw = (text or "").strip()
    if not raw:
        return ParsedTransaction(
            is_ambiguous=True,
            question="Pesannya kosong. Contoh input: `bakso 18rb` atau `gajian 5jt`.",
        )

    wallets = list(db.scalars(select(Wallet).where(Wallet.is_archived.is_(False))).all())
    categories = list(db.scalars(select(Category)).all())
    low = raw.lower()

    # Ekstrak biaya admin opsional (khusus transfer)
    admin_fee = 0
    working = raw
    admin_match = _ADMIN_FEE_PATTERN.search(working)
    if admin_match:
        parsed_fee = _parse_amount_token(admin_match.group(1), admin_match.group(2))
        if parsed_fee is not None:
            admin_fee = parsed_fee
            working = (working[:admin_match.start()] + " " + working[admin_match.end():]).strip()

    # --- Kasus 1: Transfer antar dompet ---
    is_transfer_intent = bool(re.search(r"(?i)\b(?:transfer|tf)\b", working))
    if is_transfer_intent and re.search(r"(?i)\bke\b", working):
        tr_match = _TRANSFER_PATTERN.search(working)
        amounts = extract_amounts(working)
        if len(amounts) == 0:
            return ParsedTransaction(
                is_ambiguous=True,
                question="Nominal transfernya berapa? Contoh: `transfer tunai ke gopay 100rb`.",
            )
        if len(amounts) > 1:
            return ParsedTransaction(
                is_ambiguous=True,
                question="Saya menemukan lebih dari satu nominal. Tolong tulis satu nominal utama, contoh: `transfer tunai ke gopay 100rb admin 2500`.",
            )
        if not tr_match:
            return ParsedTransaction(
                is_ambiguous=True,
                question="Format transfer kurang jelas. Contoh: `transfer tunai ke gopay 100rb`.",
            )

        src_text = tr_match.group(1).strip()
        dst_text = tr_match.group(2).strip()
        src_wallet = _match_wallet(src_text, wallets)
        dst_wallet = _match_wallet(dst_text, wallets)

        wallet_names = ", ".join(w.name for w in wallets) or "(belum ada dompet)"
        if not src_wallet or not dst_wallet:
            missing = []
            if not src_wallet:
                missing.append(f"asal '{src_text}'")
            if not dst_wallet:
                missing.append(f"tujuan '{dst_text}'")
            return ParsedTransaction(
                is_ambiguous=True,
                question=f"Dompet {', '.join(missing)} tidak ditemukan.\nDompet yang tersedia: {wallet_names}.",
            )
        if src_wallet.id == dst_wallet.id:
            return ParsedTransaction(
                is_ambiguous=True,
                question="Dompet asal dan tujuan tidak boleh sama.",
            )

        amount = amounts[0][0]
        return ParsedTransaction(
            type="transfer",
            amount=amount,
            admin_fee=admin_fee,
            wallet_id=src_wallet.id,
            wallet_name=src_wallet.name,
            to_wallet_id=dst_wallet.id,
            to_wallet_name=dst_wallet.name,
            note=f"Transfer {src_wallet.name} ke {dst_wallet.name}",
        )

    if is_transfer_intent and not re.search(r"(?i)\bmasuk\b", working):
        return ParsedTransaction(
            is_ambiguous=True,
            question="Mau transfer dari dompet mana ke mana? Contoh: `transfer tunai ke gopay 100rb`.",
        )

    # --- Kasus 2: Pemasukan / Pengeluaran ---
    amounts = extract_amounts(working)
    if len(amounts) == 0:
        return ParsedTransaction(
            is_ambiguous=True,
            question="Nominalnya belum terbaca atau ambigu. Tolong sebutkan nominal yang jelas, contoh: `bakso 18rb` atau `gajian 5jt`.",
        )
    if len(amounts) > 1:
        options = ", ".join(f"{a[0]:,}".replace(",", ".") for a in amounts)
        return ParsedTransaction(
            is_ambiguous=True,
            question=f"Saya melihat lebih dari satu angka ({options}). Mana nominal transaksinya? Tolong kirim ulang satu transaksi per pesan.",
        )

    amount, start_idx, end_idx = amounts[0]
    cleaned = (working[:start_idx] + " " + working[end_idx:]).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)

    # Deteksi dompet yang disebut secara eksplisit; jika tidak ada pakai default
    chosen_wallet = _match_wallet(cleaned, wallets) or default_wallet
    if chosen_wallet.id != default_wallet.id or re.search(
        rf"(?<!\w){re.escape(chosen_wallet.name.lower())}(?!\w)", cleaned.lower()
    ):
        note_text = re.sub(
            rf"(?i)(?<!\w){re.escape(chosen_wallet.name)}(?!\w)",
            "",
            cleaned,
        )
        note_text = re.sub(r"\s+", " ", note_text).strip(" -–,")
    else:
        note_text = cleaned

    if not note_text:
        note_text = raw

    # Deteksi masuk vs keluar
    tx_type = "masuk" if any(kw in low for kw in INCOME_KEYWORDS) else "keluar"
    category = _guess_category(db, note_text, tx_type, categories)

    return ParsedTransaction(
        type=tx_type,
        amount=amount,
        admin_fee=0,
        wallet_id=chosen_wallet.id,
        wallet_name=chosen_wallet.name,
        category_id=category.id if category else None,
        category_name=category.name if category else None,
        note=note_text[:1].upper() + note_text[1:] if note_text else "",
    )
