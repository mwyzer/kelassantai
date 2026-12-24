"""Pembacaan dokumen (.txt/.md/.pdf), chunking, dan dokumen contoh."""
import re
from pathlib import Path

from ..config import EKSTENSI_SAH, FOLDER_DOKUMEN, OVERLAP_CHUNK, UKURAN_CHUNK

CONTOH = {
    "faq_kelas_santai.md": """# FAQ Kelas Santai

Kelas Santai adalah lembaga kursus online yang mengajarkan pemrograman untuk pemula.
Semua kelas berlangsung secara live melalui Zoom dan rekamannya diunggah ke LMS
kelas.kelasantai.online paling lambat satu hari setelah sesi.

Biaya course Python Fullstack AI Engineer adalah Rp2.500.000 untuk 30 pertemuan.
Pembayaran bisa dicicil dua kali: Rp1.250.000 sebelum pertemuan 1 dan Rp1.250.000
sebelum pertemuan 16. Pembayaran dilakukan melalui transfer bank atau QRIS.

Peserta yang berhalangan hadir bisa menonton rekaman di LMS. Kehadiran minimal
75 persen (23 dari 30 pertemuan) menjadi syarat mendapatkan sertifikat.

Admin Kelas Santai dapat dihubungi lewat WhatsApp 0812-0000-0000 pada hari Senin
sampai Jumat pukul 09.00–17.00 WIB.
""",
    "aturan_kelas.md": """# Aturan Kelas

Setiap pertemuan berdurasi 2 jam dengan susunan: pembukaan, teori dan demo,
istirahat 10 menit, praktik terbimbing, lalu review dan penutup.

Tugas mandiri diberikan di setiap pertemuan dan dikumpulkan paling lambat
pukul 23.59 WIB sehari sebelum pertemuan berikutnya, dalam bentuk link GitHub
yang diunggah ke LMS. Tugas yang terlambat tetap diterima tetapi nilainya
dikurangi 10 poin.

Penilaian tugas: program berjalan tanpa error 40 persen, kesesuaian dengan
instruksi 40 persen, kerapian kode dan kreativitas 20 persen.

Peserta wajib menjaga kerahasiaan API key. API key tidak boleh ditulis di kode
yang diunggah ke GitHub; simpan di file .env yang dimasukkan ke .gitignore.
""",
    "info_course.md": """# Info Course Python Fullstack AI Engineer

Course terdiri dari 30 pertemuan yang dibagi menjadi 4 modul. Modul 1 (pertemuan
1–10) membahas backend dengan Python dan Flask. Modul 2 (pertemuan 11–15)
membahas LLM dengan DeepSeek: prompt engineering, integrasi ke Flask, dan RAG.
Modul 3 (pertemuan 16–25) membahas frontend dengan Next.js, TypeScript, dan
Tailwind CSS. Modul 4 (pertemuan 26–30) membahas deployment: VPS Linux, Nginx,
Docker, dan CI/CD.

Kebutuhan perangkat: laptop dengan RAM minimal 8 GB, sistem operasi Windows,
macOS, atau Linux, serta koneksi internet stabil. Software yang dipakai gratis:
Python, VS Code, Git, dan Node.js.

Di akhir course setiap peserta memiliki satu final project aplikasi AI fullstack
yang live di internet dan siap dijadikan portofolio.
""",
}


def baca_file(jalur):
    """Membaca isi teks satu file .txt, .md, atau .pdf."""
    jalur = Path(jalur)
    if jalur.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as e:
            raise ValueError("Membaca PDF butuh paket pypdf: pip install pypdf") from e
        halaman = [h.extract_text() or "" for h in PdfReader(str(jalur)).pages]
        teks = "\n\n".join(halaman)
        if not teks.strip():
            raise ValueError(f"{jalur.name}: tidak ada teks (PDF hasil scan? perlu OCR).")
        return teks
    return jalur.read_text(encoding="utf-8", errors="replace")


def semua_dokumen(folder=None):
    """Mengembalikan {nama_file: teks} untuk seluruh file yang didukung di folder."""
    folder = Path(folder or FOLDER_DOKUMEN)
    hasil = {}
    if not folder.is_dir():
        return hasil
    for f in sorted(folder.iterdir()):
        if f.suffix.lower() in EKSTENSI_SAH and f.is_file():
            try:
                hasil[f.name] = baca_file(f)
            except ValueError as e:
                print(f"[dokumen] dilewati: {e}")
    return hasil


def pecah_kalimat(teks):
    return [k.strip() for k in re.split(r"(?<=[.!?])\s+", teks) if k.strip()]


def potong_dokumen(teks, ukuran=UKURAN_CHUNK, overlap=OVERLAP_CHUNK):
    """Memotong teks menjadi daftar chunk dengan overlap antar potongan."""
    paragraf = [" ".join(p.split()) for p in re.split(r"\n\s*\n", teks) if p.strip()]
    satuan = []
    for par in paragraf:
        if len(par) <= ukuran:
            satuan.append(par)
            continue
        kumpul = ""
        for kal in pecah_kalimat(par):
            while len(kal) > ukuran:
                satuan.append(kal[:ukuran])
                kal = kal[ukuran - overlap:]
            if kumpul and len(kumpul) + 1 + len(kal) > ukuran:
                satuan.append(kumpul)
                kumpul = kal
            else:
                kumpul = (kumpul + " " + kal).strip()
        if kumpul:
            satuan.append(kumpul)

    chunks, sekarang = [], ""
    for s in satuan:
        if sekarang and len(sekarang) + 1 + len(s) > ukuran:
            chunks.append(sekarang)
            ekor = sekarang[-overlap:] if overlap else ""
            ekor = ekor[ekor.find(" ") + 1:] if " " in ekor else ekor
            sekarang = (ekor + " " + s).strip() if ekor else s
        else:
            sekarang = (sekarang + " " + s).strip()
    if sekarang:
        chunks.append(sekarang)
    return chunks


def buat_contoh(folder=None):
    folder = Path(folder or FOLDER_DOKUMEN)
    folder.mkdir(parents=True, exist_ok=True)
    for nama, isi in CONTOH.items():
        (folder / nama).write_text(isi, encoding="utf-8")
    return list(CONTOH)
