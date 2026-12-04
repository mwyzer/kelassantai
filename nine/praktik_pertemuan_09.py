# ============================================================
#  PRAKTIK PERTEMUAN 9 — MINI PROJECT BACKEND
#  API Manajemen Tugas (Task Manager)
#  Menggabungkan SELURUH materi Modul 1:
#    REST API + Database + Autentikasi (JWT) + Struktur rapi
#    (App Factory, Blueprint, Config, Error Handler, Validasi)
#  Course : Python Fullstack AI Engineer — Kelas Santai
#  Cara menjalankan :
#    1) venv + pip install flask flask-sqlalchemy \
#              flask-jwt-extended werkzeug flask-cors python-dotenv
#    2) buat file .env berisi: JWT_SECRET_KEY=kunci-rahasia-panjang
#    3) python praktik_pertemuan_09.py
#    4) Uji dengan Postman / Thunder Client (base: http://127.0.0.1:5000)
# ------------------------------------------------------------
#  FITUR:
#    - Register & Login (JWT)
#    - CRUD Tugas milik user yang login (tiap user hanya lihat
#      tugasnya sendiri) -> gabungan database + auth + relasi
#  Demi mudah dijalankan di kelas, semua digabung dalam satu file
#  dengan penanda bagian. Di project nyata: pecah sesuai struktur
#  App Factory (Pertemuan 8).
# ============================================================

import os
from datetime import timedelta
from flask import Flask, jsonify, request, Blueprint
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required, get_jwt_identity
)
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()
db = SQLAlchemy()


# ============================================================
#  BAGIAN 1 — CONFIG
# ============================================================
class Config:
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "rahasia-kelas-santai")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=6)


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///taskmanager.db"


# ============================================================
#  BAGIAN 2 — MODEL (dengan RELASI User -> Task)
# ============================================================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    # satu user punya banyak task
    tasks = db.relationship("Task", backref="user", lazy=True)


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    judul = db.Column(db.String(120), nullable=False)
    selesai = db.Column(db.Boolean, default=False)
    # foreign key: tugas ini milik user yang mana
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    def to_dict(self):
        return {"id": self.id, "judul": self.judul, "selesai": self.selesai}


# ============================================================
#  BAGIAN 3 — VALIDASI KONSISTEN
# ============================================================
def wajib(data, *fields):
    """Kembalikan (True, None) bila semua field ada & tak kosong."""
    if not data:
        return False, "body JSON kosong"
    for f in fields:
        if not str(data.get(f, "")).strip():
            return False, f"{f} wajib diisi"
    return True, None


# ============================================================
#  BAGIAN 4 — BLUEPRINT AUTH  (/register, /login)
# ============================================================
auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True)
    ok, pesan = wajib(data, "username", "password")
    if not ok:
        return jsonify({"error": pesan}), 400
    if User.query.filter_by(username=data["username"]).first():
        return jsonify({"error": "username sudah terpakai"}), 409
    user = User(username=data["username"],
                password_hash=generate_password_hash(data["password"]))
    db.session.add(user)
    db.session.commit()
    return jsonify({"pesan": f"User {user.username} dibuat"}), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    user = User.query.filter_by(username=data.get("username")).first()
    if user is None or not check_password_hash(user.password_hash,
                                               data.get("password", "")):
        return jsonify({"error": "username atau password salah"}), 401
    token = create_access_token(identity=str(user.id))
    return jsonify({"access_token": token}), 200


# ============================================================
#  BAGIAN 5 — BLUEPRINT TASK  (semua dilindungi JWT)
# ============================================================
task_bp = Blueprint("task", __name__, url_prefix="/tasks")


@task_bp.route("", methods=["GET"])
@jwt_required()
def get_tasks():
    user_id = int(get_jwt_identity())
    # hanya tugas milik user yang login
    tasks = Task.query.filter_by(user_id=user_id).all()
    return jsonify([t.to_dict() for t in tasks]), 200


