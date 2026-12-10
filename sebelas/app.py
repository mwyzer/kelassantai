# ============================================================
#  app.py — TITIK MASUK aplikasi (App Factory)
#  Jalankan:  python app.py
#  Uji     :  POST http://127.0.0.1:5000/chat  body {"pesan":"Halo!"}
#
#  Struktur:
#    config.py        → pengaturan & API key (.env)
#    services/llm.py  → logika memanggil LLM
#    routes/chat.py   → endpoint HTTP (Blueprint)
#    app.py           → merakit semuanya
#    cli.py           → uji cepat di terminal tanpa Flask
# ============================================================
from flask import Flask
from flask_cors import CORS

from routes.chat import chat_bp


def create_app():
    app = Flask(__name__)
    CORS(app)
    app.register_blueprint(chat_bp)
    return app


if __name__ == "__main__":
    create_app().run(debug=True)
