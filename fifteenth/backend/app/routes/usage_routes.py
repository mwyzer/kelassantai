"""Blueprint pemantauan kuota token harian user (/api/usage)."""
from flask import Blueprint, current_app, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from ..services.limiter import token_terpakai_hari_ini

usage_bp = Blueprint("usage", __name__, url_prefix="/api")


@usage_bp.get("/usage")
@jwt_required()
def usage():
    batas_harian = current_app.config["BATAS_TOKEN_HARIAN"]
    terpakai = token_terpakai_hari_ini(int(get_jwt_identity()))
    return jsonify({
        "token_hari_ini": terpakai,
        "batas_harian": batas_harian,
        "sisa": max(batas_harian - terpakai, 0),
    })
