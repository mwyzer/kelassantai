# ============================================================
#  routes/chat.py — LAPISAN HTTP (Route / Controller)
# ------------------------------------------------------------
#  Tugas file ini:
#    1. Menerima request dari luar (Postman, browser, frontend)
#    2. Memvalidasi input
#    3. Memanggil service (services/llm.py)
#    4. Mengembalikan response JSON + status code yang tepat
#
#  File ini TIDAK berisi logika AI — itu urusan service.
#
#  Endpoint:
#    GET  /          → info cara pakai API & daftar mode/endpoint
#    POST /chat      → semua mode: {"pesan": "...", "mode": "guru"|"formal"|"sentimen"|"biodata"}
#                      (bisa pakai key "mode" atau "persona", opsional)
#    POST /guru      → Teknik A (Guru Python): {"pesan": "..."}
#    POST /sentimen  → Teknik B (Few-Shot)   : {"kalimat": "..."}
#    POST /biodata   → Teknik C (JSON)       : {"teks": "..."}
#
#  Dipakai oleh: app.py (didaftarkan lewat register_blueprint)
# ============================================================
import json

from flask import Blueprint, jsonify, request

import config
from services.llm import (  # logika AI ada di service
    ekstrak_biodata,
    sentimen_few_shot,
    tanya_guru,
    tanya_llm,
)

# ------------------------------------------------------------
# BLUEPRINT = kumpulan route yang bisa "ditempel" ke aplikasi.
# Nanti di app.py:  app.register_blueprint(chat_bp)
# ------------------------------------------------------------
chat_bp = Blueprint("chat", __name__)


def _rapihkan_biodata(hasil):
    """Memastikan output biodata selalu rapi dengan 4 key standar:
    nama, kecamatan, kota, dan hobi (list).
    """
    if not isinstance(hasil, dict):
        return {"nama": None, "kecamatan": None, "kota": None, "hobi": []}

    hobi = hasil.get("hobi")
    if isinstance(hobi, str):
        hobi = [hobi.strip()] if hobi.strip() else []
    elif not isinstance(hobi, list):
        hobi = []

    return {
        "nama": hasil.get("nama"),
        "kecamatan": hasil.get("kecamatan"),
        "kota": hasil.get("kota"),
        "hobi": hobi,
    }


@chat_bp.route("/")
def beranda():
    """GET / — halaman info, memastikan server hidup."""
    return jsonify({
        "pesan": "API Chat AI — Kelas Santai (Modul 2)",
        "mode_default": config.PERSONA_DEFAULT,
        "mode_tersedia": list(config.PERSONA),
        "endpoint": {
            "POST /chat": {
                "pesan": "Apa itu list?",
                "mode": "guru | formal | sentimen | biodata",
            },
            "POST /guru": {"pesan": "Apa itu variabel di Python?"},
            "POST /sentimen": {"kalimat": "Pelayanannya cepat dan ramah!"},
            "POST /biodata": {
                "teks": "Halo, saya Budi tinggal di Kecamatan Coblong, Bandung, hobi ngoding."
            },
        },
    })


# ============================================================
#  ENDPOINT UNIVERSAL — MENDUKUNG SEMUA MODE DI config.PERSONA
# ============================================================
@chat_bp.route("/chat", methods=["POST"])
def chat():
    """POST /chat — meneruskan pesan user ke LLM sesuai mode/persona.

    Mode yang didukung: formal, guru, sentimen, biodata.
    Status code:
      200 → berhasil, berisi {"balasan": ..., "mode": "..."}
      400 → input salah ('pesan' kosong, atau mode/persona tidak dikenal)
      502 → gagal menghubungi LLM atau JSON dari mode 'biodata' tidak valid
    """
    data = request.get_json(silent=True)

    # Validasi: body harus ada & field 'pesan' tidak boleh kosong.
    if not data or not str(data.get("pesan", "")).strip():
        return jsonify({"error": "field 'pesan' wajib diisi"}), 400

    # Terima key "mode" maupun "persona" (opsional, default dari config.py).
    if "mode" in data:
        mode = data["mode"]
    elif "persona" in data:
        mode = data["persona"]
    else:
        mode = config.PERSONA_DEFAULT

    if mode not in config.PERSONA:
        return jsonify({
            "error": f"mode '{mode}' tidak dikenal",
            "mode_tersedia": list(config.PERSONA),
        }), 400

    try:
        balasan = tanya_llm(data["pesan"], mode)
        if mode == "biodata":
            balasan = _rapihkan_biodata(balasan)
        return jsonify({"balasan": balasan, "mode": mode, "persona": mode}), 200
    except json.JSONDecodeError as e:
        return jsonify({
            "error": "balasan LLM bukan JSON valid",
            "detail": str(e),
        }), 502
    except Exception as e:
        return jsonify({"error": "gagal menghubungi LLM", "detail": str(e)}), 502


# ============================================================
#  TEKNIK A — MODE GURU PYTHON (PERAN + GUARDRAIL)
# ============================================================
@chat_bp.route("/guru", methods=["POST"])
def guru():
    """POST /guru — menjawab pertanyaan pemrograman sebagai guru Python."""
    data = request.get_json(silent=True)

    if not data or not str(data.get("pesan", "")).strip():
        return jsonify({"error": "field 'pesan' wajib diisi"}), 400

    try:
        balasan = tanya_guru(data["pesan"])
        return jsonify({"balasan": balasan, "mode": "guru"}), 200
    except Exception as e:
        return jsonify({"error": "gagal menghubungi LLM", "detail": str(e)}), 502


# ============================================================
#  TEKNIK B — MODE SENTIMEN (FEW-SHOT)
# ============================================================
@chat_bp.route("/sentimen", methods=["POST"])
def sentimen():
    """POST /sentimen — mengklasifikasikan sentimen menjadi POSITIF/NEGATIF/NETRAL."""
    data = request.get_json(silent=True)

    if not data or not str(data.get("kalimat", "")).strip():
        return jsonify({"error": "field 'kalimat' wajib diisi"}), 400

    try:
        hasil = sentimen_few_shot(data["kalimat"])
        return jsonify({"kalimat": data["kalimat"], "sentimen": hasil, "mode": "sentimen"}), 200
    except Exception as e:
        return jsonify({"error": "gagal menghubungi LLM", "detail": str(e)}), 502


# ============================================================
#  TEKNIK C — MODE BIODATA (OUTPUT JSON + PARSING)
# ============================================================
@chat_bp.route("/biodata", methods=["POST"])
def biodata():
    """POST /biodata — mengekstrak nama, kecamatan, kota, dan hobi (list) menjadi JSON."""
    data = request.get_json(silent=True)

    if not data or not str(data.get("teks", "")).strip():
        return jsonify({"error": "field 'teks' wajib diisi"}), 400

    try:
        hasil = _rapihkan_biodata(ekstrak_biodata(data["teks"]))
        return jsonify({"biodata": hasil, "mode": "biodata"}), 200
    except json.JSONDecodeError as e:
        return jsonify({
            "error": "balasan LLM bukan JSON valid",
            "detail": str(e),
        }), 502
    except Exception as e:
        return jsonify({"error": "gagal menghubungi LLM", "detail": str(e)}), 502