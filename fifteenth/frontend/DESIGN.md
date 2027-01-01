# DESIGN.md: Santai AI Assistant (Ruang Belajar Hangat)

## Design Read
Reading this as: **ruang kerja tanya-jawab asisten belajar berbasis dokumen (RAG)** for **peserta dan pengajar kursus Python Fullstack Kelas Santai**, in a **Ruang Belajar Hangat (kertas buku catatan krem hangat & tinta hijau pinus)** style, dial **ENERGY 2 / RHYTHM 2 / MOTION 1**.

## Dials
- `Dial: ENERGY 2 / RHYTHM 2 / MOTION 1`

## One-Line Reasons for Major Decisions (R-31)
- **Color Palette (2 core + 1 accent):** Kertas krem hangat (`#F7F3EA` / `#FFFDF8`) dan meja pinus gelap (`#141B17` / `#1C2520`) mengurangi silau saat membaca jawaban panjang dibanding putih/hitam murni, sedangkan satu aksen hijau pinus (`#1F5C44` terang / `#6CC09B` gelap) dikhususkan untuk aksi utama dan indikator fokus agar hierarki langsung terbaca.
- **Typography:** Judul memakai serif buku cetak (`Georgia` / `Newsreader`) untuk menghadirkan karakter lembar catatan materi kursus, dipadukan sans humanis (`Segoe UI` / `Plus Jakarta Sans`) untuk keterbacaan percakapan Bahasa Indonesia, dan monospace khusus untuk potongan kode/endpoint nyata.
- **Layout:** Layar masuk memakai komposisi asimetris dua kolom (ringkasan status backend live di kiri + lembar masuk/daftar di kanan), sedangkan ruang belajar memakai lembar baca terfokus (`max-width: 72ch`) diapit daftar topik di kiri dan panel pustaka RAG + meteran kuota token asli di kanan.
- **Spacing & Radius:** Skala radius dibedakan secara fungsional (`4px` label sitasi sumber, `8px` kontrol input & tombol, `12px` lembar dialog/kartu) supaya input, label, dan wadah tidak melebur jadi bentuk kapsul seragam.
- **Identity Motif:** Garis jilid ganda di tepi atas lembar utama (*double-rule notebook header*) dan penanda sitasi dokumen asli (`Sumber: ...`) di bawah setiap jawaban asisten.
- **Icons & Visual Assets:** Identitas memakai tipografi teks `"Santai AI"` tanpa logo gambar buatan; ikon SVG fungsional dibuat khusus hanya pada kontrol yang terbantu isyarat visual (toggle tema, perlihatkan sandi, buka panel mobile) dan selalu dipasangkan dengan label aksesibel.

## ERP & Live LLM Analyst Decisions (R-31)
- **Workspace Switcher:** Navigasi dua area di header (`Diskusi Materi (RAG)` dan `Operasional ERP & AI`) menggunakan `<nav>` semantik dan garis bawah tebal `3px` + aksen hijau pinus (`aria-current="page"`) agar perpindahan fokus antara belajar materi dan administrasi kursus tetap satu klik tanpa membebani satu layar.
- **ERP Metrics Strip:** Hanya menampilkan 3 angka operasional nyata dari SQLite (`Pembayaran Masuk`, `Piutang Belum Lunas`, dan `Keterisian Kursi Kelas`) tanpa angka/persentase delta karangan supaya admin langsung tahu arus kas dan sisa kursi.
- **Responsive Invoice Table:** Memakai `<table>` semantik di dalam `@container` (`container-type: inline-size`) yang berubah menjadi tumpukan kartu berlabel (`data-label`) di bawah lebar `620px` agar kolom tagihan tetap terbaca utuh di ponsel tanpa geser horizontal halaman.
- **Live LLM ERP Analyst:** Ditempatkan berdampingan dengan buku besar tagihan di layar lebar (`>= 1080px`) supaya admin bisa langsung meminta prioritas penagihan dan melihat efek pencatatan pembayaran secara seketika.
