"""Mesin pencari vector: TF-IDF sederhana (di memori) dan ChromaDB."""
import math
import re
from collections import Counter

from ..config import FOLDER_CHROMA, NAMA_KOLEKSI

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
    """Vector store TF-IDF di memori (Python murni, tanpa unduhan model)."""

    nama = "sederhana"

    def __init__(self):
        self.data = []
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
            self.data.append({
                "id": f"{dokumen}#{i}",
                "dokumen": dokumen,
                "urutan": i,
                "teks": c,
                "tf": Counter(token(c)),
            })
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
        return [
            {"dokumen": d["dokumen"], "urutan": d["urutan"], "teks": d["teks"], "skor": round(s, 3)}
            for s, d in nilai[:k]
        ]


class MesinChroma:
    """Vector database ChromaDB persisten."""

    nama = "chroma"

    def __init__(self, folder=FOLDER_CHROMA):
        import chromadb

        self.klien = chromadb.PersistentClient(path=str(folder))
        self.koleksi = self.klien.get_or_create_collection(
            NAMA_KOLEKSI, metadata={"hnsw:space": "cosine"}
        )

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
        self.koleksi = self.klien.get_or_create_collection(
            NAMA_KOLEKSI, metadata={"hnsw:space": "cosine"}
        )

    def jumlah(self):
        return self.koleksi.count()

    def daftar(self):
        meta = self.koleksi.get(include=["metadatas"])["metadatas"]
        return dict(Counter(m["dokumen"] for m in meta))

    def cari(self, pertanyaan, k):
        n = min(k, self.jumlah())
        if n == 0:
            return []
        h = self.koleksi.query(
            query_texts=[pertanyaan],
            n_results=n,
            include=["documents", "metadatas", "distances"],
        )
        return [
            {"dokumen": m["dokumen"], "urutan": m["urutan"], "teks": t, "skor": round(1 - jarak, 3)}
            for t, m, jarak in zip(h["documents"][0], h["metadatas"][0], h["distances"][0])
        ]


def buat_mesin(pilihan="otomatis", folder_chroma=FOLDER_CHROMA):
    if pilihan in ("otomatis", "chroma"):
        try:
            return MesinChroma(folder=folder_chroma)
        except Exception as e:
            if pilihan == "chroma":
                raise SystemExit(f"ChromaDB tidak bisa dipakai: {e}\n  pip install chromadb")
            print(f"[mesin] ChromaDB tidak aktif ({e.__class__.__name__}). Memakai mesin sederhana.")
    return MesinSederhana()
