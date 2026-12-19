"""Autonomous chat, tickets, orders, playbooks, voice, memory, search & analytics endpoints."""

from typing import List
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.agent.orchestrator import support_agent
from app.config import get_settings
from app.db.database import (
    CustomerORM,
    InteractionLogORM,
    OrderORM,
    PlaybookORM,
    TicketORM,
    get_db,
)
from app.models.schemas import (
    AgentChatRequest,
    AgentChatResponse,
    MemoryQueryRequest,
    MemoryRetainRequest,
    PlaybookCreate,
    SerpSearchRequest,
    TTSRequest,
    TicketCreate,
    TicketUpdate,
)
from app.services.elevenlabs_service import elevenlabs_service
from app.services.hindsight_service import hindsight_service
from app.services.serp_service import serp_service

router = APIRouter(prefix="/api", tags=["support-agent"])


# ---------------------------------------------------------------------------
# Health & Integrations Status
# ---------------------------------------------------------------------------
@router.get("/health")
def health_check():
    s = get_settings()
    return {
        "status": "ok",
        "app": s.app_name,
        "integrations": {
            "groq_llm": "live" if s.has_groq else "demo_fallback",
            "serpapi": "live" if s.has_serpapi else "demo_fallback",
            "elevenlabs": "live" if s.has_elevenlabs else "demo_fallback",
            "hindsight": "configured" if s.hindsight_enabled else "disabled",
            "hindsight_base_url": s.hindsight_base_url,
        },
        "guardrails": {
            "auto_refund_max_usd": s.auto_refund_max_usd,
            "escalation_frustration_threshold": s.escalation_frustration_threshold,
        },
    }


# ---------------------------------------------------------------------------
# Autonomous Agent Chat
# ---------------------------------------------------------------------------
@router.post("/chat", response_model=AgentChatResponse)
async def chat_with_agent(payload: AgentChatRequest, db: Session = Depends(get_db)):
    return await support_agent.run(payload, db)


# ---------------------------------------------------------------------------
# ElevenLabs Voice Pipeline (STT -> Agent -> TTS)
# ---------------------------------------------------------------------------
@router.get("/voice/voices")
def list_voices():
    return elevenlabs_service.list_voices()


@router.post("/voice/tts")
async def synthesize_speech(payload: TTSRequest):
    return await elevenlabs_service.text_to_speech(payload.text, payload.voice_id)


@router.post("/voice/stt")
async def transcribe_speech(file: UploadFile = File(...)):
    raw = await file.read()
    return await elevenlabs_service.speech_to_text(raw, filename=file.filename or "audio.webm")


@router.post("/voice/converse")
async def voice_converse(
    file: UploadFile = File(...),
    customer_id: str = Form("cust-101"),
    session_id: str = Form("sess-voice"),
    voice_id: str = Form(""),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    stt = await elevenlabs_service.speech_to_text(raw, filename=file.filename or "audio.webm")
    transcript = stt.get("text", "").strip()
    if not transcript:
        return {
            "transcript": "",
            "stt_mode": stt.get("mode", "demo"),
            "error": stt.get("error") or stt.get("message") or "Empty transcript.",
        }

    req = AgentChatRequest(
        message=transcript,
        customer_id=customer_id,
        session_id=session_id,
        use_web_search=True,
        use_hindsight=True,
        include_audio=True,
        voice_id=voice_id or None,
    )
    reply = await support_agent.run(req, db)
    return {"transcript": transcript, "stt_mode": stt.get("mode"), "agent": reply.model_dump()}


# ---------------------------------------------------------------------------
# Hindsight Memory Studio
# ---------------------------------------------------------------------------
@router.get("/memory/{customer_id}")
def get_customer_memories(customer_id: str):
    return {
        "customer_id": customer_id,
        "bank_id": f"support-customer-{customer_id}",
        "memories": hindsight_service.list_local_memories(customer_id),
    }


@router.post("/memory/retain")
async def retain_memory(payload: MemoryRetainRequest):
    return await hindsight_service.retain(
        customer_id=payload.customer_id,
        content=payload.content,
        context=payload.context or "manual_note",
        tags=payload.tags or ["manual"],
    )


@router.post("/memory/recall")
async def recall_memory(payload: MemoryQueryRequest):
    return await hindsight_service.recall(
        customer_id=payload.customer_id,
        query=payload.query,
        budget=payload.budget,
    )


@router.post("/memory/reflect")
async def reflect_memory(payload: MemoryQueryRequest):
    return await hindsight_service.reflect(
        customer_id=payload.customer_id,
        query=payload.query,
        budget=payload.budget,
    )


# ---------------------------------------------------------------------------
# SerpAPI Live Search Explorer
# ---------------------------------------------------------------------------
@router.post("/search")
async def run_serp_search(payload: SerpSearchRequest):
    return await serp_service.search(payload.query, num_results=payload.num_results)


# ---------------------------------------------------------------------------
# Customers, Orders, Tickets & Smart Playbooks
# ---------------------------------------------------------------------------
@router.get("/customers")
def list_customers(db: Session = Depends(get_db)):
    rows = db.query(CustomerORM).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "email": r.email,
            "tier": r.tier,
            "preferred_language": r.preferred_language,
        }
        for r in rows
    ]


