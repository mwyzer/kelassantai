"""
=====================================================================
 PYTHON FULLSTACK AI ENGINEER — Kelas Santai (kelas.kelasantai.online)
 Modul 2 — LLM dengan DeepSeek
 Pertemuan 14 : RAG (RETRIEVAL-AUGMENTED GENERATION) DASAR
=====================================================================
 Praktik hari ini: CHATBOT TANYA-JAWAB BERBASIS DOKUMEN SENDIRI.

 Di Pertemuan 13 chatbot kita hanya tahu apa yang dipelajari model
 saat dilatih. Ditanya "berapa biaya kelas Santai?" ia menebak. Hari
 ini kita beri dia "contekan" yang sah: dokumen milik kita sendiri.

     DOKUMEN ──potong──> CHUNK ──embedding──> VECTOR DATABASE
                                                    │
     PERTANYAAN ──embedding──> cari chunk paling mirip (RETRIEVAL)
                                                    │
     prompt = aturan + KONTEKS (chunk) + pertanyaan  (AUGMENT)
                                                    │
     DeepSeek menjawab berdasarkan KONTEKS + sumber  (GENERATE)

 DUA MESIN PENCARI (pilih dengan --mesin)
   chroma     ChromaDB + model embedding sungguhan (paham MAKNA kalimat).
              pip install chromadb   (unduhan model ±80 MB, sekali saja)
   sederhana  TF-IDF buatan sendiri, Python murni. Paham KATA, bukan
              makna. Tidak butuh internet; dipakai untuk belajar cara
              kerja vector & cosine similarity, dan sebagai cadangan.
   otomatis   (bawaan) chroma bila terpasang, selain itu sederhana.

 PERSIAPAN
   pip install flask openai python-dotenv        (wajib)
   pip install chromadb pypdf                    (disarankan)
   File .env:   DEEPSEEK_API_KEY=sk-xxxxxxxx
   Tanpa API key -> MODE DEMO: jawaban disusun dari potongan dokumen
   (tanpa LLM, tanpa biaya), alur RAG tetap bisa dicoba.

 CARA PAKAI
   python praktik_pertemuan_14.py --contoh          # buat 3 dokumen contoh di dokumen/
   python praktik_pertemuan_14.py --potong dokumen/faq_kelas_santai.md
   python praktik_pertemuan_14.py --cari "berapa biaya kursus?"
   python praktik_pertemuan_14.py --tanya "kapan tugas dikumpulkan?"
   python praktik_pertemuan_14.py --obrol           # tanya-jawab di terminal
   python praktik_pertemuan_14.py                   # server Flask :5000
   python praktik_pertemuan_14.py --uji             # uji otomatis (tanpa internet)

 ENDPOINT
   GET    /api/health                 status, mesin, jumlah dokumen & chunk
   GET    /api/dokumen                daftar dokumen di knowledge base
   POST   /api/dokumen                {"judul": "...", "teks": "..."} tambah dokumen
   POST   /api/dokumen/unggah         form-data file=<.txt/.md/.pdf>
   DELETE /api/dokumen/<nama>         hapus satu dokumen
   POST   /api/indeks-ulang           baca ulang folder dokumen/
   GET    /api/cari?q=...&k=3         RETRIEVAL saja (tanpa LLM) -> untuk debug
   POST   /api/tanya                  {"pertanyaan": "...", "k": 3} -> jawaban + sumber
=====================================================================
"""

import argparse
import json
import math
import os
import re
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv opsional; tanpa itu isi env lewat terminal
    pass

DASAR = Path(__file__).resolve().parent

# =====================================================================
# BAGIAN 1 — KONFIGURASI
# =====================================================================
FOLDER_DOKUMEN = Path(os.getenv("FOLDER_DOKUMEN", DASAR / "dokumen"))
FOLDER_CHROMA = Path(os.getenv("FOLDER_CHROMA", DASAR / "chroma_db"))
NAMA_KOLEKSI = "kb_pertemuan_14"
EKSTENSI_SAH = {".txt", ".md", ".pdf"}

