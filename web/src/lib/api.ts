/**
 * Typed client for the Policy Pulse API.
 *
 * Calls go to this site's own /api path, which the web server passes on. The
 * browser is identified by an HttpOnly session cookie; it holds no token.
 */

export type Role = "admin" | "employee";

export interface WorkspaceStatus {
  set_up: boolean;
  name: string | null;
  setup_code_required: boolean;
  /** Google sign-in is configured on the server. */
  google: boolean;
  /** A public demo: visitors ask as a guest employee without signing in. */
  guest_access: boolean;
  /** The site is a public demo: "/" shows the landing page. */
  public_demo: boolean;
}

export interface GoogleStart {
  intent: "sign-in" | "hr-sign-in" | "setup" | "join" | "signup";
  setup_code?: string;
  token?: string;
}

export interface Workspace {
  name: string;
  hr_contact: string | null;
  suggestions: string[];
  /** True when HR wrote them; otherwise they are picked from the policies and follow them. */
  suggestions_own: boolean;
}

export interface Me {
  user: { id: string; name: string; email: string; role: Role };
  workspace: Workspace;
  /** The setup assistant, for the admin who started it. */
  setup: "active" | "paused" | "done" | null;
  /** Replies from HR not opened yet. */
  unread: number;
  /** Requests waiting for a reply; always 0 for employees. */
  waiting: number;
  retention_days: number;
  max_upload_mb: number;
  max_query_chars: number;
  /** Google sign-in is configured on the server. */
  google: boolean;
}

export interface Person {
  id: string;
  name: string;
  email: string;
  role: Role;
  active: boolean;
  joined: boolean;
  /** Has signed in with Google. */
  google: boolean;
}
export type PersonWithLink = Person & { token: string };

export interface Policy {
  id: string;
  title: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  page_count: number | null;
  /** uploaded | sample | answer (written by HR in the app) */
  source: string;
  created_at: string;
}

/** What admins also see. */
export interface ManagedDocument extends Policy {
  chunk_count: number;
  /** received → extracting → chunking → embedding → indexed, or failed_* */
  status: string;
  superseded: boolean;
  error_message: string | null;
  injection_flags: number;
  review_on: string | null;
}

export interface Citation {
  position: number;
  chunk_id: string;
  document_id: string;
  title: string;
  filename: string;
  source: string | null;
  updated_at: string | null;
  page: number | null;
  section: string | null;
  excerpt: string;
}

export interface Passage {
  id: string;
  chunk_index: number;
  page: number | null;
  section: string | null;
  content: string;
}

export interface PassageContext {
  chunk: Passage;
  document: Policy;
  previous: Passage | null;
  next: Passage | null;
}

export interface QueryResult {
  query_id: string;
  question: string;
  answer: string;
  abstained: boolean;
  reason: string | null;
  sensitive: boolean;
  citations: Citation[];
  retrieval: {
    degraded: boolean;
    generator?: string;
    searched_documents?: number;
    top_matches?: { chunk_id: string; title?: string; filename: string; page: number | null; section: string | null }[];
  };
  latency_ms: number;
  created_at: string;
}

export type PastQuestion = Pick<QueryResult, "query_id" | "question" | "answer" | "abstained" | "created_at">;

export interface HrRequest {
  id: string;
  question: string;
  note: string | null;
  reply: string | null;
  replied_by: string | null;
  created_at: string;
  replied_at: string | null;
  unread: boolean;
}
export type InboxItem = HrRequest & { from: { name: string; email: string } };

export interface PublishedAnswer {
  question: string;
  answer: string;
}

export interface Insights {
  days: number;
  questions: number;
  answered: number;
  helpful: number;
  unhelpful: number;
  waiting: number;
  series: { date: string; answered: number; declined: number }[];
  gaps: { question: string; count: number; last_asked: string }[];
  complaints: { question: string; answer: string; comment: string | null }[];
  top_documents: { id: string; title: string; count: number }[];
  review_due: { id: string; title: string; review_on: string }[];
}

