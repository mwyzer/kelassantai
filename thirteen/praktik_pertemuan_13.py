"""
============================================================
 PYTHON FULLSTACK AI ENGINEER — Kelas Santai
 Modul 2 : LLM dengan DeepSeek
 Pertemuan 13 : Integrasi DeepSeek ke Flask API
============================================================

Yang kita bangun hari ini:
  1. POST   /chat                  -> chat biasa + conversation history (multi-turn)
  2. POST   /chat/stream           -> chat streaming dengan Server-Sent Events (SSE)
  3. GET    /history/<session_id>  -> melihat riwayat percakapan
  4. DELETE /history/<session_id>  -> menghapus riwayat (mulai obrolan baru)
  5. GET    /                      -> halaman uji sederhana untuk melihat streaming

Persiapan (jalankan di terminal, di dalam virtual environment):
  pip install flask openai python-dotenv

Buat file .env di folder yang sama:
  DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxx

Menjalankan:
  python praktik_pertemuan_13.py
  lalu buka http://localhost:5000
"""

import json
import os
import uuid

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, request, stream_with_context
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    OpenAI,
    RateLimitError,
)

# ------------------------------------------------------------
# BAGIAN 1 — KONFIGURASI
# ------------------------------------------------------------
load_dotenv()  # membaca isi file .env ke environment variable

MODEL = "deepseek-chat"
MAX_HISTORY = 20        # jumlah pesan (user + assistant) yang diingat per sesi
MAX_PANJANG_PESAN = 2000  # batas karakter pesan user (kontrol biaya token)
TIMEOUT_DETIK = 30      # batas waktu menunggu jawaban DeepSeek

SYSTEM_PROMPT = (
    "Kamu adalah Santi, asisten belajar di Kelas Santai. "
    "Jawab dalam Bahasa Indonesia yang santai, jelas, dan ringkas. "
    "Jika ditanya soal coding, beri contoh singkat."
)

app = Flask(__name__)

# Client DeepSeek memakai SDK OpenAI (OpenAI-compatible), sama seperti Pertemuan 11.
# timeout   : berapa lama kita mau menunggu sebelum menyerah
# max_retries: SDK otomatis mencoba ulang jika gagal karena gangguan sementara
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY", "belum-diisi"),
    base_url="https://api.deepseek.com",
    timeout=TIMEOUT_DETIK,
    max_retries=2,
)

# ------------------------------------------------------------
# BAGIAN 2 — PENYIMPANAN HISTORY (IN-MEMORY)
# ------------------------------------------------------------
# Bentuk datanya:
# {
#   "session-abc": [
#       {"role": "user", "content": "Halo"},
#       {"role": "assistant", "content": "Halo juga!"},
#   ]
# }
# Catatan: data hilang saat server di-restart. Di Pertemuan 15 kita pindahkan ke database.
percakapan = {}


def ambil_history(session_id):
    """Mengambil list pesan milik satu sesi. Jika belum ada, dibuatkan list kosong."""
    return percakapan.setdefault(session_id, [])


def simpan_pesan(session_id, role, content):
    """Menambah satu pesan ke history, lalu memangkas jika terlalu panjang."""
    history = ambil_history(session_id)
    history.append({"role": role, "content": content})
    # Hanya simpan MAX_HISTORY pesan terakhir supaya context window & biaya terkendali
    if len(history) > MAX_HISTORY:
        del history[:-MAX_HISTORY]


def susun_messages(session_id):
    """Menyusun messages untuk dikirim ke LLM: system prompt + seluruh history."""
    return [{"role": "system", "content": SYSTEM_PROMPT}] + ambil_history(session_id)


# ------------------------------------------------------------
# BAGIAN 3 — VALIDASI INPUT & PENERJEMAH ERROR
# ------------------------------------------------------------
def baca_input():
    """
    Membaca & memvalidasi body request.
    Mengembalikan (session_id, pesan, error). Jika error tidak None, request ditolak.
    """
    data = request.get_json(silent=True) or {}
    pesan = str(data.get("message", "")).strip()
    # Jika client tidak mengirim session_id, kita buatkan yang baru
    session_id = str(data.get("session_id") or uuid.uuid4())

    if not pesan:
        return session_id, None, "Field 'message' wajib diisi."
    if len(pesan) > MAX_PANJANG_PESAN:
        return session_id, None, f"Pesan terlalu panjang (maksimal {MAX_PANJANG_PESAN} karakter)."
    return session_id, pesan, None


