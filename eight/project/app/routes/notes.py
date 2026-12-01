from flask import Blueprint, jsonify, request

from ..extensions import db
from ..models import Note
from ..validators import validasi_note

notes_bp = Blueprint("notes", __name__, url_prefix="/notes")


@notes_bp.route("", methods=["GET"])
def get_notes():
    """
    Ambil semua catatan
    ---
    tags: [Notes]
    responses:
      200:
        description: Daftar semua catatan
    """
    return jsonify([n.to_dict() for n in Note.query.all()]), 200


@notes_bp.route("/<int:note_id>", methods=["GET"])
def get_note(note_id):
    """
    Ambil satu catatan berdasarkan ID
    ---
    tags: [Notes]
    parameters:
      - name: note_id
        in: path
        type: integer
        required: true
    responses:
      200:
        description: Data catatan
      404:
        description: Catatan tidak ditemukan
    """
    note = db.session.get(Note, note_id)
    if note is None:
        return jsonify({"error": "Catatan tidak ditemukan"}), 404
    return jsonify(note.to_dict()), 200


@notes_bp.route("", methods=["POST"])
def create_note():
    """
    Tambah catatan baru
    ---
    tags: [Notes]
    consumes: [application/json]
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required: [judul, isi]
          properties:
            judul:
              type: string
              example: Belajar Flask
            isi:
              type: string
              example: Hari ini belajar Blueprint dan Swagger
    responses:
      201:
        description: Catatan berhasil dibuat
      400:
        description: Input tidak valid
    """
    data = request.get_json(silent=True)
    valid, pesan = validasi_note(data)
    if not valid:
        return jsonify({"error": pesan}), 400
    note = Note(judul=data["judul"], isi=data["isi"])
    db.session.add(note)
    db.session.commit()
    return jsonify(note.to_dict()), 201


@notes_bp.route("/<int:note_id>", methods=["DELETE"])
def delete_note(note_id):
    """
    Hapus catatan berdasarkan ID
    ---
    tags: [Notes]
    parameters:
      - name: note_id
        in: path
        type: integer
        required: true
    responses:
      200:
        description: Catatan berhasil dihapus
      404:
        description: Catatan tidak ditemukan
    """
    note = db.session.get(Note, note_id)
    if note is None:
        return jsonify({"error": "Catatan tidak ditemukan"}), 404
    db.session.delete(note)
    db.session.commit()
    return jsonify({"pesan": f"Catatan {note_id} dihapus"}), 200
