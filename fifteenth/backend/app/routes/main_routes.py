"""Blueprint beranda publik (GET /)."""
from flask import Blueprint, jsonify

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def beranda():
    return jsonify({
        "pesan": "Santai AI Assistant + ERP Kursus (Application Factory + 7 Blueprint)",
        "endpoints": [
            "GET    /api/health",
            "POST   /api/auth/register",
            "POST   /api/auth/login",
            "POST   /api/knowledge                      [JWT]",
            "GET    /api/knowledge/search?q=...         [JWT]",
            "POST   /api/conversations                  [JWT]",
            "GET    /api/conversations                  [JWT]",
            "GET    /api/conversations/<id>/messages    [JWT]",
            "POST   /api/conversations/<id>/chat        [JWT]",
            "DELETE /api/conversations/<id>             [JWT]",
            "GET    /api/usage                          [JWT]",
            "GET    /api/erp/overview                   [JWT]",
            "POST   /api/erp/batches                    [JWT]",
            "POST   /api/erp/peserta                    [JWT]",
            "POST   /api/erp/tagihan                    [JWT]",
            "PATCH  /api/erp/tagihan/<id>/bayar         [JWT]",
            "DELETE /api/erp/tagihan/<id>               [JWT]",
            "POST   /api/erp/contoh-data                [JWT]",
            "POST   /api/erp/analisis-ai                [JWT]",
        ],
    })
