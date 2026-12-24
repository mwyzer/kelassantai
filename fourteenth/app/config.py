"""Konfigurasi per lingkungan (Development, Production, Testing) untuk RAG Pertemuan 14."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    load_dotenv()
except ImportError:
    pass

DASAR = Path(__file__).resolve().parent.parent

FOLDER_DOKUMEN = Path(os.getenv("FOLDER_DOKUMEN", DASAR / "dokumen"))
FOLDER_CHROMA = Path(os.getenv("FOLDER_CHROMA", DASAR / "chroma_db"))
NAMA_KOLEKSI = "kb_pertemuan_14"
EKSTENSI_SAH = {".txt", ".md", ".pdf"}

UKURAN_CHUNK = 500       # target karakter per chunk
OVERLAP_CHUNK = 80       # karakter terakhir chunk sebelumnya yang diulang
JUMLAH_KONTEKS = 3       # k: jumlah chunk yang diambil per pertanyaan
BATAS_SKOR = {"sederhana": 0.08, "chroma": 0.25}
MAKS_PERTANYAAN = 1000   # batas karakter pertanyaan

MODEL_LLM = "deepseek-chat"
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")

SYSTEM_PROMPT = """Kamu adalah "Santi", asisten tanya-jawab Kelas Santai.
Aturan:
1. Jawab HANYA berdasarkan bagian KONTEKS. Jangan memakai pengetahuan lain.
2. Setelah setiap fakta, tulis nomor sumbernya, contoh: [1] atau [2][3].
3. Jika jawabannya tidak ada di KONTEKS, katakan:
   "Maaf, informasi itu belum ada di dokumen saya." lalu sarankan menghubungi admin.
4. Jawab dalam Bahasa Indonesia yang ramah, singkat, dan jelas."""


class Config:
    DEBUG = False
    TESTING = False
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # unggahan maks 5 MB
    FOLDER_DOKUMEN = FOLDER_DOKUMEN
    FOLDER_CHROMA = FOLDER_CHROMA
    DEEPSEEK_API_KEY = DEEPSEEK_API_KEY


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


class TestingConfig(Config):
    TESTING = True
    DEEPSEEK_API_KEY = ""


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
