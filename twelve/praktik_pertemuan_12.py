# ============================================================
#  PRAKTIK PERTEMUAN 12 — Prompt Engineering
#  Menyusun prompt agar jawaban AI berkualitas & konsisten
#  Course : Python Fullstack AI Engineer — Kelas Santai  (MODUL 2)
#  Cara menjalankan :
#    1) venv + pip install flask openai python-dotenv flask-cors
#    2) .env berisi: DEEPSEEK_API_KEY=sk-xxxx
#    3) python praktik_pertemuan_12.py
#    4) Uji endpoint dengan Postman / Thunder Client
# ------------------------------------------------------------
#  Pertemuan 11: kita bisa MEMANGGIL LLM.
#  Pertemuan 12: kita belajar BERBICARA yang benar padanya —
#  prompt yang jelas menghasilkan jawaban yang jauh lebih baik.
#
#  4 TEKNIK yang dipraktikkan di file ini:
#    A. Peran + instruksi jelas (system prompt yang baik)
#    B. Few-shot (memberi contoh input->output)
#    C. Mengatur FORMAT output (mis. JSON) + parsing-nya
#    D. Batasan & penanganan "di luar topik"
# ============================================================

import os
import json
from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
)
MODEL = "deepseek-chat"


def panggil(messages, temperature=0.5):
    """Helper: kirim messages, kembalikan teks balasan."""
    resp = client.chat.completions.create(
        model=MODEL, messages=messages, temperature=temperature
    )
    return resp.choices[0].message.content


# ============================================================
#  TEKNIK A — PERAN + INSTRUKSI JELAS
# ============================================================
# Bandingkan: prompt kabur vs prompt jelas menghasilkan kualitas
# jawaban yang sangat berbeda. system prompt yang baik memuat:
# PERAN, TUGAS, GAYA, dan BATASAN.
SYSTEM_GURU = (
    "Kamu guru Python untuk pemula di Kelas Santai. "
    "Tugas: menjelaskan konsep dengan bahasa sederhana & 1 analogi "
    "sehari-hari. Gaya: ramah, singkat (maks 4 kalimat), Bahasa "
    "Indonesia. Jika ditanya di luar topik pemrograman, tolak sopan."
)


# ============================================================
#  TEKNIK B — FEW-SHOT (memberi contoh)
# ============================================================
# Memberi 1-3 contoh input->output membantu AI meniru pola yang
# kita mau (mis. gaya klasifikasi sentimen).
def sentimen_few_shot(kalimat):
    messages = [
        {"role": "system", "content":
         "Klasifikaslikan sentimen menjadi satu kata: POSITIF, NEGATIF, atau NETRAL."},
        # contoh-contoh (few-shot):
        {"role": "user", "content": "Pelayanannya cepat dan ramah!"},
        {"role": "assistant", "content": "POSITIF"},
        {"role": "user", "content": "Paket datang telat dan rusak."},
        {"role": "assistant", "content": "NEGATIF"},
        {"role": "user", "content": "Harganya standar saja."},
        {"role": "assistant", "content": "NETRAL"},
        # input sebenarnya:
        {"role": "user", "content": kalimat},
    ]
    return panggil(messages, temperature=0)   # 0 = konsisten


# ============================================================
#  TEKNIK C — MENGATUR FORMAT OUTPUT (JSON) + PARSING
# ============================================================
# Untuk aplikasi, kita sering butuh output TERSTRUKTUR (bukan
# paragraf). Minta AI membalas JSON, lalu parse dengan json.loads.
def ekstrak_biodata(teks):
    messages = [
        {"role": "system", "content":
         "Ekstrak data dari teks user. Balas HANYA JSON valid dengan "
         "key: nama, kota, hobi (list). Tanpa penjelasan, tanpa ```."},
        {"role": "user", "content": teks},
    ]
    hasil = panggil(messages, temperature=0)
    # AI kadang membungkus dengan ```json ... ``` — bersihkan dulu.
    hasil = hasil.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(hasil)   # ubah string JSON -> dict Python


# ============================================================
#  APLIKASI FLASK — mendemokan tiap teknik sebagai endpoint
# ============================================================
app = Flask(__name__)
CORS(app)


