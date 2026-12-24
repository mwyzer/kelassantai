
from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    jwt_required,
    get_jwt_identity
)

from app.extensions import db
from app.models.task import Task

task_bp = Blueprint(
    "task",
    __name__,
    url_prefix="/tasks"
)

@task_bp.route("", methods=["GET"])
@jwt_required()
def get_tasks():
    user_id = int(get_jwt_identity())

    tasks = Task.query.filter_by(
        user_id=user_id
    ).all()

    return jsonify([
        task.to_dict() for task in tasks
    ]), 200

@task_bp.route("", methods=["POST"])
@jwt_required()
def create_task():
    user_id = int(get_jwt_identity())

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}

    judul = data.get("judul")

    if not isinstance(judul, str) or not judul.strip():
        return jsonify({
            "error": "Judul wajib diisi"
        }), 400

    task = Task(
        judul=judul.strip(),
        user_id=user_id
    )

    db.session.add(task)
    db.session.commit()

    return jsonify(task.to_dict()), 201

@task_bp.route("/<int:task_id>", methods=["PUT"])
@jwt_required()
def update_task(task_id):
    user_id = int(get_jwt_identity())

    task = Task.query.filter_by(
        id=task_id,
        user_id=user_id
    ).first()

    if task is None:
        return jsonify({
            "error": "Tugas tidak ditemukan"
        }), 404

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}

    if "judul" in data:
        judul = data["judul"]

        if not isinstance(judul, str) or not judul.strip():
            return jsonify({
                "error": "Judul tidak valid"
            }), 400

        task.judul = judul.strip()

    if "selesai" in data:
        if not isinstance(data["selesai"], bool):
            return jsonify({
                "error": "Status selesai harus boolean"
            }), 400

        task.selesai = data["selesai"]

    db.session.commit()

    return jsonify(task.to_dict()), 200

@task_bp.route("/<int:task_id>", methods=["DELETE"])
@jwt_required()
def delete_task(task_id):
    user_id = int(get_jwt_identity())

    task = Task.query.filter_by(
        id=task_id,
        user_id=user_id
    ).first()

    if task is None:
        return jsonify({
            "error": "Tugas tidak ditemukan"
        }), 404

    db.session.delete(task)
    db.session.commit()

    return jsonify({
        "pesan": "Tugas berhasil dihapus"
    }), 200