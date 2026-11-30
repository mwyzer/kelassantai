"""
=====================================================================
 PYTHON FULLSTACK AI ENGINEER — Kelas Santai (kelas.kelasantai.online)
 Modul 4 — Deployment
 Pertemuan 30 : FINAL PROJECT, MONITORING & CAREER PATH
=====================================================================
 File ini adalah ASISTEN SIAP RILIS. Taruh di AKAR repository
 santai-ai (sejajar backend/, frontend/, compose.yaml dari P29).

 Aplikasi sudah live (P28) dan ter-deploy otomatis (P29). Pertanyaan
 hari ini: kalau besok database rusak, sertifikat kedaluwarsa, atau
 disk penuh — siapa yang tahu lebih dulu, Anda atau pengguna?

   BACKUP      ops/backup.sh      pg_dump harian, rotasi 14 hari
               ops/pulihkan.sh    --latihan: pulihkan ke database
                                  SEMENTARA, hitung baris, hapus lagi
   MONITORING  --pantau DOMAIN    cek HTTPS, sertifikat, /api/health
                                  (+ --lokal: disk, RAM, container, backup)
               cron (tiap 5 menit, di server)  + GitHub Actions
               (tiap 30 menit, DARI LUAR server) + notifikasi HP (ntfy)
   LOG         --ringkas-log      jumlah permintaan, 4xx/5xx, endpoint
                                  paling lambat, baris ERROR (24 jam)
   KEAMANAN    ops/nginx-keamanan.conf   header HSTS, nosniff, dst.
               ops/daemon.json            rotasi log Docker
   PORTOFOLIO  --buat readme      kerangka README dari isi repository
   CHECKLIST   --periksa-akhir    enam bagian: HTTPS, header, rahasia,
                                  backup, monitoring, portofolio

 Hanya memakai library bawaan Python (tidak perlu pip install).
 Berjalan di Python 3.10+ (server Ubuntu, laptop, runner GitHub).

 PERINTAH
   --panduan
   --buat semua|header-nginx|backup|pulihkan|cron|log-docker|
          workflow-pantau|readme  [--domain D --user U --folder F --keluaran .]
   --pantau DOMAIN [--api A] [--lokal] [--diam] [--batas-hari 10]
   --ringkas-log [FILE | -] [--sejak 24h]
   --periksa-akhir [FOLDER] --domain D
   --uji

 CONTOH
   python3 praktik_pertemuan_30.py --buat semua --domain santai.contoh.id --keluaran .
   python3 praktik_pertemuan_30.py --pantau santai.contoh.id
   python3 praktik_pertemuan_30.py --periksa-akhir . --domain santai.contoh.id
=====================================================================
"""

import argparse
import gzip
import http.client
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DASAR = Path(__file__).resolve().parent
NAMA_BERKAS = Path(__file__).name

DOMAIN_CONTOH = "santai.domain-anda.id"
USER_CONTOH = "budi"
NAMA_PROYEK = "santai"          # proyek docker compose (Pertemuan 29)
PORT_FRONTEND, PORT_BACKEND = 3000, 5000

BATAS_HARI_SERTIFIKAT = 10       # Certbot memperbarui jauh sebelum ini; < 10 hari = pembaruan macet
BATAS_DISK_PERSEN = 85
BATAS_UMUR_CADANGAN_JAM = 26     # cadangan harian + kelonggaran 2 jam
BATAS_UMUR_LATIHAN_HARI = 35     # latihan pulih mingguan; sebulan tanpa latihan = peringatan
SIMPAN_HARI = 14
POLA_CADANGAN = "santai-*.sql.gz"
TANDA_DUMP_LENGKAP = b"PostgreSQL database dump complete"


# =====================================================================
# 1. ALAT KECIL (sama dengan Pertemuan 27-29)
# =====================================================================
OK, PERINGATAN, GAGAL, INFO = "OK", "PERINGATAN", "GAGAL", "INFO"
SIMBOL = {OK: "[ OK ]", PERINGATAN: "[ !! ]", GAGAL: "[GAGAL]", INFO: "[INFO]"}


class Laporan:
    """Kumpulan hasil pemeriksaan. Bisa langsung dicetak, atau disimpan
    dulu (mode --diam) lalu dicetak hanya bila keadaan berubah."""

    def __init__(self, cetak_langsung=True):
        self.butir = []
        self.cetak_langsung = cetak_langsung

    def catat(self, status, pesan, saran=None):
        self.butir.append((status, pesan, saran))
        if self.cetak_langsung:
            cetak_butir(status, pesan, saran)
        return status

    def judul(self, teks):
        if self.cetak_langsung:
            print(f"\n{teks}")

    def hitung(self, status):
        return sum(1 for s, _, _ in self.butir if s == status)

    def masalah(self):
        return [pesan for s, pesan, _ in self.butir if s == GAGAL]


def cetak_butir(status, pesan, saran=None):
    print(f" {SIMBOL[status]} {pesan}")
    if saran:
        print(f"         -> {saran}")


def jalankan(perintah, batas=60, folder=None, masukan=None):
    """(kode_keluar, keluaran) atau (None, pesan) bila programnya tidak ada."""
    if shutil.which(perintah[0]) is None:
        return None, f"{perintah[0]} tidak ditemukan"
    try:
        proses = subprocess.run(perintah, capture_output=True, text=True, timeout=batas, cwd=folder,
                                input=masukan)
    except subprocess.TimeoutExpired:
        return 1, "terlalu lama"
    return proses.returncode, (proses.stdout + proses.stderr).strip()


def baca_env(file):
    """Isi file .env (KUNCI=nilai) -> dict. Komentar dan baris kosong diabaikan."""
    hasil = {}
    file = Path(file)
    if not file.is_file():
        return hasil
    for baris in file.read_text(encoding="utf-8").splitlines():
        baris = baris.strip()
        if not baris or baris.startswith("#") or "=" not in baris:
            continue
        kunci, nilai = baris.split("=", 1)
        hasil[kunci.strip()] = nilai.strip().strip("\"'")
    return hasil


POLA_DOMAIN = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]$")


def rapikan_domain(teks):
    """'https://Santai.Contoh.id/' -> 'santai.contoh.id'. ValueError bila bukan nama domain."""
    domain = (teks or "").strip().lower()
    domain = re.sub(r"^[a-z]+://", "", domain).split("/")[0].split(":")[0].rstrip(".")
    if not POLA_DOMAIN.match(domain):
        raise ValueError(f"{teks!r} bukan nama domain yang sah (contoh: santai.contoh.id).")
    return domain


def folder_rumah():
    """Folder rumah pengguna ASLI, juga saat dijalankan dengan sudo."""
    asli = os.environ.get("SUDO_USER")
    if asli and os.geteuid() == 0:
        return Path("~" + asli).expanduser()
    return Path.home()


# =====================================================================
# 2. HTTP KECIL: satu permintaan, lengkap dengan info sertifikat
# =====================================================================
def minta(url, sambung_ke=None, konteks=None, batas=8, kepala=None):
    """GET satu alamat TANPA mengikuti redirect. Mengembalikan dict:
    status, kepala (huruf kecil), isi (bytes, maks 64 kB), ms, sertifikat, tls.
    sambung_ke: IP (str) atau {port: (ip, port)} — dipakai bila DNS belum
    mengarah ke server, dan oleh --uji (server tiruan di port acak).
    Melempar OSError/ssl.SSLError bila tidak tersambung."""
    bagian = urllib.parse.urlsplit(url)
    host, https = bagian.hostname, bagian.scheme == "https"
    port = bagian.port or (443 if https else 80)
    if isinstance(sambung_ke, dict):
        tujuan = sambung_ke.get(port, (host, port))
    elif sambung_ke:
        tujuan = (sambung_ke, port)
    else:
        tujuan = (host, port)
    jalur = (bagian.path or "/") + (f"?{bagian.query}" if bagian.query else "")
    mulai = time.monotonic()
    soket = socket.create_connection(tujuan, timeout=batas)
    sertifikat = tls = None
    sambungan = None
    try:
        if https:
            soket = (konteks or ssl.create_default_context()).wrap_socket(soket, server_hostname=host)
            sertifikat, tls = soket.getpeercert(), soket.version()
        sambungan = http.client.HTTPConnection(host, port, timeout=batas)
        sambungan.sock = soket
        sambungan.request("GET", jalur, headers={
            "Host": host if bagian.port is None else f"{host}:{port}",
            "User-Agent": f"santai-pantau/30 (+{NAMA_BERKAS})",
            "Accept-Encoding": "identity", **(kepala or {})})
        jawab = sambungan.getresponse()
        isi = jawab.read(65536)
        return {"status": jawab.status, "kepala": {k.lower(): v for k, v in jawab.getheaders()},
                "isi": isi, "ms": round((time.monotonic() - mulai) * 1000),
                "sertifikat": sertifikat, "tls": tls}
    finally:
        (sambungan or soket).close()


def sebab_gagal(galat):
    """Kalimat pendek untuk galat jaringan yang paling sering."""
    if isinstance(galat, ssl.SSLCertVerificationError):
        return f"sertifikat tidak sah ({galat.verify_message})"
    if isinstance(galat, socket.gaierror):
        return "nama domain tidak ditemukan (DNS)"
    if isinstance(galat, ConnectionRefusedError):
        return "sambungan ditolak (Nginx mati? port ditutup?)"
    if isinstance(galat, (socket.timeout, TimeoutError)):
        return "tidak menjawab (batas waktu habis)"
    return f"{galat.__class__.__name__}: {galat}"


def sisa_hari_sertifikat(sertifikat):
    if not sertifikat or "notAfter" not in sertifikat:
        return None
    return (ssl.cert_time_to_seconds(sertifikat["notAfter"]) - time.time()) / 86400


def penerbit(sertifikat):
    data = dict(x[0] for x in sertifikat.get("issuer", ())) if sertifikat else {}
    o, cn = data.get("organizationName"), data.get("commonName")
    if o and cn and cn.startswith(o):
        return cn
    return " ".join(v for v in (o, cn) if v) or "?"


# =====================================================================
# 3. --pantau : apakah aplikasi sehat SEKARANG?
# =====================================================================
def periksa_sertifikat(lap, nama, jawab, batas_hari):
    hari = sisa_hari_sertifikat(jawab.get("sertifikat"))
    if hari is None:
        return
    pesan = f"sertifikat {nama}: {hari:.0f} hari lagi ({penerbit(jawab['sertifikat'])}, {jawab['tls']})"
    if hari < batas_hari:
        lap.catat(GAGAL, pesan, "Pembaruan otomatis macet: sudo certbot renew --dry-run; "
                                "systemctl list-timers | grep certbot")
    else:
        lap.catat(OK, pesan)


