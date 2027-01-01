"""Model ERP Lembaga Kursus: KelasBatch, PesertaKursus, dan TagihanPembayaran."""
from ..extensions import db
from .user import sekarang


class KelasBatch(db.Model):
    __tablename__ = "erp_batches"

    id = db.Column(db.Integer, primary_key=True)
    kode_batch = db.Column(db.String(30), unique=True, nullable=False)
    nama_kelas = db.Column(db.String(150), nullable=False)
    biaya = db.Column(db.Integer, nullable=False, default=0)
    kuota = db.Column(db.Integer, nullable=False, default=20)
    status = db.Column(db.String(20), nullable=False, default="berjalan")
    dibuat_pada = db.Column(db.DateTime, default=sekarang)

    peserta_list = db.relationship(
        "PesertaKursus",
        backref="batch",
        cascade="all, delete-orphan",
        order_by="PesertaKursus.id",
    )

    def to_dict(self):
        jumlah = len(self.peserta_list)
        return {
            "id": self.id,
            "kode_batch": self.kode_batch,
            "nama_kelas": self.nama_kelas,
            "biaya": self.biaya,
            "kuota": self.kuota,
            "jumlah_peserta": jumlah,
            "sisa_kuota": max(self.kuota - jumlah, 0),
            "status": self.status,
            "dibuat_pada": self.dibuat_pada.isoformat(),
        }


class PesertaKursus(db.Model):
    __tablename__ = "erp_students"

    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(db.Integer, db.ForeignKey("erp_batches.id"), nullable=False)
    nama = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    nomor_hp = db.Column(db.String(30), nullable=False, default="-")
    status_aktif = db.Column(db.String(20), nullable=False, default="aktif")
    dibuat_pada = db.Column(db.DateTime, default=sekarang)

    tagihan_list = db.relationship(
        "TagihanPembayaran",
        backref="peserta",
        cascade="all, delete-orphan",
        order_by="TagihanPembayaran.id",
    )

    def to_dict(self):
        total_tagihan = sum(t.nominal for t in self.tagihan_list)
        total_terbayar = sum(t.nominal_terbayar for t in self.tagihan_list)
        return {
            "id": self.id,
            "batch_id": self.batch_id,
            "kode_batch": self.batch.kode_batch if self.batch else "-",
            "nama_kelas": self.batch.nama_kelas if self.batch else "-",
            "nama": self.nama,
            "email": self.email,
            "nomor_hp": self.nomor_hp,
            "status_aktif": self.status_aktif,
            "total_tagihan": total_tagihan,
            "total_terbayar": total_terbayar,
            "sisa_tagihan": max(total_tagihan - total_terbayar, 0),
            "dibuat_pada": self.dibuat_pada.isoformat(),
        }


def hitung_status_tagihan(nominal: int, nominal_terbayar: int) -> str:
    if nominal_terbayar <= 0:
        return "belum_bayar"
    if nominal_terbayar < nominal:
        return "cicilan"
    return "lunas"


class TagihanPembayaran(db.Model):
    __tablename__ = "erp_invoices"

    id = db.Column(db.Integer, primary_key=True)
    nomor_invoice = db.Column(db.String(40), unique=True, nullable=False)
    peserta_id = db.Column(db.Integer, db.ForeignKey("erp_students.id"), nullable=False)
    keterangan = db.Column(db.String(160), nullable=False)
    nominal = db.Column(db.Integer, nullable=False)
    nominal_terbayar = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="belum_bayar")
    jatuh_tempo = db.Column(db.String(20), nullable=False)
    metode_bayar = db.Column(db.String(40), nullable=False, default="-")
    dibuat_pada = db.Column(db.DateTime, default=sekarang)

    def sinkronkan_status(self) -> None:
        self.status = hitung_status_tagihan(self.nominal, self.nominal_terbayar)

    def to_dict(self):
        peserta = self.peserta
        batch = peserta.batch if peserta else None
        return {
            "id": self.id,
            "nomor_invoice": self.nomor_invoice,
            "peserta_id": self.peserta_id,
            "nama_peserta": peserta.nama if peserta else "-",
            "kode_batch": batch.kode_batch if batch else "-",
            "nama_kelas": batch.nama_kelas if batch else "-",
            "keterangan": self.keterangan,
            "nominal": self.nominal,
            "nominal_terbayar": self.nominal_terbayar,
            "sisa_tagihan": max(self.nominal - self.nominal_terbayar, 0),
            "status": hitung_status_tagihan(self.nominal, self.nominal_terbayar),
            "jatuh_tempo": self.jatuh_tempo,
            "metode_bayar": self.metode_bayar,
            "dibuat_pada": self.dibuat_pada.isoformat(),
        }
