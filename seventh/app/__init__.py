from flask import Flask

from .config import Config
from .extensions import cors, db, jwt


def create_app(config_class=Config, init_db: bool = True) -> Flask:
    app = Flask(__name__)
    app.json.sort_keys = False  # urutan key JSON sesuai urutan dictionary
    app.config.from_object(config_class)

    cors.init_app(app)  # izinkan frontend (domain lain) mengakses API ini
    db.init_app(app)
    jwt.init_app(app)

    from . import models  # noqa: F401  (daftarkan tabel ke metadata)
    from .routes import register_blueprints

    register_blueprints(app)

    if init_db:
        with app.app_context():
            db.create_all()

    return app