def periksa_luar(lap, domain, api, sambung_ke=None, konteks=None, batas_hari=BATAS_HARI_SERTIFIKAT):
    """Pemeriksaan yang bisa dilakukan DARI MANA SAJA (laptop, server, GitHub).
    Mengembalikan {"frontend": jawab, "api": jawab} untuk dipakai ulang."""
    simpan = {}
    try:
        jawab = minta(f"https://{domain}/", sambung_ke, konteks)
        simpan["frontend"] = jawab
        if jawab["status"] == 200:
            lap.catat(OK, f"https://{domain}/ -> 200 ({jawab['ms']} ms)")
        else:
            lap.catat(GAGAL, f"https://{domain}/ -> {jawab['status']}",
                      "502 = Nginx hidup, container frontend tidak: docker compose ps")
        periksa_sertifikat(lap, domain, jawab, batas_hari)
    except (OSError, ssl.SSLError) as galat:
        lap.catat(GAGAL, f"https://{domain}/ : {sebab_gagal(galat)}")
    try:
        jawab = minta(f"http://{domain}/", sambung_ke, konteks)
        lokasi = jawab["kepala"].get("location", "")
        if jawab["status"] in (301, 308) and lokasi.startswith(f"https://{domain}"):
            lap.catat(OK, f"http://{domain}/ -> {jawab['status']} ke HTTPS")
        else:
            lap.catat(PERINGATAN, f"http://{domain}/ -> {jawab['status']} {lokasi}".rstrip(),
                      "Pengunjung lewat http:// harus dialihkan ke https:// (Certbot P28)")
    except (OSError, ssl.SSLError) as galat:
        lap.catat(PERINGATAN, f"http://{domain}/ : {sebab_gagal(galat)}")
    try:
        jawab = minta(f"https://{api}/api/health", sambung_ke, konteks)
        simpan["api"] = jawab
        try:
            data = json.loads(jawab["isi"]).get("data") or {}
        except ValueError:
            data = {}
        if jawab["status"] == 503:
            lap.catat(GAGAL, f"https://{api}/api/health -> 503: database tidak terjangkau",
                      "docker compose ps db ; docker compose logs --tail 30 db")
        elif jawab["status"] != 200:
            lap.catat(GAGAL, f"https://{api}/api/health -> {jawab['status']}",
                      "docker compose logs --tail 50 backend")
        elif data.get("mode_server") != "production":
            lap.catat(GAGAL, f"backend berjalan dalam mode {data.get('mode_server')!r}, bukan production")
        elif data.get("database") != "postgresql":
            lap.catat(PERINGATAN, f"backend sehat tetapi memakai database {data.get('database')!r}")
        else:
            lap.catat(OK, f"https://{api}/api/health -> 200 (production, postgresql, {jawab['ms']} ms)")
        if api != domain:
            periksa_sertifikat(lap, api, jawab, batas_hari)
    except (OSError, ssl.SSLError) as galat:
        lap.catat(GAGAL, f"https://{api}/api/health : {sebab_gagal(galat)}")
    return simpan


def daftar_container(akar):
    """`docker compose ps --all --format json` -> list dict (format lama & baru)."""
    kode, keluaran = jalankan(["docker", "compose", "ps", "--all", "--format", "json"], folder=akar, batas=20)
    if kode != 0:
        return None
    hasil = []
    for baris in keluaran.splitlines():
        baris = baris.strip()
        if baris.startswith("["):
            hasil.extend(json.loads(baris))
        elif baris.startswith("{"):
            hasil.append(json.loads(baris))
    return hasil


def cadangan_terbaru(folder):
    daftar = sorted(Path(folder).glob(POLA_CADANGAN), key=lambda f: f.stat().st_mtime)
    return daftar


def periksa_dalam(lap, akar, folder_cadangan, batas_disk=BATAS_DISK_PERSEN):
    """Pemeriksaan yang hanya bermakna DI SERVER (--lokal)."""
    pakai = shutil.disk_usage("/")
    persen = pakai.used * 100 / pakai.total
    pesan = f"disk / terpakai {persen:.0f}% (sisa {pakai.free / 2**30:.1f} GB)"
    lap.catat(GAGAL if persen >= batas_disk else OK, pesan,
              "docker system df ; docker image prune ; du -sh ~/cadangan" if persen >= batas_disk else None)
    try:
        info = {b.split(":")[0]: int(b.split()[1]) for b in Path("/proc/meminfo").read_text().splitlines()
                if b.split(":")[0] in ("MemTotal", "MemAvailable")}
        sisa = info["MemAvailable"] * 100 / info["MemTotal"]
        lap.catat(PERINGATAN if sisa < 10 else OK,
                  f"RAM tersedia {sisa:.0f}% dari {info['MemTotal'] / 2**20:.1f} GB")
    except (OSError, KeyError, ValueError, IndexError):
        pass
    if shutil.which("docker"):
        container = daftar_container(akar)
        if container is None:
            lap.catat(GAGAL, "docker compose ps gagal dijalankan.",
                      f"Jalankan dari akar repository; user di grup docker? ({akar})")
        elif not container:
            lap.catat(GAGAL, "tidak ada container proyek ini.", "docker compose up -d")
        for c in container or []:
            nama, keadaan, sehat = c.get("Service"), c.get("State"), c.get("Health") or "-"
            if keadaan == "running" and sehat in ("healthy", "-"):
                lap.catat(OK, f"container {nama}: running, {sehat}")
            else:
                lap.catat(GAGAL, f"container {nama}: {keadaan}, {sehat}",
                          f"docker compose logs --tail 50 {nama}")
    daftar = cadangan_terbaru(folder_cadangan)
    if not daftar:
        lap.catat(GAGAL, f"belum ada cadangan di {folder_cadangan}", "ops/backup.sh (dan pasang cron)")
    else:
        umur = (time.time() - daftar[-1].stat().st_mtime) / 3600
        pesan = f"cadangan terbaru {daftar[-1].name}: {umur:.0f} jam lalu"
        lap.catat(GAGAL if umur > BATAS_UMUR_CADANGAN_JAM else OK, pesan,
                  "cron backup tidak berjalan? lihat ~/log-ops/backup.log" if umur > BATAS_UMUR_CADANGAN_JAM else None)


def kirim_notifikasi(url, judul, pesan, batas=8):
    """ntfy.sh (bawaan), Telegram (api.telegram.org/bot.../sendMessage?chat_id=...),
    atau Discord webhook. Judul harus ASCII (dikirim sebagai header)."""
    if "api.telegram.org" in url:
        data = urllib.parse.urlencode({"text": f"{judul}\n{pesan}"}).encode()
        kepala = {"Content-Type": "application/x-www-form-urlencoded"}
    elif "/api/webhooks/" in url:
        data = json.dumps({"content": f"**{judul}**\n{pesan}"}).encode()
        kepala = {"Content-Type": "application/json"}
    else:
        data = pesan.encode("utf-8")
        kepala = {"Title": judul.encode("ascii", "replace").decode(), "Content-Type": "text/plain; charset=utf-8",
                  "Tags": "rotating_light" if "MASALAH" in judul else "white_check_mark"}
    host = urllib.parse.urlsplit(url).hostname or ""
    pembuka = (urllib.request.build_opener(urllib.request.ProxyHandler({}))
               if host in ("127.0.0.1", "localhost") else urllib.request.build_opener())
    with pembuka.open(urllib.request.Request(url, data=data, headers=kepala, method="POST"), timeout=batas) as j:
        return j.status


def pantau(domain, api=None, lokal=False, diam=False, akar=".", folder_cadangan=None, file_status=None,
           url_notifikasi=None, sambung_ke=None, konteks=None, batas_hari=BATAS_HARI_SERTIFIKAT,
           batas_disk=BATAS_DISK_PERSEN, sekarang=None):
    """Satu putaran pemantauan. Notifikasi dikirim HANYA saat keadaan berubah
    (sehat -> masalah, masalah -> pulih), supaya HP tidak dibanjiri pesan."""
    domain = rapikan_domain(domain)
    api = rapikan_domain(api) if api else f"api.{domain}"
    akar = Path(akar).expanduser().resolve()
    lap = Laporan(cetak_langsung=not diam)
    waktu = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(sekarang or time.time()))
    if not diam:
        print(f"== {waktu}  pantau {domain} (api: {api})" + ("  +lokal" if lokal else ""))
    periksa_luar(lap, domain, api, sambung_ke, konteks, batas_hari)
    if lokal:
        periksa_dalam(lap, akar, Path(folder_cadangan or folder_rumah() / "cadangan").expanduser(), batas_disk)
    masalah = lap.masalah()
    keadaan = "masalah" if masalah else "sehat"

    lama = {}
    if file_status:
        file_status = Path(file_status).expanduser()
        try:
            lama = json.loads(file_status.read_text())
        except (OSError, ValueError):
            lama = {}
    # Berubah = sehat <-> masalah, ATAU masalah baru muncul. Angka dibuang dari
    # kunci supaya "disk 86%" -> "disk 87%" tidak dianggap masalah baru.
    kunci = sorted({re.sub(r"\d+", "#", m) for m in masalah})
    ganti_keadaan = lama.get("keadaan", "sehat") != keadaan
    berubah = ganti_keadaan or (bool(masalah) and kunci != lama.get("kunci", []))
    if diam and (berubah or masalah):
        print(f"== {waktu}  {keadaan.upper()}" + (f": {'; '.join(masalah)}" if masalah else ""))
    elif not diam:
        print(f"\n Ringkasan: {lap.hitung(OK)} OK, {lap.hitung(PERINGATAN)} peringatan, {len(masalah)} gagal"
              f"  -> {keadaan.upper()}")
    if berubah and url_notifikasi:
        if masalah:
            judul, pesan = f"Santai: MASALAH ({len(masalah)})", "\n".join(f"- {m}" for m in masalah)
        else:
            sejak = lama.get("sejak", "")
            judul, pesan = "Santai: PULIH", f"Semua pemeriksaan {domain} kembali OK (masalah sejak {sejak})."
        try:
            kirim_notifikasi(url_notifikasi, judul, pesan)
            print(f"   notifikasi terkirim: {judul}")
        except OSError as galat:
            print(f"   notifikasi GAGAL dikirim: {galat}")
    if file_status:
        file_status.parent.mkdir(parents=True, exist_ok=True)
        file_status.write_text(json.dumps({"keadaan": keadaan, "sejak": waktu if ganti_keadaan else lama.get("sejak", waktu),
                                           "kunci": kunci, "masalah": masalah, "terakhir": waktu}, ensure_ascii=False))
    return 1 if masalah else 0


# =====================================================================
# 4. --ringkas-log : 24 jam terakhir dalam satu layar
# =====================================================================
# Format access log Gunicorn P27: %({x-forwarded-for}i)s "%(r)s" %(s)s %(b)s %(M)sms
# Format Nginx combined juga cocok (tanpa durasi).
POLA_AKSES = re.compile(r'^(?P<ip>\S+) .*?"(?P<metode>[A-Z]+) (?P<jalur>\S+) HTTP/[\d.]+" '
                        r'(?P<status>\d{3}) (?P<byte>\S+)(?: (?P<ms>\d+)ms)?')
