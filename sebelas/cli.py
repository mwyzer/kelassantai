# ============================================================
#  cli.py — Uji cepat LLM TANPA Flask (Mode B)
#  Jalankan: python cli.py
#  Perhatikan: service yang SAMA dipakai ulang tanpa ubah apa pun.
# ============================================================
from services.llm import tanya_llm

if __name__ == "__main__":
    print("Tanya AI (ketik 'keluar' untuk berhenti)")
    while True:
        q = input("Kamu: ")
        if q.lower() == "keluar":
            break
        print("AI :", tanya_llm(q))
