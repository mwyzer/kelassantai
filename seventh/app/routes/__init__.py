from .auth_routes import auth_bp
from .book_routes import book_bp
from .main_routes import main_bp
from .user_routes import user_bp


def register_blueprints(app):
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(book_bp)