UKURAN_CHUNK = 500       # target karakter per chunk
OVERLAP_CHUNK = 80       # karakter terakhir chunk sebelumnya diulang di awal chunk berikutnya
JUMLAH_KONTEKS = 3       # k: berapa chunk yang diambil untuk satu pertanyaan
# Skor kemiripan di bawah batas ini dianggap "tidak relevan". Skala tiap mesin
# berbeda: TF-IDF memberi skor kecil, model embedding memberi skor lebih besar.
BATAS_SKOR = {"sederhana": 0.08, "chroma": 0.25}
MAKS_PERTANYAAN = 1000   # karakter

MODEL_LLM = "deepseek-chat"
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")

SYSTEM_PROMPT = """Kamu adalah "Santi", asisten tanya-jawab Kelas Santai.
Aturan:
1. Jawab HANYA berdasarkan bagian KONTEKS. Jangan memakai pengetahuan lain.
2. Setelah setiap fakta, tulis nomor sumbernya, contoh: [1] atau [2][3].
3. Jika jawabannya tidak ada di KONTEKS, katakan:
   "Maaf, informasi itu belum ada di dokumen saya." lalu sarankan menghubungi admin.
4. Jawab dalam Bahasa Indonesia yang ramah, singkat, dan jelas."""


# =====================================================================
# BAGIAN 2 — MEMBACA DOKUMEN
# =====================================================================
def baca_file(jalur):
    """Isi teks satu file .txt/.md/.pdf."""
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
    """{nama_file: teks} untuk semua file yang didukung di folder."""
    folder = folder or FOLDER_DOKUMEN
    hasil = {}
    if not Path(folder).is_dir():
        return hasil
    for f in sorted(Path(folder).iterdir()):
        if f.suffix.lower() in EKSTENSI_SAH and f.is_file():
            try:
                hasil[f.name] = baca_file(f)
            except ValueError as e:
                print(f"[dokumen] dilewati: {e}")
    return hasil


# =====================================================================
# BAGIAN 3 — CHUNKING
# Model embedding & prompt punya batas panjang, dan potongan kecil
# membuat pencarian lebih tepat sasaran. Kita potong per PARAGRAF dulu
# (supaya kalimat tidak terbelah), lalu gabungkan paragraf pendek
# sampai mendekati UKURAN_CHUNK. Paragraf yang terlalu panjang dipotong
# per kalimat. OVERLAP menjaga konteks di perbatasan dua chunk.
# =====================================================================
def pecah_kalimat(teks):
    return [k.strip() for k in re.split(r"(?<=[.!?])\s+", teks) if k.strip()]


def potong_dokumen(teks, ukuran=UKURAN_CHUNK, overlap=OVERLAP_CHUNK):
    """Teks -> daftar chunk (string)."""
    paragraf = [" ".join(p.split()) for p in re.split(r"\n\s*\n", teks) if p.strip()]
    satuan = []  # potongan kecil yang belum melebihi ukuran
    for par in paragraf:
        if len(par) <= ukuran:
            satuan.append(par)
            continue
        kumpul = ""
        for kal in pecah_kalimat(par):
            while len(kal) > ukuran:              # kalimat super panjang: potong paksa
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
            ekor = ekor[ekor.find(" ") + 1:] if " " in ekor else ekor   # mulai di awal kata
            sekarang = (ekor + " " + s).strip() if ekor else s
        else:
            sekarang = (sekarang + " " + s).strip()
    if sekarang:
        chunks.append(sekarang)
    return chunks


# =====================================================================
# BAGIAN 4 — EMBEDDING & PENCARIAN
# Embedding = mengubah teks menjadi DERET ANGKA (vector). Teks yang
# mirip -> vector yang arahnya mirip. Kemiripan diukur dengan COSINE
# SIMILARITY: 1 = searah (sangat mirip), 0 = tidak berhubungan.
# =====================================================================
KATA_UMUM = set("""
yang dan di ke dari untuk dengan pada adalah ini itu atau juga dalam akan tidak
ada saya kami kita anda kamu apa apakah bagaimana berapa kapan siapa mana mengapa
kenapa bisa dapat sudah belum harus oleh sebagai karena jika kalau maka agar
para setiap tersebut lebih secara saja hanya pun lah kah nya the a of to is
""".split())


