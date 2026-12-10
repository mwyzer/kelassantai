# ============================================================
#  app.py — TITIK MASUK aplikasi (App Factory)
# ------------------------------------------------------------
#  PRAKTIK PERTEMUAN 11 — Pengenalan LLM & Integrasi API
#  Course : Python Fullstack AI Engineer — Kelas Santai (MODUL 2)
#
#  Tugas file ini:
#    - MERAKIT semua bagian menjadi satu aplikasi Flask
#    - Menjalankan server
#
#  Cara menjalankan:
#    1) Aktifkan venv, lalu: pip install -r requirements.txt
#    2) Pastikan file .env berisi GEMINI_API_KEY=...
#    3) python app.py
#    4) Uji: POST http://127.0.0.1:5000/chat  body {"pesan":"Halo!"}
#       (Postman: pakai Desktop Agent, bukan Cloud Agent)
#
#  Struktur folder:
#    .env              → rahasia (API key) — JANGAN di-commit
#    requirements.txt  → daftar library
#    config.py         → pengaturan & API key
#    services/llm.py   → logika memanggil LLM
#    routes/chat.py    → endpoint HTTP (Blueprint)
#    app.py            → merakit semuanya (file ini)
#    cli.py            → uji cepat di terminal tanpa Flask
#
#  Alur request:
#    Client → app.py → routes/chat.py → services/llm.py → Gemini
# ============================================================
from flask import Flask
from flask_cors import CORS  # izinkan frontend dari domain lain memanggil API

from routes.chat import chat_bp  # kumpulan route /, /chat


def create_app():
    """APP FACTORY — membuat & mengonfigurasi aplikasi Flask.

    Kenapa pakai function, bukan langsung app = Flask(...)?
      - Mudah dites: test cukup panggil create_app()
      - Mudah dikembangkan: tinggal tambah register_blueprint baru
    """
    app = Flask(__name__)

    # Aktifkan CORS supaya halaman web (frontend) di alamat lain
    # boleh memanggil API ini (dipakai di pertemuan berikutnya).
    CORS(app)

    # "Tempel" semua route dari routes/chat.py ke aplikasi.
    app.register_blueprint(chat_bp)

    return app


# Blok ini hanya jalan kalau file dijalankan langsung (python app.py),
# tidak jalan kalau file ini di-import oleh file lain.
if __name__ == "__main__":
    # debug=True → server restart otomatis saat kode diubah
    # & menampilkan error detail. JANGAN dipakai di production.
    create_app().run(debug=True)
