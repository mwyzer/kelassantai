from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required

from ..extensions import db
from ..models import User

user_bp = Blueprint("user", __name__)


@user_bp.route("/profil", methods=["GET"])
@jwt_required()  # verifikasi token (Authorization: Bearer <token>)
def profil():
    token_akses = get_jwt()
    id_user = token_akses.get("id_user") or get_jwt_identity()
    if id_user is None:
        return jsonify({"error": "Token tidak valid"}), 401

    user = db.session.get(User, int(id_user))
    if user is None:
        return jsonify({"error": "User tidak ditemukan"}), 404
    return jsonify(user.info()), 200