POLA_GALAT = re.compile(r"\[(ERROR|CRITICAL)\]|Traceback \(most recent call last\)|WORKER TIMEOUT")
POLA_PREFIKS_COMPOSE = re.compile(r"^[\w.-]+\s+\|\s?")
JALUR_ALIRAN = re.compile(r"/chat$|/uji-aliran$")


def rapikan_jalur(jalur):
    """/api/todos/17?x=1 -> /api/todos/<id> (supaya endpoint yang sama terhitung bersama)."""
    jalur = jalur.split("?", 1)[0]
    return re.sub(r"/\d+(?=/|$)", "/<id>", jalur)


def persentil(daftar, p):
    urut = sorted(daftar)
    return urut[min(len(urut) - 1, int(round(p / 100 * (len(urut) - 1))))]


def ringkas_log(teks):
    """Teks log -> dict ringkasan. Baris yang tidak dikenal diabaikan."""
    hasil = {"jumlah": 0, "kelas": {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}, "status": {}, "endpoint": {},
             "ip": set(), "5xx": [], "galat": [], "aliran": 0}
    for baris in teks.splitlines():
        baris = POLA_PREFIKS_COMPOSE.sub("", baris.rstrip())
        if POLA_GALAT.search(baris):
            hasil["galat"].append(baris[:160])
            continue
        cocok = POLA_AKSES.match(baris)
        if not cocok:
            continue
        status = int(cocok["status"])
        jalur = rapikan_jalur(cocok["jalur"])
        kunci = f"{cocok['metode']} {jalur}"
        hasil["jumlah"] += 1
        hasil["kelas"][f"{status // 100}xx"] = hasil["kelas"].get(f"{status // 100}xx", 0) + 1
        hasil["status"][status] = hasil["status"].get(status, 0) + 1
        hasil["ip"].add(cocok["ip"])
        ep = hasil["endpoint"].setdefault(kunci, {"jumlah": 0, "ms": [], "aliran": bool(JALUR_ALIRAN.search(jalur))})
        ep["jumlah"] += 1
        if cocok["ms"] is not None:
            ep["ms"].append(int(cocok["ms"]))
        if ep["aliran"]:
            hasil["aliran"] += 1
        if status >= 500:
            hasil["5xx"].append(f"{status} {kunci}")
    return hasil


def cetak_ringkasan(r, sumber):
    print("=" * 68)
    print(f" Ringkasan log — {sumber}")
    print("=" * 68)
    if not r["jumlah"] and not r["galat"]:
        print(" (tidak ada baris log yang dikenali)")
        return 0
    k = r["kelas"]
    print(f" Permintaan : {r['jumlah']}  dari {len(r['ip'])} alamat IP")
    print(f" Status     : 2xx {k['2xx']}  3xx {k['3xx']}  4xx {k['4xx']}  5xx {k['5xx']}"
          + (f"   (401: {r['status'][401]})" if 401 in r["status"] else ""))
    print("\n Endpoint terbanyak:")
    for kunci, ep in sorted(r["endpoint"].items(), key=lambda x: -x[1]["jumlah"])[:5]:
        print(f"   {ep['jumlah']:>6}  {kunci}")
    lambat = [(persentil(ep["ms"], 95), max(ep["ms"]), kunci) for kunci, ep in r["endpoint"].items()
              if ep["ms"] and not ep["aliran"]]
    if lambat:
        print("\n Paling lambat (p95 / maks, ms) — tanpa chat yang memang mengalir lama:")
        for p95, maks, kunci in sorted(lambat, reverse=True)[:5]:
            print(f"   {p95:>6} / {maks:<6} {kunci}")
    if r["aliran"]:
        print(f"\n Chat mengalir (SSE): {r['aliran']} permintaan (durasi panjang itu NORMAL)")
    lap = Laporan()
    lap.judul(" Kesimpulan:")
    if r["5xx"]:
        lap.catat(PERINGATAN, f"{len(r['5xx'])} jawaban 5xx, contoh: {', '.join(r['5xx'][-3:])}",
                  "Cari Traceback di sekitar waktunya: docker compose logs backend | grep -B2 -A20 Traceback")
    else:
        lap.catat(OK, "tidak ada jawaban 5xx")
    if r["galat"]:
        lap.catat(PERINGATAN, f"{len(r['galat'])} baris ERROR/Traceback, terakhir:", r["galat"][-1])
    else:
        lap.catat(OK, "tidak ada baris ERROR / Traceback / WORKER TIMEOUT")
    if k["4xx"] > max(50, r["jumlah"] * 0.3):
        lap.catat(INFO, f"4xx cukup banyak ({k['4xx']}): bot pemindai, atau tautan rusak di frontend?")
    return 1 if (r["5xx"] or r["galat"]) else 0


def ambil_log(sumber, sejak, akar):
    if sumber == "-":
        return sys.stdin.read(), "stdin"
    if sumber:
        return Path(sumber).expanduser().read_text(encoding="utf-8", errors="replace"), sumber
    kode, keluaran = jalankan(["docker", "compose", "logs", "--no-color", "--since", sejak, "backend"],
                              folder=akar, batas=60)
    if kode != 0:
        raise ValueError(f"docker compose logs gagal: {keluaran[:200]}")
    return keluaran, f"docker compose logs --since {sejak} backend"


# =====================================================================
# 5. --buat : berkas operasional (folder ops/) + README
# =====================================================================
def isi_header_nginx():
    return """# ops/nginx-keamanan.conf — header keamanan (Pertemuan 30)
# Pasang:
#   sudo cp ops/nginx-keamanan.conf /etc/nginx/snippets/santai-keamanan.conf
#   Di /etc/nginx/sites-available/santai, pada server FRONTEND dan server API
#   (yang sekarang listen 443, hasil Certbot), tambahkan satu baris di bawah
#   client_max_body_size:
#       include snippets/santai-keamanan.conf;
#   sudo nginx -t && sudo systemctl reload nginx
# PENTING: add_header TIDAK diwariskan ke location yang punya add_header
# sendiri. Situs P28 tidak punya add_header di location, jadi aman.

# Sembunyikan versi Nginx (Server: nginx/1.24.0 -> Server: nginx).
server_tokens off;

# HSTS: browser HANYA memakai https untuk domain ini selama max-age detik.
# Mulai kecil (300 = 5 menit). Setelah yakin HTTPS stabil, naikkan ke
# 31536000 (1 tahun). Jangan tambah includeSubDomains / preload sebelum
# SEMUA subdomain Anda punya HTTPS: kesalahan HSTS sulit dibatalkan.
add_header Strict-Transport-Security "max-age=300" always;

# Browser tidak boleh "menebak" jenis file (mis. teks dianggap skrip).
add_header X-Content-Type-Options "nosniff" always;

# Halaman tidak boleh dimuat di dalam <iframe> situs lain (clickjacking).
add_header X-Frame-Options "DENY" always;

# Alamat lengkap (beserta ?query) tidak dikirim ke situs lain.
add_header Referrer-Policy "strict-origin-when-cross-origin" always;

# Fitur peramban yang tidak dipakai aplikasi dimatikan.
add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;

# Content-Security-Policy sengaja BELUM dipasang: Next.js memakai skrip
# inline yang butuh nonce. Lihat "Content Security Policy" di dokumentasi
# Next.js sebagai langkah lanjutan.
"""


def isi_backup():
    return f"""#!/usr/bin/env bash
# ops/backup.sh — cadangan PostgreSQL (Pertemuan 30)
# Dijalankan cron setiap malam; boleh juga dengan tangan:  ops/backup.sh
# Pengaturan lewat environment (bawaan dalam kurung):
#   FOLDER_CADANGAN  ($HOME/cadangan)    di LUAR repository
#   SIMPAN_HARI      ({SIMPAN_HARI})                  cadangan lebih tua dihapus
#   SALIN_KE         (kosong)            tujuan rsync di MESIN LAIN, mis.
#                                        cadangan@203.0.113.20:/srv/santai/
set -euo pipefail
umask 077                                   # file cadangan hanya bisa dibaca pemiliknya
AKAR="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
FOLDER="${{FOLDER_CADANGAN:-$HOME/cadangan}}"
SIMPAN="${{SIMPAN_HARI:-{SIMPAN_HARI}}}"
cd "$AKAR"
mkdir -p "$FOLDER"

TUJUAN="$FOLDER/santai-$(date +%Y%m%d-%H%M%S).sql.gz"
SEMENTARA="$TUJUAN.sebagian"
trap 'rm -f "$SEMENTARA"' EXIT              # gagal di tengah? jangan tinggalkan file setengah jadi

echo "== $(date '+%F %T') cadangan dimulai"
# pg_dump berjalan DI DALAM container db (versinya pasti cocok dengan server).
# -T: tanpa terminal (wajib untuk cron). pipefail: pg_dump gagal = skrip gagal.
docker compose exec -T db pg_dump -U santai -d santai --no-owner --no-privileges \\
  | gzip -9 > "$SEMENTARA"

# Periksa SEBELUM dianggap berhasil: gzip utuh dan dump selesai sampai akhir.
gzip -t "$SEMENTARA"
if ! gzip -dc "$SEMENTARA" | tail -n 20 | grep -q "PostgreSQL database dump complete"; then
  echo "== GAGAL: dump tidak lengkap"; exit 1
fi
mv "$SEMENTARA" "$TUJUAN"
echo "== tersimpan: $TUJUAN ($(du -h "$TUJUAN" | cut -f1))"

# Rotasi: hapus cadangan yang lebih tua dari SIMPAN hari.
find "$FOLDER" -maxdepth 1 -name '{POLA_CADANGAN}' -mtime +"$SIMPAN" -print -delete \\
  | sed 's/^/== dihapus (lama): /'

# Salinan di mesin lain. Cadangan yang hanya ada di server yang sama
# ikut hilang bila server itu hilang.
if [ -n "${{SALIN_KE:-}}" ]; then
  rsync -a "$TUJUAN" "$SALIN_KE"
  echo "== disalin ke $SALIN_KE"
fi
echo "== jumlah cadangan: $(find "$FOLDER" -maxdepth 1 -name '{POLA_CADANGAN}' | wc -l)"
"""


