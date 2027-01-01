"""Layanan pemanggilan LLM DeepSeek & penyusunan prompt RAG + history."""
from flask import current_app
from openai import APIConnectionError, APIError, APITimeoutError, OpenAI, RateLimitError

from ..config import JUMLAH_HISTORY, MAKS_TOKEN_JAWABAN, MODEL_LLM, SYSTEM_PROMPT


class LLMError(Exception):
    def __init__(self, pesan, status=502):
        super().__init__(pesan)
        self.pesan = pesan
        self.status = status


def susun_messages(pesan_user, history, konteks, jumlah_history=None):
    """Menyusun daftar messages: system + konteks RAG + history + pesan terbaru."""
    batas_history = JUMLAH_HISTORY if jumlah_history is None else jumlah_history
    if konteks:
        teks_konteks = "\n\n".join(
            f"[{i}] (sumber: {k['sumber']})\n{k['teks']}" for i, k in enumerate(konteks, 1)
        )
    else:
        teks_konteks = "(tidak ada dokumen yang relevan)"

    messages = [{"role": "system", "content": f"{SYSTEM_PROMPT}\n\nKONTEKS:\n{teks_konteks}"}]
    for m in history[-batas_history:]:
        messages.append({"role": m.role, "content": m.content})
    messages.append({"role": "user", "content": pesan_user})
    return messages


def tanya_llm(messages, api_key=None):
    """Mengirim messages ke DeepSeek (atau mode demo bila API key kosong)."""
    kunci = current_app.config.get("DEEPSEEK_API_KEY", "") if api_key is None else api_key
    if not kunci:
        pertanyaan = messages[-1]["content"]
        jawaban = (
            "[MODE DEMO] Isi DEEPSEEK_API_KEY di file .env untuk jawaban asli. "
            f"Pertanyaan Anda: '{pertanyaan}'."
        )
        perkiraan = sum(len(m["content"]) for m in messages) // 4 + len(jawaban) // 4
        return jawaban, perkiraan

    model = current_app.config.get("MODEL_LLM", MODEL_LLM)
    maks_token = current_app.config.get("MAKS_TOKEN_JAWABAN", MAKS_TOKEN_JAWABAN)
    klien = OpenAI(
        api_key=kunci,
        base_url="https://api.deepseek.com",
        timeout=30,
        max_retries=1,
    )
    try:
        respons = klien.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.3,
            max_tokens=maks_token,
        )
    except APITimeoutError:
        raise LLMError("AI terlalu lama merespons. Silakan coba lagi.", 504)
    except RateLimitError:
        raise LLMError("Layanan AI sedang sibuk atau saldo habis. Coba lagi nanti.", 503)
    except APIConnectionError:
        raise LLMError("Tidak bisa terhubung ke layanan AI.", 503)
    except APIError as e:
        current_app.logger.error("DeepSeek error: %s", e)
        raise LLMError("Terjadi gangguan pada layanan AI.", 502)

    return respons.choices[0].message.content, respons.usage.total_tokens
