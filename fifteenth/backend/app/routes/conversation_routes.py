"""Blueprint percakapan & chat multi-turn berbasis RAG (/api/conversations)."""
from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from ..extensions import db, kb_ext
from ..models import Conversation, Message
from ..services.erp_llm import susun_teks_konteks_erp
from ..services.limiter import batasi_request, token_terpakai_hari_ini
from ..services.llm import LLMError, susun_messages, tanya_llm

conversation_bp = Blueprint("conversations", __name__, url_prefix="/api/conversations")


def _ambil_percakapan(conversation_id: int):
    """Mengambil percakapan hanya jika milik user yang sedang login."""
    return Conversation.query.filter_by(
        id=conversation_id, user_id=int(get_jwt_identity())
    ).first()


@conversation_bp.post("")
@jwt_required()
def buat_percakapan():
    percakapan = Conversation(user_id=int(get_jwt_identity()))
    db.session.add(percakapan)
    db.session.commit()
    return jsonify(percakapan.to_dict()), 201


@conversation_bp.get("")
@jwt_required()
def daftar_percakapan():
    semua = (
        Conversation.query.filter_by(user_id=int(get_jwt_identity()))
        .order_by(Conversation.id.desc())
        .all()
    )
    return jsonify([p.to_dict() for p in semua])


@conversation_bp.get("/<int:conversation_id>/messages")
@jwt_required()
def riwayat_pesan(conversation_id: int):
    percakapan = _ambil_percakapan(conversation_id)
    if not percakapan:
        return jsonify({"error": "Percakapan tidak ditemukan."}), 404
    return jsonify({
        "percakapan": percakapan.to_dict(),
        "pesan": [m.to_dict() for m in percakapan.messages],
    })


@conversation_bp.delete("/<int:conversation_id>")
@jwt_required()
def hapus_percakapan(conversation_id: int):
    percakapan = _ambil_percakapan(conversation_id)
    if not percakapan:
        return jsonify({"error": "Percakapan tidak ditemukan."}), 404
    db.session.delete(percakapan)
    db.session.commit()
    return jsonify({"pesan": "Percakapan dihapus."})


@conversation_bp.post("/<int:conversation_id>/chat")
@jwt_required()
@batasi_request
def chat(conversation_id: int):
    user_id = int(get_jwt_identity())
    percakapan = _ambil_percakapan(conversation_id)
    if not percakapan:
        return jsonify({"error": "Percakapan tidak ditemukan."}), 404

    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    pesan = str(data.get("pesan", "")).strip()
    maks_panjang = current_app.config["MAKS_PANJANG_PESAN"]
    if not pesan:
        return jsonify({"error": "Field 'pesan' wajib diisi."}), 400
    if len(pesan) > maks_panjang:
        return jsonify({
            "error": f"Pesan terlalu panjang (maksimal {maks_panjang} karakter)."
        }), 400

    batas_harian = current_app.config["BATAS_TOKEN_HARIAN"]
    terpakai = token_terpakai_hari_ini(user_id)
    if terpakai >= batas_harian:
        return jsonify({
            "error": "Jatah token harian Anda sudah habis. Coba lagi besok.",
            "token_terpakai": terpakai,
            "batas_harian": batas_harian,
        }), 429

    kb = kb_ext.kb
    konteks = list(kb.cari(pesan, n=current_app.config["JUMLAH_KONTEKS"]))
    teks_erp = susun_teks_konteks_erp()
    if teks_erp:
        konteks.append({"sumber": "Database ERP Live", "teks": teks_erp, "jarak": None})

    history = list(percakapan.messages)
    messages = susun_messages(
        pesan,
        history,
        konteks,
        jumlah_history=current_app.config["JUMLAH_HISTORY"],
    )

    try:
        jawaban, total_token = tanya_llm(messages)
    except LLMError as e:
        return jsonify({"error": e.pesan}), e.status

    db.session.add(Message(conversation_id=percakapan.id, role="user", content=pesan))
    db.session.add(Message(
        conversation_id=percakapan.id,
        role="assistant",
        content=jawaban,
        total_token=total_token,
    ))
    if not history:
        percakapan.judul = pesan[:60]
    db.session.commit()

    return jsonify({
        "jawaban": jawaban,
        "sumber": sorted({k["sumber"] for k in konteks}),
        "pemakaian": {
            "token_request_ini": total_token,
            "token_hari_ini": terpakai + total_token,
            "batas_harian": batas_harian,
        },
    })
