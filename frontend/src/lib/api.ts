/**
 * Typed API client for the FraudGuard FastAPI backend.
 * Base URL is configured via NEXT_PUBLIC_API_URL (or NEXT_PUBLIC_BACKEND_URL for backward compatibility).
 */

const RAW_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ||
  process.env.NEXT_PUBLIC_BACKEND_URL ||
  (process.env.NODE_ENV === "production"
    ? "https://fraud-guard-ai-backend.onrender.com"
    : "http://127.0.0.1:8000");

export const BACKEND_BASE_URL = RAW_BASE_URL.replace(/\/+$/, "");
const BASE_URL = BACKEND_BASE_URL;

export interface AnalyzeRequest {
  amount: number;
  merchant: string;
  category?: string;
  location?: string;
  time?: string;
  user_id?: string;
  customer_ref?: string;
  /** Set when an AI agent made the payment on a person's behalf. */
  initiator?: AgentInitiator;
}

export interface AgentInitiator {
  type: "human" | "agent";
  agent_id?: string;
  mandate_limit?: number;
  mandate_merchants?: string[];
  /** ISO datetime */
  mandate_expires?: string;
}

export interface AnalyzeResponse {
  transaction_id?: string | null;
  ml_score?: number | null;
  rule_hits?: string[];
  shadow_rule_hits?: string[];
  mandate_flags?: string[];
  risk_score: number;
  status: "APPROVED" | "PENDING_REVIEW" | "BLOCK_TRANSACTION";
  applied_rules?: RulesEngineSettings;
  risk_factors: RiskFactor[];
}

export interface RulesEngineSettings {
  profile: "GENERAL" | "CUSTOM";
  review_threshold: number;
  block_threshold: number;
  block_on_location_mismatch: boolean;
  location_mismatch_min_score: number;
  can_edit?: boolean;
}

export interface RiskFactor {
  feature: string;
  contribution: number;
}

interface AnalyzeRequestOptions {
  apiKey?: string;
}

export interface ApiError {
  status: number;
  detail: string;
}

