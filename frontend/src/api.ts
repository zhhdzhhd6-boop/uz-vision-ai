import type {
  Approval,
  Artifacts,
  Credential,
  NotificationItem,
  Policy,
  Project,
  ProjectCard,
  Provider,
  ProviderDetection,
  StageOutput,
  UsageSummary,
  User,
  Workflow,
} from "./types";

const TOKEN_KEY = "uzvision.token";
const BASE = "/api";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (!(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`${BASE}${path}`, { ...init, headers });
  if (response.status === 401) {
    clearToken();
    if (!location.hash.includes("/login")) location.hash = "#/login";
    throw new ApiError(401, "Avtorizatsiya talab qilinadi");
  }
  if (!response.ok) {
    let detail = `Xatolik (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) detail = body.detail.map((d: { msg?: string }) => d.msg).join(", ");
    } catch {
      /* ignore */
    }
    throw new ApiError(response.status, detail);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  devLogin: () => request<{ access_token: string; user: User }>("/auth/dev-login", { method: "POST" }),
  login: (email: string, password: string) =>
    request<{ access_token: string; user: User }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (email: string, password: string, name: string) =>
    request<{ access_token: string; user: User }>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, name }),
    }),
  me: () => request<User>("/auth/me"),

  listProjects: () => request<ProjectCard[]>("/projects"),
  createProject: (payload: {
    title: string;
    idea: string;
    language: string;
    content_type: string;
    aspect_ratio: string;
    target_duration_seconds: number;
  }) => request<Project>("/projects", { method: "POST", body: JSON.stringify(payload) }),
  getWorkflow: (id: string) => request<Workflow>(`/projects/${id}`),
  updateProject: (id: string, payload: Partial<Project>) =>
    request<Project>(`/projects/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteProject: (id: string) => request<void>(`/projects/${id}`, { method: "DELETE" }),
  start: (id: string, restart = false) =>
    request<{ status: string }>(`/projects/${id}/start?restart=${restart}`, { method: "POST" }),
  pause: (id: string) => request<{ status: string }>(`/projects/${id}/pause`, { method: "POST" }),
  resume: (id: string) => request<{ status: string }>(`/projects/${id}/resume`, { method: "POST" }),
  cancel: (id: string) => request<{ status: string }>(`/projects/${id}/cancel`, { method: "POST" }),
  retryStage: (id: string, stage: string) =>
    request<Workflow>(`/projects/${id}/steps/${stage}/retry`, { method: "POST" }),
  artifacts: (id: string) => request<Artifacts>(`/projects/${id}/artifacts`),
  stage: (id: string, stage: string) => request<StageOutput>(`/projects/${id}/steps/${stage}`),
  versions: (id: string) => request<{ version: number; created_at: string }[]>(`/projects/${id}/versions`),
  approvals: (id: string) => request<Approval[]>(`/projects/${id}/approvals`),
  requestApproval: (id: string, scope: string, amount_usd: number, note: string) =>
    request<Approval>(`/projects/${id}/approvals`, {
      method: "POST",
      body: JSON.stringify({ scope, amount_usd, note }),
    }),
  uploadAsset: (id: string, kind: string, file: File) => {
    const body = new FormData();
    body.append("kind", kind);
    body.append("file", file);
    return request<{ id: string; kind: string; name: string; uri: string; mime: string; size_bytes: number }>(
      `/projects/${id}/assets`,
      { method: "POST", body },
    );
  },
  updateTimeline: (
    id: string,
    payload: {
      clips: { shot_index: number; duration_seconds: number; scene_id?: string | null }[];
      aspect_ratio?: string;
      note?: string;
    },
  ) =>
    request<{
      aspect_ratio: string;
      clips: { shot_index: number; duration_seconds: number; scene_id: string | null }[];
      manual?: boolean;
      updated_at?: string;
      note?: string;
    }>(`/projects/${id}/timeline`, { method: "PATCH", body: JSON.stringify(payload) }),
  exportManifest: async (id: string, title: string) => {
    const token = getToken();
    const response = await fetch(`${BASE}/projects/${id}/export`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!response.ok) throw new ApiError(response.status, "Eksport faylini yuklab bo'lmadi");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${title.replace(/[^\p{L}\p{N}._-]+/gu, "-").slice(0, 80) || "project"}-manifest.json`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  },

  providers: () => request<Provider[]>("/providers"),
  providerHealth: () => request<{ provider: string; status: string; detail: string; checked_at: string }[]>("/providers/health"),
  toggleProvider: (name: string, enabled: boolean) =>
    request<{ name: string; enabled: boolean }>(`/providers/${name}/enabled`, {
      method: "PATCH",
      body: JSON.stringify({ enabled }),
    }),

  credentials: () => request<Credential[]>("/credentials"),
  saveCredential: (provider: string, keyName: string, value: string, note = "") =>
    request<Credential>("/credentials", {
      method: "PUT",
      body: JSON.stringify({ provider, key_name: keyName, value, note }),
    }),
  deleteCredential: (id: string) => request<void>(`/credentials/${id}`, { method: "DELETE" }),
  setPrimaryModel: (provider: string, model: string) =>
    request<{ provider: string; model: string }>(`/credentials/${provider}/model`, {
      method: "PATCH",
      body: JSON.stringify({ model }),
    }),
  testCredential: (provider: string) =>
    request<{ provider: string; ok: boolean; detail: string }>(`/credentials/${provider}/test`, { method: "POST" }),

  autoConnectProvider: (payload: {
    base_url: string;
    api_key: string;
    account_id?: string;
    modality?: string;
    save?: boolean;
  }) =>
    request<ProviderDetection>("/providers/auto-connect", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  createCustomProvider: (payload: {
    name: string;
    display_name?: string;
    base_url: string;
    model: string;
    modality?: string;
    api_key?: string;
    note?: string;
  }) =>
    request<Provider>("/providers/custom", { method: "POST", body: JSON.stringify(payload) }),
  updateCustomProvider: (
    id: string,
    payload: { enabled?: boolean; model?: string; base_url?: string; api_key?: string; note?: string; display_name?: string },
  ) => request<Provider>(`/providers/custom/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteCustomProvider: (id: string) => request<void>(`/providers/custom/${id}`, { method: "DELETE" }),
  refreshCustomProvider: (id: string) =>
    request<Provider>(`/providers/custom/${id}/refresh`, { method: "POST" }),
  testCustomProvider: (id: string) =>
    request<{ provider: string; ok: boolean; detail: string }>(`/providers/custom/${id}/test`, { method: "POST" }),

  policy: () => request<Policy>("/settings/policy"),
  usage: () => request<UsageSummary>("/usage/summary"),
  notifications: () => request<NotificationItem[]>("/notifications"),
  markRead: (id: string) => request<NotificationItem>(`/notifications/${id}/read`, { method: "POST" }),

  adminOverview: () => request<Record<string, unknown>>("/admin/overview"),
  adminHealth: () => request<Record<string, unknown>>("/admin/health"),
  auditLogs: () => request<{ id: string; action: string; target: string; created_at: string; user_id: string }[]>("/admin/audit-logs"),
  adminApprovals: () =>
    request<{ id: string; project_id: string; scope: string; amount_usd: number; status: string; created_at: string }[]>(
      "/admin/approvals",
    ),
  decideApproval: (id: string, status: "approved" | "rejected") =>
    request<{ id: string; status: string; note: string }>(`/admin/approvals/${id}/decide?status=${status}`, {
      method: "POST",
    }),
};

export function streamEvents(
  projectId: string,
  onEvent: (payload: Record<string, unknown>) => void,
  onError: () => void,
): () => void {
  const controller = new AbortController();
  let closed = false;

  (async () => {
    try {
      const response = await fetch(`${BASE}/projects/${projectId}/events`, {
        headers: { Authorization: `Bearer ${getToken() ?? ""}` },
        signal: controller.signal,
      });
      if (!response.ok || !response.body) throw new Error("stream failed");
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (!closed) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const blocks = buffer.split("\n\n");
        buffer = blocks.pop() ?? "";
        for (const block of blocks) {
          const dataLine = block
            .split("\n")
            .filter((line) => line.startsWith("data:"))
            .map((line) => line.slice(5).trim())
            .join("");
          if (!dataLine) continue;
          try {
            onEvent(JSON.parse(dataLine));
          } catch {
            /* ignore malformed frame */
          }
        }
      }
    } catch {
      if (!closed) onError();
    }
  })();

  return () => {
    closed = true;
    controller.abort();
  };
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("uz-UZ", { dateStyle: "medium", timeStyle: "short" });
}

export function formatBytes(bytes: number): string {
  if (!bytes) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
