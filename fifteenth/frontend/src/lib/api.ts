export interface HealthStatus {
  status: string;
  mode_llm: string;
  mode_knowledge_base: string;
  jumlah_chunk: number;
}

export interface AuthLoginResponse {
  access_token: string;
  nama: string;
}

export interface AuthRegisterResponse {
  pesan: string;
  user_id: number;
}

export interface ConversationSummary {
  id: number;
  judul: string;
  jumlah_pesan: number;
  dibuat_pada: string;
}

export interface ChatMessageItem {
  id: number;
  role: "user" | "assistant";
  content: string;
  total_token: number;
  dibuat_pada: string;
}

export interface ConversationDetailResponse {
  percakapan: ConversationSummary;
  pesan: ChatMessageItem[];
}

export interface ChatSendResponse {
  jawaban: string;
  sumber: string[];
  pemakaian: {
    token_request_ini: number;
    token_hari_ini: number;
    batas_harian: number;
  };
}

export interface UsageResponse {
  token_hari_ini: number;
  batas_harian: number;
  sisa: number;
}

export interface KnowledgeChunkResult {
  teks: string;
  sumber: string;
  jarak: number | null;
}

export interface KnowledgeSearchResponse {
  pertanyaan: string;
  hasil: KnowledgeChunkResult[];
}

export interface KnowledgeAddResponse {
  pesan: string;
  jumlah_chunk: number;
  total_chunk: number;
}

/* ================= ERP + LLM TYPES ================= */
export interface ErpBatchItem {
  id: number;
  kode_batch: string;
  nama_kelas: string;
  biaya: number;
  kuota: number;
  jumlah_peserta: number;
  sisa_kuota: number;
  status: "dibuka" | "berjalan" | "selesai" | string;
  dibuat_pada: string;
}

export interface ErpStudentItem {
  id: number;
  batch_id: number;
  kode_batch: string;
  nama_kelas: string;
  nama: string;
  email: string;
  nomor_hp: string;
  status_aktif: string;
  total_tagihan: number;
  total_terbayar: number;
  sisa_tagihan: number;
  dibuat_pada: string;
}

export interface ErpInvoiceItem {
  id: number;
  nomor_invoice: string;
  peserta_id: number;
  nama_peserta: string;
  kode_batch: string;
  nama_kelas: string;
  keterangan: string;
  nominal: number;
  nominal_terbayar: number;
  sisa_tagihan: number;
  status: "belum_bayar" | "cicilan" | "lunas";
  jatuh_tempo: string;
  metode_bayar: string;
  dibuat_pada: string;
}

export interface ErpSummaryMetrics {
  jumlah_batch: number;
  total_kuota: number;
  total_peserta: number;
  peserta_aktif: number;
  total_nilai_tagihan: number;
  total_pembayaran_masuk: number;
  total_piutang: number;
  invoice_lunas: number;
  invoice_cicilan: number;
  invoice_belum_bayar: number;
}

export interface ErpOverviewResponse {
  ringkasan: ErpSummaryMetrics;
  batches: ErpBatchItem[];
  peserta: ErpStudentItem[];
  tagihan: ErpInvoiceItem[];
}

export interface ErpAiAnalysisResponse {
  pertanyaan: string;
  jawaban: string;
  mode_llm: string;
  ringkasan_erp: ErpSummaryMetrics;
  pemakaian: {
    token_request_ini: number;
    token_hari_ini: number;
    batas_harian: number;
  };
}

export class ApiError extends Error {
  status: number;
  retryAfterSeconds?: number;

  constructor(message: string, status: number, retryAfterSeconds?: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "/backend-api";

async function requestJson<T>(
  path: string,
  options: RequestInit = {},
  token?: string
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
    });
  } catch {
    throw new ApiError(
      "Tidak dapat menghubungi server Flask di port 5000. Pastikan python run.py sedang berjalan di folder backend.",
      0
    );
  }

  let payload: Record<string, unknown> = {};
  try {
    payload = (await res.json()) as Record<string, unknown>;
  } catch {
    payload = {};
  }

  if (!res.ok) {
    const retryHeader = res.headers.get("Retry-After");
    const retryBody =
      typeof payload.coba_lagi_dalam_detik === "number"
        ? payload.coba_lagi_dalam_detik
        : undefined;
    const retrySeconds = retryHeader ? Number(retryHeader) : retryBody;
    const message =
      typeof payload.error === "string"
        ? payload.error
        : `Permintaan gagal dengan kode status ${res.status}.`;
    throw new ApiError(message, res.status, retrySeconds);
  }

  return payload as T;
}

export function getHealth(): Promise<HealthStatus> {
  return requestJson<HealthStatus>("/health", { method: "GET" });
}

