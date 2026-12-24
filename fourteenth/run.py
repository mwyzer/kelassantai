"""Entry point server Flask & CLI RAG Pertemuan 14 (Application Factory + Multi-Blueprint)."""
import argparse
import json
import sys
import tempfile
from io import BytesIO
from pathlib import Path

from app import create_app
from app.config import (
    BATAS_SKOR,
    DEEPSEEK_API_KEY,
    FOLDER_DOKUMEN,
    JUMLAH_KONTEKS,
    OVERLAP_CHUNK,
    TestingConfig,
    UKURAN_CHUNK,
)
from app.services import (
    CONTOH,
    KnowledgeBase,
    MesinSederhana,
    baca_file,
    buat_contoh,
    cosine,
    potong_dokumen,
    siapkan_kb,
    susun_prompt,
    tanya,
    token,
)


def cetak_hasil_cari(hasil, batas):
    for i, c in enumerate(hasil, 1):
        tanda = "" if c["skor"] >= batas else "   (di bawah batas, akan diabaikan)"
        print(f"\n[{i}] skor {c['skor']:.3f}  {c['dokumen']} #chunk {c['urutan']}{tanda}")
        print("    " + c["teks"])


def cetak_jawaban(r):
    print(f"\nSanti: {r['jawaban']}")
    if r["sumber"]:
        print("\nSumber:")
        for s in r["sumber"]:
            print(f"  [{s['nomor']}] {s['dokumen']} (skor {s['skor']})")
    print(f"\n({r['mode']}, mesin {r['mesin']}, {r['token']} token, {r['detik']} detik)")


def uji():
    """Uji otomatis chunking, retrieval, RAG demo, error handler, dan 4 Blueprint Flask."""
    teks = ("Kalimat pertama di paragraf satu. " * 20) + "\n\n" + "Paragraf dua pendek."
    c = potong_dokumen(teks, 200, 40)
    assert all(len(x) <= 200 + 40 for x in c), [len(x) for x in c]
    assert c[-1].endswith("Paragraf dua pendek.")
    assert potong_dokumen("") == [] and potong_dokumen("Halo.") == ["Halo."]
    assert len(potong_dokumen("satu\n\ndua\n\ntiga", 500)) == 1
    assert potong_dokumen("x" * 1200, 500, 80)[1].startswith("x")
    c2 = potong_dokumen(" ".join(f"Kalimat nomor {i} selesai." for i in range(60)), 300, 60)
    assert c2[1].split()[0] in c2[0]

    assert token("Biayanya berapa, Kak?") == ["biaya", "kak"]
    assert abs(cosine({"a": 1, "b": 1}, {"a": 1, "b": 1}) - 1) < 1e-9
    assert cosine({"a": 1}, {"b": 1}) == 0.0 and cosine({}, {"a": 1}) == 0.0

    with tempfile.TemporaryDirectory() as folder:
        folder_dok = Path(folder) / "dokumen"
        buat_contoh(folder_dok)
        kb = KnowledgeBase(MesinSederhana(), folder_dokumen=folder_dok)
        hasil = kb.indeks_folder(folder_dok)
        assert set(hasil) == set(CONTOH) and all(n >= 1 for n in hasil.values())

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

        r = tanya(kb, "Berapa biaya kursusnya?", paksa_demo=True, api_key="")
        assert r["mode"] == "demo" and "2.500.000" in r["jawaban"] and r["sumber"][0]["nomor"] == 1
        r = tanya(kb, "Siapa presiden Prancis?", paksa_demo=True, api_key="")
        assert r["mode"] == "tanpa-konteks" and "belum ada" in r["jawaban"] and r["sumber"] == []
        pesan = susun_prompt("apa?", [{"dokumen": "a.md", "teks": "isi A"}])
        assert pesan[0]["role"] == "system" and "[1] (sumber: a.md)\nisi A" in pesan[1]["content"]

        app = create_app(
            config_class=TestingConfig,
            kb=kb,
            config_overrides={"FOLDER_DOKUMEN": folder_dok},
        )
        assert set(app.blueprints) == {"main", "health", "dokumen", "rag"}
        klien = app.test_client()
        assert klien.get("/").status_code == 200
        assert klien.get("/tidak-ada").status_code == 404 and "error" in klien.get("/tidak-ada").json
        assert klien.delete("/api/health").status_code == 405
        assert klien.get("/api/health").json["chunk"] == kb.mesin.jumlah()
        assert len(klien.get("/api/dokumen").json["dokumen"]) == 3
        assert klien.get("/api/cari").status_code == 400
        j = klien.get("/api/cari?q=biaya+cicilan&k=2").json
        assert len(j["hasil"]) == 2 and j["hasil"][0]["dokumen"] == "faq_kelas_santai.md"
        assert klien.post("/api/tanya", json={}).status_code == 400
        assert klien.post("/api/tanya", json={"pertanyaan": "x" * 1001}).status_code == 400
        j = klien.post("/api/tanya", json={"pertanyaan": "Nomor WhatsApp admin?"}).json
        assert "0812" in j["jawaban"], j
        baru = {
            "judul": "Jadwal Libur",
            "teks": "Kelas libur pada tanggal merah dan cuti bersama nasional.",
        }
        j = klien.post("/api/dokumen", json=baru)
        assert j.status_code == 201 and j.json["dokumen"] == "Jadwal_Libur.md"
        assert (folder_dok / "Jadwal_Libur.md").is_file()
        assert klien.get("/api/cari?q=tanggal+merah").json["hasil"][0]["dokumen"] == "Jadwal_Libur.md"
        assert klien.post("/api/dokumen", json={"judul": "x", "teks": "pendek"}).status_code == 400
        j = klien.post(
            "/api/dokumen/unggah",
            data={"file": (BytesIO(b"Promo akhir tahun diskon 20 persen."), "promo.txt")},
        )
        assert j.status_code == 201, j.json
        j = klien.post(
            "/api/dokumen/unggah",
            data={"file": (BytesIO(b"x"), "virus.exe")},
        )
        assert j.status_code == 400
        assert klien.delete("/api/dokumen/promo.txt").json["chunk_terhapus"] == 1
        assert klien.delete("/api/dokumen/promo.txt").status_code == 404
        assert len(klien.post("/api/indeks-ulang").json["dokumen"]) == 4

    print("Semua uji Pertemuan 14 (Application Factory + 4 Blueprint) lolos!")
    return 0


