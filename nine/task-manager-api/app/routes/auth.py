
from flask import Blueprint, request, jsonify
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models.user import User

auth_bp = Blueprint("auth", __name__)

@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "").strip()
    password = data.get("password", "")

    if not username or not password:
        return jsonify({
            "error": "Username dan password wajib diisi"
        }), 400

    if len(password) < 8:
        return jsonify({
            "error": "Password minimal 8 karakter"
        }), 400

    if User.query.filter_by(username=username).first():
        return jsonify({
            "error": "Username sudah digunakan"
        }), 409

    user = User(
        username=username,
        password_hash=generate_password_hash(password)
    )

    db.session.add(user)
    db.session.commit()

    return jsonify({
        "pesan": "Registrasi berhasil"
    }), 201

@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    user = User.query.filter_by(
        username=data.get("username")
    ).first()

    if not user or not check_password_hash(
        user.password_hash,
        data.get("password", "")
    ):
        return jsonify({
            "error": "Username atau password salah"
        }), 401

    token = create_access_token(
        identity=str(user.id)
    )

    return jsonify({
        "access_token": token
    }), 200