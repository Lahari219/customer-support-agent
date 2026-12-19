import type {
  AgentChatResponse,
  AnalyticsResponse,
  Customer,
  HealthResponse,
  MemoryItem,
  Order,
  Playbook,
  Ticket,
  VoiceOption,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string) || "http://localhost:8000/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  analytics: () => request<AnalyticsResponse>("/analytics"),
  customers: () => request<Customer[]>("/customers"),
  orders: (customerId?: string) =>
    request<Order[]>(customerId ? `/orders?customer_id=${encodeURIComponent(customerId)}` : "/orders"),
  tickets: (status?: string) =>
    request<Ticket[]>(status && status !== "all" ? `/tickets?status=${encodeURIComponent(status)}` : "/tickets"),
  updateTicket: (id: string, body: { status?: string; resolution_note?: string }) =>
    request<{ id: string; status: string }>(`/tickets/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  playbooks: () => request<Playbook[]>("/playbooks"),
  voices: () =>
    request<{
      mode: string;
      default_voice_id: string;
      tts_model: string;
      stt_model: string;
      voices: VoiceOption[];
    }>("/voice/voices"),
  chat: (payload: {
    message: string;
    customer_id: string;
    session_id: string;
    history: Array<{ role: string; content: string }>;
    use_web_search: boolean;
    use_hindsight: boolean;
    include_audio: boolean;
    voice_id?: string;
  }) =>
    request<AgentChatResponse>("/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  voiceConverse: (formData: FormData) =>
    request<{ transcript: string; stt_mode?: string; error?: string; agent?: AgentChatResponse }>(
      "/voice/converse",
      {
        method: "POST",
        body: formData,
      }
    ),
  getMemories: (customerId: string) =>
    request<{ customer_id: string; bank_id: string; memories: MemoryItem[] }>(
      `/memory/${encodeURIComponent(customerId)}`
    ),
  retainMemory: (customerId: string, content: string, tags: string[]) =>
    request<{ mode: string; bank_id: string; retained: boolean }>("/memory/retain", {
      method: "POST",
      body: JSON.stringify({ customer_id: customerId, content, tags }),
    }),
  recallMemory: (customerId: string, query: string, budget = "mid") =>
    request<{ mode: string; bank_id: string; memories: MemoryItem[]; duration_ms: number }>(
      "/memory/recall",
      {
        method: "POST",
        body: JSON.stringify({ customer_id: customerId, query, budget }),
      }
    ),
  reflectMemory: (customerId: string, query: string, budget = "low") =>
    request<{ mode: string; bank_id: string; reflection: string; duration_ms: number }>(
      "/memory/reflect",
      {
        method: "POST",
        body: JSON.stringify({ customer_id: customerId, query, budget }),
      }
    ),
  search: (query: string, numResults = 5) =>
    request<{
      provider: string;
      mode: string;
      query: string;
      answer_box?: string | null;
      results: Array<{ title: string; url: string; snippet: string; source: string }>;
      duration_ms: number;
    }>("/search", {
      method: "POST",
      body: JSON.stringify({ query, num_results: numResults }),
    }),
};
