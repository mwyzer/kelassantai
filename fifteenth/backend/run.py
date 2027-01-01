"""Entry point server Flask & pengujian otomatis Pertemuan 15 (App Factory + Multi-Blueprint)."""
import argparse
import sys

from app import create_app
from app.config import TestingConfig
from app.extensions import kb_ext
from app.services.knowledge import KnowledgeBase


def uji():
    """Uji otomatis 6 Blueprint: auth JWT, knowledge base, chat RAG multi-turn, isolasi user, & rate/token limit."""
    kb_uji = KnowledgeBase(paksa_kata_kunci=True)
    app = create_app(
        config_class=TestingConfig,
        kb=kb_uji,
        config_overrides={"BATAS_REQUEST_PER_MENIT": 3, "BATAS_TOKEN_HARIAN": 5000},
    )
    assert set(app.blueprints) == {
        "main",
        "health",
        "auth",
        "knowledge",
        "conversations",
        "usage",
        "erp",
    }

    klien = app.test_client()

    # 1. Beranda, health, & error handler 404/405/401
    assert klien.get("/").status_code == 200
    h = klien.get("/api/health").json
    assert h["status"] == "ok" and h["mode_llm"] == "demo" and h["jumlah_chunk"] >= 2
    assert klien.get("/tidak-ada").status_code == 404
    assert klien.delete("/api/health").status_code == 405
    assert klien.get("/api/conversations").status_code == 401

    # 2. Register & login user 1
    assert klien.post("/api/auth/register", json={"nama": "", "email": "salah", "password": "123"}).status_code == 400
    r = klien.post(
        "/api/auth/register",
        json={"nama": "Budi", "email": "budi@mail.com", "password": "rahasia123"},
    )
    assert r.status_code == 201 and r.json["user_id"] == 1
    assert (
        klien.post(
            "/api/auth/register",
            json={"nama": "Budi", "email": "budi@mail.com", "password": "rahasia123"},
        ).status_code
        == 409
    )
    assert klien.post("/api/auth/login", json={"email": "budi@mail.com", "password": "salah"}).status_code == 401
    token_budi = klien.post(
        "/api/auth/login", json={"email": "budi@mail.com", "password": "rahasia123"}
    ).json["access_token"]
    header_budi = {"Authorization": f"Bearer {token_budi}"}

    # 3. Knowledge base (tambah & cari)
    assert klien.post("/api/knowledge", headers=header_budi, json={"judul": "X", "teks": "pendek"}).status_code == 400
    rk = klien.post(
        "/api/knowledge",
        headers=header_budi,
        json={"judul": "Jadwal Kelas", "teks": "Kelas berlangsung setiap Selasa dan Kamis pukul 19.30 WIB."},
    )
    assert rk.status_code == 201 and rk.json["jumlah_chunk"] == 1
    assert klien.get("/api/knowledge/search", headers=header_budi).status_code == 400
    cari = klien.get("/api/knowledge/search?q=Selasa+Kamis", headers=header_budi).json
    assert cari["hasil"][0]["sumber"] == "Jadwal Kelas"

    # 4. Percakapan, chat RAG multi-turn, & usage
    konv = klien.post("/api/conversations", headers=header_budi).json
    cid = konv["id"]
    assert len(klien.get("/api/conversations", headers=header_budi).json) == 1

    c1 = klien.post(
        f"/api/conversations/{cid}/chat",
        headers=header_budi,
        json={"pesan": "Hari Selasa kelas mulai jam berapa?"},
    )
    assert c1.status_code == 200 and "Jadwal Kelas" in c1.json["sumber"]
    assert c1.json["pemakaian"]["token_request_ini"] > 0

    riwayat = klien.get(f"/api/conversations/{cid}/messages", headers=header_budi).json
    assert len(riwayat["pesan"]) == 2 and riwayat["percakapan"]["judul"].startswith("Hari Selasa")

    pakai = klien.get("/api/usage", headers=header_budi).json
    assert pakai["token_hari_ini"] == c1.json["pemakaian"]["token_hari_ini"]

    # 5. Isolasi antar user (user lain tidak boleh mengintip percakapan Budi)
    klien.post(
        "/api/auth/register",
        json={"nama": "Sari", "email": "sari@mail.com", "password": "rahasia123"},
    )
    token_sari = klien.post(
        "/api/auth/login", json={"email": "sari@mail.com", "password": "rahasia123"}
    ).json["access_token"]
    header_sari = {"Authorization": f"Bearer {token_sari}"}
    assert klien.get(f"/api/conversations/{cid}/messages", headers=header_sari).status_code == 404

    # 6. Rate limiting per menit (batas uji = 3 request/menit; Budi sudah pakai 1)
    assert (
        klien.post(f"/api/conversations/{cid}/chat", headers=header_budi, json={"pesan": "Tes kedua"}).status_code
        == 200
    )
    assert (
        klien.post(f"/api/conversations/{cid}/chat", headers=header_budi, json={"pesan": "Tes ketiga"}).status_code
        == 200
    )
    limit_res = klien.post(f"/api/conversations/{cid}/chat", headers=header_budi, json={"pesan": "Tes keempat"})
    assert limit_res.status_code == 429 and "Retry-After" in limit_res.headers

    # 7. Batas kuota token harian
    app.config["BATAS_TOKEN_HARIAN"] = 10
    konv_sari = klien.post("/api/conversations", headers=header_sari).json["id"]
    klien.post(f"/api/conversations/{konv_sari}/chat", headers=header_sari, json={"pesan": "Halo Santi"})
    kuota_res = klien.post(
        f"/api/conversations/{konv_sari}/chat", headers=header_sari, json={"pesan": "Masih ada kuota?"}
    )
    assert kuota_res.status_code == 429 and "token_terpakai" in kuota_res.json

    # 8. Hapus percakapan (cascade delete)
    assert klien.delete(f"/api/conversations/{cid}", headers=header_budi).status_code == 200
    assert klien.get(f"/api/conversations/{cid}/messages", headers=header_budi).status_code == 404

    # 9. Uji Modul ERP + Integrasi LLM ERP
    app.config["BATAS_TOKEN_HARIAN"] = 20000
    app.config["BATAS_REQUEST_PER_MENIT"] = 20
    ov0 = klien.get("/api/erp/overview", headers=header_budi).json
    assert ov0["ringkasan"]["jumlah_batch"] == 0

    b_res = klien.post(
        "/api/erp/batches",
        headers=header_budi,
        json={"kode_batch": "py-erp-01", "nama_kelas": "Python ERP Batch 1", "biaya": 2000000, "kuota": 5},
    )
    assert b_res.status_code == 201 and b_res.json["kode_batch"] == "PY-ERP-01"
    batch_id = b_res.json["id"]

    p_res = klien.post(
        "/api/erp/peserta",
        headers=header_budi,
        json={
            "batch_id": batch_id,
            "nama": "Andi Wijaya",
            "email": "andi@contoh.id",
            "nomor_hp": "08120001",
            "buat_tagihan_awal": True,
            "jatuh_tempo": "2027-02-01",
        },
    )
    assert p_res.status_code == 201 and p_res.json["tagihan_awal"]["status"] == "belum_bayar"
    inv_id = p_res.json["tagihan_awal"]["id"]

    # Bayar cicilan pertama -> status otomatis menjadi "cicilan"
    bayar1 = klien.patch(
        f"/api/erp/tagihan/{inv_id}/bayar",
        headers=header_budi,
        json={"nominal_bayar": 1000000, "metode_bayar": "Transfer Bank"},
    )
    assert bayar1.status_code == 200 and bayar1.json["status"] == "cicilan"

    # Analisis AI membaca piutang Rp1.000.000 secara live
    ai_erp = klien.post(
        "/api/erp/analisis-ai",
        headers=header_budi,
        json={"pertanyaan": "Siapa peserta yang masih memiliki sisa cicilan?"},
    )
    assert ai_erp.status_code == 200 and "Andi Wijaya" in ai_erp.json["jawaban"]

    # Pelunasan sisa -> status otomatis menjadi "lunas"
    bayar2 = klien.patch(
        f"/api/erp/tagihan/{inv_id}/bayar",
        headers=header_budi,
        json={"nominal_bayar": 1000000, "metode_bayar": "QRIS"},
    )
    assert bayar2.status_code == 200 and bayar2.json["status"] == "lunas"

    print("Semua uji Pertemuan 15 (Application Factory + 7 Blueprint + ERP & LLM) lolos!")
    return 0


