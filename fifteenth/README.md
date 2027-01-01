# Pertemuan 15: Fullstack Santai AI Assistant (Backend Flask + Frontend Next.js)

Folder `fifteenth/` adalah proyek penutup **Modul 2** yang sudah disusun rapi menjadi struktur **monorepo fullstack** sejajar antara `backend/` (Python Flask) dan `frontend/` (Next.js + TypeScript), mengikuti pola proyek produksi di pertemuan lanjutan kursus **Python Fullstack AI Engineer (Kelas Santai)**.

## Peta Struktur Proyek

```text
fifteenth/
├── backend/                        # REST API Server (Python + Flask, Port 5000)
│   ├── app/                        # Application Factory + 6 Blueprint + Models + Services
│   ├── chroma_db/                  # Vector database ChromaDB
│   ├── instance/                   # Database SQLite (users, conversations, messages)
│   ├── run.py                      # Titik masuk menjalankan backend & --uji
│   ├── requirements.txt            # Dependensi Python
│   ├── .env.example                # Template konfigurasi backend
│   └── README.md                   # Dokumentasi khusus backend
│
├── frontend/                       # Web Client (Next.js 15 + TypeScript, Port 3000)
│   ├── src/
│   │   ├── app/                    # App Router, layout, & sistem desain CSS
│   │   ├── components/             # AuthDesk, StudyWorkspace, & ThemeToggle
│   │   └── lib/api.ts              # Klien HTTP typed ke seluruh endpoint Flask
│   ├── DESIGN.md                   # Dokumen arah desain Ruang Belajar Hangat
│   ├── next.config.ts              # Proxy /backend-api/* -> http://127.0.0.1:5000/api/*
│   ├── package.json                # Dependensi Node.js
│   ├── .env.example                # Template konfigurasi frontend
│   └── README.md                   # Dokumentasi khusus frontend
│
├── praktik_pertemuan_15.py         # File asli satu halaman dari materi kelas (referensi)
└── README.md                       # Panduan utama fullstack ini
```

## Alur Komunikasi Frontend & Backend

```text
Browser (:3000)
  └── Next.js App (frontend/)
        └── Rewrite Proxy (/backend-api/*) + Header Authorization: Bearer <JWT>
              └── Flask App Factory (backend/ :5000)
                    ├── SQLite (users, conversations, messages, kuota token)
                    ├── ChromaDB (potongan dokumen RAG)
                    └── DeepSeek API / Mode Demo
```

## Cara Menjalankan Fullstack (2 Terminal)

### Terminal 1: Nyalakan Backend Flask (`:5000`)

```powershell
# 1. Aktifkan virtual environment Python
C:\mysites\kelassantai\venv\Scripts\Activate.ps1

# 2. Masuk ke folder backend
cd C:\mysites\kelassantai\fifteenth\backend

# 3. Salin .env.example ke .env bila belum ada, lalu jalankan uji & server
python run.py --uji
python run.py
```

### Terminal 2: Nyalakan Frontend Next.js (`:3000`)

```powershell
cd C:\mysites\kelassantai\fifteenth\frontend
npm install
npm run dev
```

Buka **http://localhost:3000** di browser:
1. Daftar akun baru di tab **Daftar Peserta Baru** (otomatis masuk setelah berhasil).
2. Mulai topik percakapan atau klik contoh pertanyaan untuk menguji jawaban **Santi** berbasis RAG.
3. Tambah materi baru atau uji pencarian potongan dokumen (0 token) di panel **Pustaka Dokumen (RAG)** serta pantau meteran **Kuota Token Hari Ini**.

## Ringkasan Endpoint Backend (`http://127.0.0.1:5000`)

| Method | Endpoint | Auth | Dipakai Oleh Komponen Frontend |
|---|---|---|---|
| `GET` | `/` | Publik | Info beranda API |
| `GET` | `/api/health` | Publik | Kartu status server di `AuthDesk` & footer `StudyWorkspace` |
| `POST` | `/api/auth/register` | Publik | Tab **Daftar Peserta Baru** di `AuthDesk` |
| `POST` | `/api/auth/login` | Publik | Tab **Masuk Akun** di `AuthDesk` |
| `POST` | `/api/knowledge` | `[JWT]` | Modal **Tambah Dokumen ke Pustaka RAG** |
| `GET` | `/api/knowledge/search?q=...` | `[JWT]` | Form **Uji Retrieval Dokumen** |
| `POST` | `/api/conversations` | `[JWT]` | Tombol **Mulai Topik Baru** |
| `GET` | `/api/conversations` | `[JWT]` | Panel kiri **Catatan Topik** |
| `GET` | `/api/conversations/<id>/messages` | `[JWT]` | Lembar riwayat diskusi utama |
| `POST` | `/api/conversations/<id>/chat` | `[JWT]` | Form **Tulis Pertanyaan** |
| `DELETE` | `/api/conversations/<id>` | `[JWT]` | Modal konfirmasi **Hapus Topik Percakapan** |
| `GET` | `/api/usage` | `[JWT]` | Meteran **Kuota Token Hari Ini** |