def isi_pulihkan():
    return f"""#!/usr/bin/env bash
# ops/pulihkan.sh — memulihkan cadangan PostgreSQL (Pertemuan 30)
#   ops/pulihkan.sh --latihan [FILE]  pulihkan ke database SEMENTARA santai_latihan,
#                                     hitung baris tiap tabel, lalu hapus lagi.
#                                     Database produksi TIDAK disentuh. (cron mingguan)
#   ops/pulihkan.sh FILE              pulihkan ke database PRODUKSI (data sekarang
#                                     diganti isi FILE). Diminta konfirmasi.
# FILE kosong = cadangan terbaru di FOLDER_CADANGAN ($HOME/cadangan).
set -euo pipefail
AKAR="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
FOLDER="${{FOLDER_CADANGAN:-$HOME/cadangan}}"
cd "$AKAR"

LATIHAN=0
if [ "${{1:-}}" = "--latihan" ]; then LATIHAN=1; shift; fi
FILE="${{1:-$(ls -1t "$FOLDER"/{POLA_CADANGAN} 2>/dev/null | head -n 1)}}"
[ -n "$FILE" ] && [ -f "$FILE" ] || {{ echo "Cadangan tidak ditemukan: ${{FILE:-$FOLDER}}"; exit 1; }}
gzip -t "$FILE"
psql_db() {{ docker compose exec -T -e PGOPTIONS=--client-min-messages=warning db psql -U santai -v ON_ERROR_STOP=1 -q "$@"; }}
HITUNG="SELECT table_name, (xpath('/row/n/text()', query_to_xml(format('SELECT count(*) AS n FROM %I', table_name), false, true, '')))[1]::text FROM information_schema.tables WHERE table_schema = 'public' ORDER BY 1"

if [ "$LATIHAN" = 1 ]; then
  echo "== $(date '+%F %T') latihan pemulihan: $(basename "$FILE")"
  psql_db -d postgres -c "DROP DATABASE IF EXISTS santai_latihan" -c "CREATE DATABASE santai_latihan"
  gzip -dc "$FILE" | psql_db -d santai_latihan --single-transaction > /dev/null
  echo "== isi cadangan (tabel | baris):"
  psql_db -d santai_latihan -At -F ' | ' -c "$HITUNG" | tee "$FOLDER/.latihan-isi"
  psql_db -d postgres -c "DROP DATABASE santai_latihan"
  # Bukti latihan untuk --periksa-akhir
  printf '%s %s\\n' "$(date '+%F %T')" "$(basename "$FILE")" > "$FOLDER/latihan-pulih-terakhir.txt"
  echo "== latihan BERHASIL: cadangan bisa dipulihkan. Database produksi tidak disentuh."
  exit 0
fi

echo "PERHATIAN: database produksi akan DIGANTI isi $(basename "$FILE")."
echo "Data yang dibuat setelah cadangan itu akan HILANG."
read -r -p "Ketik PULIHKAN untuk melanjutkan: " JAWAB
[ "$JAWAB" = "PULIHKAN" ] || {{ echo "Dibatalkan."; exit 1; }}

echo "== 1/4 cadangan pengaman keadaan sekarang"
"$AKAR/ops/backup.sh"
echo "== 2/4 hentikan backend dan frontend (database tetap menyala)"
docker compose stop frontend backend
echo "== 3/4 buat ulang database lalu isi"
psql_db -d postgres -c "DROP DATABASE santai WITH (FORCE)" -c "CREATE DATABASE santai OWNER santai"
gzip -dc "$FILE" | psql_db -d santai --single-transaction > /dev/null
psql_db -d santai -At -F ' | ' -c "$HITUNG"
echo "== 4/4 nyalakan lagi"
docker compose up -d
for _ in $(seq 1 45); do
  if curl -fs -o /dev/null http://127.0.0.1:{PORT_BACKEND}/api/health; then
    echo "== pemulihan BERHASIL"; docker compose ps; exit 0
  fi
  sleep 2
done
echo "== backend tidak sehat dalam 90 detik"; docker compose logs --tail 40 backend; exit 1
"""


def isi_cron(domain, user, folder):
    rumah = f"/home/{user}"
    return f"""# ops/crontab.txt — jadwal otomatis di server (Pertemuan 30). Waktu = zona server
# (Asia/Jakarta sejak Pertemuan 26). Pasang sebagai {user}, BUKAN root:
#   mkdir -p ~/log-ops ~/cadangan
#   crontab -l                          # kosong? lanjut. Sudah berisi? pakai crontab -e
#   crontab ops/crontab.txt
SHELL=/bin/bash
PATH=/usr/local/bin:/usr/bin:/bin
# Variabel ini dipakai perintah di bawah ($R, $L).
R={folder}
L={rumah}/log-ops

# 02:15 setiap malam: cadangan database, simpan {SIMPAN_HARI} hari.
15 2 * * * $R/ops/backup.sh >> $L/backup.log 2>&1

# 03:30 setiap Minggu: LATIHAN pemulihan dari cadangan terbaru.
30 3 * * 0 $R/ops/pulihkan.sh --latihan >> $L/pulihkan.log 2>&1

# Setiap 5 menit: pantau dari dalam server. Notifikasi ke URL_NOTIFIKASI
# (dibaca dari .env) hanya saat keadaan BERUBAH.
*/5 * * * * cd $R && python3 {NAMA_BERKAS} --pantau {domain} --lokal --diam >> $L/pantau.log 2>&1

# Senin 07:00: ringkasan log backend 7 hari ke belakang.
0 7 * * 1 cd $R && python3 {NAMA_BERKAS} --ringkas-log --sejak 168h >> $L/ringkasan.log 2>&1
"""


def isi_daemon():
    return """{
  "log-driver": "local",
  "log-opts": {
    "max-size": "10m",
    "max-file": "5"
  }
}
"""


def isi_workflow_pantau(domain, api):
    tambahan = f" --api {api}" if api != f"api.{domain}" else ""
    return f"""# .github/workflows/pantau.yml — pemantau DARI LUAR server (Pertemuan 30)
# Cron di server tidak bisa melapor bila servernya sendiri mati. Workflow
# ini berjalan di mesin GitHub. Bila gagal, job merah dan GitHub mengirim
# email ke orang yang terakhir mengubah jadwal (cron) di berkas ini.
# Catatan GitHub: jadwal bisa terlambat saat GitHub sibuk, dan di repository
# publik jadwal dinonaktifkan otomatis setelah 60 hari tanpa aktivitas.
name: Pantau Santai

on:
  schedule:
    - cron: "*/30 * * * *"      # UTC, setiap 30 menit
  workflow_dispatch:

permissions:
  contents: read

jobs:
  pantau:
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@v6
      - name: "Cek {domain} dari internet"
        run: python3 {NAMA_BERKAS} --pantau {domain}{tambahan}
"""


