"""Rate limiting per menit dan perhitungan pemakaian kuota token harian."""
import time
from functools import wraps

from flask import current_app, jsonify
from flask_jwt_extended import get_jwt_identity

from ..extensions import db
from ..models import Conversation, Message, sekarang


def batasi_request(fungsi):
    """Decorator: maksimal BATAS_REQUEST_PER_MENIT request per user dalam 60 detik."""

    @wraps(fungsi)
    def pembungkus(*args, **kwargs):
        user_id = get_jwt_identity()
        batas = current_app.config["BATAS_REQUEST_PER_MENIT"]
        catatan = current_app.extensions["catatan_request"]
        kini = time.time()
        riwayat = catatan[user_id]
        while riwayat and kini - riwayat[0] > 60:
            riwayat.popleft()
        if len(riwayat) >= batas:
            tunggu = int(60 - (kini - riwayat[0])) + 1
            respons = jsonify({
                "error": "Terlalu banyak request. Coba lagi sebentar.",
                "coba_lagi_dalam_detik": tunggu,
            })
            respons.headers["Retry-After"] = str(tunggu)
            return respons, 429
        riwayat.append(kini)
        return fungsi(*args, **kwargs)

    return pembungkus


def token_terpakai_hari_ini(user_id: int) -> int:
    """Menjumlahkan token seluruh pesan milik user sejak pukul 00:00 UTC hari ini."""
    awal_hari = sekarang().replace(hour=0, minute=0, second=0, microsecond=0)
    total = (
        db.session.query(db.func.coalesce(db.func.sum(Message.total_token), 0))
        .join(Conversation)
        .filter(Conversation.user_id == user_id, Message.dibuat_pada >= awal_hari)
        .scalar()
    )
    return int(total)
