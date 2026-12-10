# ============================================================
#  routes/chat.py — LAPISAN HTTP: terima request, validasi,
#  panggil service, kirim response. (Blueprint Flask)
# ============================================================
from flask import Blueprint, jsonify, request

from services.llm import tanya_llm

chat_bp = Blueprint("chat", __name__)


@chat_bp.route("/")
def beranda():
    return jsonify({
        "pesan": "API Chat AI — Kelas Santai (Modul 2)",
        "cara": "POST /chat dengan body JSON {\"pesan\": \"...\"}",
    })


@chat_bp.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True)
    if not data or not str(data.get("pesan", "")).strip():
        return jsonify({"error": "field 'pesan' wajib diisi"}), 400

    try:
        balasan = tanya_llm(data["pesan"])
        return jsonify({"balasan": balasan}), 200
    except Exception as e:
        # Kunci salah, kuota habis, jaringan putus → jangan sampai crash
        return jsonify({"error": "gagal menghubungi LLM", "detail": str(e)}), 502
