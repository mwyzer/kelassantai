# ============================================================
#  cli.py — Uji cepat LLM di TERMINAL, TANPA Flask (Mode B)
# ------------------------------------------------------------
#  Tugas file ini:
#    - Ngobrol langsung dengan AI lewat terminal
#    - Cocok untuk mencoba prompt tanpa menyalakan server/Postman
#
#  Cara menjalankan:
#    python cli.py            → persona default (formal / flat)
#    python cli.py santai     → persona santai (tidak flat)
#    (ketik 'keluar' untuk berhenti)
#
#  Pelajaran penting:
#    File ini memakai tanya_llm() yang SAMA dengan routes/chat.py,
#    tanpa mengubah apa pun. Inilah manfaat memisahkan logika AI
#    (service) dari urusan HTTP (routes).
# ============================================================
import sys

import config
from services.llm import tanya_llm

if __name__ == "__main__":
    # Ambil nama persona dari argumen terminal (kalau ada)
    persona = sys.argv[1] if len(sys.argv) > 1 else config.PERSONA_DEFAULT
    if persona not in config.PERSONA:
        print(f"Persona '{persona}' tidak dikenal. Pilihan: {list(config.PERSONA)}")
        sys.exit(1)

    print(f"Tanya AI [persona: {persona}] (ketik 'keluar' untuk berhenti)")

    # Loop terus sampai user mengetik 'keluar'
    while True:
        q = input("Kamu: ")
        if q.lower() == "keluar":
            break
        print("AI :", tanya_llm(q, persona))
