# Pertemuan 14: RAG Dasar (Application Factory + Multi-Blueprint)

Folder `fourteenth/` ini sudah disusun mengikuti arsitektur **Application Factory (`create_app`) + Multi-Blueprint**, memisahkan konfigurasi, extension, error handler, layanan RAG, dan kelompok route API. File asli satu halaman tetap disimpan di `praktik_pertemuan_14.py` sebagai referensi belajar.

## Struktur Folder

```text
fourteenth/
├── run.py                      # Entry point server Flask & CLI (--cari, --tanya, --obrol, --uji)
├── requirements.txt            # Daftar paket Python
├── .env.example                # Contoh file environment variable
├── md_ke_pdf.py                # Utilitas pengubah dokumen .md ke .pdf
├── praktik_pertemuan_14.py     # File asli satu halaman (referensi)
├── dokumen/                    # Knowledge base (.md / .txt / .pdf)
└── app/
    ├── __init__.py             # create_app() (Application Factory)
    ├── config.py               # Config, DevelopmentConfig, ProductionConfig, TestingConfig
    ├── extensions.py           # RAGExtension (rag_ext.init_app)
    ├── errors.py               # Error handler JSON terpusat (404, 405, 413, 500)
    ├── services/
    │   ├── dokumen.py          # Baca file, chunking, & dokumen contoh
    │   ├── mesin.py            # MesinSederhana (TF-IDF) & MesinChroma (ChromaDB)
    │   └── rag.py              # KnowledgeBase, prompt RAG, mode demo, & panggil DeepSeek
    └── routes/
        ├── __init__.py         # register_blueprints(app)
        ├── main_routes.py      # main_bp    -> GET /
        ├── health_routes.py    # health_bp  -> GET /api/health
        ├── dokumen_routes.py   # dokumen_bp -> CRUD /api/dokumen & /api/indeks-ulang
        └── rag_routes.py       # rag_bp     -> GET /api/cari & POST /api/tanya
```

## Pembagian Multi-Blueprint

| Blueprint | File | Prefix | Endpoint |
|---|---|---|---|
| `main_bp` | `app/routes/main_routes.py` | `/` | `GET /` |
| `health_bp` | `app/routes/health_routes.py` | `/api` | `GET /api/health` |
| `dokumen_bp` | `app/routes/dokumen_routes.py` | `/api` | `GET /api/dokumen`, `POST /api/dokumen`, `POST /api/dokumen/unggah`, `DELETE /api/dokumen/<nama>`, `POST /api/indeks-ulang` |
| `rag_bp` | `app/routes/rag_routes.py` | `/api` | `GET /api/cari`, `POST /api/tanya` |

## Cara Menjalankan

```powershell
cd C:\mysites\kelassantai\fourteenth

# Jalankan server Flask (http://127.0.0.1:5000)
python run.py

# Jalankan pengujian otomatis seluruh layanan & 4 Blueprint
python run.py --uji

# Perintah CLI lainnya
python run.py --cari "berapa biaya kursus?"
python run.py --tanya "kapan tugas dikumpulkan?"
python run.py --obrol
```
