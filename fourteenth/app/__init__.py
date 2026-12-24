"""Application Factory untuk proyek RAG Pertemuan 14 (Multi-Blueprint)."""
import os

from flask import Flask

from .config import CONFIG_MAP, DevelopmentConfig
from .errors import register_error_handlers
from .extensions import rag_ext
from .routes import register_blueprints


def create_app(
    config_class=None,
    kb=None,
    pilihan_mesin="otomatis",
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

    rag_ext.init_app(app, kb=kb, pilihan_mesin=pilihan_mesin)
    register_blueprints(app)
    register_error_handlers(app)
    return app
