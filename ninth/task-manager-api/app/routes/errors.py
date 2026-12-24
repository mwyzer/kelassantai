
from flask import jsonify

def register_error_handlers(app):

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({
            "error": "Resource tidak ditemukan"
        }), 404

    @app.errorhandler(405)
    def method_not_allowed(error):
        return jsonify({
            "error": "HTTP method tidak diizinkan"
        }), 405

    @app.errorhandler(500)
    def server_error(error):
        return jsonify({
            "error": "Terjadi kesalahan pada server"
        }), 500