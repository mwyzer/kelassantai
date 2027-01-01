"""Layanan Knowledge Base (RAG): chunking, ChromaDB, dan cadangan kata kunci."""
import uuid

from ..config import JUMLAH_KONTEKS, OVERLAP_CHUNK, UKURAN_CHUNK

DOKUMEN_AWAL = {
    "Info Course Python Fullstack AI Engineer": (
        "Course Python Fullstack AI Engineer di Kelas Santai terdiri dari 30 pertemuan, "
        "masing-masing berdurasi 2 jam, dengan total 60 jam belajar. Level course adalah "
        "pemula, tanpa perlu pengalaman coding sebelumnya. Course dibagi menjadi 4 modul. "
        "Modul 1 membahas backend dengan Python Flask pada pertemuan 1 sampai 10. "
        "Modul 2 membahas LLM dengan DeepSeek pada pertemuan 11 sampai 15, meliputi "
        "prompt engineering, integrasi ke Flask, dan RAG. Modul 3 membahas frontend dengan "
        "Next.js, TypeScript, dan Tailwind CSS pada pertemuan 16 sampai 25. Modul 4 membahas "
        "deployment pada pertemuan 26 sampai 30, meliputi VPS Linux, Nginx, Docker, dan CI/CD. "
        "Di akhir course peserta memiliki satu final project fullstack AI yang live di "
        "internet dan siap dijadikan portofolio."
    ),
    "Aturan Kelas (contoh)": (
        "Setiap pertemuan terdiri dari pembukaan, teori dan demo, istirahat, praktik "
        "terbimbing, lalu review dan penutup. Setiap pertemuan memiliki tugas mandiri yang "
        "dikumpulkan sebelum pertemuan berikutnya melalui link GitHub atau LMS Kelas Santai. "
        "Penilaian tugas: program berjalan tanpa error 40 persen, kesesuaian dengan "
        "instruksi 40 persen, kerapian kode dan kreativitas 20 persen. Sesi kelas direkam "
        "dan materi diunggah ke LMS setelah sesi selesai."
    ),
}


def potong_dokumen(teks, ukuran=UKURAN_CHUNK, overlap=OVERLAP_CHUNK):
    """Memotong teks panjang menjadi beberapa chunk dengan overlap."""
    teks = " ".join(teks.split())
    chunks = []
    mulai = 0
    while mulai < len(teks):
        chunks.append(teks[mulai:mulai + ukuran])
        if mulai + ukuran >= len(teks):
            break
        mulai += ukuran - overlap
    return chunks


class KnowledgeBase:
    """Pembungkus ChromaDB dengan cadangan pencarian kata kunci."""

    def __init__(self, folder="./chroma_db", nama_koleksi="kb_kelas_santai", paksa_kata_kunci=False):
        self.cadangan = []
        if paksa_kata_kunci:
            self.koleksi = None
            self.mode = "kata-kunci"
            return
        try:
            import chromadb

            klien = chromadb.PersistentClient(path=str(folder))
            self.koleksi = klien.get_or_create_collection(nama_koleksi)
            self.mode = "chromadb"
        except Exception as e:
            print(f"[KB] ChromaDB tidak aktif ({e}). Memakai pencarian kata kunci.")
            self.koleksi = None
            self.mode = "kata-kunci"

    def jumlah(self):
        return self.koleksi.count() if self.koleksi else len(self.cadangan)

    def tambah(self, judul, teks):
        """Memecah dokumen jadi chunk lalu menyimpannya. Mengembalikan jumlah chunk."""
        chunks = potong_dokumen(teks)
        if not chunks:
            return 0
        if self.koleksi:
            try:
                self.koleksi.add(
                    ids=[str(uuid.uuid4()) for _ in chunks],
                    documents=chunks,
                    metadatas=[{"sumber": judul, "urutan": i} for i in range(len(chunks))],
                )
                return len(chunks)
            except Exception as e:
                print(f"[KB] Gagal menyimpan ke ChromaDB ({e}). Beralih ke kata kunci.")
                self.koleksi, self.mode = None, "kata-kunci"
        self.cadangan.extend({"teks": c, "sumber": judul} for c in chunks)
        return len(chunks)

    def cari(self, pertanyaan, n=JUMLAH_KONTEKS):
        """Mengambil n chunk yang paling relevan dengan pertanyaan."""
        if self.jumlah() == 0:
            return []
        if self.koleksi:
            hasil = self.koleksi.query(
                query_texts=[pertanyaan], n_results=min(n, self.koleksi.count())
            )
            return [
                {"teks": dok, "sumber": meta["sumber"], "jarak": round(jarak, 3)}
                for dok, meta, jarak in zip(
                    hasil["documents"][0], hasil["metadatas"][0], hasil["distances"][0]
                )
            ]
        kata_tanya = {k.strip("?.,!").lower() for k in pertanyaan.split() if len(k) > 2}
        nilai = []
        for item in self.cadangan:
            cocok = sum(1 for k in kata_tanya if k in item["teks"].lower())
            if cocok:
                nilai.append((cocok, item))
        nilai.sort(key=lambda x: x[0], reverse=True)
        return [
            {"teks": item["teks"], "sumber": item["sumber"], "jarak": None}
            for _, item in nilai[:n]
        ]
