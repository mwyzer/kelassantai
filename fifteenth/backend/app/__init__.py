"""Application Factory untuk Santai AI Assistant — Pertemuan 15 (Multi-Blueprint)."""
import os

from flask import Flask

from .config import CONFIG_MAP, DevelopmentConfig
from .errors import register_error_handlers
from .extensions import cors, db, jwt, kb_ext
from .routes import register_blueprints


def create_app(
    config_class=None,
    kb=None,
    isi_awal_kb: bool = True,
    init_db: bool = True,
    config_overrides=None,
) -> Flask:
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    if config_class is None:
        env_name = os.getenv("FLASK_ENV", "development").lower()
        config_class = CONFIG_MAP.get(env_name, DevelopmentConfig)
    elif isinstance(config_class, str):
        config_class = CONFIG_MAP.get(config_class.lower(), DevelopmentConfig)

    app.config.from_object(config_class)
    if config_overrides:
        app.config.update(config_overrides)

    cors.init_app(app)
    db.init_app(app)
    jwt.init_app(app)
    kb_ext.init_app(app, kb=kb, isi_awal=isi_awal_kb)

    from . import models  # noqa: F401  (daftarkan semua tabel SQLAlchemy)

    register_blueprints(app)
    register_error_handlers(app, jwt)

    if init_db:
        with app.app_context():
            db.create_all()

    return app