@router.get("/orders")
def list_orders(customer_id: str | None = None, db: Session = Depends(get_db)):
    query = db.query(OrderORM)
    if customer_id:
        query = query.filter(OrderORM.customer_id == customer_id)
    rows = query.order_by(OrderORM.updated_at.desc()).all()
    return [
        {
            "id": r.id,
            "customer_id": r.customer_id,
            "product_name": r.product_name,
            "amount_usd": r.amount_usd,
            "status": r.status,
            "carrier": r.carrier,
            "tracking_number": r.tracking_number,
            "eta": r.eta,
            "issue_note": r.issue_note,
        }
        for r in rows
    ]


@router.get("/tickets")
def list_tickets(status: str | None = None, db: Session = Depends(get_db)):
    query = db.query(TicketORM)
    if status and status != "all":
        query = query.filter(TicketORM.status == status)
    rows = query.order_by(TicketORM.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "customer_id": r.customer_id,
            "order_id": r.order_id,
            "subject": r.subject,
            "summary": r.summary,
            "category": r.category,
            "emotion": r.emotion,
            "priority": r.priority,
            "status": r.status,
            "resolution_note": r.resolution_note,
            "handled_autonomously": r.handled_autonomously,
            "created_at": r.created_at.isoformat() if r.created_at else "",
        }
        for r in rows
    ]


@router.post("/tickets")
def create_ticket(payload: TicketCreate, db: Session = Depends(get_db)):
    ticket = TicketORM(
        id=f"TKT-{uuid.uuid4().hex[:6].upper()}",
        customer_id=payload.customer_id,
        order_id=payload.order_id,
        subject=payload.subject,
        summary=payload.summary,
        category=payload.category,
        priority=payload.priority,
        status="open",
        handled_autonomously=False,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return {"id": ticket.id, "status": ticket.status, "subject": ticket.subject}


@router.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: str, payload: TicketUpdate, db: Session = Depends(get_db)):
    ticket = db.query(TicketORM).filter(TicketORM.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if payload.status:
        ticket.status = payload.status
    if payload.priority:
        ticket.priority = payload.priority
    if payload.resolution_note is not None:
        ticket.resolution_note = payload.resolution_note
    db.commit()
    return {"id": ticket.id, "status": ticket.status, "priority": ticket.priority}


@router.get("/playbooks")
def list_playbooks(db: Session = Depends(get_db)):
    rows = db.query(PlaybookORM).order_by(PlaybookORM.uses_count.desc()).all()
    return [
        {
            "id": r.id,
            "title": r.title,
            "description": r.description,
            "category": r.category,
            "prompt_template": r.prompt_template,
            "icon": r.icon,
            "uses_count": r.uses_count,
        }
        for r in rows
    ]


@router.post("/playbooks")
def create_playbook(payload: PlaybookCreate, db: Session = Depends(get_db)):
    pb = PlaybookORM(
        id=f"pb-{uuid.uuid4().hex[:6]}",
        title=payload.title,
        description=payload.description,
        category=payload.category,
        prompt_template=payload.prompt_template,
        icon=payload.icon,
        uses_count=0,
    )
    db.add(pb)
    db.commit()
    db.refresh(pb)
    return {"id": pb.id, "title": pb.title}


# ---------------------------------------------------------------------------
# Analytics Overview
# ---------------------------------------------------------------------------
@router.get("/analytics")
def get_analytics(db: Session = Depends(get_db)):
    logs = db.query(InteractionLogORM).all()
    tickets = db.query(TicketORM).all()

    total_chats = len(logs)
    escalated_chats = sum(1 for l in logs if l.escalated)
    autonomous_rate = round(((total_chats - escalated_chats) / total_chats) * 100, 1) if total_chats else 86.4
    avg_latency = round(sum(l.latency_ms for l in logs) / total_chats, 1) if total_chats else 420.0
    avg_frustration = round(sum(l.frustration_score for l in logs) / total_chats, 2) if total_chats else 0.24

    emotions: dict[str, int] = {}
    for l in logs:
        emotions[l.emotion] = emotions.get(l.emotion, 0) + 1

    return {
        "total_interactions": total_chats,
        "autonomous_resolution_rate": autonomous_rate,
        "avg_latency_ms": avg_latency,
        "avg_frustration_score": avg_frustration,
        "open_tickets": sum(1 for t in tickets if t.status == "open"),
        "escalated_tickets": sum(1 for t in tickets if t.status == "escalated"),
        "resolved_tickets": sum(1 for t in tickets if t.status == "resolved"),
        "emotion_breakdown": emotions,
    }