def utama():
    pa = argparse.ArgumentParser(description="RAG Dasar (App Factory + Multi-Blueprint) — Pertemuan 14")
    pa.add_argument("--mesin", choices=["otomatis", "chroma", "sederhana"], default="otomatis")
    pa.add_argument("--env", choices=["development", "production"], default="development")
    pa.add_argument("--contoh", action="store_true", help="buat dokumen contoh di folder dokumen/")
    pa.add_argument("--potong", metavar="FILE", help="tampilkan hasil chunking satu file")
    pa.add_argument("--indeks", action="store_true", help="baca ulang folder dokumen ke vector DB")
    pa.add_argument("--cari", metavar="PERTANYAAN", help="retrieval saja (tanpa LLM)")
    pa.add_argument("--tanya", metavar="PERTANYAAN", help="satu pertanyaan RAG lengkap")
    pa.add_argument("--obrol", action="store_true", help="tanya-jawab di terminal")
    pa.add_argument("-k", type=int, default=JUMLAH_KONTEKS, help="jumlah chunk konteks")
    pa.add_argument("--demo", action="store_true", help="paksa mode demo (tanpa memanggil DeepSeek)")
    pa.add_argument("--port", type=int, default=5000)
    pa.add_argument("--uji", action="store_true", help="jalankan pengujian otomatis")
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

    app = create_app(config_class=a.env, kb=kb)
    print(
        f" Server RAG ({a.env}): http://127.0.0.1:{a.port}/   (mode LLM: "
        f"{'DeepSeek' if DEEPSEEK_API_KEY else 'DEMO tanpa API key'})"
    )
    app.run(host="127.0.0.1", port=a.port, debug=app.config["DEBUG"], use_reloader=False)
    return 0


if __name__ == "__main__":
    sys.exit(utama())