def info_repo(akar):
    """Fakta tentang repository untuk README: remote GitHub, versi paket, layanan."""
    akar = Path(akar)
    info = {"pemilik": None, "repo": akar.resolve().name, "next": None, "react": None,
            "python": [], "layanan": [], "alur": [], "gambar_python": None, "gambar_pg": None}
    kode, remote = jalankan(["git", "-C", str(akar), "remote", "get-url", "origin"])
    cocok = re.search(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?$", remote or "") if kode == 0 else None
    if cocok:
        info["pemilik"], info["repo"] = cocok.group(1), cocok.group(2)
    paket = akar / "frontend" / "package.json"
    if paket.is_file():
        dep = json.loads(paket.read_text(encoding="utf-8")).get("dependencies", {})
        info["next"], info["react"] = dep.get("next"), dep.get("react")
    req = akar / "backend" / "requirements.txt"
    if req.is_file():
        for baris in req.read_text(encoding="utf-8").splitlines():
            nama = re.split(r"[=<>\[ ;]", baris.strip(), maxsplit=1)[0]
            if nama and not baris.startswith("#"):
                info["python"].append(nama)
    compose = akar / "compose.yaml"
    if compose.is_file():
        teks = compose.read_text(encoding="utf-8")
        blok = teks.split("\nservices:", 1)[-1].split("\nvolumes:", 1)[0]
        info["layanan"] = re.findall(r"^  ([a-z][\w-]*):\s*$", blok, re.M)
        cocok = re.search(r"image:\s*(postgres:\S+)", teks)
        info["gambar_pg"] = cocok.group(1) if cocok else None
    dockerfile = akar / "backend" / "Dockerfile"
    if dockerfile.is_file():
        cocok = re.search(r"^FROM\s+(python:\S+)", dockerfile.read_text(encoding="utf-8"), re.M)
        info["gambar_python"] = cocok.group(1) if cocok else None
    alur = akar / ".github" / "workflows"
    if alur.is_dir():
        info["alur"] = sorted(f.name for f in alur.glob("*.yml"))
    return info


def pohon(akar, kedalaman=2):
    abaikan = {".git", "node_modules", ".next", ".venv", "__pycache__", ".github"}
    baris = [f"{Path(akar).resolve().name}/"]

    def jelajah(folder, awalan, tingkat):
        anak = sorted([f for f in folder.iterdir() if f.name not in abaikan and not f.name.startswith(".env")],
                      key=lambda f: (f.is_file(), f.name.lower()))
        if tingkat == kedalaman and any(f.is_dir() for f in anak):
            anak = [f for f in anak if f.is_dir()]     # folder besar: cukup subfoldernya
        for i, f in enumerate(anak[:14]):
            cabang = "└── " if i == len(anak[:14]) - 1 else "├── "
            baris.append(f"{awalan}{cabang}{f.name}{'/' if f.is_dir() else ''}")
            if f.is_dir() and tingkat < kedalaman:
                jelajah(f, awalan + ("    " if cabang == "└── " else "│   "), tingkat + 1)

    jelajah(Path(akar), "", 1)
    return "\n".join(baris)


def isi_readme(akar, domain, api):
    i = info_repo(akar)
    lencana = ""
    if i["pemilik"]:
        dasar = f"https://github.com/{i['pemilik']}/{i['repo']}/actions/workflows"
        lencana = "\n".join(f"[![{f}]({dasar}/{f}/badge.svg)]({dasar}/{f})" for f in i["alur"]) + "\n"
    py = ", ".join(i["python"]) or "Flask"
    return f"""# Santai AI Assistant

> Asisten belajar berbasis AI: chat dengan jawaban mengalir, daftar tugas pribadi,
> dan dashboard — dibangun end-to-end dari backend sampai server production.
<!-- ISI: ganti dua baris di atas dengan kalimat Anda sendiri. Siapa penggunanya, masalah apa yang diselesaikan? -->

{lencana}
**Demo:** https://{domain}  ·  **API:** https://{api}/api/health

![Tangkapan layar dashboard](docs/tangkapan-dashboard.png)
<!-- ISI: simpan 2–3 tangkapan layar di folder docs/ (dashboard, chat, tampilan HP). -->

## Fitur utama

- **Chat AI dengan streaming**: jawaban DeepSeek tampil kata demi kata (Server-Sent Events), bisa dihentikan, riwayat tersimpan.
- **Akun & sesi aman**: daftar/masuk, token JWT di cookie `httpOnly`, halaman pribadi terlindungi tiga lapis.
- **Daftar tugas** milik masing-masing pengguna, dengan prioritas dan saringan.
- **Dashboard**: ringkasan tugas, percakapan, dan pemakaian token AI harian (dengan batas).
- **Responsif & mode gelap**, nyaman dari HP.
<!-- ISI: hapus/tambah sesuai project Anda. Fitur tambahan dari tugas mandiri sangat layak disebut. -->

## Teknologi

| Lapis | Teknologi |
|---|---|
| Frontend | Next.js {i['next'] or '16'} (App Router, Server Components, Server Actions), React {i['react'] or '19'}, TypeScript, Tailwind CSS |
| Backend | Python ({i['gambar_python'] or 'python:3.13'}), {py} |
| AI | DeepSeek API (`deepseek-chat`, streaming) |
| Database | PostgreSQL ({i['gambar_pg'] or 'postgres'}) |
| Infrastruktur | VPS Ubuntu, Docker Compose ({', '.join(i['layanan']) or 'db, backend, frontend'}), Nginx, Let's Encrypt |
| CI/CD | GitHub Actions ({', '.join(i['alur']) or 'ci-cd.yml'}) |

## Arsitektur

```mermaid
flowchart LR
  U[Browser] -->|HTTPS| N[Nginx + Let's Encrypt]
  N -->|{domain}| F[frontend: Next.js]
  N -->|{api}| B[backend: Flask + Gunicorn]
  F -->|http://backend:{PORT_BACKEND}| B
  B --> D[(PostgreSQL)]
  B -->|stream| AI[DeepSeek API]
```

## Keputusan teknis

- **Cookie httpOnly, bukan localStorage**: JavaScript di browser tidak pernah memegang token, jadi XSS tidak bisa mencurinya. Next.js menjadi jembatan (`/api/[...jalur]`) yang menempelkan header `Authorization`.
- **Streaming SSE** dari Flask diteruskan apa adanya oleh Next.js dan Nginx (`proxy_buffering off`), supaya kata pertama tampil dalam < 1 detik.
- **Container hanya di `127.0.0.1`**: satu-satunya pintu dari internet adalah Nginx (port 80/443); port Docker tidak melewati firewall.
- **Image tanpa rahasia & tanpa data**: rahasia datang dari `.env` (izin 600) saat container berjalan; build frontend tidak membutuhkan backend.
<!-- ISI: tambahkan satu keputusan yang Anda ambil sendiri, beserta alasannya. Ini bagian yang paling sering ditanyakan saat wawancara. -->

## Menjalankan di laptop

```bash
git clone https://github.com/{i['pemilik'] or 'USERNAME'}/{i['repo']}.git
cd {i['repo']}
python3 praktik_pertemuan_29.py --buat env --domain localhost.test --keluaran .   # .env berisi rahasia acak
docker compose up -d --build
docker compose ps        # tunggu ketiganya healthy
```

Lalu buka http://localhost:{PORT_FRONTEND}. Tanpa `DEEPSEEK_API_KEY`, chat memakai mode tiruan.
<!-- ISI: sesuaikan bila Anda menjalankannya tanpa Docker (venv + npm run dev). -->

## Deploy & operasional

- **CI/CD**: setiap push diuji (backend `--uji`, lint, typecheck, build, build image); push ke `main` yang lolos dipasang otomatis lewat SSH (`deploy.sh`).
- **Backup**: `ops/backup.sh` setiap malam (pg_dump, rotasi {SIMPAN_HARI} hari) + latihan pemulihan mingguan ke database sementara.
- **Monitoring**: pemantau setiap 5 menit di server dan setiap 30 menit dari GitHub Actions; notifikasi ke HP saat ada masalah.
- **Keamanan**: HTTPS + HSTS, header keamanan Nginx, SSH tanpa kata sandi, ufw, container non-root.

## Struktur folder

```
{pohon(akar)}
```

## Yang saya pelajari
<!-- ISI: 3–5 kalimat dengan kata-kata sendiri. Contoh: bug tersulit dan cara menemukannya. -->

## Rencana pengembangan
<!-- ISI: 2–3 hal berikutnya (mis. pencarian riwayat chat, tes end-to-end, registry image). -->

## Penulis

<!-- ISI: Nama Anda — LinkedIn — email. -->
Dibuat sebagai final project kelas **Python Fullstack AI Engineer** — Kelas Santai.
"""


BERKAS_OPS = {
    "header-nginx": "ops/nginx-keamanan.conf",
    "backup": "ops/backup.sh",
    "pulihkan": "ops/pulihkan.sh",
    "cron": "ops/crontab.txt",
    "log-docker": "ops/daemon.json",
    "workflow-pantau": ".github/workflows/pantau.yml",
    "readme": "README.md",
}


def buat_berkas(jenis, akar=".", domain=DOMAIN_CONTOH, api=None, user=USER_CONTOH, folder=None, kecuali=()):
    domain = rapikan_domain(domain)
    api = rapikan_domain(api) if api else f"api.{domain}"
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user):
        raise ValueError(f"{user!r} bukan nama user Linux yang sah.")
    folder = folder or f"/home/{user}/santai-ai"
    pembuat = {
        "header-nginx": isi_header_nginx,
        "backup": isi_backup,
        "pulihkan": isi_pulihkan,
        "cron": lambda: isi_cron(domain, user, folder),
        "log-docker": isi_daemon,
        "workflow-pantau": lambda: isi_workflow_pantau(domain, api),
        "readme": lambda: isi_readme(akar, domain, api),
    }
    daftar = [n for n in pembuat if n not in kecuali] if jenis == "semua" else [jenis]
    return {BERKAS_OPS[nama]: pembuat[nama]() for nama in daftar}


def tulis_berkas(berkas, keluaran, timpa=False):
    """Tanpa --keluaran: cetak ke layar. File yang sudah ada TIDAK ditimpa
    (README yang sudah ada -> README.portofolio.md)."""
    if not keluaran:
        for nama, isi in berkas.items():
            if len(berkas) > 1:
                print(f"\n########## {nama} ##########")
            print(isi, end="" if isi.endswith("\n") else "\n")
        return 0
    akar = Path(keluaran).expanduser()
    for nama, isi in berkas.items():
        file = akar / nama
        if file.exists() and not timpa:
            if nama == "README.md":
                file = akar / "README.portofolio.md"
                print(f" README.md sudah ada: kerangka ditulis ke {file.name} (gabungkan sendiri)")
            else:
                print(f" dilewati (sudah ada): {file}   (--timpa untuk mengganti)")
                continue
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(isi, encoding="utf-8")
        if nama.endswith(".sh"):
            file.chmod(0o755)
        print(f" ditulis: {file}")
    return 0


# =====================================================================
# 6. --periksa-akhir : checklist production sebelum demo
# =====================================================================
HEADER_WAJIB = (
    ("strict-transport-security", "HSTS"),
    ("x-content-type-options", "nosniff"),
    ("x-frame-options", "anti-iframe"),
    ("referrer-policy", "Referrer-Policy"),
)


def periksa_header(lap, nama, jawab):
    kepala = jawab["kepala"]
    kurang, catatan = [], []
    for kunci, label in HEADER_WAJIB:
        nilai = kepala.get(kunci)
        if kunci == "x-frame-options" and not nilai and "frame-ancestors" in kepala.get("content-security-policy", ""):
            nilai = "csp"
        if not nilai:
            kurang.append(label)
        elif kunci == "strict-transport-security":
            umur = re.search(r"max-age=(\d+)", nilai)
            if not umur or int(umur.group(1)) < 300:
                kurang.append("HSTS (max-age < 300)")
            elif int(umur.group(1)) < 86400:
                catatan.append(f"{nama}: HSTS max-age={umur.group(1)} (tahap uji). Naikkan ke 31536000 "
                               "setelah HTTPS terbukti stabil.")
    if kurang:
        lap.catat(GAGAL if "HSTS" in kurang[0] else PERINGATAN, f"{nama}: header kurang: {', '.join(kurang)}",
                  "ops/nginx-keamanan.conf -> include snippets/santai-keamanan.conf; di server 443")
    else:
        lap.catat(OK, f"{nama}: HSTS, nosniff, X-Frame-Options, Referrer-Policy ada")
    for teks in catatan:
        lap.catat(INFO, teks)
    server = kepala.get("server", "")
    if re.search(r"\d", server):
        lap.catat(PERINGATAN, f"{nama}: header Server membocorkan versi ({server})", "server_tokens off;")
    if "x-powered-by" in kepala:
        lap.catat(PERINGATAN, f"{nama}: header X-Powered-By: {kepala['x-powered-by']}")


POLA_RAHASIA = (
    (r"sk-[A-Za-z0-9]{20,}", "API key (sk-...)"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "kunci privat"),
    (r"(JWT_SECRET_KEY|POSTGRES_PASSWORD)\s*=\s*[0-9a-f]{24,}", "rahasia .env terisi"),
    (r"ghp_[A-Za-z0-9]{30,}", "token GitHub"),
)
CONTOH_ENV = re.compile(r"\.env\.(example|contoh|compose\.example)$")


def periksa_repo(lap, akar):
    env = akar / ".env"
    if env.is_file():
        izin = env.stat().st_mode & 0o777
        lap.catat(OK if not izin & 0o077 else GAGAL, f".env berizin {izin:o}", None if not izin & 0o077 else "chmod 600 .env")
    if not (akar / ".git").exists():
        lap.catat(INFO, "bukan repository git: pemeriksaan riwayat dilewati.")
        return
    kode, _ = jalankan(["git", "-C", str(akar), "check-ignore", "-q", ".env"])
    if kode == 1:
        lap.catat(GAGAL, ".env TIDAK diabaikan git.", "Tambahkan .env ke .gitignore akar")
    kode, nama = jalankan(["git", "-C", str(akar), "log", "--all", "--name-only", "--format="], batas=60)
    if kode == 0:
        bocor = sorted({n for n in nama.splitlines() if n and (re.search(r"(^|/)\.env(\.|$)", n) and not CONTOH_ENV.search(n)
                                                              or n.endswith((".db", ".sqlite3", ".sql.gz")))})
        if bocor:
            lap.catat(GAGAL, f"riwayat git pernah memuat: {', '.join(bocor[:4])}",
                      "Rahasia di riwayat = bocor. GANTI rahasianya (JWT, sandi DB, API key); "
                      "menghapus dari riwayat saja tidak cukup")
        else:
            lap.catat(OK, "riwayat git bersih dari .env dan file database")
    temuan = []
    for pola, label in POLA_RAHASIA:
        kode, keluaran = jalankan(["git", "-C", str(akar), "grep", "-I", "-l", "-E", pola, "HEAD", "--"], batas=60)
        if kode == 0 and keluaran:
            temuan.append(f"{label}: {keluaran.splitlines()[0].replace('HEAD:', '')}")
    if temuan:
        lap.catat(GAGAL, f"pola rahasia di file ter-commit: {'; '.join(temuan[:3])}")
    else:
        lap.catat(OK, "tidak ada pola rahasia (sk-, kunci privat, JWT/sandi terisi) di commit terakhir")


