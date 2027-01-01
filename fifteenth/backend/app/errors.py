"""Error handler global & JWT error loader berformat JSON konsisten."""
from flask import jsonify

from .extensions import db


def register_error_handlers(app, jwt_manager):
    @app.errorhandler(404)
    def tidak_ditemukan(_):
        return jsonify({"error": "Endpoint tidak ditemukan."}), 404

    @app.errorhandler(405)
    def metode_salah(_):
        return jsonify({"error": "HTTP method tidak diizinkan untuk endpoint ini."}), 405

    @app.errorhandler(500)
    def error_server(_):
        db.session.rollback()
        return jsonify({"error": "Terjadi kesalahan di server."}), 500

    @jwt_manager.unauthorized_loader
    def tanpa_token(_):
        return jsonify({"error": "Token tidak ada. Silakan login terlebih dahulu."}), 401

    @jwt_manager.invalid_token_loader
    def token_rusak(_):
        return jsonify({"error": "Token tidak valid."}), 401

    @jwt_manager.expired_token_loader
    def token_kedaluwarsa(_header, _payload):
        return jsonify({"error": "Token kedaluwarsa. Silakan login ulang."}), 401
