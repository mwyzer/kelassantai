"use client";

import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  getHealth,
  HealthStatus,
  loginUser,
  registerUser,
} from "@/lib/api";
import { ThemeToggle } from "./ThemeToggle";

interface AuthDeskProps {
  onAuthenticated: (session: { token: string; nama: string }) => void;
}

export function AuthDesk({ onAuthenticated }: AuthDeskProps) {
  const [activeTab, setActiveTab] = useState<"login" | "register">("login");

  // Live backend health states (Empty/Loading/Error/Data -> R-27)
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthLoading, setHealthLoading] = useState<boolean>(true);
  const [healthError, setHealthError] = useState<string | null>(null);

  // Login form state
  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [showLoginPw, setShowLoginPw] = useState(false);
  const [loginFieldErrors, setLoginFieldErrors] = useState<{
    email?: string;
    password?: string;
  }>({});
  const [loginServerError, setLoginServerError] = useState<string | null>(null);
  const [loginSubmitting, setLoginSubmitting] = useState(false);

  // Register form state
  const [regNama, setRegNama] = useState("");
  const [regEmail, setRegEmail] = useState("");
  const [regPassword, setRegPassword] = useState("");
  const [showRegPw, setShowRegPw] = useState(false);
  const [regFieldErrors, setRegFieldErrors] = useState<{
    nama?: string;
    email?: string;
    password?: string;
  }>({});
  const [regServerError, setRegServerError] = useState<string | null>(null);
  const [regSubmitting, setRegSubmitting] = useState(false);

  const loginTabRef = useRef<HTMLButtonElement>(null);
  const registerTabRef = useRef<HTMLButtonElement>(null);
  const loginEmailRef = useRef<HTMLInputElement>(null);
  const loginPwRef = useRef<HTMLInputElement>(null);
  const regNamaRef = useRef<HTMLInputElement>(null);
  const regEmailRef = useRef<HTMLInputElement>(null);
  const regPwRef = useRef<HTMLInputElement>(null);

  async function checkBackendHealth() {
    setHealthLoading(true);
    setHealthError(null);
    try {
      const res = await getHealth();
      setHealth(res);
    } catch (err) {
      setHealth(null);
      setHealthError(
        err instanceof ApiError
          ? err.message
          : "Gagal memeriksa status server Flask."
      );
    } finally {
      setHealthLoading(false);
    }
  }

  useEffect(() => {
    void checkBackendHealth();
  }, []);

  function handleTabKeyDown(e: React.KeyboardEvent<HTMLDivElement>) {
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      e.preventDefault();
      if (activeTab === "login") {
        setActiveTab("register");
        registerTabRef.current?.focus();
      } else {
        setActiveTab("login");
        loginTabRef.current?.focus();
      }
    }
  }

  function validateEmail(value: string): string | undefined {
    const clean = value.trim();
    if (!clean) return "Alamat email wajib diisi.";
    if (!clean.includes("@") || !clean.includes(".")) {
      return "Masukkan format email yang valid (contoh: nama@contoh.id).";
    }
    return undefined;
  }

  async function handleLoginSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setLoginServerError(null);

    const emailErr = validateEmail(loginEmail);
    const pwErr = loginPassword ? undefined : "Kata sandi wajib diisi.";
    const errors = { email: emailErr, password: pwErr };
    setLoginFieldErrors(errors);

    if (emailErr) {
      loginEmailRef.current?.focus();
      return;
    }
    if (pwErr) {
      loginPwRef.current?.focus();
      return;
    }

    setLoginSubmitting(true);
    try {
      const res = await loginUser({
        email: loginEmail.trim(),
        password: loginPassword,
      });
      onAuthenticated({ token: res.access_token, nama: res.nama });
    } catch (err) {
      setLoginServerError(
        err instanceof ApiError ? err.message : "Gagal masuk ke akun."
      );
    } finally {
      setLoginSubmitting(false);
    }
  }

  async function handleRegisterSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setRegServerError(null);

    const namaErr = regNama.trim() ? undefined : "Nama lengkap wajib diisi.";
    const emailErr = validateEmail(regEmail);
    const pwErr =
      regPassword.length >= 6
        ? undefined
        : "Kata sandi minimal terdiri dari 6 karakter.";
    const errors = { nama: namaErr, email: emailErr, password: pwErr };
    setRegFieldErrors(errors);

    if (namaErr) {
      regNamaRef.current?.focus();
      return;
    }
    if (emailErr) {
      regEmailRef.current?.focus();
      return;
    }
    if (pwErr) {
      regPwRef.current?.focus();
      return;
    }

    setRegSubmitting(true);
    try {
      await registerUser({
        nama: regNama.trim(),
        email: regEmail.trim(),
        password: regPassword,
      });
      const loginRes = await loginUser({
        email: regEmail.trim(),
        password: regPassword,
      });
      onAuthenticated({ token: loginRes.access_token, nama: loginRes.nama });
    } catch (err) {
      setRegServerError(
        err instanceof ApiError ? err.message : "Gagal mendaftarkan akun baru."
      );
    } finally {
      setRegSubmitting(false);
    }
  }

  return (
    <div className="auth-wrapper">
      <header className="topbar">
        <div className="brand-block">
          <span className="brand-title">Santai AI</span>
          <span className="brand-sub">
            Ruang Belajar Kelas Santai · Pertemuan 15
          </span>
        </div>
        <div className="topbar-actions">
          <ThemeToggle />
        </div>
      </header>

      <main id="konten-utama" tabIndex={-1} className="auth-grid">
        <section
          className="notebook-sheet auth-form-card"
          aria-label="Akses akun peserta"
        >
          <div
            role="tablist"
            aria-label="Pilih masuk atau daftar akun"
            className="tablist-bar"
            onKeyDown={handleTabKeyDown}
          >
            <button
              ref={loginTabRef}
              type="button"
              role="tab"
              id="tab-masuk"
              aria-selected={activeTab === "login"}
              aria-controls="panel-masuk"
              tabIndex={activeTab === "login" ? 0 : -1}
              className="tab-btn"
              onClick={() => setActiveTab("login")}
            >
              Masuk Akun
            </button>
            <button
              ref={registerTabRef}
              type="button"
              role="tab"
              id="tab-daftar"
              aria-selected={activeTab === "register"}
              aria-controls="panel-daftar"
              tabIndex={activeTab === "register" ? 0 : -1}
              className="tab-btn"
              onClick={() => setActiveTab("register")}
            >
              Daftar Peserta Baru
            </button>
          </div>

          {activeTab === "login" ? (
            <div
              role="tabpanel"
              id="panel-masuk"
              aria-labelledby="tab-masuk"
            >
              <form
                method="POST"
                action="/backend-api/auth/login"
                noValidate
                aria-labelledby="judul-form-masuk"
                onSubmit={handleLoginSubmit}
              >
                <div className="notebook-rule">
                  <h2 id="judul-form-masuk">Masuk ke Ruang Belajar</h2>
                  <p className="field-hint" style={{ marginBottom: 0 }}>
                    Gunakan akun email yang sudah terdaftar untuk membuka catatan
                    percakapan pribadi Anda.
                  </p>
                </div>

                {loginServerError && (
                  <div
                    role="alert"
                    className="status-box status-box-error"
                    style={{ marginBottom: "1rem" }}
                  >
                    <strong>Gagal masuk:</strong> {loginServerError}
                  </div>
                )}

                <div className="field-group">
                  <label htmlFor="login-email">Alamat Email</label>
                  <input
                    ref={loginEmailRef}
                    id="login-email"
                    name="email"
                    type="email"
                    className="input-control"
                    autoComplete="username"
                    spellCheck={false}
                    enterKeyHint="next"
                    placeholder="nama@contoh.id"
                    required
                    value={loginEmail}
                    aria-invalid={Boolean(loginFieldErrors.email)}
                    aria-describedby={
                      loginFieldErrors.email ? "login-email-err" : undefined
                    }
                    onChange={(e) => {
                      setLoginEmail(e.target.value);
                      if (loginFieldErrors.email) {
                        setLoginFieldErrors((prev) => ({
                          ...prev,
                          email: undefined,
                        }));
                      }
                    }}
                    onBlur={() => {
                      if (loginEmail) {
                        setLoginFieldErrors((prev) => ({
                          ...prev,
                          email: validateEmail(loginEmail),
                        }));
                      }
                    }}
                  />
                  {loginFieldErrors.email && (
                    <p id="login-email-err" className="field-error" role="alert">
                      {loginFieldErrors.email}
                    </p>
                  )}
                </div>

                <div className="field-group">
                  <label htmlFor="login-password">Kata Sandi</label>
                  <div className="password-row">
                    <input
                      ref={loginPwRef}
                      id="login-password"
                      name="password"
                      type={showLoginPw ? "text" : "password"}
                      className="input-control"
                      autoComplete="current-password"
                      enterKeyHint="done"
                      required
                      value={loginPassword}
                      aria-invalid={Boolean(loginFieldErrors.password)}
                      aria-describedby={
                        loginFieldErrors.password ? "login-pw-err" : undefined
                      }
                      onChange={(e) => {
                        setLoginPassword(e.target.value);
                        if (loginFieldErrors.password) {
                          setLoginFieldErrors((prev) => ({
                            ...prev,
                            password: undefined,
                          }));
                        }
                      }}
                    />
                    <button
                      type="button"
                      className="btn btn-compact"
                      aria-pressed={showLoginPw}
                      aria-label={
                        showLoginPw
                          ? "Sembunyikan kata sandi"
                          : "Perlihatkan kata sandi"
                      }
                      onClick={() => setShowLoginPw((v) => !v)}
                    >
                      {showLoginPw ? "Sembunyikan" : "Lihat"}
                    </button>
                  </div>
                  {loginFieldErrors.password && (
                    <p id="login-pw-err" className="field-error" role="alert">
                      {loginFieldErrors.password}
                    </p>
                  )}
                </div>

                <button
                  type="submit"
                  className="btn btn-primary"
                  style={{ width: "100%" }}
                  disabled={loginSubmitting}
                >
                  {loginSubmitting
                    ? "Memverifikasi akun..."
                    : "Masuk ke Ruang Belajar"}
                </button>
              </form>
            </div>
          ) : (
            <div
              role="tabpanel"
              id="panel-daftar"
              aria-labelledby="tab-daftar"
            >
              <form
                method="POST"
                action="/backend-api/auth/register"
                noValidate
                aria-labelledby="judul-form-daftar"
                onSubmit={handleRegisterSubmit}
              >
                <div className="notebook-rule">
                  <h2 id="judul-form-daftar">Daftar Akun Peserta</h2>
                  <p className="field-hint" style={{ marginBottom: 0 }}>
                    Setiap akun mendapatkan ruang percakapan terisolasi dan
                    pencatatan kuota token harian sendiri.
                  </p>
                </div>

                {regServerError && (
                  <div
                    role="alert"
                    className="status-box status-box-error"
                    style={{ marginBottom: "1rem" }}
                  >
                    <strong>Pendaftaran ditolak:</strong> {regServerError}
                  </div>
                )}

                <div className="field-group">
                  <label htmlFor="reg-nama">Nama Lengkap</label>
                  <input
                    ref={regNamaRef}
                    id="reg-nama"
                    name="nama"
                    type="text"
                    className="input-control"
                    autoComplete="name"
                    enterKeyHint="next"
                    placeholder="Nama Lengkap Anda"
                    required
                    value={regNama}
                    aria-invalid={Boolean(regFieldErrors.nama)}
                    aria-describedby={
                      regFieldErrors.nama ? "reg-nama-err" : undefined
                    }
                    onChange={(e) => {
                      setRegNama(e.target.value);
                      if (regFieldErrors.nama) {
                        setRegFieldErrors((prev) => ({
                          ...prev,
                          nama: undefined,
                        }));
                      }
                    }}
                  />
                  {regFieldErrors.nama && (
                    <p id="reg-nama-err" className="field-error" role="alert">
                      {regFieldErrors.nama}
                    </p>
                  )}
                </div>

                <div className="field-group">
                  <label htmlFor="reg-email">Alamat Email</label>
                  <input
                    ref={regEmailRef}
                    id="reg-email"
                    name="email"
                    type="email"
                    className="input-control"
                    autoComplete="username"
                    spellCheck={false}
                    enterKeyHint="next"
                    placeholder="nama@contoh.id"
                    required
                    value={regEmail}
                    aria-invalid={Boolean(regFieldErrors.email)}
                    aria-describedby={
                      regFieldErrors.email ? "reg-email-err" : undefined
                    }
                    onChange={(e) => {
                      setRegEmail(e.target.value);
                      if (regFieldErrors.email) {
                        setRegFieldErrors((prev) => ({
                          ...prev,
                          email: undefined,
                        }));
                      }
                    }}
                    onBlur={() => {
                      if (regEmail) {
                        setRegFieldErrors((prev) => ({
                          ...prev,
                          email: validateEmail(regEmail),
                        }));
                      }
                    }}
                  />
                  {regFieldErrors.email && (
                    <p id="reg-email-err" className="field-error" role="alert">
                      {regFieldErrors.email}
                    </p>
                  )}
                </div>

                <div className="field-group">
                  <label htmlFor="reg-password">Kata Sandi Baru</label>
                  <div className="password-row">
                    <input
                      ref={regPwRef}
                      id="reg-password"
                      name="password"
                      type={showRegPw ? "text" : "password"}
                      className="input-control"
                      autoComplete="new-password"
                      minLength={6}
                      enterKeyHint="done"
                      required
                      value={regPassword}
                      aria-invalid={Boolean(regFieldErrors.password)}
                      aria-describedby={
                        regFieldErrors.password
                          ? "reg-pw-hint reg-pw-err"
                          : "reg-pw-hint"
                      }
                      onChange={(e) => {
                        setRegPassword(e.target.value);
                        if (regFieldErrors.password && e.target.value.length >= 6) {
                          setRegFieldErrors((prev) => ({
                            ...prev,
                            password: undefined,
                          }));
                        }
                      }}
                    />
                    <button
                      type="button"
                      className="btn btn-compact"
                      aria-pressed={showRegPw}
                      aria-label={
                        showRegPw
                          ? "Sembunyikan kata sandi baru"
                          : "Perlihatkan kata sandi baru"
                      }
                      onClick={() => setShowRegPw((v) => !v)}
                    >
                      {showRegPw ? "Sembunyikan" : "Lihat"}
                    </button>
                  </div>
                  <span id="reg-pw-hint" className="field-hint">
                    Minimal 6 karakter.
                  </span>
                  {regFieldErrors.password && (
                    <p id="reg-pw-err" className="field-error" role="alert">
                      {regFieldErrors.password}
                    </p>
                  )}
                </div>

                <button
                  type="submit"
                  className="btn btn-primary"
                  style={{ width: "100%" }}
                  disabled={regSubmitting}
                >
                  {regSubmitting
                    ? "Membuat akun peserta..."
                    : "Buat Akun & Masuk"}
                </button>
              </form>
            </div>
          )}
        </section>

        <section
          className="notebook-sheet auth-brief-card"
          aria-labelledby="judul-pengantar"
        >
          <div className="notebook-rule">
            <p className="field-hint" style={{ marginBottom: "0.35rem" }}>
              Modul 2 · Mini Project AI Backend + Frontend
            </p>
            <h1 id="judul-pengantar">
              Ruang Tanya-Jawab Materi Kursus Berbasis Dokumen
            </h1>
          </div>

          <p>
            Antarmuka ini terhubung langsung ke backend Flask Pertemuan 15.
            Setiap pertanyaan yang Anda kirim akan dicocokkan terlebih dahulu ke
            pustaka dokumen Kelas Santai (RAG), digabungkan dengan riwayat
            diskusi pada topik yang aktif, lalu dijawab oleh asisten belajar{" "}
            <strong>Santi</strong>.
          </p>

          <ul style={{ paddingLeft: "1.2rem", marginBottom: "1.25rem" }}>
            <li>
              <strong>Riwayat tersimpan di SQLite:</strong> percakapan tetap utuh
              walau halaman dimuat ulang dan terisolasi per akun JWT.
            </li>
            <li>
              <strong>Pustaka RAG hidup:</strong> Anda dapat menguji pencarian
              potongan dokumen tanpa biaya token atau menambahkan materi baru.
            </li>
            <li>
              <strong>Kendali biaya transparan:</strong> pemakaian token harian
              dan batas request per menit dipantau langsung dari server.
            </li>
          </ul>

          <div aria-live="polite" className="status-box">
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "0.5rem",
                flexWrap: "wrap",
              }}
            >
              <strong>Status Server Backend (Port 5000)</strong>
              <button
                type="button"
                className="btn btn-compact"
                onClick={checkBackendHealth}
                disabled={healthLoading}
              >
                {healthLoading ? "Memeriksa..." : "Periksa Ulang"}
              </button>
            </div>

            {healthLoading && (
              <p style={{ margin: "0.6rem 0 0" }}>
                Memeriksa koneksi ke endpoint <code>/api/health</code>...
              </p>
            )}

            {!healthLoading && healthError && (
              <div
                className="status-box status-box-error"
                style={{ marginTop: "0.65rem" }}
              >
                <p style={{ margin: 0 }}>
                  <strong>Belum terhubung:</strong> {healthError}
                </p>
              </div>
            )}

            {!healthLoading && health && (
              <dl className="health-dl">
                <div className="health-item">
                  <dt>Mode Model AI</dt>
                  <dd>{health.mode_llm}</dd>
                </div>
                <div className="health-item">
                  <dt>Mesin Pencari</dt>
                  <dd>{health.mode_knowledge_base}</dd>
                </div>
                <div className="health-item">
                  <dt>Chunk Terindeks</dt>
                  <dd>{health.jumlah_chunk}</dd>
                </div>
              </dl>
            )}
          </div>
        </section>
      </main>

      <footer className="workspace-footer">
        <span>Kelas Santai · Python Fullstack AI Engineer</span>
        <span>Backend Flask :5000 · Frontend Next.js :3000</span>
      </footer>
    </div>
  );
}