@app.route("/")
def beranda():
    return jsonify({"pesan": "Demo Prompt Engineering — Kelas Santai",
                    "endpoint": ["POST /guru", "POST /sentimen", "POST /biodata"]})


# TEKNIK A + D: guru Python dengan peran & batasan
@app.route("/guru", methods=["POST"])
def guru():
    data = request.get_json(silent=True)
    if not data or not str(data.get("pertanyaan", "")).strip():
        return jsonify({"error": "'pertanyaan' wajib"}), 400
    try:
        jawaban = panggil([
            {"role": "system", "content": SYSTEM_GURU},
            {"role": "user", "content": data["pertanyaan"]},
        ], temperature=0.5)
        return jsonify({"jawaban": jawaban}), 200
    except Exception as e:
        return jsonify({"error": "gagal ke LLM", "detail": str(e)}), 502


# TEKNIK B: klasifikasi sentimen (few-shot)
@app.route("/sentimen", methods=["POST"])
def sentimen():
    data = request.get_json(silent=True)
    if not data or not str(data.get("kalimat", "")).strip():
        return jsonify({"error": "'kalimat' wajib"}), 400
    try:
        return jsonify({"sentimen": sentimen_few_shot(data["kalimat"])}), 200
    except Exception as e:
        return jsonify({"error": "gagal ke LLM", "detail": str(e)}), 502


# TEKNIK C: ekstraksi biodata jadi JSON terstruktur
@app.route("/biodata", methods=["POST"])
def biodata():
    data = request.get_json(silent=True)
    if not data or not str(data.get("teks", "")).strip():
        return jsonify({"error": "'teks' wajib"}), 400
    try:
        return jsonify(ekstrak_biodata(data["teks"])), 200
    except json.JSONDecodeError:
        # AI tidak selalu patuh 100% — tangani bila JSON gagal di-parse.
        return jsonify({"error": "AI tidak mengembalikan JSON valid"}), 500
    except Exception as e:
        return jsonify({"error": "gagal ke LLM", "detail": str(e)}), 502


if __name__ == "__main__":
    app.run(debug=True)


# ============================================================
#  CARA MENGUJI (Postman / Thunder Client)
# ------------------------------------------------------------
#  POST /guru      {"pertanyaan": "Apa itu list di Python?"}
#  POST /sentimen  {"kalimat": "Kelasnya seru banget!"}   -> "POSITIF"
#  POST /biodata   {"teks": "Aku Budi dari Bandung, suka ngoding & futsal"}
#                  -> {"nama":"Budi","kota":"Bandung","hobi":["ngoding","futsal"]}
#  Coba /guru dengan pertanyaan di luar topik -> AI menolak sopan (batasan).
# ------------------------------------------------------------
#  PRINSIP PROMPT YANG BAIK (ringkas):
#   1. Beri PERAN & KONTEKS ("Kamu guru Python untuk pemula...")
#   2. Instruksi SPESIFIK & terukur ("maks 4 kalimat", "balas JSON")
#   3. Beri CONTOH bila polanya penting (few-shot)
#   4. Tentukan FORMAT output yang diinginkan
#   5. Beri BATASAN (apa yang tidak boleh / cara menolak)
#   6. Atur temperature: rendah=konsisten, tinggi=kreatif
# ------------------------------------------------------------
# TUGAS MANDIRI (file baru: prompt_lab.py)
# ------------------------------------------------------------
#  Buat 1 aplikasi Flask dengan MINIMAL 2 endpoint yang masing-masing
#  menerapkan teknik prompt berbeda, contoh:
#    - /ringkas : meringkas teks panjang jadi 3 poin (atur format)
#    - /kategori: klasifikasi teks ke kategori tetap (few-shot)
#  ATAU tema bebas lain, asal menunjukkan: peran jelas, batasan,
#  dan salah satunya output terstruktur (JSON) yang di-parse.
#  Wajib: validasi (400), try/except (502), .env, requirements.txt.
#  Kumpulkan folder/zip atau link GitHub via LMS sebelum Pertemuan 13.
# ============================================================
