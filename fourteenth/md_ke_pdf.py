"""Mengubah seluruh file .md di folder dokumen/ menjadi .pdf (tanpa ligature agar teks utuh untuk RAG)."""
from pathlib import Path

import pymupdf

FOLDER_DOKUMEN = Path(__file__).resolve().parent / "dokumen"


def tulis_pdf(md_path: Path) -> Path:
    isi_md = md_path.read_text(encoding="utf-8").replace("\u2013", "-").replace("\u2014", "-")
    blok = [b.strip() for b in isi_md.split("\n\n") if b.strip()]
    pdf_path = md_path.with_suffix(".pdf")

    doc = pymupdf.open()
    lebar, tinggi = pymupdf.paper_size("a4")
    kiri, kanan, atas, bawah = 50.0, lebar - 50.0, 50.0, tinggi - 50.0
    page = doc.new_page(width=lebar, height=tinggi)
    y = atas

    for b in blok:
        if b.startswith("#"):
            level = len(b) - len(b.lstrip("#"))
            teks = " ".join(b.lstrip("#").split())
            ukuran = 16 if level == 1 else (14 if level == 2 else 12)
            font = "hebo"  # Helvetica Bold (ASCII murni, tanpa ligature ﬁ/ﬂ)
            spasi_bawah = 10.0
        else:
            teks = " ".join(b.split())
            ukuran = 11
            font = "helv"  # Helvetica Regular (ASCII murni, tanpa ligature ﬁ/ﬂ)
            spasi_bawah = 10.0

        while True:
            sisa_ruang = page.insert_textbox(
                pymupdf.Rect(kiri, y, kanan, bawah),
                teks,
                fontsize=ukuran,
                fontname=font,
                lineheight=1.4,
            )
            if sisa_ruang >= 0:
                terpakai = (bawah - y) - sisa_ruang
                y += terpakai + spasi_bawah
                break
            page = doc.new_page(width=lebar, height=tinggi)
            y = atas

    doc.save(str(pdf_path))
    doc.close()
    return pdf_path


def konversi_semua(folder: Path = FOLDER_DOKUMEN) -> list[Path]:
    hasil = []
    for md_path in sorted(folder.glob("*.md")):
        pdf_path = tulis_pdf(md_path)
        hasil.append(pdf_path)
        print(f" diperbarui: {md_path.name} -> {pdf_path.name}")
    return hasil


if __name__ == "__main__":
    daftar = konversi_semua()
    print(f"Selesai: {len(daftar)} file PDF dibuat dari sumber .md di {FOLDER_DOKUMEN}")

