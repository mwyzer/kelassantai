import os

from flask import Flask

from app.config import DevelopmentConfig, ProductionConfig
from app.extensions import db, jwt


def create_app():
    app = Flask(__name__)

    if os.getenv("FLASK_ENV") == "production":
        app.config.from_object(ProductionConfig)
    else:
        app.config.from_object(DevelopmentConfig)

    db.init_app(app)
    jwt.init_app(app)

    from app.routes.auth import auth_bp
    from app.routes.task import task_bp
    from app.routes.errors import register_error_handlers

    app.register_blueprint(auth_bp)
    app.register_blueprint(task_bp)
    register_error_handlers(app)

    @app.route("/")
    def home():
        return {"message": "Task Manager API berjalan"}, 200

    from app.models import user, task  # noqa: F401

    with app.app_context():
        db.create_all()

    return app
