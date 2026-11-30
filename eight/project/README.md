# API Catatan (Terstruktur)

## Instalasi
```bash
python -m venv venv
venv\Scripts\activate        # Linux/Mac: source venv/bin/activate
pip install -r requirements.txt
python run.py
```

## Endpoint
| Method | URL              | Keterangan            |
|--------|------------------|-----------------------|
| GET    | /                | Info API              |
| GET    | /notes           | Semua catatan         |
| GET    | /notes/<id>      | Detail catatan        |
| POST   | /notes           | Buat catatan (judul, isi wajib) |
| DELETE | /notes/<id>      | Hapus catatan         |
