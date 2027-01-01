"""Layanan ERP & integrasi konteks data ERP live ke LLM (DeepSeek / Mode Demo)."""
from flask import current_app

from ..models import KelasBatch, PesertaKursus, TagihanPembayaran
from .llm import tanya_llm

ERP_SYSTEM_PROMPT = """Kamu adalah "Santi", Analis Operasional ERP Kelas Santai.
Aturan:
1. Jawab HANYA berdasarkan DATA ERP LIVE yang diberikan di bawah. Jangan mengarang angka, nama, atau transaksi yang tidak ada di data.
2. Sebutkan angka Rupiah, kode batch, nomor invoice, dan nama peserta secara akurat sesuai data.
3. Berikan ringkasan yang rapi, langsung ke inti, dan sertakan saran tindak lanjut operasional bila relevan (misal penagihan jatuh tempo atau sisa kuota kelas).
4. Jawab dalam Bahasa Indonesia yang jelas dan profesional."""


def format_rupiah(angka: int) -> str:
    return f"Rp{angka:,.0f}".replace(",", ".")


def hitung_metrik_erp() -> dict:
    batches = KelasBatch.query.order_by(KelasBatch.id.asc()).all()
    peserta = PesertaKursus.query.order_by(PesertaKursus.id.asc()).all()
    tagihan = TagihanPembayaran.query.order_by(TagihanPembayaran.id.desc()).all()

    total_kuota = sum(b.kuota for b in batches)
    total_peserta = len(peserta)
    peserta_aktif = sum(1 for p in peserta if p.status_aktif == "aktif")

    total_tagihan = sum(t.nominal for t in tagihan)
    total_terbayar = sum(t.nominal_terbayar for t in tagihan)
    total_piutang = sum(max(t.nominal - t.nominal_terbayar, 0) for t in tagihan)

    jumlah_lunas = sum(1 for t in tagihan if t.nominal_terbayar >= t.nominal)
    jumlah_cicilan = sum(1 for t in tagihan if 0 < t.nominal_terbayar < t.nominal)
    jumlah_belum = sum(1 for t in tagihan if t.nominal_terbayar <= 0)

    return {
        "ringkasan": {
            "jumlah_batch": len(batches),
            "total_kuota": total_kuota,
            "total_peserta": total_peserta,
            "peserta_aktif": peserta_aktif,
            "total_nilai_tagihan": total_tagihan,
            "total_pembayaran_masuk": total_terbayar,
            "total_piutang": total_piutang,
            "invoice_lunas": jumlah_lunas,
            "invoice_cicilan": jumlah_cicilan,
            "invoice_belum_bayar": jumlah_belum,
        },
        "batches": [b.to_dict() for b in batches],
        "peserta": [p.to_dict() for p in peserta],
        "tagihan": [t.to_dict() for t in tagihan],
    }


def susun_teks_konteks_erp(data_erp: dict | None = None) -> str:
    """Mengubah isi tabel SQLite ERP menjadi teks terstruktur untuk prompt LLM."""
    data = data_erp or hitung_metrik_erp()
    r = data["ringkasan"]
    if r["jumlah_batch"] == 0 and r["total_peserta"] == 0 and len(data["tagihan"]) == 0:
        return ""

    baris = [
        "=== DATA ERP LIVE KELAS SANTAI ===",
        (
            f"Ringkasan: {r['jumlah_batch']} batch kelas (kuota total {r['total_kuota']}), "
            f"{r['total_peserta']} peserta terdaftar ({r['peserta_aktif']} aktif)."
        ),
        (
            f"Keuangan: Total tagihan {format_rupiah(r['total_nilai_tagihan'])}, "
            f"pembayaran masuk {format_rupiah(r['total_pembayaran_masuk'])}, "
            f"piutang belum lunas {format_rupiah(r['total_piutang'])} "
            f"({r['invoice_lunas']} lunas, {r['invoice_cicilan']} cicilan, {r['invoice_belum_bayar']} belum bayar)."
        ),
        "\nDaftar Batch Kelas:",
    ]
    for b in data["batches"]:
        baris.append(
            f"- [{b['kode_batch']}] {b['nama_kelas']} | Biaya: {format_rupiah(b['biaya'])} | "
            f"Terisi: {b['jumlah_peserta']}/{b['kuota']} (sisa {b['sisa_kuota']}) | Status: {b['status']}"
        )

    if data["tagihan"]:
        baris.append("\nDaftar Tagihan & Pembayaran:")
        for t in data["tagihan"]:
            baris.append(
                f"- {t['nomor_invoice']} | Peserta: {t['nama_peserta']} ({t['kode_batch']}) | "
                f"{t['keterangan']} | Total: {format_rupiah(t['nominal'])}, "
                f"Terbayar: {format_rupiah(t['nominal_terbayar'])}, "
                f"Sisa: {format_rupiah(t['sisa_tagihan'])} | Status: {t['status']} | "
                f"Jatuh tempo: {t['jatuh_tempo']} | Metode: {t['metode_bayar']}"
            )
    return "\n".join(baris)


