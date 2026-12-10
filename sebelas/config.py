# ============================================================
#  config.py — semua pengaturan di SATU tempat
#  (API key dibaca dari .env, JANGAN ditulis di kode)
# ============================================================
import os
from dotenv import load_dotenv

load_dotenv()

LLM_API_KEY = os.getenv("GEMINI_API_KEY")
LLM_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
MODEL = "gemini-3.5-flash-lite"   # cek nama terbaru di aistudio.google.com

SISTEM_DEFAULT = "Kamu asisten yang ramah dan menjawab dalam Bahasa Indonesia."
TEMPERATURE = 0.7            # 0=konsisten/faktual, 1=kreatif/bervariasi
