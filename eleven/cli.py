# ============================================================
#  cli.py — Uji cepat semua mode LLM di TERMINAL, TANPA Flask
# ------------------------------------------------------------
#  Cara menjalankan:
#    python cli.py            → mode default (guru — Teknik A)
#    python cli.py guru       → mode guru Python (Teknik A)
#    python cli.py formal     → mode formal
#    python cli.py sentimen   → mode klasifikasi sentimen (Teknik B)
#    python cli.py biodata    → mode ekstrak biodata JSON (Teknik C)
#    (ketik 'keluar' untuk berhenti)
# ============================================================
import json
import sys

import config
from services.llm import tanya_llm

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else config.PERSONA_DEFAULT
    if mode not in config.PERSONA:
        print(f"Mode '{mode}' tidak dikenal. Pilihan: {list(config.PERSONA)}")
        sys.exit(1)

    print(f"Tanya AI [mode: {mode}] (ketik 'keluar' untuk berhenti)")

    while True:
        q = input("Kamu: ").strip()
        if not q:
            continue
        if q.lower() == "keluar":
            break

        try:
            hasil = tanya_llm(q, mode)
            if isinstance(hasil, (dict, list)):
                print("AI :", json.dumps(hasil, ensure_ascii=False, indent=2))
            else:
                print("AI :", hasil)
        except json.JSONDecodeError:
            print("AI : Gagal mem-parsing JSON dari balasan AI. Coba ulangi.")
        except Exception as e:
            print(f"Error: {e}")