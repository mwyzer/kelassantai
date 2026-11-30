from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt, jwt_required

book_bp = Blueprint("book", __name__)


@book_bp.route("/create_book", methods=["POST"])
@jwt_required()
def create_book():
    role = get_jwt().get("role")
    if role != "Admin":
        return jsonify({"error": "Anda tidak memiliki akses"}), 401

    data = request.get_json(silent=True) or {}  # placeholder: lanjutkan simpan buku
    return jsonify({"pesan": "Buku berhasil dibuat"}), 201
