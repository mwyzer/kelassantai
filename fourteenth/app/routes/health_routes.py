"""Blueprint status kesehatan server RAG (/api/health)."""
from flask import Blueprint, current_app, jsonify

from ..extensions import rag_ext

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health():
    kb = rag_ext.kb
    api_key = current_app.config.get("DEEPSEEK_API_KEY", "")
    return jsonify({
        "status": "ok",
        "mesin": kb.mesin.nama,
        "dokumen": len(kb.mesin.daftar()),
        "chunk": kb.mesin.jumlah(),
        "mode_llm": "deepseek" if api_key else "demo",
    })
