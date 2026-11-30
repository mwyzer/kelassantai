from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token

from ..extensions import db
from ..models import User

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    username = data.get("username")
    password = data.get("password")
    alamat = data.get("alamat")
    nomor_hp = data.get("nomor_hp")
    email = data.get("email")
    nama_lengkap = data.get("nama_lengkap")

    if not all([username, password, alamat, nomor_hp, email, nama_lengkap]):
        return jsonify({
            "error": "Semua field (username, password, nama_lengkap, "
                     "nomor_hp, alamat, email) wajib diisi"
        }), 400

    if User.query.filter_by(username=username).first():
        return jsonify({"error": "username sudah terpakai"}), 409
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "email sudah terpakai"}), 409

    user = User(username=username, nama_lengkap=nama_lengkap,
                nomor_hp=nomor_hp, alamat=alamat, email=email)
    user.set_password(password)  # disimpan sebagai HASH
    db.session.add(user)
    db.session.commit()
    return jsonify({"pesan": f"User {username} berhasil dibuat"}), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    username = data.get("username")
    password = data.get("password")

    if not username or not password:
        return jsonify({"error": "username dan password wajib diisi"}), 400

    user = User.query.filter_by(username=username).first()
    # Pesan sengaja umum: jangan bocorkan mana yang salah.
    if user is None or not user.check_password(password):
        return jsonify({"error": "username atau password salah"}), 401

    token = create_access_token(
        identity=str(user.id),
        additional_claims={
            "id_user": user.id,
            "username": user.username,
            "nama_lengkap": user.nama_lengkap,
            "nomor_hp": user.nomor_hp,
            "alamat": user.alamat,
            "email": user.email,
        },
    )
    return jsonify({"access_token": token}), 200