def periksa_cadangan(lap, folder):
    daftar = cadangan_terbaru(folder)
    if not daftar:
        lap.catat(GAGAL, f"belum ada cadangan di {folder}", "ops/backup.sh")
        return
    terbaru = daftar[-1]
    umur = (time.time() - terbaru.stat().st_mtime) / 3600
    lap.catat(GAGAL if umur > BATAS_UMUR_CADANGAN_JAM else OK,
              f"cadangan terbaru {terbaru.name}: {umur:.0f} jam lalu, {terbaru.stat().st_size / 1024:.0f} kB, "
              f"{len(daftar)} file")
    try:
        with gzip.open(terbaru, "rb") as f:
            isi = f.read()
        if TANDA_DUMP_LENGKAP in isi[-4000:]:
            lap.catat(OK, "cadangan terbaru utuh (gzip sah, dump selesai sampai akhir)")
        else:
            lap.catat(GAGAL, "cadangan terbaru tidak lengkap (tanda akhir pg_dump tidak ada)")
    except (OSError, EOFError) as galat:
        lap.catat(GAGAL, f"cadangan terbaru rusak: {galat}")
    izin = terbaru.stat().st_mode & 0o777
    if izin & 0o077:
        lap.catat(PERINGATAN, f"cadangan berizin {izin:o}: berisi seluruh data pengguna", "chmod 600; umask 077")
    bukti = Path(folder) / "latihan-pulih-terakhir.txt"
    if bukti.is_file():
        hari = (time.time() - bukti.stat().st_mtime) / 86400
        lap.catat(OK if hari <= BATAS_UMUR_LATIHAN_HARI else PERINGATAN,
                  f"latihan pemulihan terakhir: {bukti.read_text().strip()} ({hari:.0f} hari lalu)")
    else:
        lap.catat(PERINGATAN, "cadangan belum pernah DIUJI pulih.", "ops/pulihkan.sh --latihan")


def periksa_jadwal(lap, akar):
    kode, isi = jalankan(["crontab", "-l"])
    if kode is None:
        lap.catat(INFO, "crontab tidak ada di mesin ini: jadwal tidak diperiksa.")
        isi = ""
    elif kode != 0:
        isi = ""
    aktif = "\n".join(b for b in isi.splitlines() if not b.strip().startswith("#"))
    for kata, label in (("backup.sh", "cadangan harian"), ("--latihan", "latihan pemulihan"),
                        ("--pantau", "pantau lokal")):
        if kode is not None:
            lap.catat(OK if kata in aktif else PERINGATAN, f"cron {label}: {'terpasang' if kata in aktif else 'BELUM'}",
                      None if kata in aktif else "cat ops/crontab.txt | crontab -")
    if (akar / ".github" / "workflows" / "pantau.yml").is_file():
        lap.catat(OK, "pantau dari luar: .github/workflows/pantau.yml ada")
    else:
        lap.catat(PERINGATAN, "tidak ada pemantau DARI LUAR server.",
                  f"python3 {NAMA_BERKAS} --buat workflow-pantau --domain D --keluaran .  (atau UptimeRobot)")


def periksa_log_docker(lap, akar):
    container = daftar_container(akar)
    if container is None:
        lap.catat(INFO, "docker compose tidak bisa dijalankan di sini: container tidak diperiksa.")
        return
    for c in container:
        nama, keadaan, sehat = c.get("Service"), c.get("State"), c.get("Health") or "-"
        lap.catat(OK if keadaan == "running" and sehat in ("healthy", "-") else GAGAL,
                  f"container {nama}: {keadaan}, {sehat}")
        kode, keluaran = jalankan(["docker", "inspect", "-f",
                                   "{{.HostConfig.RestartPolicy.Name}} {{.HostConfig.LogConfig.Type}} "
                                   "{{json .HostConfig.LogConfig.Config}}", c.get("Name", "")])
        if kode != 0:
            continue
        kebijakan, jenis, opsi = (keluaran.split(" ", 2) + ["{}"])[:3]
        if kebijakan not in ("always", "unless-stopped"):
            lap.catat(PERINGATAN, f"container {nama}: restart {kebijakan or 'no'}")
        if jenis == "json-file" and "max-size" not in opsi:
            lap.catat(PERINGATAN, f"container {nama}: log json-file TANPA batas ukuran: disk bisa penuh.",
                      "ops/daemon.json -> /etc/docker/daemon.json, restart docker, "
                      "docker compose up -d --force-recreate")
        else:
            lap.catat(OK, f"container {nama}: log {jenis} {opsi if opsi != '{}' else '(rotasi bawaan)'}")
    kode, keluaran = jalankan(["docker", "compose", "logs", "--no-color", "--since", "24h", "backend"],
                              folder=akar, batas=60)
    if kode == 0:
        r = ringkas_log(keluaran)
        status = PERINGATAN if r["5xx"] or r["galat"] else OK
        lap.catat(status, f"log backend 24 jam: {r['jumlah']} permintaan, {len(r['5xx'])} jawaban 5xx, "
                          f"{len(r['galat'])} baris ERROR", f"python3 {NAMA_BERKAS} --ringkas-log" if status != OK else None)


BAGIAN_README = (
    (r"https://", "tautan demo"),
    (r"!\[[^\]]*\]\(", "tangkapan layar"),
    (r"^##+ .*(Teknologi|Tech)", "bagian Teknologi"),
    (r"^##+ .*(Arsitektur|Architecture)", "bagian Arsitektur"),
    (r"^##+ .*(Menjalankan|Instalasi|Getting started|Run)", "cara menjalankan"),
)


def periksa_portofolio(lap, akar):
    readme = akar / "README.md"
    if not readme.is_file():
        lap.catat(GAGAL, "README.md tidak ada di akar repository.", f"python3 {NAMA_BERKAS} --buat readme --keluaran .")
        return
    teks = readme.read_text(encoding="utf-8")
    kurang = [label for pola, label in BAGIAN_README if not re.search(pola, teks, re.M | re.I)]
    if kurang:
        lap.catat(PERINGATAN, f"README belum punya: {', '.join(kurang)}")
    else:
        lap.catat(OK, f"README: demo, tangkapan layar, teknologi, arsitektur, cara menjalankan ({len(teks.split())} kata)")
    sisa = teks.count("<!-- ISI")
    if sisa:
        lap.catat(PERINGATAN, f"README masih punya {sisa} penanda <!-- ISI -->", "Isi dengan kata-kata sendiri, lalu hapus penandanya")
    for gambar in re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", teks):
        if not gambar.startswith("http") and not (akar / gambar).is_file():
            lap.catat(PERINGATAN, f"README menunjuk gambar yang tidak ada: {gambar}")
    lisensi = [f.name for f in akar.glob("LICENSE*")]
    lap.catat(OK if lisensi else INFO, f"lisensi: {lisensi[0]}" if lisensi else
              "tanpa file LICENSE: orang lain tidak boleh memakai kodenya (boleh disengaja)")


def periksa_akhir(akar=".", domain=DOMAIN_CONTOH, api=None, folder_cadangan=None, sambung_ke=None, konteks=None):
    akar = Path(akar).expanduser().resolve()
    domain = rapikan_domain(domain)
    api = rapikan_domain(api) if api else f"api.{domain}"
    folder_cadangan = Path(folder_cadangan or folder_rumah() / "cadangan").expanduser()
    print("=" * 68)
    print(" Pertemuan 30 — CHECKLIST PRODUCTION (siap demo final project?)")
    print(f" Situs: https://{domain}   Repository: {akar}")
    print("=" * 68)
    lap = Laporan()
    di_server = shutil.which("docker") is not None and daftar_container(akar)

    lap.judul("1) Domain, HTTPS, dan aplikasi")
    jawab = periksa_luar(lap, domain, api, sambung_ke, konteks)

    lap.judul("2) Header keamanan")
    for kunci, nama in (("frontend", domain), ("api", api)):
        if kunci in jawab:
            periksa_header(lap, nama, jawab[kunci])
        else:
            lap.catat(INFO, f"{nama}: tidak terjangkau, header tidak diperiksa.")

    lap.judul("3) Rahasia dan repository")
    periksa_repo(lap, akar)

    lap.judul("4) Backup")
    if di_server:
        periksa_cadangan(lap, folder_cadangan)
    else:
        lap.catat(INFO, "bukan di server (tidak ada container proyek): jalankan bagian ini di server.")

    lap.judul("5) Monitoring dan log")
    if di_server:
        periksa_log_docker(lap, akar)
        pakai = shutil.disk_usage("/")
        persen = pakai.used * 100 / pakai.total
        lap.catat(GAGAL if persen >= BATAS_DISK_PERSEN else OK, f"disk / terpakai {persen:.0f}%")
    periksa_jadwal(lap, akar)

    lap.judul("6) Portofolio")
    periksa_portofolio(lap, akar)

    gagal = lap.hitung(GAGAL)
    print("\n" + "-" * 68)
    print(f" Ringkasan: {lap.hitung(OK)} OK, {lap.hitung(PERINGATAN)} peringatan, {gagal} gagal")
    print(" SIAP DEMO." if not gagal else " Selesaikan yang GAGAL sebelum demo.")
    return 1 if gagal else 0


# =====================================================================
# 7. --panduan
# =====================================================================
PANDUAN = f"""
 PERTEMUAN 30 — RINGKASAN LANGKAH  ((L) laptop, (S) server, (G) GitHub)
 -----------------------------------------------------------------------
  1 (L) python3 {NAMA_BERKAS} --buat semua --domain D --keluaran .
        -> ops/ (header Nginx, backup, pulihkan, crontab, daemon.json),
           .github/workflows/pantau.yml, README (atau README.portofolio.md)
  2 (L) baca setiap berkas; git add ops .github {NAMA_BERKAS} ; commit ; push
  3 (S) header keamanan: cp ops/nginx-keamanan.conf ke /etc/nginx/snippets/,
        include di server frontend & API, nginx -t, reload
  4 (S) ops/backup.sh  lalu  ops/pulihkan.sh --latihan   (BUKTIKAN bisa pulih)
  5 (S) rotasi log Docker: ops/daemon.json -> /etc/docker/daemon.json
  6 (S) notifikasi: URL_NOTIFIKASI=https://ntfy.sh/<topik-acak> di .env ;
        aplikasi ntfy di HP, berlangganan topik yang sama
  7 (S) crontab: cat ops/crontab.txt | crontab -   ; uji: --pantau D --lokal
  8 (G) tab Actions -> Pantau Santai -> Run workflow (harus hijau)
  9 (S) uji kegagalan: docker compose stop backend -> notifikasi MASALAH
        dalam 5 menit -> start -> notifikasi PULIH
 10 (L) README: isi semua <!-- ISI -->, tangkapan layar di docs/
 11 (S) --periksa-akhir . --domain D  -> 0 GAGAL = SIAP DEMO
"""


# =====================================================================
# 8. --uji
# =====================================================================
def diam_jalan(fungsi, *args, **kwargs):
    """Menjalankan fungsi tanpa mencetak; mengembalikan (kode, teks)."""
    simpan = tempfile.TemporaryFile("w+")
    lama, sys.stdout = sys.stdout, simpan
    try:
        kode = fungsi(*args, **kwargs)
    finally:
        sys.stdout = lama
    simpan.seek(0)
    return kode, simpan.read()


