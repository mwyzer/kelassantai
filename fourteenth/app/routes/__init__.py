"""Registrasi multi-blueprint ke aplikasi Flask."""
from .dokumen_routes import dokumen_bp
from .health_routes import health_bp
from .main_routes import main_bp
from .rag_routes import rag_bp


def register_blueprints(app):
    app.register_blueprint(main_bp)
    app.register_blueprint(health_bp)
    app.register_blueprint(dokumen_bp)
    app.register_blueprint(rag_bp)


__all__ = ["main_bp", "health_bp", "dokumen_bp", "rag_bp", "register_blueprints"]
