# ============================================================
#  services/llm.py — LAPISAN LAYANAN (Service Layer)
# ------------------------------------------------------------
#  Satu-satunya tempat yang "berbicara" dengan LLM (OpenAI).
#  Mendukung Teknik A (guru), Teknik B (sentimen), & Teknik C (biodata)
#  secara terpusat lewat config.PERSONA.
# ============================================================
import json

from openai import OpenAI

import config

client = OpenAI(api_key=config.LLM_API_KEY, base_url=config.LLM_BASE_URL)


def panggil(messages, temperature=0.7):
    """Mengirim daftar messages ke LLM dan mengembalikan teks balasan."""
    response = client.chat.completions.create(
        model=config.MODEL,
        messages=messages,
        temperature=temperature,
    )
    return response.choices[0].message.content or ""


def tanya_llm(pesan_user, persona=config.PERSONA_DEFAULT):
    """Mengirim satu pesan ke LLM sesuai mode/persona di config.PERSONA.

    Parameter:
      pesan_user : str — teks/pertanyaan dari pengguna
      persona    : str — nama mode di config.PERSONA
                   ("guru", "formal", "sentimen", "biodata")

    Return:
      str  — untuk mode teks biasa ("guru", "formal", "sentimen")
      dict — untuk mode berformat JSON ("biodata")
    """
    if persona not in config.PERSONA:
        raise ValueError(f"persona '{persona}' tidak dikenal")
    p = config.PERSONA[persona]

    messages = [
        {"role": "system", "content": p["sistem"]},
        # Teknik B: sisipkan contoh few-shot jika persona memilikinya
        *p.get("contoh", []),
        {"role": "user", "content": pesan_user},
    ]
    hasil = panggil(messages, temperature=p["temperature"]).strip()

    # Teknik C: jika mode memakai format JSON, bersihkan ``` lalu parse ke dict
    if p.get("format") == "json":
        hasil = (
            hasil.removeprefix("```json")
            .removeprefix("```JSON")
            .removeprefix("```")
            .removesuffix("```")
            .strip()
        )
        return json.loads(hasil)

    return hasil


# Shortcut (tetap disediakan agar routes/chat.py & pemanggil lama tetap jalan)
def tanya_guru(pesan_user):
    """Shortcut Teknik A: mode 'guru'."""
    return tanya_llm(pesan_user, persona="guru")


def sentimen_few_shot(kalimat):
    """Shortcut Teknik B: mode 'sentimen'."""
    return tanya_llm(kalimat, persona="sentimen")


def ekstrak_biodata(teks):
    """Shortcut Teknik C: mode 'biodata' (mengembalikan dict Python)."""
    return tanya_llm(teks, persona="biodata")