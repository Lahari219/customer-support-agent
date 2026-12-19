"""SQLAlchemy database models and session setup."""

from datetime import datetime
from sqlalchemy import Column, DateTime, Float, Integer, String, Text, Boolean, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import get_settings

settings = get_settings()

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()


class CustomerORM(Base):
    __tablename__ = "customers"

    id = Column(String(64), primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, nullable=False)
    tier = Column(String(32), default="standard")  # standard | plus | enterprise
    preferred_language = Column(String(16), default="en")
    created_at = Column(DateTime, default=datetime.utcnow)


class OrderORM(Base):
    __tablename__ = "orders"

    id = Column(String(64), primary_key=True, index=True)
    customer_id = Column(String(64), index=True, nullable=False)
    product_name = Column(String(200), nullable=False)
    amount_usd = Column(Float, nullable=False)
    status = Column(String(40), nullable=False)  # processing | shipped | delayed | delivered | refunded
    carrier = Column(String(80), default="FedEx")
    tracking_number = Column(String(80), default="")
    eta = Column(String(64), default="")
    issue_note = Column(Text, default="")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class TicketORM(Base):
    __tablename__ = "tickets"

    id = Column(String(64), primary_key=True, index=True)
    customer_id = Column(String(64), index=True, nullable=False)
    order_id = Column(String(64), nullable=True)
    subject = Column(String(200), nullable=False)
    summary = Column(Text, nullable=False)
    category = Column(String(64), default="general")
    emotion = Column(String(32), default="neutral")
    priority = Column(String(24), default="medium")  # low | medium | high | urgent
    status = Column(String(32), default="open")  # open | resolved | escalated
    resolution_note = Column(Text, default="")
    handled_autonomously = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PlaybookORM(Base):
    """Smart Resolution Playbooks (adapted from Cartify's Smart Bundles)."""

    __tablename__ = "playbooks"

    id = Column(String(64), primary_key=True, index=True)
    title = Column(String(120), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(64), default="general")
    prompt_template = Column(Text, nullable=False)
    icon = Column(String(32), default="sparkles")
    uses_count = Column(Integer, default=0)


class InteractionLogORM(Base):
    __tablename__ = "interaction_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), index=True, nullable=False)
    customer_id = Column(String(64), index=True, nullable=False)
    user_message = Column(Text, nullable=False)
    agent_reply = Column(Text, nullable=False)
    intent = Column(String(64), default="general_inquiry")
    emotion = Column(String(32), default="neutral")
    frustration_score = Column(Float, default=0.1)
    escalated = Column(Boolean, default=False)
    tools_used = Column(Text, default="")
    latency_ms = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db_and_seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(CustomerORM).count() == 0:
            db.add_all(
                [
                    CustomerORM(
                        id="cust-101",
                        name="Aarav Sharma",
                        email="aarav.sharma@example.com",
                        tier="enterprise",
                    ),
                    CustomerORM(
                        id="cust-102",
                        name="Maya Patel",
                        email="maya.patel@example.com",
                        tier="plus",
                    ),
                    CustomerORM(
                        id="cust-103",
                        name="Liam Chen",
                        email="liam.chen@example.com",
                        tier="standard",
                    ),
                ]
            )

        if db.query(OrderORM).count() == 0:
            db.add_all(
                [
                    OrderORM(
                        id="ORD-9042",
                        customer_id="cust-101",
                        product_name="Apex Pro Wireless Headphones",
                        amount_usd=84.99,
                        status="delayed",
                        carrier="FedEx",
                        tracking_number="FX774920118US",
                        eta="2026-12-21 (2 days late due to hub weather)",
                        issue_note="Delayed at Memphis sorting facility.",
                    ),
                    OrderORM(
                        id="ORD-9088",
                        customer_id="cust-101",
                        product_name="USB-C Studio Hub 12-in-1",
                        amount_usd=149.00,
                        status="delivered",
                        carrier="UPS",
                        tracking_number="1Z999AA10123456784",
                        eta="Delivered 2026-12-15",
                        issue_note="Eligible for 30-day warranty inspection.",
                    ),
                    OrderORM(
                        id="ORD-9115",
                        customer_id="cust-102",
                        product_name="Ceramic Espresso Grinder",
                        amount_usd=64.50,
                        status="delivered",
                        carrier="DHL",
                        tracking_number="DHL8842019",
                        eta="Delivered 2026-12-17",
                        issue_note="Customer previously reported loose lid.",
                    ),
                    OrderORM(
                        id="ORD-9201",
                        customer_id="cust-103",
                        product_name="Ergonomic Mechanical Keyboard",
                        amount_usd=129.00,
                        status="processing",
                        carrier="UPS",
                        tracking_number="Pending label",
                        eta="2026-12-23",
                        issue_note="",
                    ),
                ]
            )

        if db.query(TicketORM).count() == 0:
            db.add_all(
                [
                    TicketORM(
                        id="TKT-3001",
                        customer_id="cust-101",
                        order_id="ORD-9042",
                        subject="Delayed shipment FX774920118US",
                        summary="Order ORD-9042 stuck at Memphis hub for 48h.",
                        category="shipping",
                        emotion="frustrated",
                        priority="high",
                        status="open",
                        handled_autonomously=True,
                    ),
                    TicketORM(
                        id="TKT-3002",
                        customer_id="cust-102",
                        order_id="ORD-9115",
                        subject="Replacement lid request",
                        summary="Delivered grinder had a cracked hopper lid.",
                        category="refund_return",
                        emotion="concerned",
                        priority="medium",
                        status="resolved",
                        resolution_note="Auto-approved replacement and emailed prepaid label.",
                        handled_autonomously=True,
                    ),
                ]
            )

        if db.query(PlaybookORM).count() == 0:
            db.add_all(
                [
                    PlaybookORM(
                        id="pb-track-delay",
                        title="Track Delayed Order",
                        description="Locate order status, check live carrier alerts via SerpAPI, and recall customer SLA prefs.",
                        category="shipping",
                        prompt_template="My order ORD-9042 is delayed. Please check live tracking updates, recall my delivery preferences, and let me know my options.",
                        icon="truck",
                        uses_count=142,
                    ),
                    PlaybookORM(
                        id="pb-damaged-refund",
                        title="Damaged Item Refund",
                        description="Verify refund eligibility against auto-approval guardrails ($100 limit) and issue ticket/refund.",
                        category="refund_return",
                        prompt_template="Order ORD-9042 arrived damaged. I need a refund under $100 or an instant replacement.",
                        icon="rotate-ccw",
                        uses_count=98,
                    ),
                    PlaybookORM(
                        id="pb-warranty-search",
                        title="Warranty & Live Troubleshooting",
                        description="Run a live SerpAPI search for firmware/manual steps before opening a hardware RMA.",
                        category="technical",
                        prompt_template="My Apex Pro Wireless Headphones won't pair via Bluetooth after the latest update. Search for troubleshooting steps and check my warranty.",
                        icon="wrench",
                        uses_count=76,
                    ),
                    PlaybookORM(
                        id="pb-escalate-human",
                        title="Urgent Billing Escalation",
                        description="Handle high-emotion billing disputes over $100 with automatic supervisor escalation.",
                        category="billing",
                        prompt_template="I was charged twice for order ORD-9088 ($149) and I am really frustrated! I need a human supervisor immediately.",
                        icon="shield-alert",
                        uses_count=51,
                    ),
                ]
            )

        db.commit()
    finally:
        db.close()