def terjemahkan_error(e):
    """
    Mengubah error dari SDK menjadi (pesan ramah, status code HTTP).
    Urutan pengecekan penting: yang paling spesifik dicek lebih dulu.
    """
    if isinstance(e, APITimeoutError):
        return "AI terlalu lama merespons. Coba lagi sebentar lagi.", 504
    if isinstance(e, APIConnectionError):
        return "Tidak bisa terhubung ke layanan AI. Periksa koneksi internet server.", 503
    if isinstance(e, AuthenticationError):
        return "API key DeepSeek tidak valid. Periksa file .env di server.", 500
    if isinstance(e, RateLimitError):
        return "Terlalu banyak permintaan. Tunggu sebentar lalu coba lagi.", 429
    if isinstance(e, APIStatusError):
        if e.status_code == 402:
            return "Saldo DeepSeek habis. Hubungi admin.", 503
        return f"Layanan AI sedang bermasalah (kode {e.status_code}).", 502
    return "Terjadi kesalahan tak terduga di server.", 500


# ------------------------------------------------------------
# BAGIAN 4 — ENDPOINT /chat (NON-STREAMING + HISTORY)
# ------------------------------------------------------------
@app.post("/chat")
def chat():
    session_id, pesan, error = baca_input()
    if error:
        return jsonify({"error": error}), 400

    # 1) Simpan pesan user ke history
    simpan_pesan(session_id, "user", pesan)

    try:
        # 2) Kirim SELURUH history ke LLM — inilah yang membuat AI "ingat"
        response = client.chat.completions.create(
            model=MODEL,
            messages=susun_messages(session_id),
            temperature=0.7,
            max_tokens=800,
        )
    except Exception as e:
        # Gagal -> buang pesan user tadi supaya history tidak "menggantung"
        ambil_history(session_id).pop()
        pesan_error, status = terjemahkan_error(e)
        app.logger.error("Gagal memanggil DeepSeek: %s", e)
        return jsonify({"error": pesan_error}), status

    jawaban = response.choices[0].message.content

    # 3) Simpan jawaban AI ke history
    simpan_pesan(session_id, "assistant", jawaban)

    return jsonify({
        "session_id": session_id,
        "reply": jawaban,
        "jumlah_pesan": len(ambil_history(session_id)),
        "usage": {
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens,
        },
    })


# ------------------------------------------------------------
# BAGIAN 5 — ENDPOINT /chat/stream (SERVER-SENT EVENTS)
# ------------------------------------------------------------
def format_sse(data):
    """
    Format baku SSE: setiap event diawali 'data: ' dan diakhiri DUA newline.
    ensure_ascii=False supaya huruf non-ASCII tidak berubah jadi \\uXXXX.
    """
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.post("/chat/stream")
def chat_stream():
    session_id, pesan, error = baca_input()
    if error:
        return jsonify({"error": error}), 400

    simpan_pesan(session_id, "user", pesan)
    messages = susun_messages(session_id)

    def generate():
        """Generator: setiap 'yield' langsung dikirim ke client, tanpa menunggu selesai."""
        potongan = []  # menampung potongan jawaban untuk disimpan ke history
        try:
            # Event pertama: beri tahu client session_id yang dipakai
            yield format_sse({"type": "start", "session_id": session_id})

            stream = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                temperature=0.7,
                max_tokens=800,
                stream=True,  # <-- kunci streaming
            )

            for chunk in stream:
                if not chunk.choices:
                    continue
                teks = chunk.choices[0].delta.content
                if teks:
                    potongan.append(teks)
                    yield format_sse({"type": "token", "content": teks})

            # Stream selesai -> simpan jawaban utuh ke history
            simpan_pesan(session_id, "assistant", "".join(potongan))
            yield format_sse({"type": "done"})

        except Exception as e:
            # Header 200 sudah terlanjur terkirim, jadi error dikirim sebagai event
            pesan_error, _ = terjemahkan_error(e)
            app.logger.error("Stream gagal: %s", e)
            if potongan:
                # Sebagian jawaban sudah tampil di client -> simpan apa adanya
                simpan_pesan(session_id, "assistant", "".join(potongan))
            else:
                # Belum ada jawaban sama sekali -> buang pesan user tadi
                history = ambil_history(session_id)
                if history and history[-1]["role"] == "user":
                    history.pop()
            yield format_sse({"type": "error", "message": pesan_error})

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",   # jangan di-cache
            "X-Accel-Buffering": "no",     # minta Nginx tidak menahan (buffer) stream
        },
    )


# ------------------------------------------------------------
# BAGIAN 6 — ENDPOINT HISTORY
# ------------------------------------------------------------
@app.get("/history/<session_id>")
def lihat_history(session_id):
    history = percakapan.get(session_id, [])
    return jsonify({
        "session_id": session_id,
        "jumlah_pesan": len(history),
        "messages": history,
    })


@app.delete("/history/<session_id>")
def hapus_history(session_id):
    percakapan.pop(session_id, None)
    return jsonify({"message": "History dihapus. Percakapan dimulai dari awal."})


