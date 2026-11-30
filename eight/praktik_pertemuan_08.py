# ============================================================
#  PRAKTIK PERTEMUAN 8 — Best Practice & Dokumentasi API
#  Struktur rapi: App Factory + Blueprint + Config +
#  Error Handling Terpusat + Validasi
#  Course : Python Fullstack AI Engineer — Kelas Santai
#  Cara menjalankan :
#    1) venv + pip install flask flask-sqlalchemy
#    2) python praktik_pertemuan_08.py
#    3) Uji endpoint dengan Postman / Thunder Client
# ------------------------------------------------------------
#  CATATAN: Di project nyata, isi file ini DIPECAH menjadi
#  beberapa file (lihat komentar STRUKTUR di bawah). Demi mudah
#  dijalankan di kelas, semuanya digabung dalam satu file dengan
#  penanda bagian yang jelas. Struktur idealnya:
#
#     project/
#     |-- app/
#     |   |-- __init__.py     <- create_app() (App Factory)
#     |   |-- config.py       <- kelas konfigurasi
#     |   |-- models.py       <- model database
#     |   |-- errors.py       <- error handler terpusat
#     |   `-- routes/
#     |       `-- notes.py    <- Blueprint notes
#     |-- run.py              <- menjalankan app
#     `-- requirements.txt
# ============================================================

from flask import Flask, jsonify, request, Blueprint
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()   # dibuat KOSONG dulu, di-bind ke app di dalam factory


# ============================================================
#  BAGIAN 1 — CONFIG  (idealnya: app/config.py)
# ============================================================
# Konfigurasi dipisah per-lingkungan (development / production)
# sebagai class. Mudah berpindah tanpa mengubah kode aplikasi.
class Config:
    SQLALCHEMY_TRACK_MODIFICATIONS = False


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///notes_dev.db"


class ProductionConfig(Config):
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///notes_prod.db"  # nyata: PostgreSQL


# ============================================================
#  BAGIAN 2 — MODEL  (idealnya: app/models.py)
# ============================================================
class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    judul = db.Column(db.String(100), nullable=False)
    isi = db.Column(db.String(500), nullable=False)

    def to_dict(self):
        return {"id": self.id, "judul": self.judul, "isi": self.isi}


# ============================================================
#  BAGIAN 3 — VALIDASI  (helper sederhana, konsisten)
# ============================================================
def validasi_note(data):
    """Mengembalikan (True, None) bila valid, atau (False, pesan)."""
    if not data:
        return False, "body JSON kosong"
    if "judul" not in data or not str(data.get("judul", "")).strip():
        return False, "judul wajib diisi"
    if "isi" not in data or not str(data.get("isi", "")).strip():
        return False, "isi wajib diisi"
    return True, None


# ============================================================
#  BAGIAN 4 — BLUEPRINT ROUTE  (idealnya: app/routes/notes.py)
# ============================================================
# Blueprint memisahkan route dari file utama -> project rapi.
notes_bp = Blueprint("notes", __name__, url_prefix="/notes")


@notes_bp.route("", methods=["GET"])
def get_notes():
    return jsonify([n.to_dict() for n in Note.query.all()]), 200


@notes_bp.route("/<int:note_id>", methods=["GET"])
def get_note(note_id):
    note = Note.query.get(note_id)
    if note is None:
        # Memakai abort dengan pesan -> ditangani error handler terpusat
        return jsonify({"error": "Catatan tidak ditemukan"}), 404
    return jsonify(note.to_dict()), 200


@notes_bp.route("", methods=["POST"])
def create_note():
    data = request.get_json(silent=True)
    valid, pesan = validasi_note(data)
    if not valid:
        return jsonify({"error": pesan}), 400
    note = Note(judul=data["judul"], isi=data["isi"])
    db.session.add(note)
    db.session.commit()
    return jsonify(note.to_dict()), 201


@notes_bp.route("/<int:note_id>", methods=["DELETE"])
def delete_note(note_id):
    note = Note.query.get(note_id)
    if note is None:
        return jsonify({"error": "Catatan tidak ditemukan"}), 404
    db.session.delete(note)
    db.session.commit()
    return jsonify({"pesan": f"Catatan {note_id} dihapus"}), 200


# ============================================================
#  BAGIAN 5 — ERROR HANDLER TERPUSAT  (idealnya: app/errors.py)
# ============================================================
# Daripada mengulang penanganan error di tiap route, kita
# daftarkan handler global. Semua error jenis tertentu dibalas
# dengan format JSON yang KONSISTEN.
def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Endpoint atau data tidak ditemukan"}), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        return jsonify({"error": "Method tidak diizinkan untuk endpoint ini"}), 405

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"error": "Terjadi kesalahan di server"}), 500


# ============================================================
#  BAGIAN 6 — APP FACTORY  (idealnya: app/__init__.py)
# ============================================================
# Function create_app() membangun & mengembalikan aplikasi.
# Keuntungan: mudah membuat beberapa versi app (mis. untuk
# testing) dan konfigurasi bisa dipilih saat pembuatan.
def create_app(config_class=DevelopmentConfig):
    app = Flask(__name__)
    app.config.from_object(config_class)     # muat konfigurasi dari class

    db.init_app(app)                         # bind database ke app
    app.register_blueprint(notes_bp)         # daftarkan Blueprint
    register_error_handlers(app)             # daftarkan error handler

    @app.route("/")
    def beranda():
        return jsonify({
            "pesan": "API Catatan (Terstruktur) — Kelas Santai",
            "dokumentasi": "lihat /docs (Swagger) di project nyata",
        })

    with app.app_context():
        db.create_all()

    return app


# ============================================================
#  BAGIAN 7 — MENJALANKAN  (idealnya: run.py)
# ============================================================
app = create_app()

if __name__ == "__main__":
    app.run(debug=True)


# ============================================================
# DOKUMENTASI API (Swagger / OpenAPI) — pengenalan
# ------------------------------------------------------------
#  Dokumentasi memberi tahu pengguna API: endpoint apa saja yang
#  ada, method-nya, input & output-nya. Swagger UI menampilkan
#  dokumentasi interaktif yang bisa langsung dicoba di browser.
#
#  Contoh library: flasgger atau flask-smorest.
#     pip install flasgger
#  Lalu tambahkan docstring YAML pada route, dan Swagger UI
#  otomatis tersedia (biasanya di /apidocs). Detail dibahas &
#  didemokan di kelas.
# ------------------------------------------------------------
# TUGAS MANDIRI (refactor api_buku_auth.py -> project terstruktur)
# ------------------------------------------------------------
#  Susun ulang project buku (Pertemuan 7) menjadi struktur rapi:
#    - App Factory: create_app()
#    - Config class (Development/Production) dengan from_object
#    - Blueprint untuk route buku (dan auth)
#    - Error handler terpusat (404, 405, 500) format JSON konsisten
#    - Validasi input yang konsisten (judul & penulis wajib -> 400)
#    - (Bonus) tambahkan Swagger dengan flasgger
#    - README.md singkat: cara install & daftar endpoint
#  Kumpulkan folder/zip atau link GitHub via LMS sebelum Pertemuan 9.
# ============================================================
