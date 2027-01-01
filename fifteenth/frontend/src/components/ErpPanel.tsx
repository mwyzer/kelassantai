"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  analyzeErpWithLlm,
  ApiError,
  createErpBatch,
  createErpInvoice,
  createErpStudent,
  deleteErpInvoice,
  ErpAiAnalysisResponse,
  ErpInvoiceItem,
  ErpOverviewResponse,
  getErpOverview,
  payErpInvoice,
  seedErpSampleData,
} from "@/lib/api";

interface ErpPanelProps {
  token: string;
  onQuotaUpdated: (usage: {
    token_hari_ini: number;
    batas_harian: number;
  }) => void;
  onAuthExpired: () => void;
}

const PROMPT_ANALISIS_CEPAT = [
  "Siapa peserta yang masih memiliki sisa tunggakan dan kapan jatuh temponya?",
  "Evaluasi keterisian kuota tiap batch kelas serta total pemasukan yang sudah masuk.",
  "Susun prioritas tindak lanjut admin keuangan minggu ini berdasarkan data invoice.",
];

function formatRupiah(angka: number): string {
  return `Rp${angka.toLocaleString("id-ID")}`;
}

function labelStatusTagihan(status: ErpInvoiceItem["status"]): string {
  if (status === "lunas") return "Lunas";
  if (status === "cicilan") return "Cicilan Berjalan";
  return "Belum Bayar";
}

