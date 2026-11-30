from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db


class Kategori(db.Model):
    __tablename__ = "kategori"

    idKategori: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    namaKategori: Mapped[str] = mapped_column(String(100))
    deskripsi: Mapped[str] = mapped_column(String(255))
    createdAt: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updatedAt: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )

    def info(self) -> dict:
        return {
            "idKategori": self.idKategori,
            "namaKategori": self.namaKategori,
            "deskripsi": self.deskripsi,
            "createdAt": self.createdAt.isoformat() if self.createdAt else None,
            "updatedAt": self.updatedAt.isoformat() if self.updatedAt else None,
        }
