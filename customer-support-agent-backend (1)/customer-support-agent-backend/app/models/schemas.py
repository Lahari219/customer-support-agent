"""Pydantic request/response schemas for the Customer Support Agent API."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str
    content: str


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    customer_id: str = "cust-101"
    session_id: str = "sess-default"
    history: List[ChatMessage] = Field(default_factory=list)
    use_web_search: bool = True
    use_hindsight: bool = True
    include_audio: bool = False
    voice_id: Optional[str] = None


class EmotionAnalysis(BaseModel):
    label: str  # neutral | happy | confused | concerned | frustrated | urgent
    sentiment_score: float = Field(..., ge=-1.0, le=1.0)
    frustration_score: float = Field(..., ge=0.0, le=1.0)
    tone_directive: str


class ToolTraceItem(BaseModel):
    node: str
    tool: str
    status: str  # ok | skipped | fallback | error
    summary: str
    duration_ms: float = 0.0
    data: Optional[Dict[str, Any]] = None


class AgentChatResponse(BaseModel):
    reply: str
    session_id: str
    customer_id: str
    intent: str
    confidence: float
    emotion: EmotionAnalysis
    escalated: bool
    escalation_reason: Optional[str] = None
    ticket_id: Optional[str] = None
    suggested_actions: List[str] = Field(default_factory=list)
    citations: List[Dict[str, str]] = Field(default_factory=list)
    memory_hits: List[str] = Field(default_factory=list)
    memory_retained: bool = False
    trace: List[ToolTraceItem] = Field(default_factory=list)
    audio_base64: Optional[str] = None
    audio_mime_type: Optional[str] = None
    latency_ms: float


class TicketCreate(BaseModel):
    customer_id: str = "cust-101"
    order_id: Optional[str] = None
    subject: str
    summary: str
    category: str = "general"
    priority: str = "medium"


class TicketUpdate(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    resolution_note: Optional[str] = None


class MemoryRetainRequest(BaseModel):
    customer_id: str = "cust-101"
    content: str = Field(..., min_length=3)
    context: Optional[str] = "customer_support_interaction"
    tags: List[str] = Field(default_factory=list)


class MemoryQueryRequest(BaseModel):
    customer_id: str = "cust-101"
    query: str = Field(..., min_length=2)
    budget: str = "mid"


class SerpSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=300)
    num_results: int = Field(default=5, ge=1, le=10)


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2500)
    voice_id: Optional[str] = None


class PlaybookCreate(BaseModel):
    title: str
    description: str
    category: str = "general"
    prompt_template: str
    icon: str = "sparkles"
