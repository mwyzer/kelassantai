from flask import Blueprint, jsonify, request

from ..extensions import db
from ..models import Note
from ..validators import validasi_note

notes_bp = Blueprint("notes", __name__, url_prefix="/notes")


@notes_bp.route("", methods=["GET"])
def get_notes():
    return jsonify([n.to_dict() for n in Note.query.all()]), 200


@notes_bp.route("/<int:note_id>", methods=["GET"])
def get_note(note_id):
    note = db.session.get(Note, note_id)
    if note is None:
        return jsonify({"error": "Catatan tidak ditemukan"}), 404
    return jsonify(note.to_dict()), 200


@notes_bp.route("", methods=["POST"])
def create_note():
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
    note = db.session.get(Note, note_id)
    if note is None:
        return jsonify({"error": "Catatan tidak ditemukan"}), 404
    db.session.delete(note)
    db.session.commit()
    return jsonify({"pesan": f"Catatan {note_id} dihapus"}), 200