def jawab_erp_demo(pertanyaan: str, data_erp: dict) -> tuple[str, int]:
    """Mode demo cerdas: merangkum angka nyata dari SQLite ERP tanpa biaya API LLM."""
    r = data_erp["ringkasan"]
    if r["jumlah_batch"] == 0 and len(data_erp["tagihan"]) == 0:
        teks = (
            "[MODE DEMO ANALIS ERP] Saat ini tabel ERP masih kosong (0 batch, 0 peserta, 0 tagihan). "
            "Tambahkan batch/peserta terlebih dahulu atau muat data latihan untuk dianalisis."
        )
        return teks, len(teks) // 4

    tunggakan = [t for t in data_erp["tagihan"] if t["sisa_tagihan"] > 0]
    rincian_tunggakan = (
        "; ".join(
            f"{t['nama_peserta']} ({t['nomor_invoice']}, sisa {format_rupiah(t['sisa_tagihan'])}, jatuh tempo {t['jatuh_tempo']})"
            for t in tunggakan[:5]
        )
        if tunggakan
        else "Tidak ada tunggakan, seluruh invoice sudah lunas."
    )
    jawaban = (
        f"[MODE DEMO ANALIS ERP] Berdasarkan data database saat ini untuk pertanyaan '{pertanyaan}':\n"
        f"1. Akademik: {r['jumlah_batch']} batch aktif dengan {r['total_peserta']} peserta dari total kuota {r['total_kuota']} kursi.\n"
        f"2. Keuangan: Pembayaran masuk {format_rupiah(r['total_pembayaran_masuk'])} dari total tagihan "
        f"{format_rupiah(r['total_nilai_tagihan'])} (piutang belum lunas: {format_rupiah(r['total_piutang'])}).\n"
        f"3. Tindak Lanjut Tagihan ({len(tunggakan)} invoice belum lunas): {rincian_tunggakan}"
    )
    perkiraan_token = (len(pertanyaan) + len(jawaban)) // 4 + 80
    return jawaban, perkiraan_token


def analisis_erp_dengan_llm(pertanyaan: str) -> tuple[str, int, dict]:
    """Menjalankan analisis LLM atas snapshot data ERP live dari SQLite."""
    data_erp = hitung_metrik_erp()
    kunci = current_app.config.get("DEEPSEEK_API_KEY", "")
    if not kunci:
        jawaban, token_pakai = jawab_erp_demo(pertanyaan, data_erp)
        return jawaban, token_pakai, data_erp

    konteks_erp = susun_teks_konteks_erp(data_erp) or "(Data ERP masih kosong: 0 batch, 0 peserta, 0 tagihan)"
    messages = [
        {"role": "system", "content": f"{ERP_SYSTEM_PROMPT}\n\n{konteks_erp}"},
        {"role": "user", "content": pertanyaan},
    ]
    jawaban, token_pakai = tanya_llm(messages, api_key=kunci)
    return jawaban, token_pakai, data_erp
