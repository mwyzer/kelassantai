from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db


class User(db.Model):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    # PENTING: kolom ini menyimpan HASH, bukan password asli.
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    nama_lengkap: Mapped[str] = mapped_column(String(100), nullable=False)
    nomor_hp: Mapped[str] = mapped_column(String(15), nullable=False)
    alamat: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def info(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "nama_lengkap": self.nama_lengkap,
            "nomor_hp": self.nomor_hp,
            "alamat": self.alamat,
            "email": self.email,
        }