def utama():
    pa = argparse.ArgumentParser(
        description="Santai AI Assistant (App Factory + Multi-Blueprint) — Pertemuan 15"
    )
    pa.add_argument("--env", choices=["development", "production"], default="development")
    pa.add_argument("--port", type=int, default=5000)
    pa.add_argument("--uji", action="store_true", help="jalankan pengujian otomatis seluruh Blueprint")
    a = pa.parse_args()

    if a.uji:
        return uji()

    app = create_app(config_class=a.env)
    with app.app_context():
        kb = kb_ext.kb
        api_key = app.config.get("DEEPSEEK_API_KEY", "")
        mode_llm = app.config["MODEL_LLM"] if api_key else "DEMO (tanpa API key)"
        print("=" * 64)
        print(" Santai AI Assistant — Pertemuan 15 (App Factory + Blueprint)")
        print(f" Environment     : {a.env}")
        print(f" Mode LLM        : {mode_llm}")
        print(f" Knowledge base  : {kb.mode} — {kb.jumlah()} chunk")
        print(
            f" Batas           : {app.config['BATAS_REQUEST_PER_MENIT']} request/menit, "
            f"{app.config['BATAS_TOKEN_HARIAN']} token/hari"
        )
        print(f" Alamat          : http://127.0.0.1:{a.port}/")
        print("=" * 64)

    app.run(host="127.0.0.1", port=a.port, debug=app.config["DEBUG"])
    return 0


if __name__ == "__main__":
    sys.exit(utama())
