# ============================================================
#  app.py — TITIK MASUK APLIKASI (Entry Point Flask)
# ------------------------------------------------------------
#  Tugas file ini:
#    1. Membuat instance aplikasi Flask
#    2. Mendaftarkan blueprint dari routes/ (chat_bp)
#    3. Menjalankan server lokal
#
#  Cara menjalankan:
#    python app.py
#
#  Server berjalan di: http://127.0.0.1:5000
#  Mode tersedia     : guru (Teknik A), sentimen (Teknik B),
#                      biodata (Teknik C), formal
# ============================================================
from flask import Flask
from flask_cors import CORS  # izinkan frontend dari domain lain memanggil API

import config
from routes.chat import chat_bp

# 1) Buat aplikasi Flask
app = Flask(__name__)

# Supaya karakter Bahasa Indonesia / Unicode tampil rapi di JSON
app.json.ensure_ascii = False
# Supaya urutan key JSON biodata tetap: nama, kecamatan, kota, hobi
app.json.sort_keys = False

# Izinkan request dari frontend di domain/port lain
CORS(app)

# 2) Daftarkan blueprint route (/, /chat, /guru, /sentimen, /biodata)
app.register_blueprint(chat_bp)


if __name__ == "__main__":
    # Peringatan cepat kalau API key di .env belum terbaca
    if not config.LLM_API_KEY:
        print("PERINGATAN: OPEN_AI_API_KEY belum diisi di file .env!")

    print(f"Model         : {config.MODEL}")
    print(f"Mode default  : {config.PERSONA_DEFAULT}")
    print(f"Mode tersedia : {list(config.PERSONA)}")
    print("Endpoint aktif:")
    print("  - GET  /")
    print("  - POST /chat      (mode: guru | sentimen | biodata | formal)")
    print("  - POST /guru      (Teknik A — Guru Python)")
    print("  - POST /sentimen  (Teknik B — Few-Shot)")
    print("  - POST /biodata   (Teknik C — Output JSON: nama, kecamatan, kota, hobi)")

    # debug=True → otomatis reload setiap kali config.py / routes / services diubah
    app.run(host="127.0.0.1", port=5000, debug=True)