@task_bp.route("", methods=["POST"])
@jwt_required()
def create_task():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True)
    ok, pesan = wajib(data, "judul")
    if not ok:
        return jsonify({"error": pesan}), 400
    task = Task(judul=data["judul"], user_id=user_id)
    db.session.add(task)
    db.session.commit()
    return jsonify(task.to_dict()), 201


@task_bp.route("/<int:task_id>", methods=["PUT"])
@jwt_required()
def update_task(task_id):
    user_id = int(get_jwt_identity())
    task = Task.query.filter_by(id=task_id, user_id=user_id).first()
    if task is None:
        return jsonify({"error": "Tugas tidak ditemukan"}), 404
    data = request.get_json(silent=True) or {}
    task.judul = data.get("judul", task.judul)
    if "selesai" in data:
        task.selesai = bool(data["selesai"])
    db.session.commit()
    return jsonify(task.to_dict()), 200


@task_bp.route("/<int:task_id>", methods=["DELETE"])
@jwt_required()
def delete_task(task_id):
    user_id = int(get_jwt_identity())
    task = Task.query.filter_by(id=task_id, user_id=user_id).first()
    if task is None:
        return jsonify({"error": "Tugas tidak ditemukan"}), 404
    db.session.delete(task)
    db.session.commit()
    return jsonify({"pesan": f"Tugas {task_id} dihapus"}), 200


# ============================================================
#  BAGIAN 6 — ERROR HANDLER TERPUSAT
# ============================================================
def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Data atau endpoint tidak ditemukan"}), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        return jsonify({"error": "Method tidak diizinkan"}), 405

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"error": "Terjadi kesalahan di server"}), 500


# ============================================================
#  BAGIAN 7 — APP FACTORY
# ============================================================
def create_app(config_class=DevelopmentConfig):
    app = Flask(__name__)
    app.config.from_object(config_class)

    CORS(app)
    db.init_app(app)
    JWTManager(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(task_bp)
    register_error_handlers(app)

    @app.route("/")
    def beranda():
        return jsonify({
            "pesan": "API Task Manager — Kelas Santai",
            "alur": [
                "POST /register", "POST /login -> token",
                "GET/POST /tasks (pakai token)",
                "PUT/DELETE /tasks/<id> (pakai token)",
            ],
        })

    with app.app_context():
        db.create_all()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)


# ============================================================
#  ALUR UJI LENGKAP (Postman / Thunder Client)
# ------------------------------------------------------------
#  1) POST /register  {"username":"budi","password":"rahasia123"}  -> 201
#  2) POST /login     {"username":"budi","password":"rahasia123"}  -> token
#  3) GET  /tasks     Header: Authorization: Bearer <token>        -> [] 
#  4) POST /tasks     Header token + {"judul":"Belajar Flask"}     -> 201
#  5) PUT  /tasks/1   Header token + {"selesai": true}             -> 200
#  6) DELETE /tasks/1 Header token                                 -> 200
#  Coba juga: login user LAIN -> ia TIDAK melihat tugas budi.
#  (Bukti data terisolasi per-user melalui relasi + JWT.)
# ------------------------------------------------------------
#  MINI PROJECT — SPESIFIKASI (dikerjakan & dikumpulkan)
# ------------------------------------------------------------
#  Bangun satu API utuh bertema BEBAS (mis. Task Manager, Catatan
#  Keuangan, Wishlist, Resep) yang WAJIB memenuhi:
#    [1] Register & Login dengan JWT (password di-hash)
#    [2] Minimal 1 resource dengan CRUD lengkap, MILIK user login
#        (relasi User -> resource, tiap user hanya akses miliknya)
#    [3] Tersambung database (SQLAlchemy) — data persisten
#    [4] Struktur rapi: App Factory + Blueprint + Config
#    [5] Error handler terpusat & validasi input (400/404/401)
#    [6] .env untuk secret (JANGAN commit) + requirements.txt
#    [7] README.md: deskripsi, cara install, daftar endpoint
#    [Bonus] Dokumentasi Swagger (flasgger)
#  Kumpulkan link GitHub / folder-zip via LMS. Dipresentasikan &
#  direview pada Pertemuan 10 (penutup Modul 1).
# ============================================================
