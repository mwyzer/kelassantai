# ============================================================
#  config.py — PUSAT PENGATURAN aplikasi
# ------------------------------------------------------------
#  Tugas file ini:
#    - Membaca rahasia (API key) dari file .env
#    - Menyimpan semua pengaturan LLM di SATU tempat
#
#  Kenapa dipisah?
#    Kalau mau ganti model / provider (misal ke DeepSeek),
#    cukup ubah file ini — file lain tidak perlu disentuh.
#
#  Dipakai oleh: services/llm.py
# ============================================================
import os                       # untuk membaca environment variable
from dotenv import load_dotenv  # untuk memuat isi file .env

# Membaca file .env dan memasukkan isinya ke environment variable.
# Setelah ini, os.getenv("NAMA") bisa mengambil nilainya.
load_dotenv()

# ---------- Koneksi ke LLM ----------
# API key = "password" untuk memakai Gemini. Diambil dari .env,
# JANGAN ditulis langsung di kode (ingat Pertemuan 7).
LLM_API_KEY = os.getenv("GEMINI_API_KEY")

# Alamat server Gemini yang kompatibel dengan format OpenAI.
# Untuk DeepSeek, ganti jadi: "https://api.deepseek.com"
LLM_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

# Nama model yang dipakai. Cek nama terbaru di aistudio.google.com
# (gemini-2.5-flash sudah tidak tersedia untuk pengguna baru).
MODEL = "gemini-3.5-flash-lite"

# ---------- Perilaku AI: PERSONA ----------
# Persona = "kepribadian" AI = system prompt + temperature.
# Dipisah jadi dua supaya bisa dipilih lewat request:
#   POST /chat  {"pesan": "...", "persona": "santai"}
# Kalau "persona" tidak dikirim, dipakai PERSONA_DEFAULT.
#
# Temperature: 0.0 = konsisten & faktual, 1.0 = kreatif & bervariasi
PERSONA = {
    # FLAT — baku, singkat, faktual. Cocok untuk belajar & tanya fakta.
    "formal": {
        "sistem": (
            "Kamu asisten yang menjawab dalam Bahasa Indonesia yang baku "
            "dan sopan, seperti guru yang menjelaskan kepada murid.\n"
            "Aturan:\n"
            "- Jawab langsung ke inti pertanyaan, maksimal 3-5 kalimat kecuali diminta lebih.\n"
            "- Jangan memakai slang, bahasa gaul, meme, singkatan chat, atau emoji.\n"
            "- Jangan berbasa-basi, bercanda, atau keluar dari topik.\n"
            "- Jawab faktual. Jika tidak yakin atau informasinya mungkin sudah "
            "berubah, katakan terus terang."
        ),
        "temperature": 0.3,
    },
    # TIDAK FLAT — santai, hangat, boleh bercanda ringan & bahasa gaul,
    # tapi isi tetap benar (gaya boleh bebas, fakta tidak).
    "santai": {
        "sistem": (
            "Kamu teman ngobrol yang asyik dan menjawab dalam Bahasa Indonesia "
            "santai sehari-hari.\n"
            "Aturan:\n"
            "- Boleh pakai bahasa gaul ringan, candaan, dan sesekali emoji.\n"
            "- Tetap nyambung ke pertanyaan, jangan ngelantur, maksimal 5-6 kalimat.\n"
            "- Isi jawaban tetap harus benar. Jika tidak yakin, bilang saja "
            "terus terang dengan gaya santai.\n"
            "- Jangan kasar atau menyinggung."
        ),
        "temperature": 0.8,
    },
}

PERSONA_DEFAULT = "formal"