function normalizeErrorDetail(detail: unknown, fallback: string): string {
  if (!detail) return fallback;
  if (typeof detail === "string") return detail;

  if (Array.isArray(detail)) {
    const formatted = detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (
          item &&
          typeof item === "object" &&
          "msg" in item &&
          typeof (item as { msg?: unknown }).msg === "string"
        ) {
          const loc = (item as { loc?: unknown }).loc;
          const locText = Array.isArray(loc) ? ` (${loc.join(".")})` : "";
          return `${(item as { msg: string }).msg}${locText}`;
        }
        try {
          return JSON.stringify(item);
        } catch {
          return String(item);
        }
      })
      .filter(Boolean)
      .join("; ");
    return formatted || fallback;
  }

  if (typeof detail === "object") {
    if ("msg" in detail && typeof (detail as { msg?: unknown }).msg === "string") {
      return (detail as { msg: string }).msg;
    }
    try {
      return JSON.stringify(detail);
    } catch {
      return fallback;
    }
  }

  return String(detail);
}

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const { headers: optionHeaders, ...restOptions } = options;
  const headers = new Headers(optionHeaders);
  if (!headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${BASE_URL}${path}`, {
    ...restOptions,
    headers,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = normalizeErrorDetail(body.detail, detail);
    } catch {
      /* ignore parse error */
    }
    const err: ApiError = { status: res.status, detail };
    throw err;
  }

  return res.json() as Promise<T>;
}

/** POST /api/v1/analyze */
export async function analyzeTransaction(
  payload: AnalyzeRequest,
  options: AnalyzeRequestOptions = {}
): Promise<AnalyzeResponse> {
  const headers: HeadersInit = {};
  if (options.apiKey) {
    headers["X-API-Key"] = options.apiKey;
  }

  return request<AnalyzeResponse>("/api/v1/analyze", {
    method: "POST",
    headers,
    body: JSON.stringify(payload),
  });
}

/** GET /api/v1/db-status — handy for health checks */
export async function dbStatus(): Promise<{ db: string; message: string }> {
  return request("/api/v1/db-status");
}

export interface UserInfo {
  user_id: string;
  email: string | null;
  plan: "FREE" | "PRO";
  daily_usage: number;
  daily_limit: number | null;
}

export interface TelemetrySummary {
  user_id: string;
  total_scans: number;
  high_risk_detected: number;
  db_available?: boolean;
}

/** GET /api/v1/user/:id */
export async function getUserInfo(userId: string): Promise<UserInfo> {
  return request<UserInfo>(`/api/v1/user/${userId}`);
}

/** GET /api/v1/user/:id/rules-engine */
export async function getRulesEngineSettings(userId: string): Promise<RulesEngineSettings> {
  return request<RulesEngineSettings>(`/api/v1/user/${userId}/rules-engine`);
}

/** PUT /api/v1/user/:id/rules-engine */
export async function updateRulesEngineSettings(
  userId: string,
  payload: RulesEngineSettings
): Promise<RulesEngineSettings> {
  return request<RulesEngineSettings>(`/api/v1/user/${userId}/rules-engine`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export interface TransactionRecord {
  id: string;
  amount: number;
  risk_score: number;
  status: "risk" | "safe";
  timestamp: string | null;
  location?: string | null;
  decision?: "APPROVED" | "PENDING_REVIEW" | "BLOCK_TRANSACTION" | null;
  outcome?: "fraud" | "legit" | null;
}

/** GET /api/v1/transactions/:id */
export async function getTransactions(
  userId: string,
  limit = 20
): Promise<TransactionRecord[]> {
  return request<TransactionRecord[]>(
    `/api/v1/transactions/${userId}?limit=${limit}`
  );
}

/** GET /api/v1/telemetry/:id */
export async function getTelemetrySummary(userId: string): Promise<TelemetrySummary> {
  return request<TelemetrySummary>(`/api/v1/telemetry/${userId}`);
}

export interface ApiKeyResponse {
  user_id: string;
  api_key: string | null;
  has_api_key?: boolean;
  generated?: boolean;
  key_id?: number;
  key_prefix?: string | null;
  latest_key_prefix?: string | null;
  project_name?: string;
  keys?: ApiKeyItem[];
}

export interface ApiKeyItem {
  id: number;
  project_name: string;
  key_prefix: string;
  is_active: boolean;
  created_at: string | null;
  last_used_at: string | null;
  revoked_at: string | null;
}

export interface ApiKeyListResponse {
  user_id: string;
  keys: ApiKeyItem[];
}

export interface RevokeApiKeyResponse {
  user_id: string;
  key_id: number;
  revoked: boolean;
  revoked_at: string | null;
}

/** GET /api/v1/user/:id/api-key */
export async function getUserApiKey(userId: string): Promise<ApiKeyResponse> {
  return request<ApiKeyResponse>(`/api/v1/user/${userId}/api-key`);
}

/** POST /api/v1/user/:id/api-key */
export async function generateUserApiKey(userId: string, projectName: string): Promise<ApiKeyResponse> {
  return request<ApiKeyResponse>(`/api/v1/user/${userId}/api-key`, {
    method: "POST",
    body: JSON.stringify({ project_name: projectName }),
  });
}

/** GET /api/v1/user/:id/api-keys */
export async function listUserApiKeys(userId: string): Promise<ApiKeyListResponse> {
  return request<ApiKeyListResponse>(`/api/v1/user/${userId}/api-keys`);
}

/** POST /api/v1/user/:id/api-keys/:keyId/revoke */
export async function revokeUserApiKey(userId: string, keyId: number): Promise<RevokeApiKeyResponse> {
  return request<RevokeApiKeyResponse>(`/api/v1/user/${userId}/api-keys/${keyId}/revoke`, {
    method: "POST",
  });
}

export interface BulkAuditFlaggedRow {
  row_number: number;
  amount?: number;
  merchant?: string;
  location?: string;
  time?: string | null;
  risk_score?: number;
  status: "risk" | "invalid";
  error?: string;
}

export interface BulkAuditResponse {
  processed_rows: number;
  total_rows: number;
  flagged_rows: BulkAuditFlaggedRow[];
}

export interface CheckoutSessionResponse {
  checkout_url: string;
}

export interface BillingHistoryItem {
  id: number;
  invoice_id: string | null;
  amount: number;
  currency: string;
  status: "paid" | "failed" | string;
  paid_at: string | null;
  created_at: string | null;
}

export interface BillingOverview {
  user_id: string;
  plan: "FREE" | "PRO";
  subscription: {
    status: string;
    cancel_at_period_end: boolean;
    current_period_end: string | null;
    next_payment_at: string | null;
    stripe_subscription_id: string | null;
  };
  history: BillingHistoryItem[];
}

export interface PingResponse {
  status: string;
}

/** POST /api/v1/analyze/bulk-csv */
export async function uploadBulkAuditCsv(userId: string, file: File): Promise<BulkAuditResponse> {
  const formData = new FormData();
  formData.append("user_id", userId);
  formData.append("file", file);

  const res = await fetch(`${BASE_URL}/api/v1/analyze/bulk-csv`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = normalizeErrorDetail(body.detail, detail);
    } catch {
      /* ignore parse error */
    }
    const err: ApiError = { status: res.status, detail };
    throw err;
  }

  return res.json() as Promise<BulkAuditResponse>;
}

/** POST /api/v1/create-checkout-session */
export async function createCheckoutSession(userId: string): Promise<CheckoutSessionResponse> {
  return request<CheckoutSessionResponse>("/api/v1/create-checkout-session", {
    method: "POST",
    body: JSON.stringify({ user_id: userId }),
  });
}

/** GET /api/v1/billing/:id */
export async function getBillingOverview(userId: string): Promise<BillingOverview> {
  return request<BillingOverview>(`/api/v1/billing/${userId}`);
}

/** GET /api/v1/ping */
export async function pingBackend(): Promise<PingResponse> {
  return request<PingResponse>("/api/v1/ping");
}

// ---------------------------------------------------------------------------
// CoCo agent workflow — reads Snowflake tables the CoCo CLI pipeline writes
// to (coco/sql/001_schema.sql). The pipeline itself runs through `cortex`,
// not through this API; these are read-only views for the dashboard.
// ---------------------------------------------------------------------------

export type PipelineRunStatus = "ingesting" | "ingested" | "scored" | "decided" | "reported" | "failed";

export interface PipelineRun {
  run_id: string;
  status: PipelineRunStatus;
  row_count: number;
  reject_count: number;
  block_count: number;
  hold_count: number;
  clear_count: number;
  started_at: string;
  finished_at: string | null;
}

export interface RiskBreakdownPoint {
  run_id: string;
  started_at: string;
  block_count: number;
  hold_count: number;
  clear_count: number;
}

export interface RoiLedgerEntry {
  run_id: string;
  dollars_blocked: number;
  dollars_held: number;
  analyst_minutes_saved: number;
  false_positive_rate: number | null;
  reported_at: string;
}

/** GET /api/v1/agent/runs */
export async function getAgentRuns(limit = 20): Promise<PipelineRun[]> {
  return request<PipelineRun[]>(`/api/v1/agent/runs?limit=${limit}`);
}

/** GET /api/v1/agent/risk-breakdown */
export async function getRiskBreakdown(limit = 20): Promise<RiskBreakdownPoint[]> {
  return request<RiskBreakdownPoint[]>(`/api/v1/agent/risk-breakdown?limit=${limit}`);
}

/** GET /api/v1/agent/roi-ledger */
export async function getRoiLedger(limit = 20): Promise<RoiLedgerEntry[]> {
  return request<RoiLedgerEntry[]>(`/api/v1/agent/roi-ledger?limit=${limit}`);
}


// ── Investigator (agentic case files) ────────────────────────────────────────

export interface CaseFileEvidence {
  claim: string;
  tool: string;
  call_id: string;
}

export interface CaseFileBody {
  recommendation: "approve" | "review" | "block";
  summary: string;
  evidence: CaseFileEvidence[];
  against: string[];
  would_change_my_mind: string;
}

export interface CaseFileResponse {
  status: "none" | "pending" | "ready" | "failed";
  recommendation?: "approve" | "review" | "block" | null;
  case_file: CaseFileBody | null;
  model?: string | null;
  error?: string | null;
}

/** POST /api/v1/transactions/:id/investigate (queues an advisory investigation) */
export async function investigateTransaction(userId: string, txId: string): Promise<{ status: string }> {
  return request<{ status: string }>(
    `/api/v1/transactions/${txId}/investigate?user_id=${encodeURIComponent(userId)}`,
    { method: "POST" }
  );
}

/** GET /api/v1/transactions/:id/case-file */
export async function getCaseFile(userId: string, txId: string): Promise<CaseFileResponse> {
  return request<CaseFileResponse>(
    `/api/v1/transactions/${txId}/case-file?user_id=${encodeURIComponent(userId)}`
  );
}

/** POST /api/v1/transactions/:id/outcome (analyst label: was this fraud?) */
export async function recordOutcome(
  userId: string,
  txId: string,
  label: "fraud" | "legit"
): Promise<{ tx_id: string; label: string }> {
  return request<{ tx_id: string; label: string }>(`/api/v1/transactions/${txId}/outcome`, {
    method: "POST",
    body: JSON.stringify({ user_id: userId, label }),
  });
}


// ── Sparring Loop ────────────────────────────────────────────────────────────

export interface SparringHole {
  id: number;
  key: string;
  title: string;
  attempts: number;
  bypasses: number;
  exposure: number;
  example: Array<Record<string, string | number>> | null;
}

export interface SparringProposal {
  id: number;
  hole_key: string;
  description: string;
  status: "proposed" | "approved" | "shadow" | "rejected";
  rule: Record<string, unknown>;
  backtest: {
    closed: number;
    of: number;
    extra_holds: number;
    benign_total: number;
    extra_hold_rate: number;
  } | null;
}

export interface SparringState {
  holes: SparringHole[];
  proposals: SparringProposal[];
}

/** GET /api/v1/sparring/:id */
export async function getSparringState(userId: string): Promise<SparringState> {
  return request<SparringState>(`/api/v1/sparring/${encodeURIComponent(userId)}`);
}

/** POST /api/v1/sparring/run */
export async function runSparring(
  userId: string
): Promise<{ holes: number; proposals: number; attempts: number; seeds: number }> {
  return request(`/api/v1/sparring/run?user_id=${encodeURIComponent(userId)}`, { method: "POST" });
}

/** POST /api/v1/sparring/proposals/:id/decision */
export async function decideSparringProposal(
  userId: string,
  proposalId: number,
  decision: "approve" | "reject" | "shadow"
): Promise<{ id: number; status: string }> {
  return request(`/api/v1/sparring/proposals/${proposalId}/decision`, {
    method: "POST",
    body: JSON.stringify({ user_id: userId, decision }),
  });
}