def token(teks):
    """'Biayanya berapa, Kak?' -> ['biaya', 'kak']"""
    hasil = []
    for kata in re.findall(r"[a-z0-9]+", teks.lower()):
        for akhiran in ("nya", "lah", "kah"):
            if kata.endswith(akhiran) and len(kata) > len(akhiran) + 3:
                kata = kata[: -len(akhiran)]
                break
        if kata not in KATA_UMUM and len(kata) > 1:
            hasil.append(kata)
    return hasil


def cosine(a, b):
    """Cosine similarity dua vector jarang (dict kata -> bobot)."""
    if not a or not b:
        return 0.0
    titik = sum(nilai * b.get(kata, 0.0) for kata, nilai in a.items())
    pa = math.sqrt(sum(v * v for v in a.values()))
    pb = math.sqrt(sum(v * v for v in b.values()))
    return titik / (pa * pb) if pa and pb else 0.0


class MesinSederhana:
    """Vector store TF-IDF di memori. Vector = {kata: bobot}.
    TF  (term frequency)      : makin sering kata muncul di chunk, makin penting.
    IDF (inverse doc frequency): kata yang muncul di SEMUA chunk ('kelas') kurang
                                 membedakan, jadi bobotnya diturunkan."""

    nama = "sederhana"

    def __init__(self):
        self.data = []  # [{"id", "dokumen", "urutan", "teks", "tf"}]
        self.idf = {}

    def _hitung_idf(self):
        n = len(self.data)
        df = Counter(k for d in self.data for k in set(d["tf"]))
        self.idf = {k: math.log((1 + n) / (1 + c)) + 1 for k, c in df.items()}

    def _vector(self, tf):
        return {k: (1 + math.log(c)) * self.idf.get(k, 0.0) for k, c in tf.items()}

    def tambah(self, dokumen, chunks):
        self.hapus(dokumen)
        for i, c in enumerate(chunks):
            self.data.append({"id": f"{dokumen}#{i}", "dokumen": dokumen, "urutan": i,
                              "teks": c, "tf": Counter(token(c))})
        self._hitung_idf()

    def hapus(self, dokumen):
        sebelum = len(self.data)
        self.data = [d for d in self.data if d["dokumen"] != dokumen]
        if len(self.data) != sebelum:
            self._hitung_idf()
        return sebelum - len(self.data)

    def kosongkan(self):
        self.data, self.idf = [], {}

    def jumlah(self):
        return len(self.data)

    def daftar(self):
        return dict(Counter(d["dokumen"] for d in self.data))

    def cari(self, pertanyaan, k):
        vq = self._vector(Counter(token(pertanyaan)))
        nilai = [(cosine(vq, self._vector(d["tf"])), d) for d in self.data]
        nilai.sort(key=lambda x: x[0], reverse=True)
        return [{"dokumen": d["dokumen"], "urutan": d["urutan"], "teks": d["teks"],
                 "skor": round(s, 3)} for s, d in nilai[:k]]


class MesinChroma:
    """ChromaDB: vector database sungguhan, tersimpan di folder chroma_db/.
    Embedding dibuat otomatis oleh model bawaan Chroma (all-MiniLM-L6-v2).
    Untuk dokumen berbahasa Indonesia, model multibahasa lebih baik: lihat
    modul Bagian 4.4 (SentenceTransformerEmbeddingFunction)."""

    nama = "chroma"

    def __init__(self, folder=FOLDER_CHROMA):
        import chromadb  # ImportError ditangani buat_mesin()

        self.klien = chromadb.PersistentClient(path=str(folder))
        # hnsw:space=cosine -> distance = 1 - cosine similarity
        self.koleksi = self.klien.get_or_create_collection(NAMA_KOLEKSI, metadata={"hnsw:space": "cosine"})

    def tambah(self, dokumen, chunks):
        self.hapus(dokumen)
        if chunks:
            self.koleksi.upsert(
                ids=[f"{dokumen}#{i}" for i in range(len(chunks))],
                documents=chunks,
                metadatas=[{"dokumen": dokumen, "urutan": i} for i in range(len(chunks))],
            )

    def hapus(self, dokumen):
        ada = self.koleksi.get(where={"dokumen": dokumen})["ids"]
        if ada:
            self.koleksi.delete(ids=ada)
        return len(ada)

    def kosongkan(self):
        self.klien.delete_collection(NAMA_KOLEKSI)
        self.koleksi = self.klien.get_or_create_collection(NAMA_KOLEKSI, metadata={"hnsw:space": "cosine"})

    def jumlah(self):
        return self.koleksi.count()

    def daftar(self):
        meta = self.koleksi.get(include=["metadatas"])["metadatas"]
        return dict(Counter(m["dokumen"] for m in meta))

    def cari(self, pertanyaan, k):
        n = min(k, self.jumlah())
        if n == 0:
            return []
        h = self.koleksi.query(query_texts=[pertanyaan], n_results=n,
                               include=["documents", "metadatas", "distances"])
        return [{"dokumen": m["dokumen"], "urutan": m["urutan"], "teks": t,
                 "skor": round(1 - jarak, 3)}
                for t, m, jarak in zip(h["documents"][0], h["metadatas"][0], h["distances"][0])]


