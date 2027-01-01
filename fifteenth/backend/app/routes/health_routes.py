"""Blueprint cek status server (/api/health)."""
from flask import Blueprint, current_app, jsonify

from ..extensions import kb_ext

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health():
    kb = kb_ext.kb
    api_key = current_app.config.get("DEEPSEEK_API_KEY", "")
    model = current_app.config.get("MODEL_LLM", "deepseek-chat")
    return jsonify({
        "status": "ok",
        "mode_llm": model if api_key else "demo",
        "mode_knowledge_base": kb.mode,
        "jumlah_chunk": kb.jumlah(),
    })
