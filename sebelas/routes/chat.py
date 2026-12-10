# ============================================================
#  routes/chat.py — LAPISAN HTTP (Route / Controller)
# ------------------------------------------------------------
#  Tugas file ini:
#    1. Menerima request dari luar (Postman, browser, frontend)
#    2. Memvalidasi input
#    3. Memanggil service (services/llm.py)
#    4. Mengembalikan response JSON + status code yang tepat
#
#  File ini TIDAK berisi logika AI — itu urusan service.
#
#  Endpoint:
#    GET  /      → info cara pakai API
#    POST /chat  → kirim {"pesan": "...", "persona": "formal"|"santai"}
#                  dapat {"balasan": "...", "persona": "..."}
#                  ("persona" opsional, default dari config.py)
#
#  Dipakai oleh: app.py (didaftarkan lewat register_blueprint)
# ============================================================
from flask import Blueprint, jsonify, request

import config
from services.llm import tanya_llm  # logika AI ada di service

# ------------------------------------------------------------
# BLUEPRINT = kumpulan route yang bisa "ditempel" ke aplikasi.
# Nanti di app.py:  app.register_blueprint(chat_bp)
# Kalau aplikasi membesar, tiap fitur bisa punya blueprint sendiri
# (misal routes/user.py, routes/produk.py).
# ------------------------------------------------------------
chat_bp = Blueprint("chat", __name__)


@chat_bp.route("/")
def beranda():
    """GET / — halaman info, memastikan server hidup."""
    return jsonify({
        "pesan": "API Chat AI — Kelas Santai (Modul 2)",
        "cara": "POST /chat dengan body JSON {\"pesan\": \"...\", \"persona\": \"formal\"}",
        "persona_tersedia": list(config.PERSONA),
    })


@chat_bp.route("/chat", methods=["POST"])
def chat():
    """POST /chat — meneruskan pesan user ke LLM.

    Status code yang mungkin:
      200 → berhasil, berisi {"balasan": "..."}
      400 → input salah ('pesan' kosong, atau 'persona' tidak dikenal)
      502 → gagal menghubungi LLM (key salah, kuota, jaringan)
    """
    # 1) Baca body JSON. silent=True → kalau bukan JSON valid,
    #    hasilnya None (tidak error), jadi bisa kita tangani sendiri.
    data = request.get_json(silent=True)

    # 2) Validasi: body harus ada & field 'pesan' tidak boleh kosong.
    if not data or not str(data.get("pesan", "")).strip():
        return jsonify({"error": "field 'pesan' wajib diisi"}), 400

    # 2b) Persona opsional. Kalau tidak dikirim → pakai default.
    #     Kalau dikirim tapi tidak ada di daftar → 400.
    persona = data.get("persona", config.PERSONA_DEFAULT)
    if persona not in config.PERSONA:
        return jsonify({
            "error": f"persona '{persona}' tidak dikenal",
            "persona_tersedia": list(config.PERSONA),
        }), 400

    # 3) Panggil service. Dibungkus try/except karena panggilan
    #    ke API luar BISA GAGAL kapan saja.
    try:
        balasan = tanya_llm(data["pesan"], persona)
        # 4) Berhasil → kirim jawaban (+ persona yang dipakai)
        return jsonify({"balasan": balasan, "persona": persona}), 200
    except Exception as e:
        # 502 Bad Gateway = server kita baik-baik saja, tapi server
        # "di belakang" kita (Gemini) yang bermasalah.
        # 'detail' membantu debugging (ingat Pertemuan 2 & 8).
        return jsonify({"error": "gagal menghubungi LLM", "detail": str(e)}), 502