def buat_mesin(pilihan="otomatis"):
    if pilihan in ("otomatis", "chroma"):
        try:
            return MesinChroma()
        except Exception as e:  # chromadb belum terpasang / gagal dibuka
            if pilihan == "chroma":
                raise SystemExit(f"ChromaDB tidak bisa dipakai: {e}\n  pip install chromadb")
            print(f"[mesin] ChromaDB tidak aktif ({e.__class__.__name__}). Memakai mesin sederhana.")
    return MesinSederhana()


# =====================================================================
# BAGIAN 5 — KNOWLEDGE BASE: dokumen -> chunk -> mesin
# =====================================================================
class KnowledgeBase:
    def __init__(self, mesin):
        self.mesin = mesin

    def tambah(self, dokumen, teks):
        chunks = potong_dokumen(teks)
        try:
            self.mesin.tambah(dokumen, chunks)
        except Exception as e:
            if self.mesin.nama != "chroma":
                raise
            # Contoh: model embedding gagal diunduh karena tidak ada internet.
            print(f"[mesin] ChromaDB gagal ({e.__class__.__name__}: {e}). Beralih ke mesin sederhana.")
            lama = self.mesin
            self.mesin = MesinSederhana()
            for nama, isi in semua_dokumen().items():
                if nama != dokumen:
                    self.mesin.tambah(nama, potong_dokumen(isi))
            self.mesin.tambah(dokumen, chunks)
            del lama
        return len(chunks)

    def indeks_folder(self, folder=None, kosongkan=True):
        if kosongkan:
            self.mesin.kosongkan()
        hasil = {}
        for nama, teks in semua_dokumen(folder).items():
            hasil[nama] = self.tambah(nama, teks)
        return hasil

    def cari(self, pertanyaan, k=JUMLAH_KONTEKS):
        return self.mesin.cari(pertanyaan, k)


# =====================================================================
# BAGIAN 6 — AUGMENT & GENERATE
# =====================================================================
def susun_prompt(pertanyaan, konteks):
    """Pesan untuk LLM. Setiap chunk diberi nomor supaya bisa dikutip [n]."""
    blok = "\n\n".join(f"[{i}] (sumber: {c['dokumen']})\n{c['teks']}" for i, c in enumerate(konteks, 1))
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"KONTEKS:\n{blok or '(kosong)'}\n\nPERTANYAAN: {pertanyaan}"},
    ]


def jawab_demo(pertanyaan, konteks):
    """Tanpa LLM: ambil kalimat dari chunk teratas yang paling banyak
    berbagi kata dengan pertanyaan. Ini BUKAN AI, hanya menunjukkan
    bahwa bagian retrieval sudah bekerja."""
    if not konteks:
        return "Maaf, informasi itu belum ada di dokumen saya. Silakan hubungi admin Kelas Santai."
    kata = set(token(pertanyaan))
    calon = []
    for i, c in enumerate(konteks, 1):
        for kal in pecah_kalimat(c["teks"]):
            calon.append((len(kata & set(token(kal))), -i, kal, i))
    calon.sort(reverse=True)
    terbaik = [f"{kal} [{i}]" for nilai, _, kal, i in calon[:2] if nilai > 0] or [f"{calon[0][2]} [1]"]
    return "(MODE DEMO, tanpa LLM) " + " ".join(terbaik)


