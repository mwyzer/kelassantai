"""Blueprint Operasional ERP Lembaga Kursus & Analisis AI (/api/erp)."""
from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from ..extensions import db
from ..models import (
    Conversation,
    KelasBatch,
    Message,
    PesertaKursus,
    TagihanPembayaran,
    hitung_status_tagihan,
)
from ..services.erp_llm import analisis_erp_dengan_llm, hitung_metrik_erp
from ..services.limiter import batasi_request, token_terpakai_hari_ini
from ..services.llm import LLMError

erp_bp = Blueprint("erp", __name__, url_prefix="/api/erp")


def _ambil_json() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _nomor_invoice_berikutnya() -> str:
    terakhir = db.session.query(db.func.max(TagihanPembayaran.id)).scalar() or 0
    return f"INV-KS-{terakhir + 1:04d}"


@erp_bp.get("/overview")
@jwt_required()
def overview():
    return jsonify(hitung_metrik_erp())


@erp_bp.post("/batches")
@jwt_required()
def buat_batch():
    data = _ambil_json()
    kode = str(data.get("kode_batch", "")).strip().upper()
    nama = str(data.get("nama_kelas", "")).strip()
    try:
        biaya = int(data.get("biaya", 0))
        kuota = int(data.get("kuota", 20))
    except (TypeError, ValueError):
        return jsonify({"error": "Biaya dan kuota harus berupa angka bulat."}), 400

    status = str(data.get("status", "berjalan")).strip().lower()
    if status not in {"dibuka", "berjalan", "selesai"}:
        status = "berjalan"

    if not kode or not nama or biaya < 0 or kuota < 1:
        return jsonify({
            "error": "Kode batch dan nama kelas wajib diisi, biaya >= 0, kuota minimal 1."
        }), 400
    if KelasBatch.query.filter_by(kode_batch=kode).first():
        return jsonify({"error": f"Kode batch {kode} sudah terdaftar."}), 409

    batch = KelasBatch(
        kode_batch=kode,
        nama_kelas=nama,
        biaya=biaya,
        kuota=kuota,
        status=status,
    )
    db.session.add(batch)
    db.session.commit()
    return jsonify(batch.to_dict()), 201


