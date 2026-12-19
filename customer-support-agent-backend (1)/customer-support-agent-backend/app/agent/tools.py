"""Domain tools used by the autonomous LangGraph Customer Support Agent."""

import re
import uuid
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.database import CustomerORM, OrderORM, TicketORM

ORDER_ID_PATTERN = re.compile(r"\b(ORD-\d{3,6})\b", re.IGNORECASE)


def extract_order_ids(text: str) -> List[str]:
    return list({m.upper() for m in ORDER_ID_PATTERN.findall(text)})


def lookup_customer_profile(db: Session, customer_id: str) -> Optional[Dict[str, Any]]:
    row = db.query(CustomerORM).filter(CustomerORM.id == customer_id).first()
    if not row:
        return None
    return {
        "id": row.id,
        "name": row.name,
        "email": row.email,
        "tier": row.tier,
        "preferred_language": row.preferred_language,
    }


def lookup_orders(db: Session, customer_id: str, message: str) -> List[Dict[str, Any]]:
    order_ids = extract_order_ids(message)
    if order_ids:
        rows = db.query(OrderORM).filter(OrderORM.id.in_(order_ids)).all()
    else:
        rows = (
            db.query(OrderORM)
            .filter(OrderORM.customer_id == customer_id)
            .order_by(OrderORM.updated_at.desc())
            .limit(4)
            .all()
        )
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


def evaluate_refund_policy(orders: List[Dict[str, Any]], message: str) -> Dict[str, Any]:
    settings = get_settings()
    lower = message.lower()
    wants_refund = any(
        w in lower for w in ("refund", "money back", "charged twice", "double charge", "damaged", "return")
    )
    if not wants_refund:
        return {"applicable": False, "auto_approved": False, "reason": "No refund/billing dispute detected."}

    if not orders:
        return {
            "applicable": True,
            "auto_approved": False,
            "reason": "Order ID not found; human verification needed.",
        }

    target = orders[0]
    double_charge = "charged twice" in lower or "double charge" in lower
    if double_charge:
        return {
            "applicable": True,
            "auto_approved": False,
            "order_id": target["id"],
            "amount_usd": target["amount_usd"],
            "reason": "Duplicate billing disputes require supervisor verification.",
        }

    if target["amount_usd"] <= settings.auto_refund_max_usd:
        return {
            "applicable": True,
            "auto_approved": True,
            "order_id": target["id"],
            "amount_usd": target["amount_usd"],
            "reason": f"Order {target['id']} (${target['amount_usd']:.2f}) is within the ${settings.auto_refund_max_usd:.0f} auto-refund limit.",
        }

    return {
        "applicable": True,
        "auto_approved": False,
        "order_id": target["id"],
        "amount_usd": target["amount_usd"],
        "reason": f"Order {target['id']} (${target['amount_usd']:.2f}) exceeds the ${settings.auto_refund_max_usd:.0f} auto-approval limit.",
    }


def create_or_escalate_ticket(
    db: Session,
    customer_id: str,
    order_id: Optional[str],
    intent: str,
    emotion_label: str,
    summary: str,
    escalated: bool,
    resolution_note: str = "",
) -> str:
    ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
    priority = "urgent" if escalated else ("high" if emotion_label in ("frustrated", "urgent") else "medium")
    status = "escalated" if escalated else ("resolved" if resolution_note else "open")

    ticket = TicketORM(
        id=ticket_id,
        customer_id=customer_id,
        order_id=order_id,
        subject=f"{intent.replace('_', ' ').title()}" + (f" — {order_id}" if order_id else ""),
        summary=summary[:600],
        category=intent,
        emotion=emotion_label,
        priority=priority,
        status=status,
        resolution_note=resolution_note,
        handled_autonomously=not escalated,
    )
    db.add(ticket)
    db.commit()
    return ticket_id