def panggil_llm(pesan):
    """Mengembalikan (jawaban, pemakaian_token). Sama seperti P11–P13."""
    from openai import OpenAI

    klien = OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com", timeout=30, max_retries=1)
    r = klien.chat.completions.create(model=MODEL_LLM, messages=pesan, temperature=0.2, max_tokens=600)
    return r.choices[0].message.content, r.usage.total_tokens


def tanya(kb, pertanyaan, k=JUMLAH_KONTEKS, paksa_demo=False):
    """Satu putaran RAG lengkap: retrieve -> augment -> generate."""
    mulai = time.time()
    hasil = kb.cari(pertanyaan, k)                              # 1. RETRIEVE
    konteks = [c for c in hasil if c["skor"] >= BATAS_SKOR[kb.mesin.nama]]      #    buang yang tidak relevan
    pesan = susun_prompt(pertanyaan, konteks)                   # 2. AUGMENT
    if not konteks:
        jawaban, token_dipakai, mode = jawab_demo(pertanyaan, []), 0, "tanpa-konteks"
    elif paksa_demo or not DEEPSEEK_API_KEY:
        jawaban, token_dipakai, mode = jawab_demo(pertanyaan, konteks), 0, "demo"
    else:
        jawaban, token_dipakai = panggil_llm(pesan)             # 3. GENERATE
        mode = "deepseek"
    return {
        "pertanyaan": pertanyaan,
        "jawaban": jawaban,
        "sumber": [{"nomor": i, "dokumen": c["dokumen"], "potongan": c["teks"][:160] + ("…" if len(c["teks"]) > 160 else ""),
                    "skor": c["skor"]} for i, c in enumerate(konteks, 1)],
        "diabaikan": len(hasil) - len(konteks),
        "mode": mode,
        "mesin": kb.mesin.nama,
        "token": token_dipakai,
        "detik": round(time.time() - mulai, 2),
    }


# =====================================================================
# BAGIAN 7 — API FLASK
# =====================================================================
def buat_app(kb):
    from flask import Flask, jsonify, request
    from werkzeug.utils import secure_filename

    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # unggahan maks 5 MB

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "mesin": kb.mesin.nama, "dokumen": len(kb.mesin.daftar()),
                        "chunk": kb.mesin.jumlah(), "mode_llm": "deepseek" if DEEPSEEK_API_KEY else "demo"})

    @app.get("/api/dokumen")
    def daftar():
        return jsonify({"dokumen": [{"nama": n, "chunk": c} for n, c in sorted(kb.mesin.daftar().items())]})

    @app.post("/api/dokumen")
    def tambah():
        data = request.get_json(silent=True) or {}
        judul, teks = str(data.get("judul", "")).strip(), str(data.get("teks", "")).strip()
        if not judul or len(teks) < 20:
            return jsonify({"error": "judul wajib diisi dan teks minimal 20 karakter"}), 400
        nama = secure_filename(judul) or "dokumen"
        nama = nama if nama.endswith((".md", ".txt")) else nama + ".md"
        FOLDER_DOKUMEN.mkdir(exist_ok=True)
        (FOLDER_DOKUMEN / nama).write_text(teks, encoding="utf-8")
        return jsonify({"dokumen": nama, "chunk": kb.tambah(nama, teks)}), 201

    @app.post("/api/dokumen/unggah")
    def unggah():
        f = request.files.get("file")
        if f is None or not f.filename:
            return jsonify({"error": "kirim file lewat form-data dengan nama field 'file'"}), 400
        nama = secure_filename(f.filename)
        if Path(nama).suffix.lower() not in EKSTENSI_SAH:
            return jsonify({"error": f"hanya {', '.join(sorted(EKSTENSI_SAH))}"}), 400
        FOLDER_DOKUMEN.mkdir(exist_ok=True)
        tujuan = FOLDER_DOKUMEN / nama
        f.save(tujuan)
        try:
            teks = baca_file(tujuan)
        except ValueError as e:
            tujuan.unlink(missing_ok=True)
            return jsonify({"error": str(e)}), 400
        return jsonify({"dokumen": nama, "chunk": kb.tambah(nama, teks)}), 201

    @app.delete("/api/dokumen/<nama>")
    def hapus(nama):
        terhapus = kb.mesin.hapus(nama)
        file = FOLDER_DOKUMEN / secure_filename(nama)
        if file.is_file():
            file.unlink()
        if not terhapus:
            return jsonify({"error": f"dokumen {nama} tidak ada"}), 404
        return jsonify({"dokumen": nama, "chunk_terhapus": terhapus})

    @app.post("/api/indeks-ulang")
    def indeks_ulang():
        return jsonify({"dokumen": kb.indeks_folder()})

    @app.get("/api/cari")
    def cari():
        q = request.args.get("q", "").strip()
        if not q:
            return jsonify({"error": "parameter q wajib diisi"}), 400
        k = min(max(request.args.get("k", JUMLAH_KONTEKS, type=int), 1), 10)
        return jsonify({"q": q, "hasil": kb.cari(q, k)})

    @app.post("/api/tanya")
    def tanya_api():
        data = request.get_json(silent=True) or {}
        q = str(data.get("pertanyaan", "")).strip()
        if not q:
            return jsonify({"error": "pertanyaan wajib diisi"}), 400
        if len(q) > MAKS_PERTANYAAN:
            return jsonify({"error": f"pertanyaan maksimal {MAKS_PERTANYAAN} karakter"}), 400
        k = min(max(int(data.get("k", JUMLAH_KONTEKS)), 1), 10)
        try:
            return jsonify(tanya(kb, q, k))
        except Exception as e:  # galat API DeepSeek: timeout, saldo, kunci salah
            app.logger.warning("LLM gagal: %s", e)
            return jsonify({"error": "Layanan AI sedang bermasalah. Coba lagi.",
                            "detail": e.__class__.__name__}), 502

    return app


