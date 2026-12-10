# ============================================================
#  services/llm.py — LAPISAN LAYANAN: urusan bicara dengan LLM
#  Tidak tahu apa-apa soal Flask/HTTP → bisa dipakai di mana saja
#  (route Flask, CLI, notebook, unit test).
# ============================================================
from openai import OpenAI

import config

client = OpenAI(api_key=config.LLM_API_KEY, base_url=config.LLM_BASE_URL)


def tanya_llm(pesan_user, sistem=config.SISTEM_DEFAULT):
    """Mengirim satu pesan ke LLM dan mengembalikan teks balasan.

    Struktur 'messages':
      - role "system"   : instruksi/peran untuk AI
      - role "user"     : pesan dari pengguna
      - role "assistant": balasan AI (muncul di percakapan lanjutan)
    """
    response = client.chat.completions.create(
        model=config.MODEL,
        messages=[
            {"role": "system", "content": sistem},
            {"role": "user", "content": pesan_user},
        ],
        temperature=config.TEMPERATURE,
    )
    return response.choices[0].message.content
