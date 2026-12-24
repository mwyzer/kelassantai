"""Error handler terpusat agar seluruh respons error berformat JSON konsisten."""
from flask import jsonify


def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Endpoint atau resource tidak ditemukan"}), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        return jsonify({"error": "Method HTTP tidak diizinkan untuk endpoint ini"}), 405

    @app.errorhandler(413)
    def payload_too_large(e):
        return jsonify({"error": "Ukuran file terlalu besar (maksimal 5 MB)"}), 413

    @app.errorhandler(500)
    def internal_error(e):
        return jsonify({"error": "Terjadi kesalahan internal di server"}), 500
