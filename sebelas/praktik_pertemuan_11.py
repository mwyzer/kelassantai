# ============================================================
#  PRAKTIK PERTEMUAN 11 — Pengenalan LLM & Integrasi API DeepSeek
#  Panggilan LLM pertama + Endpoint /chat di Flask
#  Course : Python Fullstack AI Engineer — Kelas Santai  (MODUL 2)
#  Cara menjalankan :
#    1) venv + pip install flask openai python-dotenv flask-cors
#       (DeepSeek kompatibel dengan SDK OpenAI — cukup ganti base_url)
#    2) Buat file .env berisi:  DEEPSEEK_API_KEY=sk-xxxxxxxx
#       (dapatkan API key dari platform.deepseek.com)
#    3) python praktik_pertemuan_11.py
#    4) Uji: POST http://127.0.0.1:5000/chat  body {"pesan":"Halo!"}
# ------------------------------------------------------------
#  KONSEP:
#   - LLM (Large Language Model) = model AI yang memahami &
#     menghasilkan teks. Kita TIDAK melatih model; kita MEMANGGIL
#     model yang sudah jadi lewat API (seperti memanggil REST API
#     di Modul 1, tapi jawabannya "pintar").
#   - DeepSeek menyediakan API yang kompatibel dengan format OpenAI,
#     jadi kita pakai SDK 'openai' dengan base_url DeepSeek.
# ============================================================

import os
from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# ------------------------------------------------------------
# MEMBUAT CLIENT DEEPSEEK
# ------------------------------------------------------------
# base_url diarahkan ke server DeepSeek. api_key diambil dari .env
# (ingat Pertemuan 7: rahasia JANGAN ditulis di kode!).
client = OpenAI(
    api_key=os.getenv("GEMINI_API_KEY"),
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
)

MODEL = "gemini-2.5-flash"   # model Gemini (cek nama terbaru di aistudio.google.com)


# ------------------------------------------------------------
# FUNCTION INTI — mengirim pesan ke LLM & menerima balasan
# ------------------------------------------------------------
def tanya_llm(pesan_user, sistem="Kamu asisten yang ramah dan menjawab dalam Bahasa Indonesia."):
    """Mengirim satu pesan ke DeepSeek dan mengembalikan teks balasan.

    Struktur 'messages' adalah inti percakapan LLM:
      - role "system" : instruksi/peran untuk AI (mengatur perilaku)
      - role "user"   : pesan dari pengguna
      - role "assistant": (balasan AI — muncul di percakapan lanjutan)
    """
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": sistem},
            {"role": "user", "content": pesan_user},
        ],
        temperature=0.7,   # 0=konsisten/faktual, 1=kreatif/bervariasi
    )
    # Balasan teks ada di sini:
    return response.choices[0].message.content


# ============================================================
#  APLIKASI FLASK — endpoint /chat
# ============================================================
app = Flask(__name__)
CORS(app)


@app.route("/")
def beranda():
    return jsonify({
        "pesan": "API Chat AI — Kelas Santai (Modul 2)",
        "cara": "POST /chat dengan body JSON {\"pesan\": \"...\"}",
    })


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True)
    if not data or not str(data.get("pesan", "")).strip():
        return jsonify({"error": "field 'pesan' wajib diisi"}), 400

    try:
        balasan = tanya_llm(data["pesan"])
        return jsonify({"balasan": balasan}), 200
    except Exception as e:
        # Panggilan API bisa gagal (kunci salah, kuota habis, jaringan).
        # Selalu tangani agar server tidak crash (ingat Pertemuan 2 & 8).
        return jsonify({"error": "gagal menghubungi LLM", "detail": str(e)}), 502


if __name__ == "__main__":
    app.run(debug=True)


# ============================================================
#  MODE B — Uji cepat TANPA Flask (langsung di terminal)
# ------------------------------------------------------------
#  Jika ingin mencoba pemanggilan LLM saja tanpa menjalankan
#  server, jalankan potongan berikut (hapus tanda komentar):
#
#  if __name__ == "__main__":
#      print("Tanya AI (ketik 'keluar' untuk berhenti)")
#      while True:
#          q = input("Kamu: ")
#          if q.lower() == "keluar":
#              break
#          print("AI :", tanya_llm(q))
# ------------------------------------------------------------
#  CATATAN BIAYA & KEAMANAN:
#   - Setiap panggilan API memakai "token" dan bisa berbiaya.
#     Cek harga & kuota di platform.deepseek.com.
#   - API key = rahasia. Simpan di .env, masukkan .env ke
#     .gitignore. JANGAN pernah commit / bagikan API key.
# ------------------------------------------------------------
# TUGAS MANDIRI (file baru: asisten_tema.py)
# ------------------------------------------------------------
#  Buat Flask app ber-.env dengan endpoint /tanya yang memanggil
#  DeepSeek, TAPI beri "kepribadian" lewat pesan system. Pilih satu
#  peran, misalnya:
#    - "Chef" yang menyarankan resep dari bahan yang disebut user
#    - "Tutor Python" yang menjelaskan konsep untuk pemula
#    - "Travel planner" yang membuat itinerary singkat
#  Wajib:
#    - system prompt yang jelas mengatur peran & gaya jawaban
#    - validasi input (400) + try/except untuk kegagalan API (502)
#    - API key dari .env, requirements.txt lengkap
#  Kumpulkan folder/zip atau link GitHub via LMS sebelum Pertemuan 12.
#  (JANGAN sertakan file .env!)
# ============================================================
