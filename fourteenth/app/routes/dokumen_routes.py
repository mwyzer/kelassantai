"""Blueprint manajemen dokumen knowledge base (/api/dokumen & /api/indeks-ulang)."""
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request
from werkzeug.utils import secure_filename

from ..config import EKSTENSI_SAH
from ..extensions import rag_ext
from ..services.dokumen import baca_file

dokumen_bp = Blueprint("dokumen", __name__, url_prefix="/api")


@dokumen_bp.get("/dokumen")
def daftar():
    kb = rag_ext.kb
    return jsonify({
        "dokumen": [{"nama": n, "chunk": c} for n, c in sorted(kb.mesin.daftar().items())]
    })


@dokumen_bp.post("/dokumen")
def tambah():
    kb = rag_ext.kb
    folder_dokumen = Path(current_app.config["FOLDER_DOKUMEN"])
    data = request.get_json(silent=True) or {}
    judul = str(data.get("judul", "")).strip()
    teks = str(data.get("teks", "")).strip()
    if not judul or len(teks) < 20:
        return jsonify({"error": "judul wajib diisi dan teks minimal 20 karakter"}), 400

    nama = secure_filename(judul) or "dokumen"
    nama = nama if nama.endswith((".md", ".txt")) else nama + ".md"
    folder_dokumen.mkdir(parents=True, exist_ok=True)
    (folder_dokumen / nama).write_text(teks, encoding="utf-8")
    return jsonify({"dokumen": nama, "chunk": kb.tambah(nama, teks)}), 201


@dokumen_bp.post("/dokumen/unggah")
def unggah():
    kb = rag_ext.kb
    folder_dokumen = Path(current_app.config["FOLDER_DOKUMEN"])
    f = request.files.get("file")
    if f is None or not f.filename:
        return jsonify({"error": "kirim file lewat form-data dengan nama field 'file'"}), 400

    nama = secure_filename(f.filename)
    if Path(nama).suffix.lower() not in EKSTENSI_SAH:
        return jsonify({"error": f"hanya {', '.join(sorted(EKSTENSI_SAH))}"}), 400

    folder_dokumen.mkdir(parents=True, exist_ok=True)
    tujuan = folder_dokumen / nama
    f.save(tujuan)
    try:
        teks = baca_file(tujuan)
    except ValueError as e:
        tujuan.unlink(missing_ok=True)
        return jsonify({"error": str(e)}), 400
    return jsonify({"dokumen": nama, "chunk": kb.tambah(nama, teks)}), 201


@dokumen_bp.delete("/dokumen/<nama>")
def hapus(nama):
    kb = rag_ext.kb
    folder_dokumen = Path(current_app.config["FOLDER_DOKUMEN"])
    terhapus = kb.mesin.hapus(nama)
    file = folder_dokumen / secure_filename(nama)
    if file.is_file():
        file.unlink()
    if not terhapus:
        return jsonify({"error": f"dokumen {nama} tidak ada"}), 404
    return jsonify({"dokumen": nama, "chunk_terhapus": terhapus})


@dokumen_bp.post("/indeks-ulang")
def indeks_ulang():
    kb = rag_ext.kb
    folder_dokumen = Path(current_app.config["FOLDER_DOKUMEN"])
    return jsonify({"dokumen": kb.indeks_folder(folder_dokumen)})