/** A line of the setup conversation: said, done, typed by the admin, or a policy answer. */
export interface AssistantLog {
  kind: "say" | "did" | "user" | "answer";
  text: string;
  detail?: string;
}

/** A common question the assistant asked itself. */
export interface AssistantTest {
  question: string;
  answered: boolean;
  answer: string;
  title: string | null;
}

/** Something it worked out, with the line it was read from. */
export interface AssistantFact {
  value: string;
  quote: string | null;
  source: string | null;
}

export interface AssistantState {
  /** It has work it can do alone: call step() again. */
  running: boolean;
  /** What it needs from the admin; empty while it works. */
  waiting: "" | "policies" | "plan" | "gaps" | "people" | "done";
  log: AssistantLog[];
  plan: { name: string; name_source: string; company: AssistantFact; hr_contact: AssistantFact; stated_reviews: number } | null;
  plan_done: boolean;
  suggestions: string[];
  tests: AssistantTest[];
  test_count: number;
  documents: { id: string; title: string; source: string; in_use: boolean }[];
  people: number;
  draft_emails: string[];
  draft_answer: PublishedAnswer | null;
  /** A language model is connected. */
  model: boolean;
}

export interface Stats {
  documents: number;
  chunks: number;
  vector_backend: string;
  embedding_backend: string;
  embedding_provider: string;
  llm_provider: string;
  llm_model: string;
  retention_days: number;
  api_tokens: boolean;
  latency_p50_ms: number | null;
  latency_p95_ms: number | null;
  version: string;
}

export interface EvalRunSummary {
  id: string;
  status: string;
  case_count: number;
  configuration: string;
  metrics: { summary?: Record<string, Record<string, unknown>> } | null;
  created_at: string | null;
}

