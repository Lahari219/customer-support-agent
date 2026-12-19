"""Autonomous Customer Support Agent built with LangGraph.

Pipeline (adapted from Cartify's Voice + Emotion + Intent pipeline):
  1. recall_memory         -> Vectorize Hindsight `arecall` (+ optional `areflect`)
  2. analyze_emotion       -> Emotion, sentiment & frustration scoring + intent routing
  3. execute_tools         -> Order DB lookup, SerpAPI live search, refund policy check
  4. decide_escalation     -> Guardrail check (frustration threshold, high-value disputes)
  5. synthesize_response   -> Groq LLM response (or deterministic fallback)
  6. retain_memory         -> Persist distilled facts & outcome back to Hindsight
"""

import json
import time
from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.agent.tools import (
    create_or_escalate_ticket,
    evaluate_refund_policy,
    lookup_customer_profile,
    lookup_orders,
)
from app.config import get_settings
from app.db.database import InteractionLogORM
from app.models.schemas import (
    AgentChatRequest,
    AgentChatResponse,
    EmotionAnalysis,
    ToolTraceItem,
)
from app.services.elevenlabs_service import elevenlabs_service
from app.services.hindsight_service import hindsight_service
from app.services.serp_service import serp_service

try:
    from langchain_groq import ChatGroq
    from langchain_core.messages import HumanMessage, SystemMessage
except ImportError:  # pragma: no cover
    ChatGroq = None
    HumanMessage = None
    SystemMessage = None


class SupportAgentState(TypedDict, total=False):
    request: AgentChatRequest
    db: Session
    customer: Optional[Dict[str, Any]]
    memory_hits: List[str]
    memory_reflection: str
    intent: str
    confidence: float
    emotion: Dict[str, Any]
    orders: List[Dict[str, Any]]
    policy_check: Dict[str, Any]
    web_results: List[Dict[str, str]]
    citations: List[Dict[str, str]]
    escalated: bool
    escalation_reason: Optional[str]
    ticket_id: Optional[str]
    reply: str
    suggested_actions: List[str]
    memory_retained: bool
    trace: List[Dict[str, Any]]


def _classify_intent_and_emotion(text: str) -> tuple[str, float, Dict[str, Any]]:
    lower = text.lower()

    # Intent classification
    if any(w in lower for w in ("charged twice", "double charge", "invoice", "billing", "payment", "overcharged")):
        intent, conf = "billing_dispute", 0.91
    elif any(w in lower for w in ("refund", "damaged", "broken", "return", "replace", "crack")):
        intent, conf = "refund_return", 0.90
    elif any(w in lower for w in ("delay", "late", "where is my order", "tracking", "shipment", "stuck", "fedex", "ups", "dhl")):
        intent, conf = "shipping_delay", 0.92
    elif any(w in lower for w in ("bluetooth", "pair", "firmware", "reset", "error", "won't work", "warranty", "troubleshoot")):
        intent, conf = "technical_support", 0.89
    elif any(w in lower for w in ("supervisor", "manager", "human", "escalate", "agent please")):
        intent, conf = "human_escalation", 0.95
    else:
        intent, conf = "general_inquiry", 0.78

    # Emotion & frustration scoring (Cartify-inspired Emotion AI)
    frustrated_hits = sum(
        1 for w in ("frustrated", "angry", "unacceptable", "terrible", "furious", "worst", "charged twice", "immediately", "asap", "stuck")
        if w in lower
    )
    urgent_hits = sum(1 for w in ("urgent", "immediately", "emergency", "now", "today", "deadline") if w in lower)
    happy_hits = sum(1 for w in ("thanks", "thank you", "great", "awesome", "love", "appreciate") if w in lower)
    confused_hits = sum(1 for w in ("how do", "confused", "why is", "help me understand", "not sure") if w in lower)
    exclamations = text.count("!")

    frustration = min(0.98, 0.12 + frustrated_hits * 0.24 + min(exclamations, 3) * 0.08 + urgent_hits * 0.12)
    if happy_hits > 0 and frustrated_hits == 0:
        label, sentiment = "happy", 0.78
        frustration = 0.05
        directive = "Match their warmth, keep it crisp, and offer proactive next steps."
    elif frustration >= 0.72:
        label, sentiment = ("urgent" if urgent_hits > 0 else "frustrated"), -0.78
        directive = "Acknowledge frustration empathetically first, take immediate ownership, avoid robotic disclaimers."
    elif confused_hits > 0:
        label, sentiment = "confused", -0.15
        directive = "Use clear step-by-step instructions with numbered bullets."
    elif frustrated_hits > 0:
        label, sentiment = "concerned", -0.40
        directive = "Be reassuring, cite concrete facts and ETAs, and state exact resolution steps."
    else:
        label, sentiment = "neutral", 0.15
        directive = "Stay concise, helpful, and action-oriented."

    emotion = {
        "label": label,
        "sentiment_score": round(sentiment, 2),
        "frustration_score": round(frustration, 2),
        "tone_directive": directive,
    }
    return intent, conf, emotion


