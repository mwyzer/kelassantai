from .extensions import db


class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    judul = db.Column(db.String(100), nullable=False)
    isi = db.Column(db.String(500), nullable=False)

    def to_dict(self):
        return {"id": self.id, "judul": self.judul, "isi": self.isi}
