"""Inisialisasi SQLAlchemy, JWTManager, KnowledgeBase, dan state rate limiter."""
from collections import defaultdict, deque

from flask import current_app
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_sqlalchemy import SQLAlchemy

cors = CORS()
db = SQLAlchemy()
jwt = JWTManager()


class KnowledgeBaseExtension:
    """Mengikat KnowledgeBase & pencatat rate-limit ke instance aplikasi Flask."""

    def init_app(self, app, kb=None, isi_awal=True):
        from .services.knowledge import DOKUMEN_AWAL, KnowledgeBase

        if kb is None:
            kb = KnowledgeBase(
                folder=app.config["FOLDER_CHROMA"],
                nama_koleksi=app.config["NAMA_KOLEKSI"],
            )
        if isi_awal and kb.jumlah() == 0:
            for judul, teks in DOKUMEN_AWAL.items():
                kb.tambah(judul, teks)

        app.extensions["kb"] = kb
        app.extensions["catatan_request"] = defaultdict(deque)
        return kb

    @property
    def kb(self):
        return current_app.extensions["kb"]


kb_ext = KnowledgeBaseExtension()