# =====================================================================
# BAGIAN 8 — DOKUMEN CONTOH
# =====================================================================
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


def buat_contoh(folder=None):
    folder = Path(folder or FOLDER_DOKUMEN)
    folder.mkdir(parents=True, exist_ok=True)
    for nama, isi in CONTOH.items():
        (folder / nama).write_text(isi, encoding="utf-8")
    return list(CONTOH)


# =====================================================================
# BAGIAN 9 — UJI OTOMATIS (mesin sederhana, mode demo, tanpa internet)
# =====================================================================
def uji():
    global DEEPSEEK_API_KEY, FOLDER_DOKUMEN
    simpan_key, simpan_folder = DEEPSEEK_API_KEY, FOLDER_DOKUMEN
    DEEPSEEK_API_KEY = ""
    try:
        # --- chunking ---
        teks = ("Kalimat pertama di paragraf satu. " * 20) + "\n\n" + "Paragraf dua pendek."
        c = potong_dokumen(teks, 200, 40)
        assert all(len(x) <= 200 + 40 for x in c), [len(x) for x in c]
        assert c[-1].endswith("Paragraf dua pendek.")
        assert potong_dokumen("") == [] and potong_dokumen("Halo.") == ["Halo."]
        assert len(potong_dokumen("satu\n\ndua\n\ntiga", 500)) == 1           # paragraf pendek digabung
        assert potong_dokumen("x" * 1200, 500, 80)[1].startswith("x")           # potong paksa tetap jalan
        # overlap: awal chunk kedua mengulang ekor chunk pertama
        c2 = potong_dokumen(" ".join(f"Kalimat nomor {i} selesai." for i in range(60)), 300, 60)
        assert c2[1].split()[0] in c2[0]

        # --- token & cosine ---
        assert token("Biayanya berapa, Kak?") == ["biaya", "kak"]
        assert abs(cosine({"a": 1, "b": 1}, {"a": 1, "b": 1}) - 1) < 1e-9
        assert cosine({"a": 1}, {"b": 1}) == 0.0 and cosine({}, {"a": 1}) == 0.0

        with tempfile.TemporaryDirectory() as folder:
            FOLDER_DOKUMEN = Path(folder) / "dokumen"
            buat_contoh(FOLDER_DOKUMEN)
            kb = KnowledgeBase(MesinSederhana())
            hasil = kb.indeks_folder(FOLDER_DOKUMEN)
            assert set(hasil) == set(CONTOH) and all(n >= 1 for n in hasil.values())

            # --- retrieval: dokumen yang tepat ada di urutan pertama ---
            kasus = {
                "berapa biaya course python fullstack?": "faq_kelas_santai.md",
                "kapan tugas mandiri dikumpulkan?": "aturan_kelas.md",
                "laptop RAM berapa yang dibutuhkan?": "info_course.md",
                "syarat sertifikat kehadiran": "faq_kelas_santai.md",
            }
            for q, harap in kasus.items():
                atas = kb.cari(q, 3)[0]
                assert atas["dokumen"] == harap, (q, atas)
                assert atas["skor"] > BATAS_SKOR["sederhana"]

            # --- RAG penuh (mode demo) ---
            r = tanya(kb, "Berapa biaya kursusnya?")
            assert r["mode"] == "demo" and "2.500.000" in r["jawaban"] and r["sumber"][0]["nomor"] == 1
            r = tanya(kb, "Siapa presiden Prancis?")
            assert r["mode"] == "tanpa-konteks" and "belum ada" in r["jawaban"] and r["sumber"] == []
            pesan = susun_prompt("apa?", [{"dokumen": "a.md", "teks": "isi A"}])
            assert pesan[0]["role"] == "system" and "[1] (sumber: a.md)\nisi A" in pesan[1]["content"]

            # --- API Flask ---
            try:
                import flask  # noqa: F401
            except ImportError:
                print("  (Flask belum terpasang: uji API dilewati)")
            else:
                klien = buat_app(kb).test_client()
                assert klien.get("/api/health").json["chunk"] == kb.mesin.jumlah()
                assert len(klien.get("/api/dokumen").json["dokumen"]) == 3
                assert klien.get("/api/cari").status_code == 400
                j = klien.get("/api/cari?q=biaya+cicilan&k=2").json
                assert len(j["hasil"]) == 2 and j["hasil"][0]["dokumen"] == "faq_kelas_santai.md"
                assert klien.post("/api/tanya", json={}).status_code == 400
                assert klien.post("/api/tanya", json={"pertanyaan": "x" * 1001}).status_code == 400
                j = klien.post("/api/tanya", json={"pertanyaan": "Nomor WhatsApp admin?"}).json
                assert "0812" in j["jawaban"], j
                baru = {"judul": "Jadwal Libur", "teks": "Kelas libur pada tanggal merah dan cuti bersama nasional."}
                j = klien.post("/api/dokumen", json=baru)
                assert j.status_code == 201 and j.json["dokumen"] == "Jadwal_Libur.md"
                assert (FOLDER_DOKUMEN / "Jadwal_Libur.md").is_file()
                assert klien.get("/api/cari?q=tanggal+merah").json["hasil"][0]["dokumen"] == "Jadwal_Libur.md"
                assert klien.post("/api/dokumen", json={"judul": "x", "teks": "pendek"}).status_code == 400
                from io import BytesIO
                j = klien.post("/api/dokumen/unggah", data={"file": (BytesIO(b"Promo akhir tahun diskon 20 persen."), "promo.txt")})
                assert j.status_code == 201, j.json
                j = klien.post("/api/dokumen/unggah", data={"file": (BytesIO(b"x"), "virus.exe")})
                assert j.status_code == 400
                assert klien.delete("/api/dokumen/promo.txt").json["chunk_terhapus"] == 1
                assert klien.delete("/api/dokumen/promo.txt").status_code == 404
                assert len(klien.post("/api/indeks-ulang").json["dokumen"]) == 4
    finally:
        DEEPSEEK_API_KEY, FOLDER_DOKUMEN = simpan_key, simpan_folder
    print("Semua uji Pertemuan 14 lolos: chunking + overlap, token & cosine, retrieval 4 kasus,")
    print("RAG mode demo, tanpa-konteks, susunan prompt, dan 15 pemeriksaan API Flask.")
    return 0


