from flask import Flask, jsonify
from flasgger import Swagger              # ← tambah import ini

from .config import DevelopmentConfig
from .errors import register_error_handlers
from .extensions import db
from .routes.notes import notes_bp


def create_app(config_class=DevelopmentConfig):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    app.register_blueprint(notes_bp)
    register_error_handlers(app)
    Swagger(app)

    @app.route("/")
    def beranda():
        return jsonify({
            "pesan": "API Catatan (Terstruktur) — Kelas Santai",
            "dokumentasi": "lihat /docs (Swagger) di project nyata",
        })

    with app.app_context():
        from . import models  # noqa: F401  (pastikan model terdaftar)
        db.create_all()

    return app
