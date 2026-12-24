"""Blueprint halaman beranda publik (GET /)."""
from flask import Blueprint, jsonify

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def beranda():
    return jsonify({
        "pesan": "API RAG Pertemuan 14 (Application Factory + Multi-Blueprint) — Kelas Santai",
        "endpoints": [
            "GET    /api/health",
            "GET    /api/dokumen",
            "POST   /api/dokumen",
            "POST   /api/dokumen/unggah",
            "DELETE /api/dokumen/<nama>",
            "POST   /api/indeks-ulang",
            "GET    /api/cari?q=...&k=3",
            "POST   /api/tanya",
        ],
    })
