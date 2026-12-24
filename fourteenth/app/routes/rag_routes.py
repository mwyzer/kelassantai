"""Blueprint pencarian retrieval & tanya-jawab RAG (/api/cari & /api/tanya)."""
from flask import Blueprint, current_app, jsonify, request

from ..config import JUMLAH_KONTEKS, MAKS_PERTANYAAN
from ..extensions import rag_ext
from ..services.rag import tanya

rag_bp = Blueprint("rag", __name__, url_prefix="/api")


@rag_bp.get("/cari")
def cari():
    kb = rag_ext.kb
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"error": "parameter q wajib diisi"}), 400
    k = min(max(request.args.get("k", JUMLAH_KONTEKS, type=int), 1), 10)
    return jsonify({"q": q, "hasil": kb.cari(q, k)})


@rag_bp.post("/tanya")
def tanya_api():
    kb = rag_ext.kb
    api_key = current_app.config.get("DEEPSEEK_API_KEY", "")
    data = request.get_json(silent=True) or {}
    q = str(data.get("pertanyaan", "")).strip()
    if not q:
        return jsonify({"error": "pertanyaan wajib diisi"}), 400
    if len(q) > MAKS_PERTANYAAN:
        return jsonify({"error": f"pertanyaan maksimal {MAKS_PERTANYAAN} karakter"}), 400
    k = min(max(int(data.get("k", JUMLAH_KONTEKS)), 1), 10)
    try:
        return jsonify(tanya(kb, q, k, api_key=api_key))
    except Exception as e:
        current_app.logger.warning("LLM gagal: %s", e)
        return jsonify({
            "error": "Layanan AI sedang bermasalah. Coba lagi.",
            "detail": e.__class__.__name__,
        }), 502
