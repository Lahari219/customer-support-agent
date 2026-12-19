export interface EmotionAnalysis {
  label: "neutral" | "happy" | "confused" | "concerned" | "frustrated" | "urgent" | string;
  sentiment_score: number;
  frustration_score: number;
  tone_directive: string;
}

export interface ToolTraceItem {
  node: string;
  tool: string;
  status: "ok" | "skipped" | "fallback" | "error" | string;
  summary: string;
  duration_ms: number;
  data?: Record<string, unknown>;
}

export interface Citation {
  title: string;
  url: string;
  source: string;
}

export interface AgentChatResponse {
  reply: string;
  session_id: string;
  customer_id: string;
  intent: string;
  confidence: number;
  emotion: EmotionAnalysis;
  escalated: boolean;
  escalation_reason?: string | null;
  ticket_id?: string | null;
  suggested_actions: string[];
  citations: Citation[];
  memory_hits: string[];
  memory_retained: boolean;
  trace: ToolTraceItem[];
  audio_base64?: string | null;
  audio_mime_type?: string | null;
  latency_ms: number;
}

export interface UIMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  meta?: AgentChatResponse;
}

export interface Customer {
  id: string;
  name: string;
  email: string;
  tier: string;
  preferred_language: string;
}

export interface Order {
  id: string;
  customer_id: string;
  product_name: string;
  amount_usd: number;
  status: string;
  carrier: string;
  tracking_number: string;
  eta: string;
  issue_note: string;
}

export interface Ticket {
  id: string;
  customer_id: string;
  order_id?: string | null;
  subject: string;
  summary: string;
  category: string;
  emotion: string;
  priority: string;
  status: string;
  resolution_note: string;
  handled_autonomously: boolean;
  created_at: string;
}

export interface Playbook {
  id: string;
  title: string;
  description: string;
  category: string;
  prompt_template: string;
  icon: string;
  uses_count: number;
}

export interface MemoryItem {
  id?: string;
  content: string;
  context?: string;
  tags?: string[];
  timestamp?: string;
  score?: number;
}

export interface VoiceOption {
  id: string;
  name: string;
  style: string;
}

export interface HealthResponse {
  status: string;
  app: string;
  integrations: {
    groq_llm: string;
    serpapi: string;
    elevenlabs: string;
    hindsight: string;
    hindsight_base_url: string;
  };
  guardrails: {
    auto_refund_max_usd: number;
    escalation_frustration_threshold: number;
  };
}

export interface AnalyticsResponse {
  total_interactions: number;
  autonomous_resolution_rate: number;
  avg_latency_ms: number;
  avg_frustration_score: number;
  open_tickets: number;
  escalated_tickets: number;
  resolved_tickets: number;
  emotion_breakdown: Record<string, number>;
}
