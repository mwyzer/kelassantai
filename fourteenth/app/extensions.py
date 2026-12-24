"""Extension KnowledgeBase RAG (dibuat kosong dulu, di-bind di dalam create_app)."""
from flask import current_app

from .services.rag import siapkan_kb


class RAGExtension:
    """Mengikat instance KnowledgeBase ke aplikasi Flask tanpa variabel global."""

    def init_app(self, app, kb=None, pilihan_mesin="otomatis"):
        if kb is None:
            kb = siapkan_kb(
                pilihan_mesin,
                folder_dokumen=app.config["FOLDER_DOKUMEN"],
                folder_chroma=app.config["FOLDER_CHROMA"],
            )
        app.extensions["kb"] = kb
        return kb

    @property
    def kb(self):
        return current_app.extensions["kb"]


rag_ext = RAGExtension()