CONTOH_LOG = """\
backend-1  | [2026-10-20 08:00:01 +0700] [1] [INFO] Starting gunicorn 26.2.0
backend-1  | 198.51.100.7 "GET /api/health HTTP/1.0" 200 412 3ms
backend-1  | 198.51.100.7 "GET /api/todos HTTP/1.0" 200 220 12ms
backend-1  | 198.51.100.7 "PATCH /api/todos/17 HTTP/1.0" 200 80 15ms
backend-1  | 198.51.100.8 "PATCH /api/todos/3?x=1 HTTP/1.0" 404 40 9ms
backend-1  | 203.0.113.9 "GET /api/auth/me HTTP/1.0" 401 60 2ms
backend-1  | 198.51.100.7 "POST /api/conversations/5/chat HTTP/1.0" 200 900 18000ms
backend-1  | 198.51.100.7 "GET /api/dashboard HTTP/1.0" 500 41 950ms
backend-1  | [2026-10-20 08:03:11 +0700] [9] [ERROR] Exception on /api/dashboard [GET]
backend-1  | Traceback (most recent call last):
backend-1  | 192.0.2.1 - - [20/Oct/2026:08:04:00 +0700] "GET /wp-login.php HTTP/1.1" 404 0 "-" "bot"
"""


def buat_sertifikat_uji(folder, hari=20):
    """CA uji + sertifikat santai.test/api.santai.test. Python 3.13 memeriksa
    keyUsage/AKI dengan ketat (VERIFY_X509_STRICT), jadi semuanya ditulis."""
    f = Path(folder)
    (f / "ext.cnf").write_text("subjectAltName=DNS:santai.test,DNS:www.santai.test,DNS:api.santai.test\n"
                               "basicConstraints=CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\n"
                               "extendedKeyUsage=serverAuth\nauthorityKeyIdentifier=keyid,issuer\n"
                               "subjectKeyIdentifier=hash\n")
    langkah = [
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "ca.key", "-out", "ca.crt",
         "-days", "60", "-subj", "/O=Santai Uji/CN=Santai Uji CA", "-addext", "basicConstraints=critical,CA:TRUE",
         "-addext", "keyUsage=critical,keyCertSign,cRLSign", "-addext", "subjectKeyIdentifier=hash"],
        ["openssl", "req", "-newkey", "rsa:2048", "-nodes", "-keyout", "srv.key", "-out", "srv.csr",
         "-subj", "/CN=santai.test"],
        ["openssl", "x509", "-req", "-in", "srv.csr", "-CA", "ca.crt", "-CAkey", "ca.key", "-CAcreateserial",
         "-out", "srv.crt", "-days", str(hari), "-extfile", "ext.cnf"],
    ]
    for perintah in langkah:
        kode, keluaran = jalankan(perintah, folder=str(f))
        if kode != 0:
            return None
    return f / "ca.crt", f / "srv.crt", f / "srv.key"


class ServerTiruan:
    """Frontend + API tiruan di port acak (HTTPS) + pengalih HTTP + penampung notifikasi."""

    def __init__(self, sert, kunci):
        self.mode = "sehat"
        self.notifikasi = []
        induk = self

        class Penangan(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                host = (self.headers.get("Host") or "").split(":")[0]
                kepala = {}
                if induk.mode != "tanpa-header":
                    kepala = {"Strict-Transport-Security": "max-age=31536000",
                              "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
                              "Referrer-Policy": "strict-origin-when-cross-origin"}
                if self.server.server_port == induk.port_http:
                    self.kirim(301, b"", {"Location": f"https://{host}{self.path}"})
                elif host.startswith("api.") and self.path == "/api/health":
                    if induk.mode == "db-mati":
                        self.kirim(503, b'{"galat": "Database tidak terjangkau"}', kepala)
                    else:
                        data = {"data": {"status": "ok", "mode_server": "production", "database": "postgresql"}}
                        self.kirim(200, json.dumps(data).encode(), {**kepala, "Content-Type": "application/json"})
                elif self.path == "/":
                    if induk.mode == "frontend-mati":
                        self.kirim(502, b"Bad Gateway", {"Server": "nginx/1.24.0"})
                    else:
                        self.kirim(200, b"<html>Santai</html>", {**kepala, "Server": "nginx"})
                else:
                    self.kirim(404, b"", {})

            def do_POST(self):
                panjang = int(self.headers.get("Content-Length") or 0)
                induk.notifikasi.append((self.headers.get("Title"), self.rfile.read(panjang).decode()))
                self.kirim(200, b"ok", {})

            def kirim(self, status, isi, kepala):
                self.send_response(status)
                for k, v in kepala.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(isi)))
                self.end_headers()
                self.wfile.write(isi)

        self.https = ThreadingHTTPServer(("127.0.0.1", 0), Penangan)
        konteks = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        konteks.load_cert_chain(sert, kunci)
        self.https.socket = konteks.wrap_socket(self.https.socket, server_side=True)
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Penangan)
        self.port_http = self.http.server_port
        for server in (self.https, self.http):
            threading.Thread(target=server.serve_forever, daemon=True).start()
        self.sambung_ke = {443: ("127.0.0.1", self.https.server_port), 80: ("127.0.0.1", self.port_http)}
        self.url_notifikasi = f"http://127.0.0.1:{self.port_http}/santai-uji"

    def tutup(self):
        for server in (self.https, self.http):
            server.shutdown()
            server.server_close()


