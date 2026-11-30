"""Konfigurasi aplikasi: memuat .env dan menyusun setting Flask."""
import os
from pathlib import Path

from dotenv import load_dotenv

# .env di folder seventh/ (JANGAN commit .env ke GitHub!)
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
load_dotenv()


def build_database_uri() -> str:
    """Format: mysql+pymysql://user:password@host:port/nama_database"""
    db_user = os.getenv("DBUSER")
    db_host = os.getenv("DBHOST")
    db_port = os.getenv("DBPORT")
    db_name = os.getenv("DBNAME")
    if db_user and db_host and db_port and db_name:
        db_pass = os.getenv("DBPASS", "")
        return f"mysql+pymysql://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"
    return os.getenv("DATABASE_URL", "mysql+pymysql://root:@localhost:3306/fullstack")


class Config:
    SQLALCHEMY_DATABASE_URI = build_database_uri()
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    # Kunci rahasia penandatangan token JWT (nilai default hanya untuk belajar)
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "rahasia-kelas-santai")
