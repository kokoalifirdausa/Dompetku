"""Unit test impor mutasi bank (BCA, Mandiri, deteksi duplikat, saran transfer, revert batch)."""

from app.importers.registry import auto_parse_statement


def test_bca_and_mandiri_parsers():
    bca_csv = (
        "Tanggal,Keterangan,Jumlah,DB/CR\n"
        "15/12/2026,TRSF E-BANKING TOPUP GOPAY,100.000,DB\n"
        "16/12/2026,GAJI BULANAN PT CONTOH,5.000.000,CR\n"
    ).encode("utf-8")

    fmt, _headers, _raw, rows = auto_parse_statement("mutasi_bca.csv", bca_csv)
    assert fmt == "bca"
    assert len(rows) == 2
    assert rows[0].amount == 100_000 and rows[0].tx_type == "keluar"
    assert rows[1].amount == 5_000_000 and rows[1].tx_type == "masuk"

    mandiri_csv = (
        "Posting Date,Remark,Debit,Credit\n"
        "15/12/2026,BELI KOPI KENANGAN,25000,0\n"
        "16/12/2026,BONUS AKHIR TAHUN,0,1500000\n"
    ).encode("utf-8")

    fmt2, _h2, _r2, rows2 = auto_parse_statement("mandiri.csv", mandiri_csv)
    assert fmt2 == "mandiri"
    assert len(rows2) == 2
    assert rows2[0].amount == 25_000 and rows2[0].tx_type == "keluar"
    assert rows2[1].amount == 1_500_000 and rows2[1].tx_type == "masuk"


def test_import_preview_duplicate_transfer_suggestion_commit_and_revert(api_request):
    bca_id = api_request("POST", "/api/wallets", json={"name": "BCA", "type": "bank", "initial_balance": 1_000_000}).json()["id"]
    gopay_id = api_request("POST", "/api/wallets", json={"name": "GoPay", "type": "e-wallet", "initial_balance": 0}).json()["id"]

    csv_bytes = (
        "Tanggal,Keterangan,Jumlah,DB/CR\n"
        "15/12/2026,TOPUP GOPAY,100000,DB\n"
        "15/12/2026,BAKSO MALANG,20000,DB\n"
        "15/12/2026,BAKSO MALANG,20000,DB\n"
    ).encode("utf-8")

    r_prev = api_request(
        "POST",
        "/api/import-batches/preview",
        data={"wallet_id": str(bca_id), "bank_format": "auto"},
        files={"file": ("bca.csv", csv_bytes, "text/csv")},
    )
    assert r_prev.status_code == 200
    body = r_prev.json()
    assert body["detected_format"] == "bca"
    assert body["duplicate_count"] == 1
    assert body["transfer_suggestion_count"] == 1
    assert body["rows"][0]["suggested_transfer_wallet_id"] == gopay_id

    # Commit baris 0 sebagai transfer & baris 1 sebagai keluar
    r_commit = api_request(
        "POST",
        "/api/import-batches/commit",
        json={
            "filename": "bca.csv",
            "bank_format": "bca",
            "wallet_id": bca_id,
            "total_rows": 3,
            "rows": [
                {
                    "date": body["rows"][0]["date"],
                    "description": body["rows"][0]["description"],
                    "amount": body["rows"][0]["amount"],
                    "type": "transfer",
                    "to_wallet_id": gopay_id,
                    "import_hash": body["rows"][0]["import_hash"],
                },
                {
                    "date": body["rows"][1]["date"],
                    "description": body["rows"][1]["description"],
                    "amount": body["rows"][1]["amount"],
                    "type": "keluar",
                    "category_id": body["rows"][1]["category_id"],
                    "import_hash": body["rows"][1]["import_hash"],
                },
            ],
        },
    )
    assert r_commit.status_code == 201
    batch_id = r_commit.json()["id"]
    assert r_commit.json()["imported_rows"] == 2
    assert r_commit.json()["skipped_rows"] == 1

    assert api_request("GET", f"/api/wallets/{bca_id}").json()["balance"] == 880_000
    assert api_request("GET", f"/api/wallets/{gopay_id}").json()["balance"] == 100_000

    # Preview ulang file sama: kedua baris yg sudah disimpan terdeteksi duplikat DB
    r_prev2 = api_request(
        "POST",
        "/api/import-batches/preview",
        data={"wallet_id": str(bca_id), "bank_format": "auto"},
        files={"file": ("bca.csv", csv_bytes, "text/csv")},
    )
    assert r_prev2.json()["duplicate_count"] == 3

    # Revert batch -> saldo kembali ke awal
    r_rev = api_request("POST", f"/api/import-batches/{batch_id}/revert")
    assert r_rev.status_code == 200
    assert r_rev.json()["status"] == "reverted"
    assert api_request("GET", f"/api/wallets/{bca_id}").json()["balance"] == 1_000_000
    assert api_request("GET", f"/api/wallets/{gopay_id}").json()["balance"] == 0