def uji():
    # --- berkas yang dibuat ---
    with tempfile.TemporaryDirectory() as folder:
        akar = Path(folder) / "repo"
        (akar / "frontend").mkdir(parents=True)
        (akar / "backend").mkdir()
        (akar / "frontend" / "package.json").write_text('{"dependencies": {"next": "16.4.0", "react": "19.3.0"}}')
        (akar / "backend" / "requirements.txt").write_text("flask==3.1.2\nflask-jwt-extended==4.7.1\ngunicorn==26.2.0\n")
        (akar / "compose.yaml").write_text("name: santai\nservices:\n  db:\n    image: postgres:17-alpine\n"
                                           "  backend:\n    build: ./backend\n  frontend:\n    build: ./frontend\n"
                                           "volumes:\n  data-postgres:\n")
        berkas = buat_berkas("semua", akar, "santai.contoh.id", user="sari", folder="/home/sari/santai-ai")
        assert set(berkas) == set(BERKAS_OPS.values())
        cron = berkas["ops/crontab.txt"]
        assert "R=/home/sari/santai-ai\nL=/home/sari/log-ops\n" in cron and "$R/ops/backup.sh >> $L/backup.log" in cron
        assert "--pantau santai.contoh.id --lokal --diam" in cron
        assert "%" not in "\n".join(b for b in cron.splitlines() if not b.startswith("#")), "cron: % harus di-escape"
        assert json.loads(berkas["ops/daemon.json"])["log-opts"]["max-size"] == "10m"
        assert "max-age=300" in berkas["ops/nginx-keamanan.conf"] and "server_tokens off;" in berkas["ops/nginx-keamanan.conf"]
        assert "--pantau santai.contoh.id\n" in berkas[".github/workflows/pantau.yml"]
        readme = berkas["README.md"]
        assert "Next.js 16.4.0" in readme and "postgres:17-alpine" in readme and "db, backend, frontend" in readme
        assert "```mermaid" in readme and "https://santai.contoh.id" in readme
        try:
            buat_berkas("cron", akar, "santai.contoh.id", user="Bu di")
            raise AssertionError("user tidak sah diterima")
        except ValueError:
            pass
        # tulis: skrip executable, README yang sudah ada tidak ditimpa
        (akar / "README.md").write_text("# lama\n")
        diam_jalan(tulis_berkas, berkas, akar)
        assert (akar / "README.md").read_text() == "# lama\n" and (akar / "README.portofolio.md").is_file()
        for skrip in ("ops/backup.sh", "ops/pulihkan.sh"):
            assert os.access(akar / skrip, os.X_OK)
            kode, keluaran = jalankan(["bash", "-n", str(akar / skrip)])
            assert kode in (0, None), keluaran
            kode, keluaran = jalankan(["shellcheck", "-S", "warning", str(akar / skrip)])
            assert kode in (0, None), keluaran
        kode, keluaran = jalankan(["actionlint", str(akar / ".github/workflows/pantau.yml")])
        assert kode in (0, None), keluaran
        if shutil.which("nginx"):
            conf = Path(folder) / "nginx.conf"
            conf.write_text(f"pid {folder}/nginx.pid; error_log {folder}/err.log; events {{}} http {{ "
                            f"access_log off; server {{ listen 127.0.0.1:1; include {akar}/ops/nginx-keamanan.conf; }} }}\n")
            kode, keluaran = jalankan(["nginx", "-t", "-q", "-c", str(conf)])
            assert kode == 0, keluaran

        # --- README: penanda ISI dan bagian wajib ---
        lap = Laporan(cetak_langsung=False)
        (akar / "README.md").write_text(readme)
        periksa_portofolio(lap, akar)
        assert any("penanda <!-- ISI -->" in p for _, p, _ in lap.butir)
        assert any("gambar yang tidak ada" in p for _, p, _ in lap.butir)
        lap = Laporan(cetak_langsung=False)
        (akar / "README.md").write_text("# X\nhttps://x.id\n## Teknologi\n## Arsitektur\n## Menjalankan\n")
        periksa_portofolio(lap, akar)
        assert any("tangkapan layar" in p for s, p, _ in lap.butir if s == PERINGATAN)

        # --- cadangan: umur, keutuhan, izin, latihan ---
        cad = Path(folder) / "cadangan"
        cad.mkdir()
        lama = cad / "santai-20261001-021500.sql.gz"
        with gzip.open(lama, "wb") as f:
            f.write(b"-- dump\n-- PostgreSQL database dump complete\n")
        os.utime(lama, (time.time() - 50 * 3600,) * 2)
        lap = Laporan(cetak_langsung=False)
        periksa_cadangan(lap, cad)
        assert lap.butir[0][0] == GAGAL and "50 jam" in lap.butir[0][1]
        assert any("belum pernah DIUJI" in p for _, p, _ in lap.butir)
        baru = cad / "santai-20261020-021500.sql.gz"
        with gzip.open(baru, "wb") as f:
            f.write(b"-- dump terpotong di tengah\nINSERT INTO")
        baru.chmod(0o644)
        lap = Laporan(cetak_langsung=False)
        periksa_cadangan(lap, cad)
        status = [s for s, _, _ in lap.butir]
        assert status[0] == OK and status[1] == GAGAL and PERINGATAN in status[2:3]
        baru.write_bytes(b"bukan gzip")
        lap = Laporan(cetak_langsung=False)
        periksa_cadangan(lap, cad)
        assert any("rusak" in p for _, p, _ in lap.butir)

        # --- riwayat git dengan .env & pola rahasia ---
        if shutil.which("git"):
            repo = Path(folder) / "git"
            repo.mkdir()
            git = ["git", "-C", str(repo), "-c", "user.name=u", "-c", "user.email=u@x", "-c", "commit.gpgsign=false"]
            jalankan(git[:3] + ["init", "-q"])
            (repo / ".env").write_text("JWT_SECRET_KEY=" + "ab" * 32 + "\n")
            (repo / ".env.compose.example").write_text("JWT_SECRET_KEY=GANTI\n")
            jalankan(git + ["add", "-A"])
            jalankan(git + ["commit", "-qm", "salah"])
            jalankan(git + ["rm", "-q", "--cached", ".env"])
            (repo / ".gitignore").write_text(".env\n")
            jalankan(git + ["add", "-A"])
            jalankan(git + ["commit", "-qm", "perbaiki"])
            lap = Laporan(cetak_langsung=False)
            periksa_repo(lap, repo)
            teks = "\n".join(p for _, p, _ in lap.butir)
            assert "riwayat git pernah memuat: .env" in teks and ".env.compose.example" not in teks, teks
            assert "berizin 644" in teks

    # --- ringkasan log ---
    r = ringkas_log(CONTOH_LOG)
    assert r["jumlah"] == 8 and r["kelas"]["5xx"] == 1 and r["kelas"]["4xx"] == 3, r
    assert r["endpoint"]["PATCH /api/todos/<id>"]["jumlah"] == 2
    assert r["endpoint"]["POST /api/conversations/<id>/chat"]["aliran"] and r["aliran"] == 1
    assert len(r["galat"]) == 2 and len(r["ip"]) == 4 and r["status"][401] == 1
    kode, teks = diam_jalan(cetak_ringkasan, r, "contoh")
    assert kode == 1 and "950 / 950    GET /api/dashboard" in teks and "18000" not in teks.split("Chat mengalir")[0]
    assert diam_jalan(cetak_ringkasan, ringkas_log(CONTOH_LOG.split("backend-1  | 198.51.100.7 \"GET /api/dash")[0]), "x")[0] == 0

    # --- pantau & header dengan server HTTPS tiruan ---
    if not shutil.which("openssl"):
        print(" (openssl tidak ada: uji pantau HTTPS dilewati)")
    else:
        with tempfile.TemporaryDirectory() as folder:
            ca, sert, kunci = buat_sertifikat_uji(folder)
            konteks = ssl.create_default_context(cafile=str(ca))
            server = ServerTiruan(sert, kunci)
            try:
                status = Path(folder) / "status.json"
                ikut = dict(sambung_ke=server.sambung_ke, konteks=konteks, file_status=status,
                            url_notifikasi=server.url_notifikasi)
                kode, teks = diam_jalan(pantau, "santai.test", **ikut)
                assert kode == 0 and "SEHAT" in teks and "sertifikat santai.test: 20 hari lagi (Santai Uji" in teks, teks
                assert "-> 301 ke HTTPS" in teks and "(production, postgresql" in teks
                assert server.notifikasi == []                       # sehat sejak awal: diam
                kode, teks = diam_jalan(pantau, "santai.test", batas_hari=30, **ikut)
                assert kode == 1 and "Pembaruan otomatis macet" in teks   # sertifikat < 30 hari
                assert server.notifikasi[-1][0] == "Santai: MASALAH (2)"
                server.mode = "db-mati"
                kode, teks = diam_jalan(pantau, "santai.test", diam=True, **ikut)
                assert kode == 1 and "MASALAH: " in teks and "503" in teks
                assert len(server.notifikasi) == 2 and "503" in server.notifikasi[-1][1]   # masalah BARU: dikirim
                kode, teks = diam_jalan(pantau, "santai.test", diam=True, **ikut)
                assert kode == 1 and len(server.notifikasi) == 2     # masalah yang sama: TIDAK dikirim lagi
                server.mode = "sehat"
                kode, teks = diam_jalan(pantau, "santai.test", diam=True, **ikut)
                assert kode == 0 and "SEHAT" in teks and len(server.notifikasi) == 3, (kode, teks, server.notifikasi)
                assert server.notifikasi[-1][0] == "Santai: PULIH"
                kode, teks = diam_jalan(pantau, "santai.test", diam=True, **ikut)
                assert teks == "" and len(server.notifikasi) == 3     # sehat & tidak berubah: sunyi
                assert json.loads(status.read_text())["keadaan"] == "sehat"
                # sertifikat tidak dipercaya (tanpa CA uji)
                lap = Laporan(cetak_langsung=False)
                periksa_luar(lap, "santai.test", "api.santai.test", server.sambung_ke, ssl.create_default_context())
                assert "sertifikat tidak sah" in lap.butir[0][1]
                # header keamanan
                lap = Laporan(cetak_langsung=False)
                periksa_header(lap, "santai.test", minta("https://santai.test/", server.sambung_ke, konteks))
                assert [s for s, _, _ in lap.butir] == [OK]
                server.mode = "tanpa-header"
                lap = Laporan(cetak_langsung=False)
                periksa_header(lap, "santai.test", minta("https://santai.test/", server.sambung_ke, konteks))
                assert lap.butir[0][0] == GAGAL and "HSTS, nosniff" in lap.butir[0][1]
                server.mode = "frontend-mati"
                lap = Laporan(cetak_langsung=False)
                periksa_header(lap, "santai.test", minta("https://santai.test/", server.sambung_ke, konteks))
                assert any("membocorkan versi (nginx/1.24.0)" in p for _, p, _ in lap.butir)
            finally:
                server.tutup()

    # --- notifikasi: bentuk pesan Telegram & Discord ---
    tangkap = []

    class Palsu:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class Pembuka:
        def open(self, permintaan, timeout):
            tangkap.append(permintaan)
            return Palsu()

    asli = urllib.request.build_opener
    urllib.request.build_opener = lambda *a: Pembuka()
    try:
        kirim_notifikasi("https://api.telegram.org/botX/sendMessage?chat_id=1", "Santai: PULIH", "ok")
        kirim_notifikasi("https://discord.com/api/webhooks/1/abc", "Santai: PULIH", "ok")
        kirim_notifikasi("https://ntfy.sh/santai-ab12", "Santai: MASALAH (1)", "- backend mati")
    finally:
        urllib.request.build_opener = asli
    assert tangkap[0].data == b"text=Santai%3A+PULIH%0Aok"
    assert json.loads(tangkap[1].data) == {"content": "**Santai: PULIH**\nok"}
    assert tangkap[2].get_header("Title") == "Santai: MASALAH (1)" and tangkap[2].get_header("Tags") == "rotating_light"

    print("Uji Pertemuan 30 lolos: 7 berkas (header Nginx, backup, pulihkan, crontab, daemon.json,")
    print("workflow pantau, README), pemeriksa cadangan/riwayat git/README, ringkasan log, dan pantau")
    print("HTTPS tiruan (sertifikat, 301, 503, 502, notifikasi hanya saat keadaan berubah).")
    return 0


# =====================================================================
# 9. PROGRAM UTAMA
# =====================================================================
def utama():
    pengurai = argparse.ArgumentParser(description="Asisten siap rilis & monitoring (Pertemuan 30)")
    pengurai.add_argument("--panduan", action="store_true")
    pengurai.add_argument("--buat", choices=["semua", *BERKAS_OPS])
    pengurai.add_argument("--domain", default=DOMAIN_CONTOH, help=f"domain frontend (bawaan: {DOMAIN_CONTOH})")
    pengurai.add_argument("--api", help="domain backend (bawaan: api.<domain>)")
    pengurai.add_argument("--user", default=USER_CONTOH, help="user Linux di server (untuk crontab)")
    pengurai.add_argument("--folder", help="folder repository di server (bawaan: /home/<user>/santai-ai)")
    pengurai.add_argument("--keluaran", metavar="FOLDER", help="akar repository tujuan (mis. .)")
    pengurai.add_argument("--timpa", action="store_true")
    pengurai.add_argument("--pantau", metavar="DOMAIN")
    pengurai.add_argument("--lokal", action="store_true", help="--pantau: + disk, RAM, container, cadangan")
    pengurai.add_argument("--diam", action="store_true", help="--pantau: cetak hanya bila ada masalah/berubah")
    pengurai.add_argument("--batas-hari", type=int, default=BATAS_HARI_SERTIFIKAT)
    pengurai.add_argument("--status-file", help="bawaan dengan --lokal: ~/log-ops/pantau-status.json")
    pengurai.add_argument("--sambung-ke", metavar="IP", help="sambung ke IP ini (DNS belum mengarah)")
    pengurai.add_argument("--folder-cadangan", help="bawaan: ~/cadangan")
    pengurai.add_argument("--ringkas-log", nargs="?", const="", metavar="FILE")
    pengurai.add_argument("--sejak", default="24h")
    pengurai.add_argument("--periksa-akhir", nargs="?", const=".", metavar="FOLDER")
    pengurai.add_argument("--uji", action="store_true")
    p = pengurai.parse_args()
    try:
        if p.uji:
            return uji()
        if p.buat:
            akar = p.keluaran or "."
            ikut = (akar, p.domain, p.api, p.user, p.folder)
            if p.buat == "semua" and p.keluaran:
                # README dibuat TERAKHIR supaya struktur folder & lencana memuat ops/ dan pantau.yml
                tulis_berkas(buat_berkas("semua", *ikut, kecuali=("readme",)), p.keluaran, p.timpa)
                kode = tulis_berkas(buat_berkas("readme", *ikut), p.keluaran, p.timpa)
            else:
                kode = tulis_berkas(buat_berkas(p.buat, *ikut), p.keluaran, p.timpa)
            if p.buat in ("semua", "cron") and p.keluaran:
                print(f"\n Notifikasi ke HP: tambahkan ke .env di server (topik acak = kata sandinya):\n"
                      f"   URL_NOTIFIKASI=https://ntfy.sh/santai-{secrets.token_hex(6)}")
            return kode
        if p.pantau:
            env = baca_env(Path.cwd() / ".env")
            url = os.environ.get("URL_NOTIFIKASI") or env.get("URL_NOTIFIKASI")
            status = p.status_file or (str(folder_rumah() / "log-ops" / "pantau-status.json") if p.lokal else None)
            return pantau(p.pantau, p.api, p.lokal, p.diam, ".", p.folder_cadangan, status, url,
                          p.sambung_ke, None, p.batas_hari)
        if p.ringkas_log is not None:
            teks, sumber = ambil_log(p.ringkas_log, p.sejak, ".")
            return cetak_ringkasan(ringkas_log(teks), sumber)
        if p.periksa_akhir:
            return periksa_akhir(p.periksa_akhir, p.domain, p.api, p.folder_cadangan, p.sambung_ke)
    except ValueError as galat:
        print(f" GAGAL: {galat}")
        return 1
    print(PANDUAN)
    return 0


if __name__ == "__main__":
    sys.exit(utama())
