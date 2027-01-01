# Frontend Santai AI Assistant (Next.js + TypeScript)

Folder `frontend/` berisi antarmuka web berbasis **Next.js 15 (App Router) + TypeScript** untuk proyek **Santai AI Assistant**, dirancang dengan tema **Ruang Belajar Hangat** (kertas buku catatan krem hangat dan aksen hijau pinus, lengkap dengan toggle mode terang/gelap).

## Struktur `frontend/`

```text
frontend/
├── DESIGN.md                       # Arah desain, skala dial, & alasan keputusan visual
├── next.config.ts                  # Rewrite proxy /backend-api/* -> Flask :5000/api/*
├── package.json
├── tsconfig.json
├── .env.example                    # Variabel FLASK_BACKEND_URL
└── src/
    ├── lib/
    │   └── api.ts                  # Klien API typed untuk seluruh endpoint Flask
    ├── components/
    │   ├── AuthDesk.tsx            # Halaman masuk/daftar + status server live
    │   ├── StudyWorkspace.tsx      # Ruang diskusi RAG, topik, modal dokumen, & kuota
    │   └── ThemeToggle.tsx         # Toggle mode terang/gelap sinkron sistem
    └── app/
        ├── globals.css             # Token warna, aksesibilitas, & 3 breakpoint responsif
        ├── layout.tsx              # Root HTML lang="id" & pencegah FOUC tema
        └── page.tsx                # Pengatur sesi autentikasi peserta
```

## Cara Menjalankan Frontend

Pastikan server Flask di `../backend` sudah berjalan di port `5000`, lalu di terminal terpisah jalankan:

```powershell
cd C:\mysites\kelassantai\fifteenth\frontend
npm install
npm run dev
```

Buka **http://localhost:3000** di browser.
