# ============================================================
#  services/llm.py — LAPISAN LAYANAN (Service Layer)
# ------------------------------------------------------------
#  Tugas file ini:
#    - Satu-satunya tempat yang "berbicara" dengan LLM (Gemini)
#
#  Ciri penting:
#    - TIDAK tahu apa-apa soal Flask / HTTP / request / response.
#    - Masuk: teks pertanyaan  →  Keluar: teks jawaban.
#    - Karena itu bisa dipakai di mana saja: routes/chat.py
#      (lewat API), cli.py (lewat terminal), atau unit test.
#
#  Bergantung pada: config.py
#  Dipakai oleh   : routes/chat.py, cli.py
# ============================================================
from openai import OpenAI  # SDK OpenAI — Gemini kompatibel dengan formatnya

import config  # ambil API key, base URL, model, dll.

# ------------------------------------------------------------
# MEMBUAT CLIENT
# ------------------------------------------------------------
# Client dibuat SEKALI saat file ini di-import, lalu dipakai
# berulang kali (lebih efisien daripada membuat baru tiap request).
# base_url diarahkan ke server Gemini, bukan server OpenAI.
client = OpenAI(api_key=config.LLM_API_KEY, base_url=config.LLM_BASE_URL)


# ------------------------------------------------------------
# FUNCTION INTI
# ------------------------------------------------------------
def tanya_llm(pesan_user, persona=config.PERSONA_DEFAULT):
    """Mengirim satu pesan ke LLM dan mengembalikan teks balasan.

    Parameter:
      pesan_user : str — pertanyaan dari pengguna
      persona    : str — nama persona di config.PERSONA
                   ("formal" = flat, "santai" = tidak flat)

    Return:
      str — teks jawaban dari AI

    Struktur 'messages' adalah inti percakapan LLM:
      - role "system"   : instruksi/peran untuk AI (diambil dari persona)
      - role "user"     : pesan dari pengguna
      - role "assistant": balasan AI (muncul di percakapan lanjutan)

    Catatan: function ini bisa melempar Exception (persona tidak
    dikenal, key salah, kuota habis, jaringan putus). Yang menangani
    adalah pemanggilnya (lihat routes/chat.py).
    """
    # Ambil pengaturan persona: system prompt + temperature
    if persona not in config.PERSONA:
        raise ValueError(f"persona '{persona}' tidak dikenal")
    p = config.PERSONA[persona]

    # Kirim permintaan ke LLM
    response = client.chat.completions.create(
        model=config.MODEL,
        messages=[
            {"role": "system", "content": p["sistem"]},
            {"role": "user", "content": pesan_user},
        ],
        temperature=p["temperature"],
    )

    # LLM bisa mengembalikan beberapa pilihan jawaban (choices).
    # Kita ambil yang pertama [0], lalu ambil isi teksnya.
    return response.choices[0].message.content
