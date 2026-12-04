
from app.extensions import db

class Task(db.Model):
    id = db.Column(
        db.Integer,
        primary_key=True
    )

    judul = db.Column(
        db.String(120),
        nullable=False
    )

    selesai = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    def to_dict(self):
        return {
            "id": self.id,
            "judul": self.judul,
            "selesai": self.selesai
        }