class CustomerSupportAgent:
    """Compiled LangGraph state-machine orchestrating memory, search, policy, and voice."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.graph = self._build_graph()

    def _build_graph(self):
        builder = StateGraph(SupportAgentState)
        builder.add_node("recall_memory", self._node_recall_memory)
        builder.add_node("analyze_emotion", self._node_analyze_emotion)
        builder.add_node("execute_tools", self._node_execute_tools)
        builder.add_node("decide_escalation", self._node_decide_escalation)
        builder.add_node("synthesize_response", self._node_synthesize_response)
        builder.add_node("retain_memory", self._node_retain_memory)

        builder.set_entry_point("recall_memory")
        builder.add_edge("recall_memory", "analyze_emotion")
        builder.add_edge("analyze_emotion", "execute_tools")
        builder.add_edge("execute_tools", "decide_escalation")
        builder.add_edge("decide_escalation", "synthesize_response")
        builder.add_edge("synthesize_response", "retain_memory")
        builder.add_edge("retain_memory", END)
        return builder.compile()

    async def _node_recall_memory(self, state: SupportAgentState) -> SupportAgentState:
        req = state["request"]
        db = state["db"]
        trace = list(state.get("trace", []))

        customer = lookup_customer_profile(db, req.customer_id)
        if not req.use_hindsight:
            trace.append(
                {
                    "node": "recall_memory",
                    "tool": "hindsight.arecall",
                    "status": "skipped",
                    "summary": "Hindsight memory disabled for this request.",
                    "duration_ms": 0.0,
                }
            )
            return {"customer": customer, "memory_hits": [], "memory_reflection": "", "trace": trace}

        recall_res = await hindsight_service.recall(req.customer_id, req.message, budget="mid")
        hits = [m.get("content", "") for m in recall_res.get("memories", []) if m.get("content")]
        reflection = ""
        if hits:
            reflect_res = await hindsight_service.reflect(req.customer_id, req.message, budget="low")
            reflection = reflect_res.get("reflection", "")

        trace.append(
            {
                "node": "recall_memory",
                "tool": f"hindsight ({recall_res.get('mode', 'local')})",
                "status": "ok" if recall_res.get("mode") == "live" else "fallback",
                "summary": f"Recalled {len(hits)} memories from bank '{recall_res.get('bank_id')}'.",
                "duration_ms": recall_res.get("duration_ms", 0.0),
                "data": {"bank_id": recall_res.get("bank_id"), "hits_count": len(hits)},
            }
        )
        return {
            "customer": customer,
            "memory_hits": hits,
            "memory_reflection": reflection,
            "trace": trace,
        }

    async def _node_analyze_emotion(self, state: SupportAgentState) -> SupportAgentState:
        started = time.perf_counter()
        req = state["request"]
        trace = list(state.get("trace", []))
        intent, conf, emotion = _classify_intent_and_emotion(req.message)

        trace.append(
            {
                "node": "analyze_emotion",
                "tool": "emotion_intent_classifier",
                "status": "ok",
                "summary": f"Intent: {intent} ({int(conf * 100)}%) | Emotion: {emotion['label']} (frustration {emotion['frustration_score']})",
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                "data": {"intent": intent, "emotion": emotion},
            }
        )
        return {"intent": intent, "confidence": conf, "emotion": emotion, "trace": trace}

    async def _node_execute_tools(self, state: SupportAgentState) -> SupportAgentState:
        req = state["request"]
        db = state["db"]
        intent = state["intent"]
        trace = list(state.get("trace", []))

        # 1. Order DB Lookup
        t0 = time.perf_counter()
        orders = lookup_orders(db, req.customer_id, req.message)
        trace.append(
            {
                "node": "execute_tools",
                "tool": "orders_db_lookup",
                "status": "ok",
                "summary": f"Matched {len(orders)} order record(s) for customer {req.customer_id}.",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
                "data": {"order_ids": [o["id"] for o in orders]},
            }
        )

        # 2. Refund / Billing Guardrail Evaluation
        t1 = time.perf_counter()
        policy_check = evaluate_refund_policy(orders, req.message)
        if policy_check.get("applicable"):
            trace.append(
                {
                    "node": "execute_tools",
                    "tool": "policy_guardrail_engine",
                    "status": "ok",
                    "summary": policy_check.get("reason", ""),
                    "duration_ms": round((time.perf_counter() - t1) * 1000, 1),
                    "data": policy_check,
                }
            )

        # 3. SerpAPI Live Search
        web_results: List[Dict[str, str]] = []
        citations: List[Dict[str, str]] = []
        should_search = req.use_web_search and intent in (
            "shipping_delay",
            "technical_support",
            "general_inquiry",
            "refund_return",
        )
        if should_search:
            search_query = self._build_search_query(req.message, intent, orders)
            search_res = await serp_service.search(search_query, num_results=3)
            web_results = search_res.get("results", [])
            citations = [
                {"title": r["title"], "url": r["url"], "source": r["source"]}
                for r in web_results
                if r.get("url")
            ]
            trace.append(
                {
                    "node": "execute_tools",
                    "tool": f"serpapi ({search_res.get('mode', 'demo')})",
                    "status": "ok" if search_res.get("mode") == "live" else "fallback",
                    "summary": f"Searched '{search_query}' -> {len(web_results)} results.",
                    "duration_ms": search_res.get("duration_ms", 0.0),
                    "data": {"query": search_query, "results": len(web_results)},
                }
            )
        else:
            trace.append(
                {
                    "node": "execute_tools",
                    "tool": "serpapi",
                    "status": "skipped",
                    "summary": "Live web search skipped for this request/intent.",
                    "duration_ms": 0.0,
                }
            )

        return {
            "orders": orders,
            "policy_check": policy_check,
            "web_results": web_results,
            "citations": citations,
            "trace": trace,
        }

    @staticmethod
    def _build_search_query(message: str, intent: str, orders: List[Dict[str, Any]]) -> str:
        if intent == "shipping_delay" and orders:
            carrier = orders[0].get("carrier", "FedEx")
            return f"{carrier} service alert shipping delay Memphis hub"
        if intent == "technical_support" and orders:
            product = orders[0].get("product_name", "")
            return f"{product} {message[:80]} troubleshooting guide"
        return message[:100]

    async def _node_decide_escalation(self, state: SupportAgentState) -> SupportAgentState:
        started = time.perf_counter()
        req = state["request"]
        db = state["db"]
        emotion = state["emotion"]
        intent = state["intent"]
        orders = state.get("orders", [])
        policy = state.get("policy_check", {})
        trace = list(state.get("trace", []))

        escalated = False
        reason: Optional[str] = None
        if intent == "human_escalation":
            escalated = True
            reason = "Customer explicitly requested a human supervisor."
        elif intent == "billing_dispute":
            escalated = True
            reason = policy.get("reason") or "Billing dispute requires supervisor verification."
        elif policy.get("applicable") and not policy.get("auto_approved"):
            escalated = True
            reason = policy.get("reason")
        elif emotion["frustration_score"] >= self.settings.escalation_frustration_threshold:
            escalated = True
            reason = (
                f"Frustration score {emotion['frustration_score']:.2f} exceeded "
                f"threshold {self.settings.escalation_frustration_threshold:.2f}."
            )

        ticket_id: Optional[str] = None
        should_create_ticket = escalated or policy.get("auto_approved") or intent == "shipping_delay"
        if should_create_ticket:
            primary_order = orders[0]["id"] if orders else None
            resolution_note = (
                f"Autonomous refund approved for {policy.get('order_id')} (${policy.get('amount_usd', 0):.2f})."
                if policy.get("auto_approved")
                else ""
            )
            ticket_id = create_or_escalate_ticket(
                db=db,
                customer_id=req.customer_id,
                order_id=primary_order,
                intent=intent,
                emotion_label=emotion["label"],
                summary=req.message,
                escalated=escalated,
                resolution_note=resolution_note,
            )

        trace.append(
            {
                "node": "decide_escalation",
                "tool": "escalation_guardrail",
                "status": "ok",
                "summary": (
                    f"Escalated to human ({reason})" if escalated else "Approved for autonomous resolution."
                )
                + (f" | Ticket: {ticket_id}" if ticket_id else ""),
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                "data": {"escalated": escalated, "ticket_id": ticket_id},
            }
        )
        return {
            "escalated": escalated,
            "escalation_reason": reason,
            "ticket_id": ticket_id,
            "trace": trace,
        }

    async def _node_synthesize_response(self, state: SupportAgentState) -> SupportAgentState:
        started = time.perf_counter()
        req = state["request"]
        trace = list(state.get("trace", []))

        reply = ""
        used_mode = "fallback"
        if self.settings.has_groq and ChatGroq is not None:
            try:
                reply = await self._generate_with_groq(state)
                used_mode = "live"
            except Exception as exc:
                reply = self._generate_deterministic_reply(state)
                trace.append(
                    {
                        "node": "synthesize_response",
                        "tool": "groq_llm",
                        "status": "error",
                        "summary": f"Groq call failed ({exc}); used structured fallback.",
                        "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                    }
                )
        else:
            reply = self._generate_deterministic_reply(state)

        suggested = self._build_suggested_actions(state)
        trace.append(
            {
                "node": "synthesize_response",
                "tool": f"groq ({used_mode}: {self.settings.groq_model})",
                "status": "ok" if used_mode == "live" else "fallback",
                "summary": f"Drafted empathetic response ({len(reply)} chars) tailored to '{state['emotion']['label']}' tone.",
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            }
        )
        return {"reply": reply, "suggested_actions": suggested, "trace": trace}

    async def _generate_with_groq(self, state: SupportAgentState) -> str:
        req = state["request"]
        llm = ChatGroq(
            api_key=self.settings.groq_api_key,
            model=self.settings.groq_model,
            temperature=0.35,
            max_tokens=500,
        )
        context_payload = {
            "customer": state.get("customer"),
            "emotion": state.get("emotion"),
            "intent": state.get("intent"),
            "hindsight_memories": state.get("memory_hits", []),
            "hindsight_reflection": state.get("memory_reflection", ""),
            "orders": state.get("orders", []),
            "policy_check": state.get("policy_check", {}),
            "serpapi_results": state.get("web_results", []),
            "escalated": state.get("escalated", False),
            "escalation_reason": state.get("escalation_reason"),
            "ticket_id": state.get("ticket_id"),
        }
        system_prompt = (
            "You are CareFlow AI, an autonomous, empathetic customer support agent evolved from Cartify's "
            "Voice + Emotion AI architecture. Follow these rules strictly:\n"
            "1. Adapt your tone to `emotion.tone_directive`.\n"
            "2. Ground every order status, ETA, refund amount, and ticket ID ONLY in the supplied JSON context.\n"
            "3. Reference Hindsight customer memories naturally when helpful (never say 'according to JSON').\n"
            "4. Summarize relevant SerpAPI troubleshooting/carrier facts concisely when provided.\n"
            "5. If `escalated` is true, reassure the customer that their ticket is queued for a human supervisor with full context.\n"
            "6. Keep the reply crisp (under 170 words) so it sounds natural when spoken via ElevenLabs TTS."
        )
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(
                content=f"Context:\n{json.dumps(context_payload, indent=2)}\n\nCustomer message: {req.message}"
            ),
        ]
        response = await llm.ainvoke(messages)
        return str(response.content).strip()

    @staticmethod
    def _generate_deterministic_reply(state: SupportAgentState) -> str:
        customer = state.get("customer") or {"name": "there", "tier": "standard"}
        orders = state.get("orders", [])
        emotion = state["emotion"]
        intent = state["intent"]
        policy = state.get("policy_check", {})
        web_results = state.get("web_results", [])
        ticket_id = state.get("ticket_id")
        escalated = state.get("escalated", False)
        memory_hits = state.get("memory_hits", [])

        name = customer["name"].split()[0]
        parts: List[str] = []

        if emotion["label"] in ("frustrated", "urgent"):
            parts.append(f"Hi {name}, I completely understand how frustrating this is, and I'm taking ownership of it right away.")
        else:
            parts.append(f"Hi {name}, I'd be happy to help you with that right away.")

        if memory_hits:
            parts.append(f"I checked your account history so you won't need to repeat yourself ({memory_hits[0][:95]}...).")

        if intent == "shipping_delay" and orders:
            o = orders[0]
            parts.append(
                f"Your order **{o['id']}** ({o['product_name']}) via **{o['carrier']}** "
                f"(tracking `{o['tracking_number']}`) is currently **{o['status']}** — updated ETA: **{o['eta']}**."
            )
        elif policy.get("auto_approved"):
            parts.append(
                f"Good news: your request qualifies for **instant autonomous approval**. "
                f"I have processed a refund/replacement ticket for **{policy['order_id']}** (${policy['amount_usd']:.2f}) under our $100 fast-track policy."
            )
        elif intent == "technical_support" and web_results:
            top = web_results[0]
            parts.append(f"From our live knowledge lookup (**{top['title']}**): {top['snippet']}")

        if web_results and intent == "shipping_delay":
            parts.append(f"Live carrier note: {web_results[0]['snippet']}")

        if escalated:
            parts.append(
                f"Because {state.get('escalation_reason', 'this needs supervisor review')}, "
                f"I've escalated this directly to a **Senior Support Specialist** with your full transcript and memory context."
            )

        if ticket_id:
            parts.append(f"Reference ticket: **`{ticket_id}`**.")

        return " ".join(parts)

    @staticmethod
    def _build_suggested_actions(state: SupportAgentState) -> List[str]:
        intent = state["intent"]
        if state.get("escalated"):
            return ["Request supervisor callback", "Attach receipt/screenshot", "View escalated ticket"]
        if intent == "shipping_delay":
            return ["Request $15 delay credit", "Switch delivery to pickup point", "Enable SMS ETA alerts"]
        if intent == "refund_return":
            return ["Email prepaid return label", "Track refund payout", "Order replacement item"]
        if intent == "technical_support":
            return ["Run step-by-step reset", "Check 30-day warranty", "Book live technician call"]
        return ["Check recent orders", "Review support history", "Talk to human agent"]

    async def _node_retain_memory(self, state: SupportAgentState) -> SupportAgentState:
        req = state["request"]
        trace = list(state.get("trace", []))

        if not req.use_hindsight:
            trace.append(
                {
                    "node": "retain_memory",
                    "tool": "hindsight.aretain",
                    "status": "skipped",
                    "summary": "Hindsight retain skipped (disabled).",
                    "duration_ms": 0.0,
                }
            )
            return {"memory_retained": False, "trace": trace}

        fact = (
            f"Customer asked ({state['intent']}, emotion={state['emotion']['label']}): "
            f"\"{req.message[:180]}\". Outcome: escalated={state['escalated']}, "
            f"ticket={state.get('ticket_id') or 'none'}."
        )
        res = await hindsight_service.retain(
            customer_id=req.customer_id,
            content=fact,
            context="support_turn",
            tags=[state["intent"], state["emotion"]["label"]],
        )
        trace.append(
            {
                "node": "retain_memory",
                "tool": f"hindsight.aretain ({res.get('mode', 'local')})",
                "status": "ok" if res.get("mode") == "live" else "fallback",
                "summary": f"Persisted support summary into bank '{res.get('bank_id')}'.",
                "duration_ms": res.get("duration_ms", 0.0),
            }
        )
        return {"memory_retained": bool(res.get("retained")), "trace": trace}

    async def run(self, request: AgentChatRequest, db: Session) -> AgentChatResponse:
        started = time.perf_counter()
        final_state = await self.graph.ainvoke(
            {"request": request, "db": db, "trace": []}
        )

        audio_b64: Optional[str] = None
        audio_mime: Optional[str] = None
        trace = list(final_state.get("trace", []))

        if request.include_audio:
            t_tts = time.perf_counter()
            plain_text = final_state["reply"].replace("**", "").replace("`", "")
            tts_res = await elevenlabs_service.text_to_speech(plain_text, request.voice_id)
            audio_b64 = tts_res.get("audio_base64")
            audio_mime = tts_res.get("mime_type")
            trace.append(
                {
                    "node": "voice_output",
                    "tool": f"elevenlabs_tts ({tts_res.get('mode', 'demo')})",
                    "status": "ok" if tts_res.get("mode") == "live" else "fallback",
                    "summary": (
                        "Generated spoken MP3 reply via ElevenLabs."
                        if audio_b64
                        else tts_res.get("message", "Audio skipped.")
                    ),
                    "duration_ms": round((time.perf_counter() - t_tts) * 1000, 1),
                }
            )

        latency_ms = round((time.perf_counter() - started) * 1000, 1)

        # Log interaction for analytics
        log_row = InteractionLogORM(
            session_id=request.session_id,
            customer_id=request.customer_id,
            user_message=request.message,
            agent_reply=final_state["reply"],
            intent=final_state["intent"],
            emotion=final_state["emotion"]["label"],
            frustration_score=final_state["emotion"]["frustration_score"],
            escalated=final_state.get("escalated", False),
            tools_used=",".join(t["tool"] for t in trace),
            latency_ms=latency_ms,
        )
        db.add(log_row)
        db.commit()

        return AgentChatResponse(
            reply=final_state["reply"],
            session_id=request.session_id,
            customer_id=request.customer_id,
            intent=final_state["intent"],
            confidence=final_state["confidence"],
            emotion=EmotionAnalysis(**final_state["emotion"]),
            escalated=final_state.get("escalated", False),
            escalation_reason=final_state.get("escalation_reason"),
            ticket_id=final_state.get("ticket_id"),
            suggested_actions=final_state.get("suggested_actions", []),
            citations=final_state.get("citations", []),
            memory_hits=final_state.get("memory_hits", []),
            memory_retained=final_state.get("memory_retained", False),
            trace=[ToolTraceItem(**item) for item in trace],
            audio_base64=audio_b64,
            audio_mime_type=audio_mime,
            latency_ms=latency_ms,
        )


support_agent = CustomerSupportAgent()
