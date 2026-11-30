from flask import Blueprint, jsonify

main_bp = Blueprint("main", __name__)


@main_bp.route("/", methods=["GET"])
def beranda():
    """PUBLIC — bebas diakses siapa saja."""
    return jsonify({
        "pesan": "API Auth Kelas Santai",
        "alur": ["POST /register", "POST /login -> token", "GET /profil (pakai token)"],
    }), 200