# =====================================================================
# BAGIAN 10 — PROGRAM UTAMA
# =====================================================================
def cetak_hasil_cari(hasil, batas):
    for i, c in enumerate(hasil, 1):
        tanda = "" if c["skor"] >= batas else "   (di bawah batas, akan diabaikan)"
        print(f"\n[{i}] skor {c['skor']:.3f}  {c['dokumen']} #chunk {c['urutan']}{tanda}")
        print("    " + c["teks"][:300] + ("…" if len(c["teks"]) > 300 else ""))


def cetak_jawaban(r):
    print(f"\nSanti: {r['jawaban']}")
    if r["sumber"]:
        print("\nSumber:")
        for s in r["sumber"]:
            print(f"  [{s['nomor']}] {s['dokumen']} (skor {s['skor']})")
    print(f"\n({r['mode']}, mesin {r['mesin']}, {r['token']} token, {r['detik']} detik)")


def siapkan_kb(pilihan):
    kb = KnowledgeBase(buat_mesin(pilihan))
    if not FOLDER_DOKUMEN.is_dir() or not semua_dokumen():
        print(f"[dokumen] folder {FOLDER_DOKUMEN} kosong. Membuat dokumen contoh (--contoh).")
        buat_contoh()
    if kb.mesin.nama == "sederhana" or kb.mesin.jumlah() == 0:
        hasil = kb.indeks_folder()
        print(f"[indeks] {len(hasil)} dokumen, {sum(hasil.values())} chunk, mesin {kb.mesin.nama}")
    else:
        print(f"[indeks] memakai indeks ChromaDB yang tersimpan: {kb.mesin.jumlah()} chunk "
              "(--indeks untuk membaca ulang folder dokumen)")
    return kb


