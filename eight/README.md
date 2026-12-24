# Pertemuan 8: Best Practice dan Dokumentasi API dengan Flask

Materi ini adalah bagian dari kursus **Python Fullstack AI Engineer (Kelas Santai)**. Di pertemuan ke-8, kita merapikan kode Flask yang tadinya menumpuk di satu file menjadi arsitektur yang siap dikembangkan untuk proyek nyata, sekaligus mengenalkan dokumentasi API otomatis dengan Swagger.

## Tujuan Pembelajaran

Setelah menyelesaikan materi ini, peserta mampu:
1. Menerapkan pola **Application Factory** (`create_app()`) agar aplikasi mudah dikonfigurasi dan diuji.
2. Memisahkan konfigurasi per lingkungan (`DevelopmentConfig` dan `ProductionConfig`).
3. Mengelompokkan endpoint menggunakan **Blueprint** (`url_prefix="/notes"`).
4. Menulis fungsi validasi input yang konsisten sebelum menyentuh database.
5. Menangani error HTTP (`404`, `405`, `500`) secara terpusat dengan format JSON yang seragam.
6. Membaca dan mencoba dokumentasi interaktif menggunakan Swagger UI (`flasgger`).

## Isi Folder `eight`

Folder ini menyediakan dua versi aplikasi catatan (`Note`) dengan fungsi yang sama supaya mudah dibandingkan saat belajar:

```text
eight/
├── praktik_pertemuan_08.py   # Versi satu file (untuk memahami alur dari atas ke bawah)
├── README.md                 # Panduan belajar ini
└── project/                  # Versi terstruktur (sudah dipecah per modul + Swagger)
    ├── run.py                # Titik masuk menjalankan server
    ├── requirements.txt      # Daftar paket Python
    └── app/
        ├── __init__.py       # create_app() (Application Factory)
        ├── config.py         # Kelas konfigurasi Development & Production
        ├── extensions.py     # Inisialisasi objek SQLAlchemy
        ├── models.py         # Model database Note
        ├── validators.py     # Validasi body JSON
        ├── errors.py         # Error handler global (404, 405, 500)
        └── routes/
            └── notes.py      # Blueprint CRUD catatan (/notes)
```

## Cara Menjalankan

Buka terminal di dalam folder `eight`, lalu aktifkan virtual environment.

### Opsi A: Menjalankan versi satu file (`praktik_pertemuan_08.py`)

Cocok dipakai saat pertama kali mengikuti penjelasan di kelas:

```powershell
# 1. Buat & aktifkan virtual environment (jika belum ada)
python -m venv .venv
.\.venv\Scripts\activate

# 2. Pasang paket yang dibutuhkan
pip install flask flask-sqlalchemy

# 3. Jalankan server
python praktik_pertemuan_08.py
```

### Opsi B: Menjalankan versi proyek terstruktur (`project/`)

Cocok dipakai untuk melihat hasil pemecahan modul beserta dokumentasi Swagger:

```powershell
cd project
pip install -r requirements.txt
python run.py
```

Server berjalan di `http://127.0.0.1:5000`. Jika menjalankan versi `project/`, buka `http://127.0.0.1:5000/apidocs` di browser untuk mencoba endpoint lewat Swagger UI.

## Daftar Endpoint dan Contoh JSON

Base URL: `http://127.0.0.1:5000`

| Method | Endpoint | Fungsi | Status Sukses |
|---|---|---|---|
| `GET` | `/` | Cek status beranda API | `200 OK` |
| `GET` | `/notes` | Mengambil seluruh daftar catatan | `200 OK` |
| `GET` | `/notes/<id>` | Mengambil satu catatan berdasarkan `id` | `200 OK` |
| `POST` | `/notes` | Menambah catatan baru | `201 Created` |
| `DELETE` | `/notes/<id>` | Menghapus catatan berdasarkan `id` | `200 OK` |

### 1. Info API (`GET /`)

Response (`200 OK`):
```json
{
  "pesan": "API Catatan (Terstruktur) — Kelas Santai",
  "dokumentasi": "lihat /docs (Swagger) di project nyata"
}
```

### 2. Buat Catatan Baru (`POST /notes`)

Request body (`Content-Type: application/json`):
```json
{
  "judul": "Belajar Flask",
  "isi": "Memisahkan kode dengan App Factory dan Blueprint"
}
```

Response sukses (`201 Created`):
```json
{
  "id": 1,
  "judul": "Belajar Flask",
  "isi": "Memisahkan kode dengan App Factory dan Blueprint"
}
```

Response gagal validasi (`400 Bad Request`):
```json
{
  "error": "judul wajib diisi"
}
```
*(Pesan validasi bisa berupa `"body JSON kosong"`, `"judul wajib diisi"`, atau `"isi wajib diisi"`).*

### 3. Ambil Semua Catatan (`GET /notes`)

Response (`200 OK`):
```json
[
  {
    "id": 1,
    "judul": "Belajar Flask",
    "isi": "Memisahkan kode dengan App Factory dan Blueprint"
  }
]
```

### 4. Ambil Satu Catatan (`GET /notes/<id>`)

Contoh: `GET /notes/1`

Response sukses (`200 OK`):
```json
{
  "id": 1,
  "judul": "Belajar Flask",
  "isi": "Memisahkan kode dengan App Factory dan Blueprint"
}
```

Response jika `id` tidak ditemukan (`404 Not Found`):
```json
{
  "error": "Catatan tidak ditemukan"
}
```

### 5. Hapus Catatan (`DELETE /notes/<id>`)

Contoh: `DELETE /notes/1`

Response sukses (`200 OK`):
```json
{
  "pesan": "Catatan 1 dihapus"
}
```

Response jika `id` tidak ditemukan (`404 Not Found`):
```json
{
  "error": "Catatan tidak ditemukan"
}
```

## Contoh Pengujian Cepat dengan `curl`

Di PowerShell, gunakan `curl.exe` (atau uji melalui Postman / Thunder Client):

```powershell
# Tambah catatan
curl.exe -X POST http://127.0.0.1:5000/notes -H "Content-Type: application/json" -d "{\"judul\": \"Catatan Pertama\", \"isi\": \"Belajar Blueprint\"}"

# Lihat semua catatan
curl.exe http://127.0.0.1:5000/notes

# Lihat catatan ID 1
curl.exe http://127.0.0.1:5000/notes/1

# Hapus catatan ID 1
curl.exe -X DELETE http://127.0.0.1:5000/notes/1
```

## Latihan Mandiri

Susun ulang proyek API Buku + Autentikasi JWT dari Pertemuan 7 menjadi proyek terstruktur seperti di folder `project/`:
1. Gunakan `create_app()` (Application Factory) dan kelas `Config` (`DevelopmentConfig` / `ProductionConfig`).
2. Pisahkan Blueprint untuk autentikasi (`auth`) dan CRUD buku (`buku`).
3. Pasang error handler terpusat untuk `404`, `405`, dan `500` dengan format JSON yang konsisten.
4. Validasi setiap input buku (misalnya `judul` dan `penulis` wajib diisi, kembalikan `400` jika kosong).
5. Tambahkan endpoint `PUT /notes/<id>` pada proyek catatan ini sebagai latihan tambahan untuk memperbarui isi catatan.
6. *(Bonus)* Pasang `flasgger` dan lengkapi dokumentasi Swagger pada setiap endpoint.
