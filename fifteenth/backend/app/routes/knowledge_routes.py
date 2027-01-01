"""Blueprint manajemen & pencarian knowledge base RAG (/api/knowledge)."""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..extensions import kb_ext

knowledge_bp = Blueprint("knowledge", __name__, url_prefix="/api/knowledge")


@knowledge_bp.post("")
@jwt_required()
def tambah_dokumen():
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    judul = str(data.get("judul", "")).strip()
    teks = str(data.get("teks", "")).strip()
    if not judul or len(teks) < 20:
        return jsonify({"error": "Judul wajib diisi dan teks minimal 20 karakter."}), 400

    kb = kb_ext.kb
    jumlah_chunk = kb.tambah(judul, teks)
    return jsonify({
        "pesan": "Dokumen ditambahkan ke knowledge base.",
        "jumlah_chunk": jumlah_chunk,
        "total_chunk": kb.jumlah(),
    }), 201


@knowledge_bp.get("/search")
@jwt_required()
def cari_dokumen():
    """Menguji retrieval saja tanpa memanggil LLM (0 token)."""
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"error": "Parameter q wajib diisi."}), 400
    return jsonify({"pertanyaan": q, "hasil": kb_ext.kb.cari(q)})
