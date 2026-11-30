def validasi_note(data):
    """Mengembalikan (True, None) bila valid, atau (False, pesan)."""
    if not data:
        return False, "body JSON kosong"
    if not str(data.get("judul", "")).strip():
        return False, "judul wajib diisi"
    if not str(data.get("isi", "")).strip():
        return False, "isi wajib diisi"
    return True, None