# ------------------------------------------------------------
# BAGIAN 7 — HALAMAN UJI STREAMING (sementara, UI asli dibuat di Pertemuan 24)
# ------------------------------------------------------------
HALAMAN_UJI = """<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<title>Uji Chat Streaming — Kelas Santai</title>
<style>
  body { font-family: sans-serif; max-width: 720px; margin: 32px auto; padding: 0 16px; }
  #log { border: 1px solid #ccc; border-radius: 8px; padding: 12px; min-height: 240px; white-space: pre-wrap; }
  .user { color: #3776AB; font-weight: bold; }
  .error { color: #C0503C; }
  form { display: flex; gap: 8px; margin-top: 12px; }
  input { flex: 1; padding: 8px; }
  button { padding: 8px 16px; }
</style>
</head>
<body>
<h2>Uji Chat Streaming</h2>
<div id="log"></div>
<form id="form">
  <input id="pesan" placeholder="Tulis pesan..." autocomplete="off" required>
  <button>Kirim</button>
  <button type="button" id="reset">Reset</button>
</form>
<script>
  let sessionId = null;
  const log = document.getElementById("log");

  function tulis(teks, kelas) {
    const el = document.createElement("span");
    if (kelas) el.className = kelas;
    el.textContent = teks;
    log.appendChild(el);
    return el;
  }

  document.getElementById("form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("pesan");
    const pesan = input.value;
    input.value = "";
    tulis("Kamu: " + pesan + "\\n", "user");
    const jawaban = tulis("Santi: ");

    const res = await fetch("/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: pesan, session_id: sessionId }),
    });

    if (!res.ok) {
      const err = await res.json();
      tulis(err.error + "\\n\\n", "error");
      return;
    }

    // Membaca stream sedikit demi sedikit
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\\n\\n");
      buffer = events.pop();  // sisa yang belum lengkap disimpan dulu
      for (const ev of events) {
        if (!ev.startsWith("data: ")) continue;
        const data = JSON.parse(ev.slice(6));
        if (data.type === "start") sessionId = data.session_id;
        if (data.type === "token") jawaban.textContent += data.content;
        if (data.type === "error") tulis(data.message, "error");
      }
    }
    tulis("\\n\\n");
  });

  document.getElementById("reset").addEventListener("click", async () => {
    if (sessionId) await fetch("/history/" + sessionId, { method: "DELETE" });
    sessionId = null;
    log.textContent = "";
  });
</script>
</body>
</html>"""


@app.get("/")
def halaman_uji():
    return HALAMAN_UJI


# ------------------------------------------------------------
# BAGIAN 8 — MENJALANKAN SERVER
# ------------------------------------------------------------
if __name__ == "__main__":
    if not os.getenv("DEEPSEEK_API_KEY"):
        print("PERINGATAN: DEEPSEEK_API_KEY belum diisi di file .env")
    # threaded=True supaya server tetap bisa melayani request lain saat ada stream berjalan
    app.run(debug=True, port=5000, threaded=True)


# ============================================================
# CARA MENGUJI (Thunder Client / Postman / curl)
# ============================================================
# 1) Chat pertama (tanpa session_id -> server membuatkan):
#    curl -X POST http://localhost:5000/chat \
#         -H "Content-Type: application/json" \
#         -d '{"message": "Halo, nama saya Budi"}'
#
# 2) Chat kedua (pakai session_id dari jawaban no. 1) -> AI harus ingat nama:
#    curl -X POST http://localhost:5000/chat \
#         -H "Content-Type: application/json" \
#         -d '{"message": "Siapa nama saya?", "session_id": "ISI_SESSION_ID"}'
#
# 3) Streaming (opsi -N supaya curl tidak menahan output):
#    curl -N -X POST http://localhost:5000/chat/stream \
#         -H "Content-Type: application/json" \
#         -d '{"message": "Jelaskan apa itu REST API dalam 3 kalimat"}'
#
# 4) Lihat & hapus history:
#    curl http://localhost:5000/history/ISI_SESSION_ID
#    curl -X DELETE http://localhost:5000/history/ISI_SESSION_ID
# 134734d7-892b-4198-aeb3-2ad006b2895b
#
# ============================================================
# TUGAS MANDIRI
# ============================================================
# 1. Tambahkan endpoint GET /sessions yang menampilkan daftar semua session_id
#    beserta jumlah pesannya.
# 2. Izinkan client mengirim field opsional "persona" ("guru", "teman", "formal")
#    yang mengganti SYSTEM_PROMPT (pakai library prompt dari Pertemuan 12).
# 3. Pada event "done" di /chat/stream, sertakan jumlah karakter jawaban.
# 4. (Tantangan) Lindungi /chat dengan @jwt_required dari Pertemuan 7 dan
#    gunakan identitas user sebagai bagian dari session_id.
