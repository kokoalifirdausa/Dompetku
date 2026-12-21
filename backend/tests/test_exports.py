"""Unit test untuk endpoint ekspor CSV, Excel (.xlsx), dan PDF transaksi."""

from datetime import date


def test_export_csv_xlsx_pdf(api_request):
    w = api_request("POST", "/api/wallets", json={"name": "Tunai", "type": "tunai", "initial_balance": 100000})
    assert w.status_code == 201
    w_id = w.json()["id"]

    cats = api_request("GET", "/api/categories", params={"type": "keluar"}).json()
    makan_id = next(c["id"] for c in cats if c["name"] == "Makan")

    r_tx = api_request(
        "POST",
        "/api/transactions",
        json={
            "date": date.today().isoformat(),
            "type": "keluar",
            "amount": 18000,
            "wallet_id": w_id,
            "category_id": makan_id,
            "note": "Bakso uji ekspor",
        },
    )
    assert r_tx.status_code == 201

    r_csv = api_request("GET", "/api/transactions/export/csv")
    assert r_csv.status_code == 200
    assert "text/csv" in r_csv.headers["content-type"]
    assert "Bakso uji ekspor" in r_csv.content.decode("utf-8-sig")

    r_xlsx = api_request("GET", "/api/transactions/export/xlsx")
    assert r_xlsx.status_code == 200
    assert "spreadsheetml" in r_xlsx.headers["content-type"]
    assert r_xlsx.content[:2] == b"PK"

    r_pdf = api_request("GET", "/api/transactions/export/pdf")
    assert r_pdf.status_code == 200
    assert "application/pdf" in r_pdf.headers["content-type"]
    assert r_pdf.content[:4] == b"%PDF"

    r_bad = api_request("GET", "/api/transactions/export/doc")
    assert r_bad.status_code == 400
