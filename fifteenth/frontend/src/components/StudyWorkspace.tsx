"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  addKnowledge,
  ApiError,
  ChatMessageItem,
  ConversationSummary,
  createConversation,
  deleteConversation,
  getConversationMessages,
  getHealth,
  getUsage,
  HealthStatus,
  KnowledgeChunkResult,
  listConversations,
  searchKnowledge,
  sendChatMessage,
  UsageResponse,
} from "@/lib/api";
import { ThemeToggle } from "./ThemeToggle";
import { ErpPanel } from "./ErpPanel";

interface StudyWorkspaceProps {
  token: string;
  nama: string;
  onLogout: () => void;
}

const CONTOH_PERTANYAAN = [
  "Course ini terdiri dari berapa pertemuan dan apa saja 4 modulnya?",
  "Bagaimana bobot penilaian tugas mandiri di Kelas Santai?",
  "Apa yang dipelajari pada Modul 3 dan Modul 4?",
];

function formatWaktu(iso: string): string {
  try {
    const date = new Date(iso.endsWith("Z") ? iso : `${iso}Z`);
    return new Intl.DateTimeFormat("id-ID", {
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    }).format(date);
  } catch {
    return iso;
  }
}

export function StudyWorkspace({ token, nama, onLogout }: StudyWorkspaceProps) {
  const [activeArea, setActiveArea] = useState<"chat" | "erp">("chat");

  // Conversations list states (R-27: loading, error, empty, data)
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [convLoading, setConvLoading] = useState(true);
  const [convError, setConvError] = useState<string | null>(null);
  const [creatingConv, setCreatingConv] = useState(false);

  // Active conversation & messages states (R-27)
  const [activeId, setActiveId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [lastSourcesByMsgId, setLastSourcesByMsgId] = useState<
    Record<number, string[]>
  >({});
  const [msgLoading, setMsgLoading] = useState(false);
  const [msgError, setMsgError] = useState<string | null>(null);

  // Composer states
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);

  // Usage & health states (R-27)
  const [usage, setUsage] = useState<UsageResponse | null>(null);
  const [usageLoading, setUsageLoading] = useState(true);
  const [usageError, setUsageError] = useState<string | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);

  // Knowledge search states (R-27)
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<
    KnowledgeChunkResult[] | null
  >(null);
  const [searchingKb, setSearchingKb] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  // Add knowledge form states
  const [docJudul, setDocJudul] = useState("");
  const [docTeks, setDocTeks] = useState("");
  const [addingDoc, setAddingDoc] = useState(false);
  const [addDocError, setAddDocError] = useState<string | null>(null);
  const [addDocSuccess, setAddDocSuccess] = useState<string | null>(null);

  // Delete target & native <dialog> refs (Modern Web Guidance)
  const [pendingDelete, setPendingDelete] =
    useState<ConversationSummary | null>(null);
  const [deleting, setDeleting] = useState(false);

  const deleteDialogRef = useRef<HTMLDialogElement>(null);
  const topicsDialogRef = useRef<HTMLDialogElement>(null);
  const ragDialogRef = useRef<HTMLDialogElement>(null);
  const addDocDialogRef = useRef<HTMLDialogElement>(null);
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const handleAuthExpired = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) {
        onLogout();
        return true;
      }
      return false;
    },
    [onLogout]
  );

  const loadUsageAndHealth = useCallback(async () => {
    setUsageLoading(true);
    setUsageError(null);
    try {
      const [u, h] = await Promise.all([getUsage(token), getHealth()]);
      setUsage(u);
      setHealth(h);
    } catch (err) {
      if (handleAuthExpired(err)) return;
      setUsageError(
        err instanceof ApiError ? err.message : "Gagal memuat kuota token."
      );
    } finally {
      setUsageLoading(false);
    }
  }, [token, handleAuthExpired]);

  const loadConversations = useCallback(async () => {
    setConvLoading(true);
    setConvError(null);
    try {
      const list = await listConversations(token);
      setConversations(list);
      setActiveId((prev) => {
        if (prev && list.some((c) => c.id === prev)) return prev;
        return list.length > 0 ? list[0].id : null;
      });
    } catch (err) {
      if (handleAuthExpired(err)) return;
      setConvError(
        err instanceof ApiError
          ? err.message
          : "Gagal memuat daftar percakapan."
      );
    } finally {
      setConvLoading(false);
    }
  }, [token, handleAuthExpired]);

  const loadMessages = useCallback(
    async (convId: number) => {
      setMsgLoading(true);
      setMsgError(null);
      try {
        const detail = await getConversationMessages(token, convId);
        setMessages(detail.pesan);
        setConversations((prev) =>
          prev.map((c) => (c.id === convId ? detail.percakapan : c))
        );
      } catch (err) {
        if (handleAuthExpired(err)) return;
        setMsgError(
          err instanceof ApiError
            ? err.message
            : "Gagal memuat riwayat pesan topik ini."
        );
      } finally {
        setMsgLoading(false);
      }
    },
    [token, handleAuthExpired]
  );

  useEffect(() => {
    void loadConversations();
    void loadUsageAndHealth();
  }, [loadConversations, loadUsageAndHealth]);

  useEffect(() => {
    if (activeId !== null) {
      setChatError(null);
      void loadMessages(activeId);
    } else {
      setMessages([]);
    }
  }, [activeId, loadMessages]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "auto", block: "end" });
  }, [messages, sending]);

  async function handleCreateConversation(): Promise<number | null> {
    setCreatingConv(true);
    setConvError(null);
    try {
      const created = await createConversation(token);
      setConversations((prev) => [created, ...prev]);
      setActiveId(created.id);
      setMessages([]);
      topicsDialogRef.current?.close();
      requestAnimationFrame(() => composerRef.current?.focus());
      return created.id;
    } catch (err) {
      if (handleAuthExpired(err)) return null;
      setConvError(
        err instanceof ApiError
          ? err.message
          : "Gagal membuat topik percakapan baru."
      );
      return null;
    } finally {
      setCreatingConv(false);
    }
  }

  function openDeleteConfirmation(conv: ConversationSummary) {
    setPendingDelete(conv);
    const dlg = deleteDialogRef.current;
    if (dlg && !dlg.open) {
      dlg.returnValue = "";
      dlg.showModal();
    }
  }

  async function confirmDeleteConversation() {
    if (!pendingDelete) return;
    setDeleting(true);
    try {
      await deleteConversation(token, pendingDelete.id);
      const deletedId = pendingDelete.id;
      setConversations((prev) => {
        const remaining = prev.filter((c) => c.id !== deletedId);
        if (activeId === deletedId) {
          setActiveId(remaining.length > 0 ? remaining[0].id : null);
        }
        return remaining;
      });
      deleteDialogRef.current?.close();
      setPendingDelete(null);
    } catch (err) {
      if (handleAuthExpired(err)) return;
      setChatError(
        err instanceof ApiError ? err.message : "Gagal menghapus percakapan."
      );
      deleteDialogRef.current?.close();
    } finally {
      setDeleting(false);
    }
  }

  async function submitQuestion(textToSubmit: string) {
    const clean = textToSubmit.trim();
    if (!clean || sending) return;
    if (clean.length > 2000) {
      setChatError("Pertanyaan terlalu panjang (maksimal 2000 karakter).");
      composerRef.current?.focus();
      return;
    }

    setChatError(null);
    let targetConvId = activeId;
    if (targetConvId === null) {
      const newId = await handleCreateConversation();
      if (newId === null) return;
      targetConvId = newId;
    }

    setSending(true);
    try {
      const res = await sendChatMessage(token, targetConvId, clean);
      setDraft("");
      const detail = await getConversationMessages(token, targetConvId);
      setMessages(detail.pesan);
      setConversations((prev) =>
        prev.map((c) => (c.id === targetConvId ? detail.percakapan : c))
      );

      const lastMsg = detail.pesan[detail.pesan.length - 1];
      if (lastMsg && res.sumber.length > 0) {
        setLastSourcesByMsgId((prev) => ({
          ...prev,
          [lastMsg.id]: res.sumber,
        }));
      }

      setUsage({
        token_hari_ini: res.pemakaian.token_hari_ini,
        batas_harian: res.pemakaian.batas_harian,
        sisa: Math.max(
          res.pemakaian.batas_harian - res.pemakaian.token_hari_ini,
          0
        ),
      });
    } catch (err) {
      if (handleAuthExpired(err)) return;
      if (err instanceof ApiError) {
        const retryNote = err.retryAfterSeconds
          ? ` Tunggu sekitar ${err.retryAfterSeconds} detik sebelum mengirim lagi.`
          : "";
        setChatError(`${err.message}${retryNote}`);
      } else {
        setChatError("Gagal mengirim pesan ke server.");
      }
    } finally {
      setSending(false);
    }
  }

  function handleComposerKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    // Modern Web Guidance: guard IME composition before Enter submit
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      void submitQuestion(draft);
    }
  }

  async function handleSearchKnowledge(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const clean = searchQuery.trim();
    if (!clean) {
      setSearchError("Masukkan kata kunci pencarian dokumen terlebih dahulu.");
      return;
    }
    setSearchingKb(true);
    setSearchError(null);
    try {
      const res = await searchKnowledge(token, clean);
      setSearchResults(res.hasil);
    } catch (err) {
      if (handleAuthExpired(err)) return;
      setSearchError(
        err instanceof ApiError ? err.message : "Pencarian dokumen gagal."
      );
    } finally {
      setSearchingKb(false);
    }
  }

  async function handleAddKnowledge(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setAddDocError(null);
    setAddDocSuccess(null);

    const cleanJudul = docJudul.trim();
    const cleanTeks = docTeks.trim();
    if (!cleanJudul || cleanTeks.length < 20) {
      setAddDocError(
        "Judul dokumen wajib diisi dan isi materi minimal 20 karakter."
      );
      return;
    }

    setAddingDoc(true);
    try {
      const res = await addKnowledge(token, {
        judul: cleanJudul,
        teks: cleanTeks,
      });
      setAddDocSuccess(
        `Dokumen "${cleanJudul}" tersimpan (${res.jumlah_chunk} chunk baru, total ${res.total_chunk} chunk).`
      );
      setDocJudul("");
      setDocTeks("");
      const updatedHealth = await getHealth();
      setHealth(updatedHealth);
    } catch (err) {
      if (handleAuthExpired(err)) return;
      setAddDocError(
        err instanceof ApiError ? err.message : "Gagal menyimpan dokumen."
      );
    } finally {
      setAddingDoc(false);
    }
  }

  const activeConversation =
    conversations.find((c) => c.id === activeId) || null;

  function renderTopicsContent() {
    return (
      <>
        <button
          type="button"
          className="btn btn-primary"
          style={{ width: "100%" }}
          onClick={() => void handleCreateConversation()}
          disabled={creatingConv}
        >
          {creatingConv ? "Membuat topik..." : "Mulai Topik Baru"}
        </button>

        {convLoading && (
          <p className="field-hint" style={{ marginTop: "0.85rem" }}>
            Memuat daftar topik percakapan...
          </p>
        )}

        {!convLoading && convError && (
          <div
            className="status-box status-box-error"
            style={{ marginTop: "0.85rem" }}
          >
            <p style={{ marginBottom: "0.5rem" }}>{convError}</p>
            <button
              type="button"
              className="btn btn-compact"
              onClick={() => void loadConversations()}
            >
              Muat Ulang
            </button>
          </div>
        )}

        {!convLoading && !convError && conversations.length === 0 && (
          <div className="status-box" style={{ marginTop: "0.85rem" }}>
            Belum ada topik percakapan. Klik <strong>Mulai Topik Baru</strong>{" "}
            di atas atau langsung ketik pertanyaan di lembar utama.
          </div>
        )}

        {!convLoading && conversations.length > 0 && (
          <ul className="topic-list">
            {conversations.map((conv) => (
              <li key={conv.id} className="topic-row">
                <button
                  type="button"
                  className="topic-select-btn"
                  aria-current={conv.id === activeId ? "true" : undefined}
                  onClick={() => {
                    setActiveId(conv.id);
                    topicsDialogRef.current?.close();
                  }}
                >
                  <span className="topic-title-text">{conv.judul}</span>
                  <span className="topic-meta-text">
                    {conv.jumlah_pesan} pesan · {formatWaktu(conv.dibuat_pada)}
                  </span>
                </button>
                <button
                  type="button"
                  className="btn btn-compact"
                  aria-label={`Hapus topik ${conv.judul}`}
                  onClick={() => openDeleteConfirmation(conv)}
                >
                  Hapus
                </button>
              </li>
            ))}
          </ul>
        )}
      </>
    );
  }

  function renderRagAndUsageContent(idSuffix: string) {
    return (
      <>
        <div className="panel-section">
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: "0.5rem",
            }}
          >
            <h3>Kuota Token Hari Ini</h3>
            <button
              type="button"
              className="btn btn-compact"
              onClick={() => void loadUsageAndHealth()}
              disabled={usageLoading}
            >
              Segarkan
            </button>
          </div>

          {usageLoading && (
            <p className="field-hint">Menghitung pemakaian token hari ini...</p>
          )}

          {!usageLoading && usageError && (
            <div className="status-box status-box-error">{usageError}</div>
          )}

          {!usageLoading && usage && (
            <div>
              <progress
                className="quota-progress"
                value={usage.token_hari_ini}
                max={usage.batas_harian}
                aria-label="Pemakaian kuota token harian"
              />
              <p className="field-hint" style={{ marginBottom: "0.25rem" }}>
                Terpakai:{" "}
                <strong>{usage.token_hari_ini.toLocaleString("id-ID")}</strong>{" "}
                / {usage.batas_harian.toLocaleString("id-ID")} token
              </p>
              <p className="field-hint" style={{ marginBottom: 0 }}>
                Sisa hari ini:{" "}
                <strong>{usage.sisa.toLocaleString("id-ID")} token</strong>
              </p>
            </div>
          )}
        </div>

        <div className="panel-section">
          <h3>Pustaka Dokumen (RAG)</h3>
          <p className="field-hint">
            {health
              ? `Mesin aktif: ${health.mode_knowledge_base} (${health.jumlah_chunk} chunk) · Model: ${health.mode_llm}`
              : "Uji potongan dokumen yang ditarik server tanpa memanggil LLM (0 token)."}
          </p>

          <button
            type="button"
            className="btn"
            style={{ width: "100%", marginBottom: "0.9rem" }}
            onClick={() => {
              setAddDocError(null);
              setAddDocSuccess(null);
              ragDialogRef.current?.close();
              const dlg = addDocDialogRef.current;
              if (dlg && !dlg.open) dlg.showModal();
            }}
          >
            Tambah Dokumen Rujukan
          </button>

          <search>
            <form method="GET" action="/backend-api/knowledge/search" onSubmit={handleSearchKnowledge}>
              <div className="field-group" style={{ marginBottom: "0.6rem" }}>
                <label htmlFor={`kb-search-${idSuffix}`}>
                  Uji Retrieval Dokumen (Gratis 0 Token)
                </label>
                <input
                  id={`kb-search-${idSuffix}`}
                  name="q"
                  type="search"
                  className="input-control"
                  enterKeyHint="search"
                  autoCorrect="off"
                  spellCheck={false}
                  placeholder="Misal: jadwal atau modul"
                  value={searchQuery}
                  onChange={(e) => {
                    setSearchQuery(e.target.value);
                    if (searchError) setSearchError(null);
                  }}
                />
              </div>
              <button
                type="submit"
                className="btn btn-compact"
                style={{ width: "100%" }}
                disabled={searchingKb}
              >
                {searchingKb ? "Mencari potongan..." : "Cari Potongan Dokumen"}
              </button>
            </form>
          </search>

          {searchError && (
            <p className="field-error" role="alert" style={{ marginTop: "0.6rem" }}>
              {searchError}
            </p>
          )}

          {searchResults !== null && searchResults.length === 0 && (
            <div className="status-box" style={{ marginTop: "0.75rem" }}>
              Tidak ditemukan potongan dokumen yang cocok dengan kata kunci
              tersebut. Tambahkan materi baru lewat tombol{" "}
              <strong>Tambah Dokumen Rujukan</strong>.
            </div>
          )}

          {searchResults && searchResults.length > 0 && (
            <ul className="chunk-results" aria-label="Hasil pencarian dokumen">
              {searchResults.map((chunk, idx) => (
                <li key={`${chunk.sumber}-${idx}`} className="chunk-item">
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      gap: "0.4rem",
                      flexWrap: "wrap",
                      marginBottom: "0.35rem",
                    }}
                  >
                    <strong>{chunk.sumber}</strong>
                    {chunk.jarak !== null && (
                      <span className="field-hint">Jarak: {chunk.jarak}</span>
                    )}
                  </div>
                  <p style={{ margin: 0 }}>{chunk.teks}</p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </>
    );
  }

  return (
    <div className="workspace-shell">
      <header className="topbar">
        <div className="brand-block">
          <span className="brand-title">Santai AI & ERP</span>
          <span className="brand-sub">Peserta aktif: {nama}</span>
        </div>

        <nav className="area-nav" aria-label="Area ruang kerja">
          <button
            type="button"
            className="area-nav-btn"
            aria-current={activeArea === "chat" ? "page" : undefined}
            onClick={() => setActiveArea("chat")}
          >
            Diskusi Materi (RAG)
          </button>
          <button
            type="button"
            className="area-nav-btn"
            aria-current={activeArea === "erp" ? "page" : undefined}
            onClick={() => setActiveArea("erp")}
          >
            Operasional ERP & AI
          </button>
        </nav>

        <div className="topbar-actions">
          {activeArea === "chat" && (
            <>
              <button
                type="button"
                className="btn btn-compact mobile-topics-trigger"
                aria-haspopup="dialog"
                onClick={() => {
                  const dlg = topicsDialogRef.current;
                  if (dlg && !dlg.open) dlg.showModal();
                }}
              >
                Topik ({conversations.length})
              </button>

              <button
                type="button"
                className="btn btn-compact mobile-rag-trigger"
                aria-haspopup="dialog"
                onClick={() => {
                  const dlg = ragDialogRef.current;
                  if (dlg && !dlg.open) dlg.showModal();
                }}
              >
                Pustaka & Kuota
              </button>
            </>
          )}

          <ThemeToggle />

          <button
            type="button"
            className="btn btn-compact"
            onClick={onLogout}
          >
            Keluar Akun
          </button>
        </div>
      </header>

      {activeArea === "erp" ? (
        <ErpPanel
          token={token}
          onQuotaUpdated={({ token_hari_ini, batas_harian }) => {
            setUsage({
              token_hari_ini,
              batas_harian,
              sisa: Math.max(batas_harian - token_hari_ini, 0),
            });
          }}
          onAuthExpired={onLogout}
        />
      ) : (
      <div className="workspace-body">
        <nav
          className="sidebar-topics-desktop"
          aria-label="Daftar topik percakapan"
        >
          <h2 style={{ fontSize: "1.1rem", marginBottom: "0.75rem" }}>
            Catatan Topik
          </h2>
          {renderTopicsContent()}
        </nav>

        <main id="konten-utama" tabIndex={-1} className="chat-main">
          <section
            className="notebook-sheet chat-sheet"
            aria-labelledby="judul-lembar-diskusi"
          >
            <div className="notebook-rule">
              <h1
                id="judul-lembar-diskusi"
                style={{ fontSize: "clamp(1.25rem, 1.8vw + 0.8rem, 1.65rem)" }}
              >
                {activeConversation
                  ? activeConversation.judul
                  : "Lembar Tanya-Jawab Baru"}
              </h1>
              <p className="field-hint" style={{ marginBottom: 0 }}>
                {activeConversation
                  ? `Topik #${activeConversation.id} · ${messages.length} pesan tersimpan di database`
                  : "Pilih contoh pertanyaan di bawah atau ketik langsung pertanyaan Anda untuk memulai topik baru."}
              </p>
            </div>

            {msgLoading && (
              <div role="status" aria-live="polite" className="status-box">
                Membuka riwayat catatan percakapan...
              </div>
            )}

            {!msgLoading && msgError && (
              <div role="alert" className="status-box status-box-error">
                <p style={{ marginBottom: "0.5rem" }}>{msgError}</p>
                {activeId !== null && (
                  <button
                    type="button"
                    className="btn btn-compact"
                    onClick={() => void loadMessages(activeId)}
                  >
                    Coba Muat Lagi
                  </button>
                )}
              </div>
            )}

            {!msgLoading && !msgError && messages.length === 0 && (
              <div className="status-box">
                <p style={{ marginBottom: "0.5rem" }}>
                  <strong>Lembar diskusi masih kosong.</strong> Tanyakan materi
                  silabus, aturan pengumpulan tugas, atau dokumen tambahan yang
                  Anda masukkan ke Pustaka RAG.
                </p>
                <div className="starter-grid">
                  {CONTOH_PERTANYAAN.map((contoh) => (
                    <button
                      key={contoh}
                      type="button"
                      className="btn btn-compact"
                      disabled={sending}
                      onClick={() => void submitQuestion(contoh)}
                    >
                      {contoh}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {!msgLoading && messages.length > 0 && (
              <ol className="message-list" aria-label="Riwayat percakapan">
                {messages.map((m) => {
                  const isUser = m.role === "user";
                  const sources = lastSourcesByMsgId[m.id] || [];
                  return (
                    <li
                      key={m.id}
                      className={`message-card ${
                        isUser ? "message-card-user" : "message-card-assistant"
                      }`}
                    >
                      <div className="message-header">
                        <span className="message-author">
                          {isUser ? `Anda (${nama})` : "Santi · Asisten Belajar"}
                        </span>
                        <span className="message-meta">
                          {formatWaktu(m.dibuat_pada)}
                          {!isUser && m.total_token > 0
                            ? ` · ${m.total_token} token`
                            : ""}
                        </span>
                      </div>
                      <div className="message-body">{m.content}</div>
                      {!isUser && sources.length > 0 && (
                        <div
                          className="source-list"
                          aria-label="Sumber dokumen rujukan"
                        >
                          {sources.map((src) => (
                            <span key={src} className="source-tag">
                              Sumber: {src}
                            </span>
                          ))}
                        </div>
                      )}
                    </li>
                  );
                })}
              </ol>
            )}

            {sending && (
              <div role="status" aria-live="polite" className="status-box">
                Santi sedang menelusuri pustaka dokumen RAG dan menyusun
                jawaban...
              </div>
            )}

            {chatError && (
              <div role="alert" className="status-box status-box-error">
                <strong>Pesan belum terkirim:</strong> {chatError}
              </div>
            )}

            <div ref={messagesEndRef} />

            <form
              className="composer-form"
              method="POST"
              onSubmit={(e) => {
                e.preventDefault();
                void submitQuestion(draft);
              }}
            >
              <div className="field-group" style={{ marginBottom: "0.4rem" }}>
                <label htmlFor="pesan-chat">Tulis Pertanyaan</label>
                <textarea
                  ref={composerRef}
                  id="pesan-chat"
                  name="pesan"
                  className="textarea-control"
                  rows={3}
                  maxLength={2000}
                  required
                  placeholder="Tanyakan materi modul, aturan kelas, atau topik coding..."
                  aria-describedby="info-karakter-chat"
                  value={draft}
                  onChange={(e) => {
                    setDraft(e.target.value);
                    if (chatError) setChatError(null);
                  }}
                  onKeyDown={handleComposerKeyDown}
                />
              </div>
              <div className="composer-footer">
                <span id="info-karakter-chat" className="field-hint">
                  {draft.length} / 2000 karakter · Tekan Enter untuk kirim,
                  Shift+Enter baris baru
                </span>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={sending}
                >
                  {sending ? "Mengirim..." : "Kirim Pertanyaan"}
                </button>
              </div>
            </form>
          </section>
        </main>

        <aside
          className="aside-rag-desktop"
          aria-label="Pustaka dokumen dan kuota token"
        >
          {renderRagAndUsageContent("desktop")}
        </aside>
      </div>
      )}

      <footer className="workspace-footer">
        <span>Santai AI Assistant · Pertemuan 15</span>
        <span>
          {health
            ? `Backend: ${health.mode_llm} · KB: ${health.mode_knowledge_base}`
            : "Terhubung ke Flask API"}
        </span>
      </footer>

      {/* Modal 1: Konfirmasi Hapus Percakapan (native <dialog>, autofocus di Batal) */}
      <dialog
        ref={deleteDialogRef}
        aria-labelledby="hapus-dialog-judul"
        onClose={() => {
          if (deleteDialogRef.current) {
            deleteDialogRef.current.returnValue = "";
          }
        }}
      >
        <div className="dialog-inner">
          <div className="dialog-header">
            <h1 id="hapus-dialog-judul" className="dialog-title">
              Hapus Topik Percakapan?
            </h1>
          </div>
          <p>
            Topik{" "}
            <strong>{pendingDelete ? `"${pendingDelete.judul}"` : ""}</strong>{" "}
            beserta seluruh riwayat pesannya di database akan dihapus permanen.
          </p>
          <div className="dialog-actions">
            <form method="dialog">
              <button
                type="submit"
                value="cancel"
                className="btn"
                autoFocus
                disabled={deleting}
              >
                Batal
              </button>
            </form>
            <button
              type="button"
              className="btn btn-danger"
              disabled={deleting}
              onClick={() => void confirmDeleteConversation()}
            >
              {deleting ? "Menghapus..." : "Hapus Permanen"}
            </button>
          </div>
        </div>
      </dialog>

      {/* Modal 2: Tambah Dokumen Rujukan Baru ke Knowledge Base */}
      <dialog ref={addDocDialogRef} aria-labelledby="tambah-dok-judul">
        <div className="dialog-inner">
          <div className="dialog-header">
            <h1 id="tambah-dok-judul" className="dialog-title">
              Tambah Dokumen ke Pustaka RAG
            </h1>
            <button
              type="button"
              className="btn btn-compact"
              onClick={() => addDocDialogRef.current?.close()}
            >
              Tutup
            </button>
          </div>

          <form method="POST" onSubmit={handleAddKnowledge} noValidate>
            {addDocError && (
              <div
                role="alert"
                className="status-box status-box-error"
                style={{ marginBottom: "0.9rem" }}
              >
                {addDocError}
              </div>
            )}
            {addDocSuccess && (
              <div
                role="status"
                aria-live="polite"
                className="status-box"
                style={{ marginBottom: "0.9rem" }}
              >
                {addDocSuccess}
              </div>
            )}

            <div className="field-group">
              <label htmlFor="dok-judul">Judul Dokumen</label>
              <input
                id="dok-judul"
                name="judul"
                type="text"
                className="input-control"
                placeholder="Contoh: Jadwal Sesi Live Mingguan"
                required
                value={docJudul}
                onChange={(e) => setDocJudul(e.target.value)}
              />
            </div>

            <div className="field-group">
              <label htmlFor="dok-teks">Isi Materi Dokumen</label>
              <textarea
                id="dok-teks"
                name="teks"
                className="textarea-control"
                rows={5}
                placeholder="Tulis isi materi minimal 20 karakter untuk dipotong menjadi chunk RAG..."
                required
                minLength={20}
                aria-describedby="dok-teks-hint"
                value={docTeks}
                onChange={(e) => setDocTeks(e.target.value)}
              />
              <span id="dok-teks-hint" className="field-hint">
                Minimal 20 karakter ({docTeks.trim().length} karakter terisi).
              </span>
            </div>

            <div className="dialog-actions">
              <button
                type="button"
                className="btn"
                onClick={() => addDocDialogRef.current?.close()}
              >
                Selesai
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={addingDoc}
              >
                {addingDoc ? "Mengindeks chunk..." : "Simpan ke Knowledge Base"}
              </button>
            </div>
          </form>
        </div>
      </dialog>

      {/* Modal 3: Panel Topik Percakapan untuk layar HP (< 720px) */}
      <dialog ref={topicsDialogRef} aria-labelledby="drawer-topik-judul">
        <div className="dialog-inner">
          <div className="dialog-header">
            <h1 id="drawer-topik-judul" className="dialog-title">
              Catatan Topik Percakapan
            </h1>
            <button
              type="button"
              className="btn btn-compact"
              autoFocus
              onClick={() => topicsDialogRef.current?.close()}
            >
              Tutup
            </button>
          </div>
          {renderTopicsContent()}
        </div>
      </dialog>

      {/* Modal 4: Panel Pustaka RAG & Kuota untuk layar HP dan Tablet (< 1080px) */}
      <dialog ref={ragDialogRef} aria-labelledby="drawer-rag-judul">
        <div className="dialog-inner">
          <div className="dialog-header">
            <h1 id="drawer-rag-judul" className="dialog-title">
              Pustaka RAG & Kuota Token
            </h1>
            <button
              type="button"
              className="btn btn-compact"
              autoFocus
              onClick={() => ragDialogRef.current?.close()}
            >
              Tutup
            </button>
          </div>
          {renderRagAndUsageContent("modal")}
        </div>
      </dialog>
    </div>
  );
}
