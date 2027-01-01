"""Blueprint autentikasi user (/api/auth/register & /api/auth/login)."""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token

from ..extensions import db
from ..models import User

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _ambil_json() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@auth_bp.post("/register")
def register():
    data = _ambil_json()
    nama = str(data.get("nama", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if not nama or "@" not in email or len(password) < 6:
        return jsonify({
            "error": "Nama wajib diisi, email harus valid, password minimal 6 karakter."
        }), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email sudah terdaftar."}), 409

    user = User(nama=nama, email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return jsonify({"pesan": "Registrasi berhasil.", "user_id": user.id}), 201


@auth_bp.post("/login")
def login():
    data = _ambil_json()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Email atau password salah."}), 401

    token = create_access_token(identity=str(user.id))
    return jsonify({"access_token": token, "nama": user.nama})