export function ErpPanel({
  token,
  onQuotaUpdated,
  onAuthExpired,
}: ErpPanelProps) {
  // ERP overview states (R-27: loading, error, empty, data)
  const [erp, setErp] = useState<ErpOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [seeding, setSeeding] = useState(false);

  // Invoice status filter (3 choices -> visible radio buttons per Modern Web Guidance)
  const [filterStatus, setFilterStatus] = useState<
    "semua" | "belum_lunas" | "lunas"
  >("semua");

  // LLM Analyst states
  const [aiQuestion, setAiQuestion] = useState("");
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);
  const [aiResult, setAiResult] = useState<ErpAiAnalysisResponse | null>(null);

  // Form states: Batch
  const [kodeBatch, setKodeBatch] = useState("");
  const [namaKelas, setNamaKelas] = useState("");
  const [biayaBatch, setBiayaBatch] = useState("2500000");
  const [kuotaBatch, setKuotaBatch] = useState("20");
  const [statusBatch, setStatusBatch] = useState("berjalan");
  const [batchFormErr, setBatchFormErr] = useState<string | null>(null);
  const [savingBatch, setSavingBatch] = useState(false);

  // Form states: Student
  const [stuBatchId, setStuBatchId] = useState<string>("");
  const [stuNama, setStuNama] = useState("");
  const [stuEmail, setStuEmail] = useState("");
  const [stuHp, setStuHp] = useState("");
  const [stuBuatTagihan, setStuBuatTagihan] = useState(true);
  const [stuJatuhTempo, setStuJatuhTempo] = useState("2027-01-31");
  const [stuFormErr, setStuFormErr] = useState<string | null>(null);
  const [savingStu, setSavingStu] = useState(false);

  // Form states: Manual Invoice
  const [invPesertaId, setInvPesertaId] = useState<string>("");
  const [invKeterangan, setInvKeterangan] = useState("");
  const [invNominal, setInvNominal] = useState("1250000");
  const [invJatuhTempo, setInvJatuhTempo] = useState("2027-02-15");
  const [invFormErr, setInvFormErr] = useState<string | null>(null);
  const [savingInv, setSavingInv] = useState(false);

  // Form states: Record Payment
  const [activePayInvoice, setActivePayInvoice] =
    useState<ErpInvoiceItem | null>(null);
  const [payNominal, setPayNominal] = useState("");
  const [payMetode, setPayMetode] = useState("Transfer Bank");
  const [payFormErr, setPayFormErr] = useState<string | null>(null);
  const [savingPay, setSavingPay] = useState(false);

  // Delete confirmation state
  const [pendingDeleteInv, setPendingDeleteInv] =
    useState<ErpInvoiceItem | null>(null);
  const [deletingInv, setDeletingInv] = useState(false);

  // Native <dialog> refs
  const batchDialogRef = useRef<HTMLDialogElement>(null);
  const studentDialogRef = useRef<HTMLDialogElement>(null);
  const invoiceDialogRef = useRef<HTMLDialogElement>(null);
  const payDialogRef = useRef<HTMLDialogElement>(null);
  const deleteInvDialogRef = useRef<HTMLDialogElement>(null);

  const check401 = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) {
        onAuthExpired();
        return true;
      }
      return false;
    },
    [onAuthExpired]
  );

  const loadErp = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getErpOverview(token);
      setErp(data);
      if (data.batches.length > 0) {
        setStuBatchId((prev) => prev || String(data.batches[0].id));
      }
      if (data.peserta.length > 0) {
        setInvPesertaId((prev) => prev || String(data.peserta[0].id));
      }
    } catch (err) {
      if (check401(err)) return;
      setError(
        err instanceof ApiError
          ? err.message
          : "Gagal memuat data operasional ERP."
      );
    } finally {
      setLoading(false);
    }
  }, [token, check401]);

  useEffect(() => {
    void loadErp();
  }, [loadErp]);

  async function handleSeedSample() {
    setSeeding(true);
    setError(null);
    try {
      await seedErpSampleData(token);
      await loadErp();
    } catch (err) {
      if (check401(err)) return;
      setError(
        err instanceof ApiError
          ? err.message
          : "Gagal memuat data contoh latihan ERP."
      );
    } finally {
      setSeeding(false);
    }
  }

  async function handleRunAiAnalysis(questionText: string) {
    const clean = questionText.trim();
    if (!clean || aiLoading) return;
    setAiLoading(true);
    setAiError(null);
    try {
      const res = await analyzeErpWithLlm(token, clean);
      setAiResult(res);
      onQuotaUpdated({
        token_hari_ini: res.pemakaian.token_hari_ini,
        batas_harian: res.pemakaian.batas_harian,
      });
    } catch (err) {
      if (check401(err)) return;
      if (err instanceof ApiError) {
        const retryNote = err.retryAfterSeconds
          ? ` Tunggu sekitar ${err.retryAfterSeconds} detik.`
          : "";
        setAiError(`${err.message}${retryNote}`);
      } else {
        setAiError("Gagal menjalankan analisis AI atas data ERP.");
      }
    } finally {
      setAiLoading(false);
    }
  }

  async function handleCreateBatch(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBatchFormErr(null);
    const biayaNum = Number(biayaBatch);
    const kuotaNum = Number(kuotaBatch);
    if (!kodeBatch.trim() || !namaKelas.trim()) {
      setBatchFormErr("Kode batch dan nama kelas wajib diisi.");
      return;
    }
    if (Number.isNaN(biayaNum) || biayaNum < 0 || Number.isNaN(kuotaNum) || kuotaNum < 1) {
      setBatchFormErr("Masukkan angka biaya (>= 0) dan kuota (>= 1) yang valid.");
      return;
    }
    setSavingBatch(true);
    try {
      const created = await createErpBatch(token, {
        kode_batch: kodeBatch.trim(),
        nama_kelas: namaKelas.trim(),
        biaya: biayaNum,
        kuota: kuotaNum,
        status: statusBatch,
      });
      setKodeBatch("");
      setNamaKelas("");
      setStuBatchId(String(created.id));
      batchDialogRef.current?.close();
      await loadErp();
    } catch (err) {
      if (check401(err)) return;
      setBatchFormErr(
        err instanceof ApiError ? err.message : "Gagal menyimpan batch kelas."
      );
    } finally {
      setSavingBatch(false);
    }
  }

  async function handleCreateStudent(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setStuFormErr(null);
    if (!stuBatchId || !stuNama.trim() || !stuEmail.includes("@")) {
      setStuFormErr("Pilih batch, isi nama lengkap, dan masukkan email yang valid.");
      return;
    }
    setSavingStu(true);
    try {
      const created = await createErpStudent(token, {
        batch_id: Number(stuBatchId),
        nama: stuNama.trim(),
        email: stuEmail.trim(),
        nomor_hp: stuHp.trim() || "-",
        buat_tagihan_awal: stuBuatTagihan,
        jatuh_tempo: stuJatuhTempo,
      });
      setStuNama("");
      setStuEmail("");
      setStuHp("");
      setInvPesertaId(String(created.peserta.id));
      studentDialogRef.current?.close();
      await loadErp();
    } catch (err) {
      if (check401(err)) return;
      setStuFormErr(
        err instanceof ApiError ? err.message : "Gagal mendaftarkan peserta."
      );
    } finally {
      setSavingStu(false);
    }
  }

  async function handleCreateInvoice(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setInvFormErr(null);
    const nom = Number(invNominal);
    if (!invPesertaId || !invKeterangan.trim() || Number.isNaN(nom) || nom <= 0) {
      setInvFormErr("Pilih peserta, tulis keterangan, dan isi nominal tagihan > 0.");
      return;
    }
    setSavingInv(true);
    try {
      await createErpInvoice(token, {
        peserta_id: Number(invPesertaId),
        keterangan: invKeterangan.trim(),
        nominal: nom,
        nominal_terbayar: 0,
        jatuh_tempo: invJatuhTempo,
        metode_bayar: "-",
      });
      setInvKeterangan("");
      invoiceDialogRef.current?.close();
      await loadErp();
    } catch (err) {
      if (check401(err)) return;
      setInvFormErr(
        err instanceof ApiError ? err.message : "Gagal membuat tagihan baru."
      );
    } finally {
      setSavingInv(false);
    }
  }

  function openPayDialog(inv: ErpInvoiceItem) {
    setActivePayInvoice(inv);
    setPayNominal(String(inv.sisa_tagihan));
    setPayMetode("Transfer Bank");
    setPayFormErr(null);
    const dlg = payDialogRef.current;
    if (dlg && !dlg.open) dlg.showModal();
  }

  async function handleRecordPayment(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!activePayInvoice) return;
    setPayFormErr(null);
    const bayar = Number(payNominal);
    if (Number.isNaN(bayar) || bayar <= 0) {
      setPayFormErr("Masukkan nominal pembayaran lebih dari Rp0.");
      return;
    }
    setSavingPay(true);
    try {
      await payErpInvoice(token, activePayInvoice.id, {
        nominal_bayar: bayar,
        metode_bayar: payMetode,
      });
      payDialogRef.current?.close();
      setActivePayInvoice(null);
      await loadErp();
    } catch (err) {
      if (check401(err)) return;
      setPayFormErr(
        err instanceof ApiError ? err.message : "Gagal mencatat pembayaran."
      );
    } finally {
      setSavingPay(false);
    }
  }

  async function handleConfirmDeleteInvoice() {
    if (!pendingDeleteInv) return;
    setDeletingInv(true);
    try {
      await deleteErpInvoice(token, pendingDeleteInv.id);
      deleteInvDialogRef.current?.close();
      setPendingDeleteInv(null);
      await loadErp();
    } catch (err) {
      if (check401(err)) return;
      setError(
        err instanceof ApiError ? err.message : "Gagal menghapus tagihan."
      );
      deleteInvDialogRef.current?.close();
    } finally {
      setDeletingInv(false);
    }
  }

  const filteredInvoices = (erp?.tagihan || []).filter((inv) => {
    if (filterStatus === "lunas") return inv.status === "lunas";
    if (filterStatus === "belum_lunas") return inv.status !== "lunas";
    return true;
  });

  return (
    <main id="konten-utama" tabIndex={-1} className="erp-layout">
      <section
        className="notebook-sheet erp-ledger-card"
        aria-labelledby="judul-erp-utama"
      >
        <div className="notebook-rule">
          <div className="erp-header-row">
            <div>
              <h1
                id="judul-erp-utama"
                style={{ fontSize: "clamp(1.3rem, 1.9vw + 0.8rem, 1.75rem)" }}
              >
                Buku Besar ERP Kursus & Tagihan Peserta
              </h1>
              <p className="field-hint" style={{ marginBottom: 0 }}>
                Kelola batch kelas, pendaftaran peserta, dan pembayaran cicilan.
                Seluruh angka di bawah dihitung langsung dari database SQLite.
              </p>
            </div>
            <div className="erp-action-bar">
              <button
                type="button"
                className="btn btn-primary btn-compact"
                onClick={() => {
                  setBatchFormErr(null);
                  batchDialogRef.current?.showModal();
                }}
              >
                Tambah Batch Kelas
              </button>
              <button
                type="button"
                className="btn btn-compact"
                disabled={!erp || erp.batches.length === 0}
                onClick={() => {
                  setStuFormErr(null);
                  studentDialogRef.current?.showModal();
                }}
              >
                Daftarkan Peserta
              </button>
              <button
                type="button"
                className="btn btn-compact"
                disabled={!erp || erp.peserta.length === 0}
                onClick={() => {
                  setInvFormErr(null);
                  invoiceDialogRef.current?.showModal();
                }}
              >
                Buat Tagihan
              </button>
            </div>
          </div>
        </div>

        {loading && (
          <div role="status" aria-live="polite" className="status-box">
            Memuat data batch kelas, peserta, dan tagihan dari server...
          </div>
        )}

        {!loading && error && (
          <div role="alert" className="status-box status-box-error">
            <p style={{ marginBottom: "0.5rem" }}>
              <strong>Gagal memuat ERP:</strong> {error}
            </p>
            <button
              type="button"
              className="btn btn-compact"
              onClick={() => void loadErp()}
            >
              Coba Lagi
            </button>
          </div>
        )}

        {!loading && !error && erp && (
          <>
            {/* 3 metrik keputusan operasional nyata dari SQLite (tanpa angka/delta karangan) */}
            <dl className="erp-metrics-strip">
              <div className="erp-metric-box">
                <dt>Pembayaran Masuk</dt>
                <dd>{formatRupiah(erp.ringkasan.total_pembayaran_masuk)}</dd>
                <span className="field-hint">
                  Dari total tagihan{" "}
                  {formatRupiah(erp.ringkasan.total_nilai_tagihan)} (
                  {erp.ringkasan.invoice_lunas} lunas)
                </span>
              </div>
              <div className="erp-metric-box">
                <dt>Piutang Belum Lunas</dt>
                <dd>{formatRupiah(erp.ringkasan.total_piutang)}</dd>
                <span className="field-hint">
                  {erp.ringkasan.invoice_cicilan} cicilan berjalan ·{" "}
                  {erp.ringkasan.invoice_belum_bayar} belum bayar
                </span>
              </div>
              <div className="erp-metric-box">
                <dt>Keterisian Kursi Kelas</dt>
                <dd>
                  {erp.ringkasan.total_peserta} / {erp.ringkasan.total_kuota}{" "}
                  peserta
                </dd>
                <span className="field-hint">
                  Tersebar pada {erp.ringkasan.jumlah_batch} batch kelas
                </span>
              </div>
            </dl>

            {erp.batches.length === 0 ? (
              <div className="status-box" style={{ marginTop: "1.1rem" }}>
                <p style={{ marginBottom: "0.75rem" }}>
                  <strong>Database ERP masih kosong.</strong> Mulai dengan
                  membuat batch kelas pertama Anda, atau muat data latihan
                  berlabel <code>(Contoh)</code> untuk mencoba alur penagihan
                  dan analisis LLM.
                </p>
                <div className="erp-action-bar">
                  <button
                    type="button"
                    className="btn btn-primary btn-compact"
                    onClick={() => batchDialogRef.current?.showModal()}
                  >
                    Buat Batch Pertama
                  </button>
                  <button
                    type="button"
                    className="btn btn-compact"
                    disabled={seeding}
                    onClick={() => void handleSeedSample()}
                  >
                    {seeding
                      ? "Memuat data latihan..."
                      : "Muat Data Latihan ERP (Contoh)"}
                  </button>
                </div>
              </div>
            ) : (
              <>
                {/* Ringkasan Batch Aktif */}
                <div style={{ marginTop: "1.25rem" }}>
                  <h2>Daftar Batch & Kuota Kelas</h2>
                  <div className="batch-strip">
                    {erp.batches.map((b) => (
                      <div key={b.id} className="batch-card">
                        <div
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            gap: "0.5rem",
                            alignItems: "baseline",
                          }}
                        >
                          <strong>{b.kode_batch}</strong>
                          <span className="source-tag">Status: {b.status}</span>
                        </div>
                        <p style={{ margin: "0.3rem 0", fontWeight: 600 }}>
                          {b.nama_kelas}
                        </p>
                        <p className="field-hint" style={{ margin: 0 }}>
                          Biaya {formatRupiah(b.biaya)} · Terisi{" "}
                          <strong>
                            {b.jumlah_peserta}/{b.kuota}
                          </strong>{" "}
                          (sisa {b.sisa_kuota} kursi)
                        </p>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Tabel Tagihan Responsif (@container stacked di layar sempit) */}
                <div style={{ marginTop: "1.4rem" }}>
                  <div className="erp-table-toolbar">
                    <h2 style={{ marginBottom: 0 }}>
                      Daftar Tagihan & Cicilan ({filteredInvoices.length})
                    </h2>
                    <fieldset className="filter-fieldset">
                      <legend className="visually-hidden">
                        Saring status tagihan
                      </legend>
                      {(
                        [
                          ["semua", "Semua"],
                          ["belum_lunas", "Belum Lunas"],
                          ["lunas", "Lunas"],
                        ] as const
                      ).map(([val, label]) => (
                        <label key={val} className="filter-radio-label">
                          <input
                            type="radio"
                            name="filter_status_tagihan"
                            value={val}
                            checked={filterStatus === val}
                            onChange={() => setFilterStatus(val)}
                          />
                          <span>{label}</span>
                        </label>
                      ))}
                    </fieldset>
                  </div>

                  {filteredInvoices.length === 0 ? (
                    <div className="status-box" style={{ marginTop: "0.75rem" }}>
                      Tidak ada tagihan pada filter ini. Gunakan tombol{" "}
                      <strong>Daftarkan Peserta</strong> atau{" "}
                      <strong>Buat Tagihan</strong> di atas untuk menambah
                      catatan pembayaran.
                    </div>
                  ) : (
                    <div
                      tabIndex={0}
                      role="region"
                      aria-labelledby="caption-tabel-erp"
                      className="erp-table-wrapper"
                    >
                      <table className="erp-table">
                        <caption
                          id="caption-tabel-erp"
                          className="visually-hidden"
                        >
                          Tabel tagihan pembayaran peserta kursus Kelas Santai
                        </caption>
                        <thead>
                          <tr>
                            <th scope="col">Invoice</th>
                            <th scope="col">Peserta & Batch</th>
                            <th scope="col">Rincian & Jatuh Tempo</th>
                            <th scope="col">Terbayar / Sisa</th>
                            <th scope="col">Status</th>
                            <th scope="col">Tindakan</th>
                          </tr>
                        </thead>
                        <tbody>
                          {filteredInvoices.map((inv) => (
                            <tr key={inv.id}>
                              <th scope="row">{inv.nomor_invoice}</th>
                              <td data-label="Peserta">
                                <strong>{inv.nama_peserta}</strong>
                                <div className="field-hint">
                                  {inv.kode_batch}
                                </div>
                              </td>
                              <td data-label="Rincian">
                                <div>{inv.keterangan}</div>
                                <div className="field-hint">
                                  Tempo: {inv.jatuh_tempo} · Metode:{" "}
                                  {inv.metode_bayar}
                                </div>
                              </td>
                              <td data-label="Nominal">
                                <div>
                                  <strong>
                                    {formatRupiah(inv.nominal_terbayar)}
                                  </strong>{" "}
                                  / {formatRupiah(inv.nominal)}
                                </div>
                                <div className="field-hint">
                                  Sisa: {formatRupiah(inv.sisa_tagihan)}
                                </div>
                              </td>
                              <td data-label="Status">
                                <span
                                  className={`invoice-status invoice-status-${inv.status}`}
                                >
                                  {labelStatusTagihan(inv.status)}
                                </span>
                              </td>
                              <td data-label="Tindakan">
                                <div className="table-row-actions">
                                  {inv.sisa_tagihan > 0 && (
                                    <button
                                      type="button"
                                      className="btn btn-primary btn-compact"
                                      onClick={() => openPayDialog(inv)}
                                    >
                                      Catat Bayar
                                    </button>
                                  )}
                                  <button
                                    type="button"
                                    className="btn btn-compact"
                                    aria-label={`Hapus invoice ${inv.nomor_invoice}`}
                                    onClick={() => {
                                      setPendingDeleteInv(inv);
                                      deleteInvDialogRef.current?.showModal();
                                    }}
                                  >
                                    Hapus
                                  </button>
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </>
            )}
          </>
        )}
      </section>

      {/* Kolom Kanan: Asisten Analis Operasional ERP (LLM) */}
      <aside
        className="notebook-sheet erp-ai-card"
        aria-labelledby="judul-analis-ai"
      >
        <div className="notebook-rule">
          <h2 id="judul-analis-ai">Analis Operasional AI (LLM)</h2>
          <p className="field-hint" style={{ marginBottom: 0 }}>
            Santi membaca snapshot batch, peserta, pemasukan, dan piutang
            langsung dari database ERP lalu menyusun analisis atau prioritas
            penagihan.
          </p>
        </div>

        <div className="starter-grid" style={{ marginTop: 0, marginBottom: "0.9rem" }}>
          {PROMPT_ANALISIS_CEPAT.map((prompt) => (
            <button
              key={prompt}
              type="button"
              className="btn btn-compact"
              style={{ textAlign: "left", justifyContent: "flex-start" }}
              disabled={aiLoading}
              onClick={() => void handleRunAiAnalysis(prompt)}
            >
              {prompt}
            </button>
          ))}
        </div>

        <form
          method="POST"
          onSubmit={(e) => {
            e.preventDefault();
            void handleRunAiAnalysis(aiQuestion);
          }}
        >
          <div className="field-group" style={{ marginBottom: "0.6rem" }}>
            <label htmlFor="erp-ai-input">Pertanyaan Analisis ERP</label>
            <textarea
              id="erp-ai-input"
              name="pertanyaan"
              className="textarea-control"
              rows={3}
              maxLength={2000}
              required
              placeholder="Contoh: Hitung persentase pembayaran masuk dan siapa yang harus dihubungi lebih dulu..."
              value={aiQuestion}
              onChange={(e) => {
                setAiQuestion(e.target.value);
                if (aiError) setAiError(null);
              }}
              onKeyDown={(e) => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing
                ) {
                  e.preventDefault();
                  void handleRunAiAnalysis(aiQuestion);
                }
              }}
            />
          </div>
          <button
            type="submit"
            className="btn btn-primary"
            style={{ width: "100%" }}
            disabled={aiLoading}
          >
            {aiLoading ? "Menganalisis data ERP..." : "Jalankan Analisis AI"}
          </button>
        </form>

        {aiLoading && (
          <div
            role="status"
            aria-live="polite"
            className="status-box"
            style={{ marginTop: "1rem" }}
          >
            Mengambil snapshot tabel SQLite ERP dan menyusun laporan analisis...
          </div>
        )}

        {aiError && (
          <div
            role="alert"
            className="status-box status-box-error"
            style={{ marginTop: "1rem" }}
          >
            <strong>Analisis gagal:</strong> {aiError}
          </div>
        )}

        {!aiLoading && !aiError && !aiResult && (
          <div className="status-box" style={{ marginTop: "1rem" }}>
            Belum ada laporan analisis pada sesi ini. Pilih salah satu tombol
            pertanyaan cepat di atas atau tulis pertanyaan operasional Anda.
          </div>
        )}

        {!aiLoading && aiResult && (
          <article
            className="message-card message-card-assistant"
            style={{ marginTop: "1rem" }}
            aria-label="Hasil analisis AI ERP"
          >
            <div className="message-header">
              <span className="message-author">Laporan Santi · Analis ERP</span>
              <span className="message-meta">
                {aiResult.mode_llm} · {aiResult.pemakaian.token_request_ini}{" "}
                token
              </span>
            </div>
            <p className="field-hint" style={{ marginBottom: "0.45rem" }}>
              Pertanyaan: <em>{aiResult.pertanyaan}</em>
            </p>
            <div className="message-body">{aiResult.jawaban}</div>
          </article>
        )}
      </aside>

      {/* Dialog 1: Tambah Batch Kelas */}
      <dialog ref={batchDialogRef} aria-labelledby="dlg-batch-title">
        <div className="dialog-inner">
          <div className="dialog-header">
            <h1 id="dlg-batch-title" className="dialog-title">
              Tambah Batch Kelas Baru
            </h1>
            <button
              type="button"
              className="btn btn-compact"
              onClick={() => batchDialogRef.current?.close()}
            >
              Tutup
            </button>
          </div>
          <form method="POST" onSubmit={handleCreateBatch} noValidate>
            {batchFormErr && (
              <div
                role="alert"
                className="status-box status-box-error"
                style={{ marginBottom: "0.9rem" }}
              >
                {batchFormErr}
              </div>
            )}
            <div className="field-group">
              <label htmlFor="erp-kode-batch">Kode Batch</label>
              <input
                id="erp-kode-batch"
                name="kode_batch"
                type="text"
                className="input-control"
                autoCorrect="off"
                spellCheck={false}
                placeholder="Contoh: PY-AI-B03"
                required
                value={kodeBatch}
                onChange={(e) => setKodeBatch(e.target.value)}
              />
            </div>
            <div className="field-group">
              <label htmlFor="erp-nama-kelas">Nama Kelas / Program</label>
              <input
                id="erp-nama-kelas"
                name="nama_kelas"
                type="text"
                className="input-control"
                placeholder="Contoh: Python Fullstack AI Engineer Batch 3"
                required
                value={namaKelas}
                onChange={(e) => setNamaKelas(e.target.value)}
              />
            </div>
            <div className="field-group">
              <label htmlFor="erp-biaya-batch">Biaya Kursus (Rupiah)</label>
              <input
                id="erp-biaya-batch"
                name="biaya"
                type="text"
                inputMode="numeric"
                className="input-control"
                required
                value={biayaBatch}
                onChange={(e) =>
                  setBiayaBatch(e.target.value.replace(/[^\d]/g, ""))
                }
              />
            </div>
            <div className="field-group">
              <label htmlFor="erp-kuota-batch">Kuota Maksimal Peserta</label>
              <input
                id="erp-kuota-batch"
                name="kuota"
                type="text"
                inputMode="numeric"
                className="input-control"
                required
                value={kuotaBatch}
                onChange={(e) =>
                  setKuotaBatch(e.target.value.replace(/[^\d]/g, ""))
                }
              />
            </div>
            <fieldset className="filter-fieldset" style={{ marginBottom: "1rem" }}>
              <legend style={{ fontWeight: 600, fontSize: "0.94rem", marginBottom: "0.35rem" }}>
                Status Batch
              </legend>
              {(["dibuka", "berjalan", "selesai"] as const).map((st) => (
                <label key={st} className="filter-radio-label">
                  <input
                    type="radio"
                    name="status_batch"
                    value={st}
                    checked={statusBatch === st}
                    onChange={() => setStatusBatch(st)}
                  />
                  <span>{st}</span>
                </label>
              ))}
            </fieldset>
            <div className="dialog-actions">
              <button
                type="button"
                className="btn"
                onClick={() => batchDialogRef.current?.close()}
              >
                Batal
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={savingBatch}
              >
                {savingBatch ? "Menyimpan..." : "Simpan Batch"}
              </button>
            </div>
          </form>
        </div>
      </dialog>

      {/* Dialog 2: Daftarkan Peserta Baru */}
      <dialog ref={studentDialogRef} aria-labelledby="dlg-stu-title">
        <div className="dialog-inner">
          <div className="dialog-header">
            <h1 id="dlg-stu-title" className="dialog-title">
              Daftarkan Peserta ke Batch
            </h1>
            <button
              type="button"
              className="btn btn-compact"
              onClick={() => studentDialogRef.current?.close()}
            >
              Tutup
            </button>
          </div>
          <form method="POST" onSubmit={handleCreateStudent} noValidate>
            {stuFormErr && (
              <div
                role="alert"
                className="status-box status-box-error"
                style={{ marginBottom: "0.9rem" }}
              >
                {stuFormErr}
              </div>
            )}
            <div className="field-group">
              <label htmlFor="stu-batch-select">Pilih Batch Kelas</label>
              <select
                id="stu-batch-select"
                name="batch_id"
                className="input-control"
                value={stuBatchId}
                onChange={(e) => setStuBatchId(e.target.value)}
              >
                {(erp?.batches || []).map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.kode_batch} - {b.nama_kelas} (sisa {b.sisa_kuota} kursi)
                  </option>
                ))}
              </select>
            </div>
            <div className="field-group">
              <label htmlFor="stu-nama">Nama Lengkap Peserta</label>
              <input
                id="stu-nama"
                name="nama"
                type="text"
                autoComplete="name"
                className="input-control"
                placeholder="Nama Lengkap Peserta"
                required
                value={stuNama}
                onChange={(e) => setStuNama(e.target.value)}
              />
            </div>
            <div className="field-group">
              <label htmlFor="stu-email">Email Peserta</label>
              <input
                id="stu-email"
                name="email"
                type="email"
                spellCheck={false}
                className="input-control"
                placeholder="peserta@contoh.id"
                required
                value={stuEmail}
                onChange={(e) => setStuEmail(e.target.value)}
              />
            </div>
            <div className="field-group">
              <label htmlFor="stu-hp">Nomor WhatsApp / Telepon</label>
              <input
                id="stu-hp"
                name="nomor_hp"
                type="tel"
                autoComplete="tel"
                className="input-control"
                placeholder="0812-xxxx-xxxx"
                value={stuHp}
                onChange={(e) => setStuHp(e.target.value)}
              />
            </div>
            <div className="field-group">
              <label
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "0.55rem",
                  minHeight: "44px",
                }}
              >
                <input
                  type="checkbox"
                  name="buat_tagihan_awal"
                  checked={stuBuatTagihan}
                  onChange={(e) => setStuBuatTagihan(e.target.checked)}
                />
                <span>Terbitkan invoice biaya kelas otomatis</span>
              </label>
            </div>
            {stuBuatTagihan && (
              <div className="field-group">
                <label htmlFor="stu-tempo">Tanggal Jatuh Tempo Tagihan</label>
                <input
                  id="stu-tempo"
                  name="jatuh_tempo"
                  type="date"
                  className="input-control"
                  value={stuJatuhTempo}
                  onChange={(e) => setStuJatuhTempo(e.target.value)}
                />
              </div>
            )}
            <div className="dialog-actions">
              <button
                type="button"
                className="btn"
                onClick={() => studentDialogRef.current?.close()}
              >
                Batal
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={savingStu}
              >
                {savingStu ? "Mendaftarkan..." : "Simpan Peserta"}
              </button>
            </div>
          </form>
        </div>
      </dialog>

      {/* Dialog 3: Buat Tagihan Manual */}
      <dialog ref={invoiceDialogRef} aria-labelledby="dlg-inv-title">
        <div className="dialog-inner">
          <div className="dialog-header">
            <h1 id="dlg-inv-title" className="dialog-title">
              Terbitkan Tagihan Pembayaran
            </h1>
            <button
              type="button"
              className="btn btn-compact"
              onClick={() => invoiceDialogRef.current?.close()}
            >
              Tutup
            </button>
          </div>
          <form method="POST" onSubmit={handleCreateInvoice} noValidate>
            {invFormErr && (
              <div
                role="alert"
                className="status-box status-box-error"
                style={{ marginBottom: "0.9rem" }}
              >
                {invFormErr}
              </div>
            )}
            <div className="field-group">
              <label htmlFor="inv-peserta-select">Peserta</label>
              <select
                id="inv-peserta-select"
                name="peserta_id"
                className="input-control"
                value={invPesertaId}
                onChange={(e) => setInvPesertaId(e.target.value)}
              >
                {(erp?.peserta || []).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.nama} ({p.kode_batch})
                  </option>
                ))}
              </select>
            </div>
            <div className="field-group">
              <label htmlFor="inv-ket">Keterangan Tagihan</label>
              <input
                id="inv-ket"
                name="keterangan"
                type="text"
                className="input-control"
                placeholder="Contoh: Cicilan Tahap 2 Pertemuan 16"
                required
                value={invKeterangan}
                onChange={(e) => setInvKeterangan(e.target.value)}
              />
            </div>
            <div className="field-group">
              <label htmlFor="inv-nom">Nominal Tagihan (Rupiah)</label>
              <input
                id="inv-nom"
                name="nominal"
                type="text"
                inputMode="numeric"
                className="input-control"
                required
                value={invNominal}
                onChange={(e) =>
                  setInvNominal(e.target.value.replace(/[^\d]/g, ""))
                }
              />
            </div>
            <div className="field-group">
              <label htmlFor="inv-tempo">Tanggal Jatuh Tempo</label>
              <input
                id="inv-tempo"
                name="jatuh_tempo"
                type="date"
                className="input-control"
                required
                value={invJatuhTempo}
                onChange={(e) => setInvJatuhTempo(e.target.value)}
              />
            </div>
            <div className="dialog-actions">
              <button
                type="button"
                className="btn"
                onClick={() => invoiceDialogRef.current?.close()}
              >
                Batal
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={savingInv}
              >
                {savingInv ? "Menerbitkan..." : "Terbitkan Invoice"}
              </button>
            </div>
          </form>
        </div>
      </dialog>

      {/* Dialog 4: Catat Pembayaran / Cicilan */}
      <dialog ref={payDialogRef} aria-labelledby="dlg-pay-title">
        <div className="dialog-inner">
          <div className="dialog-header">
            <h1 id="dlg-pay-title" className="dialog-title">
              Catat Pembayaran Invoice
            </h1>
            <button
              type="button"
              className="btn btn-compact"
              onClick={() => payDialogRef.current?.close()}
            >
              Tutup
            </button>
          </div>
          {activePayInvoice && (
            <form method="POST" onSubmit={handleRecordPayment} noValidate>
              <p className="field-hint">
                <strong>{activePayInvoice.nomor_invoice}</strong> ·{" "}
                {activePayInvoice.nama_peserta} · Sisa tagihan saat ini:{" "}
                <strong>{formatRupiah(activePayInvoice.sisa_tagihan)}</strong>
              </p>
              {payFormErr && (
                <div
                  role="alert"
                  className="status-box status-box-error"
                  style={{ marginBottom: "0.9rem" }}
                >
                  {payFormErr}
                </div>
              )}
              <div className="field-group">
                <label htmlFor="pay-nominal">Nominal Dibayarkan (Rupiah)</label>
                <input
                  id="pay-nominal"
                  name="nominal_bayar"
                  type="text"
                  inputMode="numeric"
                  className="input-control"
                  required
                  value={payNominal}
                  onChange={(e) =>
                    setPayNominal(e.target.value.replace(/[^\d]/g, ""))
                  }
                />
              </div>
              <fieldset className="filter-fieldset" style={{ marginBottom: "1rem" }}>
                <legend style={{ fontWeight: 600, fontSize: "0.94rem", marginBottom: "0.35rem" }}>
                  Metode Pembayaran
                </legend>
                {(["Transfer Bank", "QRIS", "Tunai"] as const).map((m) => (
                  <label key={m} className="filter-radio-label">
                    <input
                      type="radio"
                      name="metode_bayar"
                      value={m}
                      checked={payMetode === m}
                      onChange={() => setPayMetode(m)}
                    />
                    <span>{m}</span>
                  </label>
                ))}
              </fieldset>
              <div className="dialog-actions">
                <button
                  type="button"
                  className="btn"
                  onClick={() => payDialogRef.current?.close()}
                >
                  Batal
                </button>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={savingPay}
                >
                  {savingPay ? "Menyimpan..." : "Simpan Pembayaran"}
                </button>
              </div>
            </form>
          )}
        </div>
      </dialog>

      {/* Dialog 5: Konfirmasi Hapus Invoice (autofocus di Batal) */}
      <dialog ref={deleteInvDialogRef} aria-labelledby="dlg-del-inv-title">
        <div className="dialog-inner">
          <div className="dialog-header">
            <h1 id="dlg-del-inv-title" className="dialog-title">
              Hapus Catatan Tagihan?
            </h1>
          </div>
          <p>
            Invoice{" "}
            <strong>
              {pendingDeleteInv ? pendingDeleteInv.nomor_invoice : ""}
            </strong>{" "}
            milik {pendingDeleteInv?.nama_peserta} akan dihapus permanen dari
            buku besar ERP.
          </p>
          <div className="dialog-actions">
            <form method="dialog">
              <button
                type="submit"
                value="cancel"
                className="btn"
                autoFocus
                disabled={deletingInv}
              >
                Batal
              </button>
            </form>
            <button
              type="button"
              className="btn btn-danger"
              disabled={deletingInv}
              onClick={() => void handleConfirmDeleteInvoice()}
            >
              {deletingInv ? "Menghapus..." : "Hapus Tagihan"}
            </button>
          </div>
        </div>
      </dialog>
    </main>
  );
}
