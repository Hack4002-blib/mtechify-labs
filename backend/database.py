# MTechify/backend/database.py
# ============================================
# MTechify Labs — Database Models & Connection
# SQLAlchemy 2.0 ORM — Compatible with live Supabase PostgreSQL & local SQLite
# ============================================

from __future__ import annotations

import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from sqlalchemy import (
    create_engine,
    Column,
    String,
    Integer,
    Float,
    DateTime,
    Text,
    Index,
    text,
)
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# Load .env FIRST (override=False so explicit env vars like test SQLite URL win)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"), override=False)

DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)


def _resolve_database_url() -> str:
    """Resolve DATABASE_URL safely from environment — never hardcode credentials."""
    if os.getenv("MTECHIFY_USE_SQLITE", "").lower() in ("1", "true", "yes"):
        sqlite_path = os.getenv("SQLITE_DB_PATH") or os.path.join(DATA_DIR, "mtechify.db")
        return f"sqlite:///{sqlite_path}"

    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        sqlite_path = os.path.join(DATA_DIR, "mtechify.db")
        print(f"⚠️  No DATABASE_URL set — using local SQLite: {sqlite_path}")
        return f"sqlite:///{sqlite_path}"

    # Handle legacy postgres:// prefix for SQLAlchemy 2.x
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return url


DATABASE_URL = _resolve_database_url()

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        echo=False,
    )
else:
    engine = create_engine(
        DATABASE_URL,
        pool_size=5,
        max_overflow=10,
        pool_timeout=30,
        pool_recycle=1800,
        pool_pre_ping=True,
        echo=False,
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


def utc_now() -> datetime:
    """Return timezone-naive UTC datetime (matches existing Supabase schema)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ============================================
# CORE TABLES (Matched 1:1 with live Supabase schema)
# ============================================
class ContactSubmission(Base):
    __tablename__ = "contacts"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(120), nullable=False)
    phone = Column(String(30), nullable=False)
    service = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    __table_args__ = (Index("ix_contacts_created", "created_at"),)


class ChatLog(Base):
    __tablename__ = "chat_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(100), nullable=False)
    user_message = Column(Text, nullable=False)
    bot_response = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=utc_now, nullable=False)

    __table_args__ = (
        Index("ix_chatlogs_timestamp", "timestamp"),
        Index("ix_chatlogs_user", "user_id"),
    )


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    whatsapp = Column(String(30), nullable=False)
    inquiry_type = Column(String(100), nullable=False)
    details = Column(Text, nullable=False)
    status = Column(String(30), default="new", nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    __table_args__ = (
        Index("ix_leads_status", "status"),
        Index("ix_leads_created", "created_at"),
    )


class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    client_name = Column(String(120), nullable=False)
    rating = Column(Integer, nullable=False)
    review_text = Column(Text, nullable=False)
    whatsapp = Column(String(30), nullable=True)
    is_approved = Column(String(20), default="pending", nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    __table_args__ = (
        Index("ix_reviews_approved", "is_approved"),
        Index("ix_reviews_created", "created_at"),
    )


class Candidate(Base):
    __tablename__ = "candidates"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    whatsapp = Column(String(30), nullable=False)
    email = Column(String(120), nullable=True)
    expertise = Column(String(100), nullable=False)
    experience = Column(String(60), nullable=False)
    portfolio_link = Column(String(500), nullable=True)
    message = Column(Text, nullable=True)
    status = Column(String(30), default="new", nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    __table_args__ = (
        Index("ix_candidates_status", "status"),
        Index("ix_candidates_created", "created_at"),
    )


class Visitor(Base):
    __tablename__ = "visitors"

    id = Column(Integer, primary_key=True)
    ip_address = Column(String(64), nullable=True)
    user_agent = Column(Text, nullable=True)
    page_visited = Column(String(200), nullable=True)
    referrer = Column(String(500), nullable=True)
    country = Column(String(100), nullable=True)
    city = Column(String(100), nullable=True)
    device = Column(String(50), nullable=True)
    browser = Column(String(50), nullable=True)
    os = Column(String(50), nullable=True)
    visited_at = Column(DateTime, default=utc_now, nullable=False)

    __table_args__ = (
        Index("ix_visitors_time", "visited_at"),
        Index("ix_visitors_device", "device"),
    )


class ServiceConfig(Base):
    __tablename__ = "service_configs"

    id = Column(Integer, primary_key=True, index=True)
    service_key = Column(String(50), unique=True, nullable=False)
    service_name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    icon = Column(String(30), nullable=True)
    is_active = Column(String(20), default="coming_soon", nullable=False)  # "active" | "coming_soon"
    is_permanent = Column(Integer, default=0, nullable=False)              # 1 = cannot delete
    display_order = Column(Integer, default=0, nullable=False)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        Index("ix_services_order", "display_order"),
        Index("ix_services_active", "is_active"),
    )


class PricingPackage(Base):
    __tablename__ = "pricing_packages"

    id = Column(Integer, primary_key=True, index=True)
    service_key = Column(String(50), nullable=False)
    package_name = Column(String(100), nullable=False)
    price = Column(Integer, nullable=False)
    currency = Column(String(15), default="PKR", nullable=False)
    description = Column(Text, nullable=True)
    features = Column(Text, nullable=True)   # JSON list of strings
    is_popular = Column(Integer, default=0, nullable=False)
    is_active = Column(Integer, default=1, nullable=False)
    display_order = Column(Integer, default=0, nullable=False)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        Index("ix_pricing_service", "service_key"),
        Index("ix_pricing_order", "service_key", "display_order"),
        Index("ix_pricing_active", "is_active"),
    )


# ============================================
# NEW SAFE TABLES (Non-breaking additions)
# ============================================
class UnknownQuery(Base):
    """Logs unmatched/low-confidence chatbot messages for review in Admin Panel."""
    __tablename__ = "unknown_queries"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    detected_intent = Column(String(60), default="unknown")
    confidence = Column(Float, default=0.0)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    __table_args__ = (Index("ix_unknown_queries_created", "created_at"),)


class AdminAuditLog(Base):
    """Audit trail of admin logins, failures, and destructive/config actions."""
    __tablename__ = "admin_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    action = Column(String(80), nullable=False)
    target = Column(String(200), default="")
    ip_address = Column(String(64), default="unknown")
    status = Column(String(20), default="success")
    created_at = Column(DateTime, default=utc_now, nullable=False)

    __table_args__ = (Index("ix_audit_created", "created_at"),)


def init_db() -> None:
    """Create any missing tables and safely widen legacy Postgres column limits."""
    Base.metadata.create_all(bind=engine)
    if not DATABASE_URL.startswith("sqlite"):
        try:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE services_config ALTER COLUMN icon TYPE VARCHAR(64)"))
        except Exception as exc:
            print(f"  ℹ️  Column migration note: {exc}")


def get_db():
    """Yield a SQLAlchemy session and always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


init_db()