export interface EvalCaseResult {
  case_id: string;
  question: string;
  abstained: boolean;
  correct: boolean | null;
  configuration?: string;
  answer?: string;
  answerable?: boolean;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** Fired when the server no longer accepts the session, so the app can show sign-in. */
export const SIGNED_OUT = "policy-pulse:signed-out";

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const form = body instanceof FormData;
  const res = await fetch(`/api${path}`, {
    method,
    headers: body !== undefined && !form ? { "Content-Type": "application/json" } : undefined,
    body: form ? body : body !== undefined ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  if (res.status === 204) return undefined as T;
  const payload = await res.json().catch(() => null);
  if (res.ok && payload !== null) return payload as T;
  const error = payload?.error;
  if (res.status === 401 && error?.code === "unauthorized") window.dispatchEvent(new Event(SIGNED_OUT));
  // No error body means the web server answered for an API it could not reach.
  throw new ApiError(
    res.status,
    error?.code ?? "unreachable",
    error?.message ?? "Can’t reach the Policy Pulse server. Try again in a moment.",
  );
}

const get = <T>(path: string) => request<T>("GET", path);
const post = <T>(path: string, body: unknown = {}) => request<T>("POST", path, body);

export function saveFile(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = Object.assign(document.createElement("a"), { href: url, download: filename });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const fileUrl = (documentId: string) => `/api/documents/${documentId}/file`;
export const inviteUrl = (token: string) => `${window.location.origin}/#join/${token}`;

export const api = {
  workspace: () => get<WorkspaceStatus>("/workspace"),
  setUp: (body: { email: string; password: string; setup_code: string }) => post("/setup", body),
  signIn: (email: string, password: string) => post("/sign-in", { email, password }),
  startGoogle: (body: GoogleStart) => post<{ url: string }>("/google/start", body),
  signOut: () => post("/sign-out"),
  guest: () => post("/guest"),
  signUp: (body: { name: string; email: string; password: string }) => post("/signup", body),
  checkLink: (token: string) => post<{ name: string; email: string; joined: boolean }>("/links/check", { token }),
  acceptLink: (token: string, name: string, password: string) => post("/links/accept", { token, name, password }),
  me: () => get<Me>("/me"),

  assistant: {
    state: () => get<AssistantState>("/assistant"),
    step: () => post<AssistantState>("/assistant/step"),
    samples: () => post<AssistantState>("/assistant/samples"),
    approve: (plan: { name: string; company: string; hr_contact: string; reminders: boolean }) => post<AssistantState>("/assistant/plan", plan),
    answer: (question: string, answer: string) => post<AssistantState>("/assistant/answer", { question, answer }),
    invite: (emails: string[]) => post<{ links: PersonWithLink[]; state: AssistantState }>("/assistant/invite", { emails }),
    message: (text: string) => post<AssistantState>("/assistant/message", { text }),
    skip: () => post<AssistantState>("/assistant/skip"),
    setStatus: (status: "active" | "paused" | "done") => request("PUT", "/assistant/status", { status }),
  },

  ask: (question: string) => post<QueryResult>("/queries", { question }),
  history: (limit = 50) => get<{ items: PastQuestion[] }>(`/queries?limit=${limit}`),
  getQuery: (id: string) => get<QueryResult>(`/queries/${id}`),
  deleteQuery: (id: string) => request<void>("DELETE", `/queries/${id}`),
  feedback: (queryId: string, rating: "thumbs_up" | "thumbs_down", comment?: string) =>
    post("/feedback", { query_id: queryId, rating, comment }),
  sendToHr: (question: string, note: string) => post<HrRequest>("/requests", { question, note }),
  myRequests: () => get<{ items: HrRequest[] }>("/requests"),
  markSeen: () => post("/requests/seen"),

  listDocuments: <T extends Policy = Policy>(q = "", status = "") =>
    get<{ items: T[]; total: number }>(`/documents?${new URLSearchParams({ q, status, limit: "200" })}`),
  getDocument: (id: string) => get<{ document: Policy; passages: Passage[] }>(`/documents/${id}`),
  getPassage: (chunkId: string) => get<PassageContext>(`/chunks/${chunkId}`),
  uploadDocument: (file: File, replaces?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (replaces) form.append("replaces", replaces);
    return post<{ document: ManagedDocument; duplicate: boolean }>("/documents", form);
  },
  editDocument: (id: string, title: string, reviewOn: string | null) =>
    request<ManagedDocument>("PATCH", `/documents/${id}`, { title, review_on: reviewOn }),
  deleteDocument: (id: string) => request<void>("DELETE", `/documents/${id}`),
  removeSamples: () => request<{ removed: number }>("DELETE", "/samples"),

  inbox: () => get<{ items: InboxItem[] }>("/inbox"),
  reply: (id: string, reply: string, publish: PublishedAnswer | null) => post(`/inbox/${id}/reply`, { reply, publish }),
  publishAnswer: (body: PublishedAnswer) => post("/answers", body),
  dismissGap: (question: string) => post("/gaps/dismiss", { question }),
  insights: (days: number) => get<Insights>(`/insights?days=${days}`),

  people: () => get<{ items: Person[] }>("/people"),
  invite: (emails: string[], role: Role) => post<{ items: PersonWithLink[] }>("/people", { emails, role }),
  newLink: (id: string) => post<PersonWithLink>(`/people/${id}/link`),
  updatePerson: (id: string, change: { role?: Role; active?: boolean }) => request<Person>("PATCH", `/people/${id}`, change),

  updateWorkspace: (body: { name: string; hr_contact: string; suggestions: string[] }) =>
    request<Workspace>("PUT", "/workspace", body),
  stats: () => get<Stats>("/stats"),

  startEvalRun: (configurations: string[]) => post<{ id: string }>("/eval/runs", { configurations }),
  listEvalRuns: () => get<{ items: EvalRunSummary[] }>("/eval/runs?limit=30"),
  getEvalRunCases: (id: string) => get<{ items: EvalCaseResult[] }>(`/eval/runs/${id}/cases`),
};
