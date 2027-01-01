"""Registrasi 7 Blueprint ke aplikasi Flask Pertemuan 15 (RAG + ERP + LLM)."""
from .auth_routes import auth_bp
from .conversation_routes import conversation_bp
from .erp_routes import erp_bp
from .health_routes import health_bp
from .knowledge_routes import knowledge_bp
from .main_routes import main_bp
from .usage_routes import usage_bp


def register_blueprints(app):
    app.register_blueprint(main_bp)
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(knowledge_bp)
    app.register_blueprint(conversation_bp)
    app.register_blueprint(usage_bp)
    app.register_blueprint(erp_bp)


__all__ = [
    "main_bp",
    "health_bp",
    "auth_bp",
    "knowledge_bp",
    "conversation_bp",
    "usage_bp",
    "erp_bp",
    "register_blueprints",
]