def utama():
    pa = argparse.ArgumentParser(description="RAG Dasar — Pertemuan 14 Kelas Santai")
    pa.add_argument("--mesin", choices=["otomatis", "chroma", "sederhana"], default="otomatis")
    pa.add_argument("--contoh", action="store_true", help="buat dokumen contoh di folder dokumen/")
    pa.add_argument("--potong", metavar="FILE", help="tampilkan hasil chunking satu file")
    pa.add_argument("--indeks", action="store_true", help="baca ulang folder dokumen ke vector DB")
    pa.add_argument("--cari", metavar="PERTANYAAN", help="retrieval saja (tanpa LLM)")
    pa.add_argument("--tanya", metavar="PERTANYAAN", help="satu pertanyaan RAG lengkap")
    pa.add_argument("--obrol", action="store_true", help="tanya-jawab di terminal")
    pa.add_argument("-k", type=int, default=JUMLAH_KONTEKS, help="jumlah chunk konteks")
    pa.add_argument("--demo", action="store_true", help="paksa mode demo (tanpa memanggil DeepSeek)")
    pa.add_argument("--port", type=int, default=5000)
    pa.add_argument("--uji", action="store_true")
    a = pa.parse_args()

    if a.uji:
        return uji()
    if a.contoh:
        for nama in buat_contoh():
            print(f" ditulis: {FOLDER_DOKUMEN / nama}")
        return 0
    if a.potong:
        chunks = potong_dokumen(baca_file(a.potong))
        for i, c in enumerate(chunks):
            print(f"\n--- chunk {i}  ({len(c)} karakter) ---\n{c}")
        print(f"\nTotal {len(chunks)} chunk (ukuran {UKURAN_CHUNK}, overlap {OVERLAP_CHUNK}).")
        return 0

    kb = siapkan_kb(a.mesin)
    if a.indeks and kb.mesin.nama == "chroma":
        hasil = kb.indeks_folder()
        print(f"[indeks] dibaca ulang: {json.dumps(hasil, ensure_ascii=False)}")
    if a.cari:
        cetak_hasil_cari(kb.cari(a.cari, a.k), BATAS_SKOR[kb.mesin.nama])
        return 0
    if a.tanya:
        cetak_jawaban(tanya(kb, a.tanya, a.k, a.demo))
        return 0
    if a.obrol:
        print("Ketik pertanyaan (kosong/keluar untuk berhenti).")
        while True:
            try:
                q = input("\nAnda: ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not q or q.lower() in ("keluar", "exit", "q"):
                break
            try:
                cetak_jawaban(tanya(kb, q, a.k, a.demo))
            except Exception as e:
                print(f"[galat] {e.__class__.__name__}: {e}")
        return 0
    if a.indeks:
        return 0

    app = buat_app(kb)
    print(f" Server RAG: http://127.0.0.1:{a.port}/api/health   (mode LLM: "
          f"{'DeepSeek' if DEEPSEEK_API_KEY else 'DEMO tanpa API key'})")
    app.run(host="127.0.0.1", port=a.port, debug=False)
    return 0


if __name__ == "__main__":
    sys.exit(utama())
