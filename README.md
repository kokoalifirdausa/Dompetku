# Receh — Pencatat Keuangan Pribadi

Aplikasi pencatat keuangan pribadi (satu pengguna) dengan input via bot Telegram, penyimpanan SQLite (`data/receh.db`), dan dashboard web.

- Bahasa antarmuka: **Bahasa Indonesia**
- Mata uang: **Rupiah** (`Rp 4.593.660`, disimpan sebagai integer tanpa desimal)
- Zona waktu: **Asia/Jakarta**

## Status Pengembangan

- [x] **Fase 1** — Fondasi data, migrasi Alembic, seed kategori default, REST API, & unit test
- [x] **Fase 2** — Bot Telegram (parser bahasa natural, inline button, perintah, peringatan anggaran, pengingat rutin, foto struk)
- [x] **Fase 3** — Dashboard web (React + Vite + TypeScript + Tailwind + Recharts)
- [x] **Fase 4** — Impor mutasi bank (CSV/Excel BCA & Mandiri, deteksi duplikat & transfer)
- [x] **Fase 5** — Penyempurnaan (backup harian otomatis, `/backup`, restore, scheduler, logging)

## Backup, Restore & Log

- Backup otomatis harian tersimpan di `backups/` (maks. **14 file** terakhir).
- Kirim `/backup` ke bot Telegram untuk mengunduh salinan database terbaru kapan saja.
- API manajemen backup (terproteksi login PIN):
  - `GET /api/system/backups`
  - `POST /api/system/backups`
  - `GET /api/system/backups/{filename}/download`
  - `POST /api/system/backups/{filename}/restore` (membuat backup pengaman `pre_restore_*.db` sebelum menimpa).
- Log error tercatat di `data/receh.log` (rotasi otomatis 2 MB, tidak memuat token/PIN).

## Instalasi & Menjalankan (Fase 1 - Backend)

1. Salin `.env.example` menjadi `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
   Sesuaikan `WEB_PIN`, `SECRET_KEY`, dan (mulai Fase 2) `TELEGRAM_BOT_TOKEN` serta `TELEGRAM_ALLOWED_USER_ID`.

2. Buat virtual environment & pasang dependensi backend:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. Jalankan migrasi database & seed kategori default:
   ```powershell
   alembic upgrade head
   python -m app.seed
   ```

4. Jalankan server API:
   ```powershell
   uvicorn app.main:app --reload
   ```
   Dokumentasi interaktif Swagger tersedia di: `http://127.0.0.1:8000/docs`

5. Jalankan unit test:
   ```powershell
   pytest -v
   ```

## Cara Membuat Bot Telegram (untuk Fase 2)

1. Buka Telegram, cari **@BotFather**, lalu kirim `/newbot`.
2. Ikuti instruksi untuk memberi nama dan username bot (harus berakhiran `bot`).
3. Salin token yang diberikan ke `TELEGRAM_BOT_TOKEN` di file `.env`.
4. Cari **@userinfobot** di Telegram untuk mendapatkan User ID angka Anda, lalu isi ke `TELEGRAM_ALLOWED_USER_ID` di file `.env`.
