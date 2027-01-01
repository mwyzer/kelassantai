# Backend Santai AI Assistant (Flask + JWT + SQLAlchemy + RAG)

Folder `backend/` berisi layanan REST API untuk **Santai AI Assistant** (Pertemuan 15) menggunakan arsitektur **Application Factory (`create_app`) + 6 Blueprint**.

## Struktur `backend/`

```text
backend/
├── run.py                          # Entry point server Flask (:5000) & --uji
├── requirements.txt                # Daftar paket Python backend
├── .env.example                    # Contoh konfigurasi environment variable
├── chroma_db/                      # Penyimpanan vector ChromaDB (otomatis dibuat)
├── instance/                       # Penyimpanan SQLite santai_ai.db (otomatis dibuat)
└── app/
    ├── __init__.py                 # create_app() (Application Factory + CORS)
    ├── config.py                   # DevelopmentConfig, ProductionConfig, TestingConfig
    ├── extensions.py               # cors, db, jwt, & kb_ext
    ├── errors.py                   # Error handler JSON terpusat (404, 405, 500, & JWT 401)
    ├── models/
    │   ├── user.py                 # Model User (tabel users)
    │   └── conversation.py         # Model Conversation & Message
    ├── services/
    │   ├── knowledge.py            # Chunking, ChromaDB / kata kunci, & dokumen awal
    │   ├── limiter.py              # Decorator @batasi_request & hitung kuota token harian
    │   └── llm.py                  # Penyusun prompt RAG + history & pemanggil DeepSeek
    └── routes/
        ├── __init__.py             # register_blueprints(app)
        ├── main_routes.py          # main_bp         -> GET /
        ├── health_routes.py        # health_bp       -> GET /api/health
        ├── auth_routes.py          # auth_bp         -> /api/auth/register & /login
        ├── knowledge_routes.py     # knowledge_bp    -> /api/knowledge & /search
        ├── conversation_routes.py  # conversation_bp -> CRUD /api/conversations & /chat
        └── usage_routes.py         # usage_bp        -> GET /api/usage
```

## Cara Menjalankan Backend

```powershell
C:\mysites\kelassantai\venv\Scripts\Activate.ps1
cd C:\mysites\kelassantai\fifteenth\backend

# Uji otomatis seluruh fitur & 6 Blueprint
python run.py --uji

# Jalankan server API di http://127.0.0.1:5000
python run.py
```