@erp_bp.post("/peserta")
@jwt_required()
def tambah_peserta():
    data = _ambil_json()
    try:
        batch_id = int(data.get("batch_id", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Pilih batch kelas yang valid."}), 400

    nama = str(data.get("nama", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    nomor_hp = str(data.get("nomor_hp", "-")).strip() or "-"
    buat_tagihan_awal = bool(data.get("buat_tagihan_awal", True))
    jatuh_tempo = str(data.get("jatuh_tempo", "2027-01-15")).strip() or "2027-01-15"

    if not nama or "@" not in email:
        return jsonify({"error": "Nama peserta dan email yang valid wajib diisi."}), 400

    batch = db.session.get(KelasBatch, batch_id)
    if not batch:
        return jsonify({"error": "Batch kelas tidak ditemukan."}), 404
    if len(batch.peserta_list) >= batch.kuota:
        return jsonify({"error": f"Kuota batch {batch.kode_batch} sudah penuh."}), 409

    peserta = PesertaKursus(
        batch_id=batch.id,
        nama=nama,
        email=email,
        nomor_hp=nomor_hp,
        status_aktif="aktif",
    )
    db.session.add(peserta)
    db.session.flush()

    invoice_dibuat = None
    if buat_tagihan_awal and batch.biaya > 0:
        inv = TagihanPembayaran(
            nomor_invoice=_nomor_invoice_berikutnya(),
            peserta_id=peserta.id,
            keterangan=f"Biaya Kursus {batch.kode_batch}",
            nominal=batch.biaya,
            nominal_terbayar=0,
            status="belum_bayar",
            jatuh_tempo=jatuh_tempo,
            metode_bayar="-",
        )
        db.session.add(inv)
        db.session.flush()
        invoice_dibuat = inv.to_dict()

    db.session.commit()
    return jsonify({
        "peserta": peserta.to_dict(),
        "tagihan_awal": invoice_dibuat,
    }), 201


@erp_bp.post("/tagihan")
@jwt_required()
def buat_tagihan():
    data = _ambil_json()
    try:
        peserta_id = int(data.get("peserta_id", 0))
        nominal = int(data.get("nominal", 0))
        nominal_terbayar = int(data.get("nominal_terbayar", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "ID peserta dan nominal harus berupa angka."}), 400

    keterangan = str(data.get("keterangan", "")).strip()
    jatuh_tempo = str(data.get("jatuh_tempo", "")).strip()
    metode_bayar = str(data.get("metode_bayar", "-")).strip() or "-"

    if not keterangan or not jatuh_tempo or nominal <= 0 or nominal_terbayar < 0:
        return jsonify({
            "error": "Keterangan, tanggal jatuh tempo, dan nominal > 0 wajib diisi."
        }), 400

    peserta = db.session.get(PesertaKursus, peserta_id)
    if not peserta:
        return jsonify({"error": "Data peserta tidak ditemukan."}), 404

    terbayar_bersih = min(nominal_terbayar, nominal)
    inv = TagihanPembayaran(
        nomor_invoice=_nomor_invoice_berikutnya(),
        peserta_id=peserta.id,
        keterangan=keterangan,
        nominal=nominal,
        nominal_terbayar=terbayar_bersih,
        status=hitung_status_tagihan(nominal, terbayar_bersih),
        jatuh_tempo=jatuh_tempo,
        metode_bayar=metode_bayar if terbayar_bersih > 0 else "-",
    )
    db.session.add(inv)
    db.session.commit()
    return jsonify(inv.to_dict()), 201


@erp_bp.patch("/tagihan/<int:tagihan_id>/bayar")
@jwt_required()
def catat_pembayaran(tagihan_id: int):
    inv = db.session.get(TagihanPembayaran, tagihan_id)
    if not inv:
        return jsonify({"error": "Data tagihan tidak ditemukan."}), 404

    data = _ambil_json()
    try:
        nominal_bayar = int(data.get("nominal_bayar", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Nominal pembayaran harus berupa angka."}), 400

    metode = str(data.get("metode_bayar", "Transfer Bank")).strip() or "Transfer Bank"
    if nominal_bayar <= 0:
        return jsonify({"error": "Nominal pembayaran harus lebih dari 0."}), 400

    sisa = max(inv.nominal - inv.nominal_terbayar, 0)
    if sisa == 0:
        return jsonify({"error": "Tagihan ini sudah lunas."}), 400

    inv.nominal_terbayar = min(inv.nominal, inv.nominal_terbayar + nominal_bayar)
    inv.metode_bayar = metode
    inv.sinkronkan_status()
    db.session.commit()
    return jsonify(inv.to_dict())


@erp_bp.delete("/tagihan/<int:tagihan_id>")
@jwt_required()
def hapus_tagihan(tagihan_id: int):
    inv = db.session.get(TagihanPembayaran, tagihan_id)
    if not inv:
        return jsonify({"error": "Data tagihan tidak ditemukan."}), 404
    db.session.delete(inv)
    db.session.commit()
    return jsonify({"pesan": "Tagihan berhasil dihapus."})


@erp_bp.post("/contoh-data")
@jwt_required()
def isi_contoh_latihan():
    """Mengisi data latihan berlabel eksplisit [Contoh] bila tabel ERP masih kosong."""
    if KelasBatch.query.count() > 0:
        return jsonify({
            "pesan": "Data ERP sudah berisi data, tidak perlu memuat data contoh lagi.",
            "dibuat": False,
        })

    b1 = KelasBatch(
        kode_batch="PY-AI-B01",
        nama_kelas="Python Fullstack AI Engineer (Contoh Batch 1)",
        biaya=2500000,
        kuota=15,
        status="berjalan",
    )
    b2 = KelasBatch(
        kode_batch="WEB-NEXT-B02",
        nama_kelas="Next.js & TypeScript Fundamental (Contoh Batch 2)",
        biaya=1500000,
        kuota=12,
        status="dibuka",
    )
    db.session.add_all([b1, b2])
    db.session.flush()

    p1 = PesertaKursus(
        batch_id=b1.id,
        nama="Raka Pratama (Contoh)",
        email="raka.latihan@contoh.id",
        nomor_hp="0812-1111-0001",
        status_aktif="aktif",
    )
    p2 = PesertaKursus(
        batch_id=b1.id,
        nama="Nadia Putri (Contoh)",
        email="nadia.latihan@contoh.id",
        nomor_hp="0812-1111-0002",
        status_aktif="aktif",
    )
    p3 = PesertaKursus(
        batch_id=b2.id,
        nama="Dimas Saputra (Contoh)",
        email="dimas.latihan@contoh.id",
        nomor_hp="0812-1111-0003",
        status_aktif="aktif",
    )
    db.session.add_all([p1, p2, p3])
    db.session.flush()

    inv1 = TagihanPembayaran(
        nomor_invoice="INV-KS-0001",
        peserta_id=p1.id,
        keterangan="Pelunasan Penuh PY-AI-B01",
        nominal=2500000,
        nominal_terbayar=2500000,
        status="lunas",
        jatuh_tempo="2026-12-10",
        metode_bayar="QRIS",
    )
    inv2 = TagihanPembayaran(
        nomor_invoice="INV-KS-0002",
        peserta_id=p2.id,
        keterangan="Cicilan Bertahap PY-AI-B01 (2x Rp1.250.000)",
        nominal=2500000,
        nominal_terbayar=1250000,
        status="cicilan",
        jatuh_tempo="2027-01-10",
        metode_bayar="Transfer Bank",
    )
    inv3 = TagihanPembayaran(
        nomor_invoice="INV-KS-0003",
        peserta_id=p3.id,
        keterangan="Tagihan Pendaftaran WEB-NEXT-B02",
        nominal=1500000,
        nominal_terbayar=0,
        status="belum_bayar",
        jatuh_tempo="2027-01-05",
        metode_bayar="-",
    )
    db.session.add_all([inv1, inv2, inv3])
    db.session.commit()
    return jsonify({
        "pesan": "Data contoh latihan ERP berhasil dimuat.",
        "dibuat": True,
    }), 201


@erp_bp.post("/analisis-ai")
@jwt_required()
@batasi_request
def analisis_ai():
    """Asisten LLM khusus menganalisis data ERP live & mencatat pemakaian kuota token harian."""
    user_id = int(get_jwt_identity())
    data = _ambil_json()
    pertanyaan = str(
        data.get(
            "pertanyaan",
            "Buat ringkasan eksekutif kondisi kelas, pemasukan, dan tindak lanjut tagihan saat ini.",
        )
    ).strip()
    maks_panjang = current_app.config["MAKS_PANJANG_PESAN"]
    if not pertanyaan:
        return jsonify({"error": "Pertanyaan analisis wajib diisi."}), 400
    if len(pertanyaan) > maks_panjang:
        return jsonify({
            "error": f"Pertanyaan terlalu panjang (maksimal {maks_panjang} karakter)."
        }), 400

    batas_harian = current_app.config["BATAS_TOKEN_HARIAN"]
    terpakai = token_terpakai_hari_ini(user_id)
    if terpakai >= batas_harian:
        return jsonify({
            "error": "Jatah token harian Anda sudah habis. Coba lagi besok.",
            "token_terpakai": terpakai,
            "batas_harian": batas_harian,
        }), 429

    try:
        jawaban, total_token, data_erp = analisis_erp_dengan_llm(pertanyaan)
    except LLMError as e:
        return jsonify({"error": e.pesan}), e.status

    # Catat ke riwayat percakapan khusus "Log Analisis ERP" agar kuota token harian tercatat akurat
    log_conv = (
        Conversation.query.filter_by(user_id=user_id, judul="Analisis Operasional ERP")
        .order_by(Conversation.id.desc())
        .first()
    )
    if not log_conv:
        log_conv = Conversation(user_id=user_id, judul="Analisis Operasional ERP")
        db.session.add(log_conv)
        db.session.flush()

    db.session.add(Message(conversation_id=log_conv.id, role="user", content=f"[ERP] {pertanyaan}"))
    db.session.add(
        Message(
            conversation_id=log_conv.id,
            role="assistant",
            content=jawaban,
            total_token=total_token,
        )
    )
    db.session.commit()

    api_key = current_app.config.get("DEEPSEEK_API_KEY", "")
    model_aktif = current_app.config.get("MODEL_LLM", "deepseek-chat") if api_key else "demo"
    return jsonify({
        "pertanyaan": pertanyaan,
        "jawaban": jawaban,
        "mode_llm": model_aktif,
        "ringkasan_erp": data_erp["ringkasan"],
        "pemakaian": {
            "token_request_ini": total_token,
            "token_hari_ini": terpakai + total_token,
            "batas_harian": batas_harian,
        },
    })
