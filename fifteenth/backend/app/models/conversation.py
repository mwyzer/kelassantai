"""Model Conversation dan Message untuk riwayat chat multi-turn."""
from ..extensions import db
from .user import sekarang


class Conversation(db.Model):
    __tablename__ = "conversations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    judul = db.Column(db.String(150), default="Percakapan baru")
    dibuat_pada = db.Column(db.DateTime, default=sekarang)

    messages = db.relationship(
        "Message",
        backref="conversation",
        cascade="all, delete-orphan",
        order_by="Message.id",
    )

    def to_dict(self):
        return {
            "id": self.id,
            "judul": self.judul,
            "jumlah_pesan": len(self.messages),
            "dibuat_pada": self.dibuat_pada.isoformat(),
        }


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(
        db.Integer, db.ForeignKey("conversations.id"), nullable=False
    )
    role = db.Column(db.String(20), nullable=False)   # "user" atau "assistant"
    content = db.Column(db.Text, nullable=False)
    total_token = db.Column(db.Integer, default=0)    # dicatat di pesan assistant
    dibuat_pada = db.Column(db.DateTime, default=sekarang)

    def to_dict(self):
        return {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "total_token": self.total_token,
            "dibuat_pada": self.dibuat_pada.isoformat(),
        }
