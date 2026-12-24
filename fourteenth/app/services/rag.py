"""Alur inti RAG: KnowledgeBase, penyusunan prompt, pemanggilan LLM, dan mode demo."""
import time
from pathlib import Path

from ..config import (
    BATAS_SKOR,
    DEEPSEEK_API_KEY,
    FOLDER_CHROMA,
    FOLDER_DOKUMEN,
    JUMLAH_KONTEKS,
    MODEL_LLM,
    SYSTEM_PROMPT,
)
from .dokumen import buat_contoh, pecah_kalimat, potong_dokumen, semua_dokumen
from .mesin import MesinSederhana, buat_mesin, token


class KnowledgeBase:
    def __init__(self, mesin, folder_dokumen=None):
        self.mesin = mesin
        self.folder_dokumen = Path(folder_dokumen or FOLDER_DOKUMEN)

    def tambah(self, dokumen, teks):
        chunks = potong_dokumen(teks)
        try:
            self.mesin.tambah(dokumen, chunks)
        except Exception as e:
            if self.mesin.nama != "chroma":
                raise
            print(f"[mesin] ChromaDB gagal ({e.__class__.__name__}: {e}). Beralih ke mesin sederhana.")
            lama = self.mesin
            self.mesin = MesinSederhana()
            for nama, isi in semua_dokumen(self.folder_dokumen).items():
                if nama != dokumen:
                    self.mesin.tambah(nama, potong_dokumen(isi))
            self.mesin.tambah(dokumen, chunks)
            del lama
        return len(chunks)

    def indeks_folder(self, folder=None, kosongkan=True):
        target = Path(folder or self.folder_dokumen)
        if kosongkan:
            self.mesin.kosongkan()
        hasil = {}
        for nama, teks in semua_dokumen(target).items():
            hasil[nama] = self.tambah(nama, teks)
        return hasil

    def cari(self, pertanyaan, k=JUMLAH_KONTEKS):
        return self.mesin.cari(pertanyaan, k)


def susun_prompt(pertanyaan, konteks):
    """Menyusun messages LLM dengan konteks bernomor [1], [2], dst."""
    blok = "\n\n".join(
        f"[{i}] (sumber: {c['dokumen']})\n{c['teks']}" for i, c in enumerate(konteks, 1)
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"KONTEKS:\n{blok or '(kosong)'}\n\nPERTANYAAN: {pertanyaan}"},
    ]


def jawab_demo(pertanyaan, konteks):
    """Mode demo tanpa LLM: memilih kalimat yang paling banyak berbagi kata kunci."""
    if not konteks:
        return "Maaf, informasi itu belum ada di dokumen saya. Silakan hubungi admin Kelas Santai."
    kata = set(token(pertanyaan))
    calon = []
    for i, c in enumerate(konteks, 1):
        for kal in pecah_kalimat(c["teks"]):
            calon.append((len(kata & set(token(kal))), -i, kal, i))
    calon.sort(reverse=True)
    terbaik = [f"{kal} [{i}]" for nilai, _, kal, i in calon[:2] if nilai > 0] or [
        f"{calon[0][2]} [1]"
    ]
    return "(MODE DEMO, tanpa LLM) " + " ".join(terbaik)


def panggil_llm(pesan, api_key=None):
    """Memanggil DeepSeek API dan mengembalikan (jawaban, total_tokens)."""
    from openai import OpenAI

    kunci = DEEPSEEK_API_KEY if api_key is None else api_key
    klien = OpenAI(
        api_key=kunci,
        base_url="https://api.deepseek.com",
        timeout=30,
        max_retries=1,
    )
    r = klien.chat.completions.create(
        model=MODEL_LLM,
        messages=pesan,
        temperature=0.2,
        max_tokens=600,
    )
    return r.choices[0].message.content, r.usage.total_tokens


def tanya(kb, pertanyaan, k=JUMLAH_KONTEKS, paksa_demo=False, api_key=None):
    """Satu putaran penuh RAG: retrieve -> augment -> generate."""
    mulai = time.time()
    kunci = DEEPSEEK_API_KEY if api_key is None else api_key
    hasil = kb.cari(pertanyaan, k)
    konteks = [c for c in hasil if c["skor"] >= BATAS_SKOR[kb.mesin.nama]]
    pesan = susun_prompt(pertanyaan, konteks)

    if not konteks:
        jawaban, token_dipakai, mode = jawab_demo(pertanyaan, []), 0, "tanpa-konteks"
    elif paksa_demo or not kunci:
        jawaban, token_dipakai, mode = jawab_demo(pertanyaan, konteks), 0, "demo"
    else:
        jawaban, token_dipakai = panggil_llm(pesan, api_key=kunci)
        mode = "deepseek"

    return {
        "pertanyaan": pertanyaan,
        "jawaban": jawaban,
        "sumber": [
            {
                "nomor": i,
                "dokumen": c["dokumen"],
                "potongan": c["teks"][:160] + ("…" if len(c["teks"]) > 160 else ""),
                "skor": c["skor"],
            }
            for i, c in enumerate(konteks, 1)
        ],
        "diabaikan": len(hasil) - len(konteks),
        "mode": mode,
        "mesin": kb.mesin.nama,
        "token": token_dipakai,
        "detik": round(time.time() - mulai, 2),
    }


def siapkan_kb(pilihan="otomatis", folder_dokumen=None, folder_chroma=None):
    folder_dok = Path(folder_dokumen or FOLDER_DOKUMEN)
    folder_chr = Path(folder_chroma or FOLDER_CHROMA)
    kb = KnowledgeBase(buat_mesin(pilihan, folder_chroma=folder_chr), folder_dokumen=folder_dok)
    if not folder_dok.is_dir() or not semua_dokumen(folder_dok):
        print(f"[dokumen] folder {folder_dok} kosong. Membuat dokumen contoh (--contoh).")
        buat_contoh(folder_dok)
    if kb.mesin.nama == "sederhana" or kb.mesin.jumlah() == 0:
        hasil = kb.indeks_folder(folder_dok)
        print(f"[indeks] {len(hasil)} dokumen, {sum(hasil.values())} chunk, mesin {kb.mesin.nama}")
    else:
        print(
            f"[indeks] memakai indeks ChromaDB yang tersimpan: {kb.mesin.jumlah()} chunk "
            "(--indeks untuk membaca ulang folder dokumen)"
        )
    return kb