export function registerUser(input: {
  nama: string;
  email: string;
  password: string;
}): Promise<AuthRegisterResponse> {
  return requestJson<AuthRegisterResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function loginUser(input: {
  email: string;
  password: string;
}): Promise<AuthLoginResponse> {
  return requestJson<AuthLoginResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function getUsage(token: string): Promise<UsageResponse> {
  return requestJson<UsageResponse>("/usage", { method: "GET" }, token);
}

export function listConversations(token: string): Promise<ConversationSummary[]> {
  return requestJson<ConversationSummary[]>(
    "/conversations",
    { method: "GET" },
    token
  );
}

export function createConversation(token: string): Promise<ConversationSummary> {
  return requestJson<ConversationSummary>(
    "/conversations",
    { method: "POST" },
    token
  );
}

export function getConversationMessages(
  token: string,
  conversationId: number
): Promise<ConversationDetailResponse> {
  return requestJson<ConversationDetailResponse>(
    `/conversations/${conversationId}/messages`,
    { method: "GET" },
    token
  );
}

export function deleteConversation(
  token: string,
  conversationId: number
): Promise<{ pesan: string }> {
  return requestJson<{ pesan: string }>(
    `/conversations/${conversationId}`,
    { method: "DELETE" },
    token
  );
}

export function sendChatMessage(
  token: string,
  conversationId: number,
  pesan: string
): Promise<ChatSendResponse> {
  return requestJson<ChatSendResponse>(
    `/conversations/${conversationId}/chat`,
    {
      method: "POST",
      body: JSON.stringify({ pesan }),
    },
    token
  );
}

export function addKnowledge(
  token: string,
  input: { judul: string; teks: string }
): Promise<KnowledgeAddResponse> {
  return requestJson<KnowledgeAddResponse>(
    "/knowledge",
    {
      method: "POST",
      body: JSON.stringify(input),
    },
    token
  );
}

export function searchKnowledge(
  token: string,
  query: string
): Promise<KnowledgeSearchResponse> {
  const params = new URLSearchParams({ q: query });
  return requestJson<KnowledgeSearchResponse>(
    `/knowledge/search?${params.toString()}`,
    { method: "GET" },
    token
  );
}

/* ================= ERP + LLM API CALLS ================= */
export function getErpOverview(token: string): Promise<ErpOverviewResponse> {
  return requestJson<ErpOverviewResponse>("/erp/overview", { method: "GET" }, token);
}

export function seedErpSampleData(
  token: string
): Promise<{ pesan: string; dibuat: boolean }> {
  return requestJson<{ pesan: string; dibuat: boolean }>(
    "/erp/contoh-data",
    { method: "POST" },
    token
  );
}

export function createErpBatch(
  token: string,
  input: {
    kode_batch: string;
    nama_kelas: string;
    biaya: number;
    kuota: number;
    status: string;
  }
): Promise<ErpBatchItem> {
  return requestJson<ErpBatchItem>(
    "/erp/batches",
    {
      method: "POST",
      body: JSON.stringify(input),
    },
    token
  );
}

export function createErpStudent(
  token: string,
  input: {
    batch_id: number;
    nama: string;
    email: string;
    nomor_hp: string;
    buat_tagihan_awal: boolean;
    jatuh_tempo: string;
  }
): Promise<{ peserta: ErpStudentItem; tagihan_awal: ErpInvoiceItem | null }> {
  return requestJson<{
    peserta: ErpStudentItem;
    tagihan_awal: ErpInvoiceItem | null;
  }>(
    "/erp/peserta",
    {
      method: "POST",
      body: JSON.stringify(input),
    },
    token
  );
}

export function createErpInvoice(
  token: string,
  input: {
    peserta_id: number;
    keterangan: string;
    nominal: number;
    nominal_terbayar: number;
    jatuh_tempo: string;
    metode_bayar: string;
  }
): Promise<ErpInvoiceItem> {
  return requestJson<ErpInvoiceItem>(
    "/erp/tagihan",
    {
      method: "POST",
      body: JSON.stringify(input),
    },
    token
  );
}

export function payErpInvoice(
  token: string,
  invoiceId: number,
  input: { nominal_bayar: number; metode_bayar: string }
): Promise<ErpInvoiceItem> {
  return requestJson<ErpInvoiceItem>(
    `/erp/tagihan/${invoiceId}/bayar`,
    {
      method: "PATCH",
      body: JSON.stringify(input),
    },
    token
  );
}

export function deleteErpInvoice(
  token: string,
  invoiceId: number
): Promise<{ pesan: string }> {
  return requestJson<{ pesan: string }>(
    `/erp/tagihan/${invoiceId}`,
    { method: "DELETE" },
    token
  );
}

export function analyzeErpWithLlm(
  token: string,
  pertanyaan: string
): Promise<ErpAiAnalysisResponse> {
  return requestJson<ErpAiAnalysisResponse>(
    "/erp/analisis-ai",
    {
      method: "POST",
      body: JSON.stringify({ pertanyaan }),
    },
    token
  );
}
