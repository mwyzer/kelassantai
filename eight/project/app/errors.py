from flask import jsonify


def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Endpoint atau data tidak ditemukan"}), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        return jsonify({"error": "Method tidak diizinkan untuk endpoint ini"}), 405

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"error": "Terjadi kesalahan di server"}), 500
