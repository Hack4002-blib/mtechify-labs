# MTechify/backend/app.py
# ============================================
# MTechify Labs — Hardened Backend API v3.0
# FastAPI + SQLAlchemy + Bearer Auth + Smart Chatbot
# ============================================

from __future__ import annotations

import csv
import io
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from analytics import get_analytics_summary
from chatbot import generate_chat_reply
from database import (
    AdminAuditLog,
    Candidate,
    ChatLog,
    ContactSubmission,
    Lead,
    PricingPackage,
    Review,
    ServiceConfig,
    UnknownQuery,
    Visitor,
    get_db,
    utc_now,
)
from models import (
    AdminLoginRequest,
    CandidateRequest,
    ChatMessage,
    ChatResponse,
    ContactForm,
    Inquiry,
    PricingAddRequest,
    PricingUpdateRequest,
    ReviewRequest,
    ServiceAddRequest,
    ServiceToggleRequest,
    ServiceUpdateRequest,
    StatusUpdateRequest,
    SuccessResponse,
    TrackRequest,
)
from security import (
    get_allowed_origins,
    get_client_ip,
    is_using_default_password,
    issue_admin_token,
    login_guard,
    rate_limiter,
    require_admin,
    revoke_admin_token,
    sanitize_key,
    sanitize_phone,
    sanitize_text,
    sanitize_url,
    verify_admin_password,
)

BACKEND_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BACKEND_DIR.parent / "frontend"
ADMIN_TEMPLATE_PATH = BACKEND_DIR / "templates" / "admin.html"
DEBUG_MODE = os.getenv("DEBUG", "").lower() in ("1", "true", "yes")


# ============================================
# AUDIT HELPER
# ============================================
def log_audit(
    db: Session,
    action: str,
    target: str = "",
    ip_address: str = "unknown",
    status: str = "success",
) -> None:
    try:
        db.add(
            AdminAuditLog(
                action=action[:80],
                target=str(target)[:200],
                ip_address=ip_address[:64],
                status=status[:20],
            )
        )
        db.commit()
    except Exception:
        db.rollback()


def _normalize_features(features_val) -> str:
    """Normalize pricing package features into a valid JSON list string."""
    if features_val is None:
        return "[]"
    if isinstance(features_val, list):
        cleaned = [sanitize_text(str(item), 120) for item in features_val if str(item).strip()]
        return json.dumps(cleaned)
    raw = str(features_val).strip()
    if not raw:
        return "[]"
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            cleaned = [sanitize_text(str(item), 120) for item in parsed if str(item).strip()]
            return json.dumps(cleaned)
    except Exception:
        pass
    # Fallback: newline or comma separated lines
    parts = [sanitize_text(line, 120) for line in raw.splitlines() if line.strip()]
    return json.dumps(parts)


# ============================================
# IDEMPOTENT DATABASE SEEDING
# ============================================
DEFAULT_SERVICES = [
    {
        "service_key": "graphic_design",
        "service_name": "Graphic Design & Branding",
        "description": "Logos, brand identity kits, business cards, banners, posters, and high-converting social creatives delivered same-day.",
        "icon": "fa-solid fa-pen-nib",
        "is_active": "active",
        "is_permanent": 1,
        "display_order": 1,
    },
    {
        "service_key": "video_editing",
        "service_name": "Video Editing & Reels",
        "description": "High-retention Reels, TikToks, YouTube Shorts, and Meta Ad videos with Urdu/English captions, SFX, and crisp pacing.",
        "icon": "fa-solid fa-clapperboard",
        "is_active": "active",
        "is_permanent": 1,
        "display_order": 2,
    },
    {
        "service_key": "social_media",
        "service_name": "Social Media Marketing",
        "description": "Complete Facebook, Instagram & TikTok management — monthly content calendars, Reels, Meta Ads lead campaigns & growth reports.",
        "icon": "fa-solid fa-bullhorn",
        "is_active": "active",
        "is_permanent": 1,
        "display_order": 3,
    },
    {
        "service_key": "web_development",
        "service_name": "Web Development",
        "description": "Fast, mobile-first business websites, landing pages, and e-commerce stores engineered to turn visitors into WhatsApp leads.",
        "icon": "fa-solid fa-code",
        "is_active": "coming_soon",
        "is_permanent": 1,
        "display_order": 4,
    },
    {
        "service_key": "erp_software",
        "service_name": "ERP, CRM & POS Software",
        "description": "Complete ERP, CRM & POS business management software — inventory control, fast billing, customer CRM, accounts & multi-branch reporting for SMEs.",
        "icon": "fa-solid fa-server",
        "is_active": "coming_soon",
        "is_permanent": 1,
        "display_order": 5,
    },
    {
        "service_key": "ai_automation",
        "service_name": "AI Automation & Agents",
        "description": "Custom AI chatbots, WhatsApp lead qualification bots, and smart business workflow automation that save hours every week.",
        "icon": "fa-solid fa-robot",
        "is_active": "coming_soon",
        "is_permanent": 1,
        "display_order": 6,
    },
]

DEFAULT_PACKAGES = {
    "graphic_design": [
        {
            "package_name": "Logo Only",
            "price": 500,
            "description": "Fast entry logo for new shops & startups",
            "features": ["1 Custom Logo Concept", "High-Res PNG + Vector File", "2 Free Revisions", "Same-Day Delivery (6–8 hrs)", "Full Commercial Rights"],
            "is_popular": 0,
            "display_order": 1,
        },
        {
            "package_name": "Starter Branding",
            "price": 1200,
            "description": "Most popular — complete launch essentials",
            "features": ["Logo + Business Card + Letterhead", "PNG + PDF + Print-Ready Vector", "Unlimited Revisions", "Same-Day Delivery", "Source Files Included"],
            "is_popular": 1,
            "display_order": 2,
        },
        {
            "package_name": "Complete Branding",
            "price": 2000,
            "description": "Full brand identity for growing businesses",
            "features": ["Logo + Business Card + Letterhead", "FB/IG Cover + Promo Banner", "All Formats (PNG, PDF, SVG)", "Brand Color & Font Guide", "1 Month Free Support"],
            "is_popular": 0,
            "display_order": 3,
        },
        {
            "package_name": "Premium Identity Pack",
            "price": 3500,
            "description": "Complete agency-grade visual identity",
            "features": ["Everything in Complete Branding", "Social Media Kit (5 Templates)", "Company Profile / Brochure Design", "Priority 24–48 hr Turnaround", "Dedicated Founder Support"],
            "is_popular": 0,
            "display_order": 4,
        },
    ],
    "video_editing": [
        {
            "package_name": "Single Promo Reel",
            "price": 1200,
            "description": "Trial edit for Reels, Shorts & TikToks",
            "features": ["1 Vertical Video (up to 60s)", "Dynamic Urdu/English Captions", "Trending Audio & SFX Sync", "2 Free Revisions", "24-Hour Turnaround"],
            "is_popular": 0,
            "display_order": 1,
        },
        {
            "package_name": "Starter Reels Pack (5 Videos)",
            "price": 5000,
            "description": "Save PKR 1,000 — ideal for weekly promos",
            "features": ["5 Reels / TikTok / Ad Videos", "Hook Optimization & Subtitles", "Color Grading & Brand Overlay", "2 Revisions per Video", "3–5 Day Delivery"],
            "is_popular": 1,
            "display_order": 2,
        },
        {
            "package_name": "Monthly Creator / Biz (12 Reels)",
            "price": 11000,
            "description": "3 professionally edited Reels every week",
            "features": ["12 Short-Form Videos / Month", "Consistent Brand Style & Captions", "1 High-Converting Meta Ad Cut", "Dedicated WhatsApp Delivery", "Priority Revisions"],
            "is_popular": 0,
            "display_order": 3,
        },
        {
            "package_name": "Pro Growth Pack (20 Reels + 2 Ads)",
            "price": 18000,
            "description": "Full-throttle video engine for scaling brands",
            "features": ["20 Short-Form Reels / Month", "2 Direct-Response Meta Ad Videos", "Custom Motion Graphics & Hooks", "Thumbnail Frames Included", "Dedicated Editor Queue"],
            "is_popular": 0,
            "display_order": 4,
        },
    ],
    "social_media": [
        {
            "package_name": "Starter Presence",
            "price": 12000,
            "currency": "PKR/mo",
            "description": "Consistent brand presence (FB + IG)",
            "features": ["8 Custom Static Posts / Month", "4 Edited Reels / Month", "Captions, Hashtags & Scheduling", "Bio & Page Optimization", "Ad Spend Separate (Client Account)"],
            "is_popular": 0,
            "display_order": 1,
        },
        {
            "package_name": "Business Growth",
            "price": 22000,
            "currency": "PKR/mo",
            "description": "Best value — content + Meta Ads lead gen",
            "features": ["12 Static Posts + 8 Reels / Month", "Meta Ads Setup & Optimization", "WhatsApp Lead Funnel Setup", "Monthly Performance Report", "FB + IG + TikTok (Ad Spend Separate)"],
            "is_popular": 1,
            "display_order": 2,
        },
        {
            "package_name": "Scale / E-Commerce Pro",
            "price": 35000,
            "currency": "PKR/mo",
            "description": "Aggressive growth for e-com & multi-branch brands",
            "features": ["15 Posts + 12 Reels / Month", "Full Meta Ads Funnel + Retargeting", "Competitor & Creative Testing", "Bi-Weekly Strategy Calls", "Priority Creative Turnaround"],
            "is_popular": 0,
            "display_order": 3,
        },
    ],
    "web_development": [
        {
            "package_name": "Starter Landing Page",
            "price": 7000,
            "description": "High-converting single-page presence",
            "features": ["1-Page Responsive Design", "WhatsApp & Lead Form Integration", "Free Hosting Setup", "Mobile Speed Optimized", "2-Day Delivery"],
            "is_popular": 0,
            "display_order": 1,
        },
        {
            "package_name": "Business Website",
            "price": 15000,
            "description": "Complete multi-page agency-grade site",
            "features": ["3–5 Custom Pages", "Mobile-First & Basic SEO", "Domain & SSL Setup Support", "WhatsApp + Contact Automation", "3–5 Day Delivery"],
            "is_popular": 1,
            "display_order": 2,
        },
        {
            "package_name": "Premium Business Site",
            "price": 25000,
            "description": "Custom design + CMS + analytics",
            "features": ["Up to 8 Custom Pages", "Blog / Admin Content Manager", "Advanced SEO & Search Console", "Analytics & Speed Tuning", "1 Month Free Support"],
            "is_popular": 0,
            "display_order": 3,
        },
        {
            "package_name": "E-Commerce Starter",
            "price": 40000,
            "description": "Start selling online across Pakistan",
            "features": ["Product Catalog (up to 30 items)", "Cart, Checkout & Order Panel", "JazzCash / EasyPaisa / COD Ready", "Mobile Responsive Storefront", "1–2 Week Delivery"],
            "is_popular": 0,
            "display_order": 4,
        },
    ],
    "erp_software": [
        {
            "package_name": "POS & Inventory Starter",
            "price": 3000,
            "currency": "PKR/mo",
            "description": "Single-counter shop & retail business",
            "features": ["Fast POS Billing & Thermal Receipts", "Stock & Inventory Tracking with Alerts", "Supplier & Purchase Management", "Daily Sales & Expense Reports", "Free Consultation & Demo"],
            "is_popular": 0,
            "display_order": 1,
        },
        {
            "package_name": "Business ERP + CRM",
            "price": 6000,
            "currency": "PKR/mo",
            "description": "Growing SMEs — POS + Inventory + CRM + Accounts",
            "features": ["Everything in Starter (Up to 3 Users)", "Customer CRM, Ledger & Udhaar Tracking", "Full Accounts, P&L & Cashflow Reports", "Barcode & Multi-Payment Support", "Cloud Backup Vault & Local Support"],
            "is_popular": 1,
            "display_order": 2,
        },
        {
            "package_name": "Enterprise Multi-Branch",
            "price": 10000,
            "currency": "PKR/mo",
            "description": "Wholesale, distributors & multi-branch teams",
            "features": ["Everything in Business ERP + CRM", "Multi-Counter LAN & Multi-Branch Sync", "Staff Roles, Permissions & Payroll", "Inter-Branch Stock Transfers", "Priority Customizations & Support"],
            "is_popular": 0,
            "display_order": 3,
        },
    ],
}


def seed_default_data(db: Session) -> None:
    """Safely ensure core services and default packages exist without clobbering existing rows."""
    existing_keys = {row[0] for row in db.query(ServiceConfig.service_key).all()}
    added_services = 0
    updated_legacy = 0
    for svc in DEFAULT_SERVICES:
        if svc["service_key"] not in existing_keys:
            db.add(ServiceConfig(**svc))
            added_services += 1
        elif svc["service_key"] == "erp_software":
            # Normalize legacy "Smart ERP" seed copy if present on existing DBs
            row = db.query(ServiceConfig).filter(ServiceConfig.service_key == "erp_software").first()
            if row and ("smart erp" in (row.service_name or "").lower() or "dvago" in (row.description or "").lower()):
                row.service_name = svc["service_name"]
                row.description = svc["description"]
                updated_legacy += 1

    added_pkgs = 0
    for svc_key, pkgs in DEFAULT_PACKAGES.items():
        existing_pkgs = db.query(PricingPackage).filter(PricingPackage.service_key == svc_key).all()
        if not existing_pkgs:
            for p in pkgs:
                db.add(
                    PricingPackage(
                        service_key=svc_key,
                        package_name=p["package_name"],
                        price=p["price"],
                        currency=p.get("currency", "PKR"),
                        description=p["description"],
                        features=json.dumps(p["features"]),
                        is_popular=p["is_popular"],
                        is_active=1,
                        display_order=p["display_order"],
                    )
                )
                added_pkgs += 1
        elif svc_key == "erp_software" and any("smart erp" in (ep.package_name or "").lower() for ep in existing_pkgs):
            # Replace legacy Smart ERP default packages cleanly with general ERP/CRM/POS packages
            for ep in existing_pkgs:
                if "smart erp" in (ep.package_name or "").lower():
                    db.delete(ep)
            for p in pkgs:
                db.add(
                    PricingPackage(
                        service_key=svc_key,
                        package_name=p["package_name"],
                        price=p["price"],
                        currency=p.get("currency", "PKR"),
                        description=p["description"],
                        features=json.dumps(p["features"]),
                        is_popular=p["is_popular"],
                        is_active=1,
                        display_order=p["display_order"],
                    )
                )
            updated_legacy += 1

    if added_services or added_pkgs or updated_legacy:
        db.commit()
        print(f"  ✓ Seeded {added_services} new service(s), {added_pkgs} package(s), normalized {updated_legacy} legacy item(s)")


# ============================================
# LIFESPAN
# ============================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("\n" + "=" * 54)
    print("  MTechify Labs API v3.0 — Starting...")
    if is_using_default_password():
        print("  ⚠️  WARNING: ADMIN_PASSWORD is using fallback default! Set a strong ADMIN_PASSWORD env var.")
    print("=" * 54)

    db = next(get_db())
    try:
        seed_default_data(db)
        print("  ✅ Database ready & seeded")
    except Exception as exc:
        print(f"  ⚠️  Seed error: {exc}")
    finally:
        db.close()

    yield

    rate_limiter.cleanup()
    print("\n👋 MTechify Labs API — Shutting down")


# ============================================
# APP & MIDDLEWARE
# ============================================
app = FastAPI(
    title="MTechify Labs API",
    description="Hardened Backend API for MTechify Labs — Pakistan's Modern Digital Agency",
    version="3.0.0",
    lifespan=lifespan,
    docs_url="/api/docs" if DEBUG_MODE else None,
    redoc_url="/api/redoc" if DEBUG_MODE else None,
    openapi_url="/api/openapi.json" if DEBUG_MODE else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Admin-Token"],
)


@app.middleware("http")
async def security_headers_and_rate_limit(request: Request, call_next):
    """Add security headers and enforce per-IP sliding-window rate limits."""
    if request.method == "OPTIONS":
        return await call_next(request)

    path = request.url.path
    ip = get_client_ip(request)

    # Strict rate limiting per bucket
    if path == "/api/admin/login" and request.method == "POST":
        if not rate_limiter.is_allowed(f"login:{ip}", max_requests=12, window_seconds=300):
            return JSONResponse(status_code=429, content={"detail": "Too many login attempts. Please wait a few minutes."})
    elif path in ("/api/contact", "/api/review", "/api/careers", "/api/lead") and request.method == "POST":
        if not rate_limiter.is_allowed(f"form:{ip}", max_requests=15, window_seconds=300):
            return JSONResponse(status_code=429, content={"detail": "Too many submissions. Please try again in a few minutes."})
    elif path == "/api/chat" and request.method == "POST":
        if not rate_limiter.is_allowed(f"chat:{ip}", max_requests=60, window_seconds=60):
            return JSONResponse(status_code=429, content={"detail": "Slow down — too many chat messages."})
    elif request.method in ("POST", "PUT", "PATCH", "DELETE"):
        if not rate_limiter.is_allowed(f"write:{ip}", max_requests=120, window_seconds=60):
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded."})

    response = await call_next(request)

    # Hardened HTTP security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    if path.startswith("/api/admin") or path == "/admin":
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"

    return response


# ============================================
# PUBLIC API — Root & Health
# ============================================
@app.get("/", tags=["Public"])
def root():
    return {
        "name": "MTechify Labs API",
        "status": "active",
        "version": "3.0.0",
        "website": "https://mtechify-labs.netlify.app",
        "contact": "hello.mtechifylabs@gmail.com",
    }


@app.get("/api/health", tags=["Public"])
def health_check():
    return {
        "status": "healthy",
        "agency": "MTechify Labs",
        "version": "3.0.0",
        "timestamp": utc_now().isoformat() + "Z",
    }


# ============================================
# PUBLIC API — Smart Chatbot
# ============================================
@app.post("/api/chat", response_model=ChatResponse, tags=["Public"])
def chat(message: ChatMessage, request: Request, db: Session = Depends(get_db)):
    """Handle visitor chat messages with live DB catalog + multi-turn context."""
    clean_msg = sanitize_text(message.message, 600)
    if not clean_msg:
        raise HTTPException(status_code=422, detail="Message cannot be empty.")

    try:
        result = generate_chat_reply(clean_msg, db, last_topic=message.last_topic)
        reply_text = result["response"]

        try:
            db.add(
                ChatLog(
                    user_id=sanitize_text(message.user_id or "web", 100) or "web",
                    user_message=clean_msg,
                    bot_response=reply_text[:1500],
                )
            )
            if result.get("intent") == "unknown":
                db.add(
                    UnknownQuery(
                        user_id=sanitize_text(message.user_id or "web", 100) or "web",
                        message=clean_msg,
                        detected_intent="unknown",
                        confidence=float(result.get("confidence", 0.0)),
                    )
                )
            db.commit()
        except Exception:
            db.rollback()

        return ChatResponse(
            response=reply_text,
            success=True,
            intent=result.get("intent", "general"),
            topic=result.get("topic"),
            confidence=float(result.get("confidence", 1.0)),
            quick_replies=result.get("quick_replies", []),
            cta=result.get("cta"),
            show_lead_form=bool(result.get("show_lead_form", False)),
        )
    except Exception:
        return ChatResponse(
            response="WhatsApp us directly at +92 310 3888922 — our team replies within 1 hour!",
            success=True,
            intent="error_fallback",
            quick_replies=["Pricing Details", "Contact Info"],
        )


# ============================================
# PUBLIC API — Contact, Reviews, Careers, Leads, Tracking
# ============================================
@app.post("/api/contact", response_model=SuccessResponse, tags=["Public"])
def submit_contact(form: ContactForm, db: Session = Depends(get_db)):
    try:
        submission = ContactSubmission(
            name=sanitize_text(form.name, 120),
            email=sanitize_text(form.email, 120),
            phone=sanitize_phone(form.phone),
            service=sanitize_text(form.service, 100),
            message=sanitize_text(form.message, 1200),
        )
        db.add(submission)
        db.commit()
        return SuccessResponse(message="Message received! Our team will contact you on WhatsApp within 1 hour.")
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not save message. Please message us on WhatsApp.")


@app.post("/api/review", response_model=SuccessResponse, tags=["Public"])
def submit_review(review: ReviewRequest, db: Session = Depends(get_db)):
    try:
        db.add(
            Review(
                client_name=sanitize_text(review.client_name, 120),
                rating=review.rating,
                review_text=sanitize_text(review.review_text, 1000),
                whatsapp=sanitize_phone(review.whatsapp),
                is_approved="pending",
            )
        )
        db.commit()
        return SuccessResponse(message="Thank you! Your review has been submitted for approval.")
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not save review right now.")


@app.get("/api/reviews", tags=["Public"])
def get_reviews(db: Session = Depends(get_db)):
    reviews = (
        db.query(Review)
        .filter(Review.is_approved == "approved")
        .order_by(Review.created_at.desc())
        .limit(24)
        .all()
    )
    return {
        "reviews": [
            {
                "id": r.id,
                "client_name": r.client_name,
                "rating": r.rating,
                "review_text": r.review_text,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in reviews
        ]
    }


@app.post("/api/careers", response_model=SuccessResponse, tags=["Public"])
def submit_candidate(candidate: CandidateRequest, db: Session = Depends(get_db)):
    try:
        db.add(
            Candidate(
                full_name=sanitize_text(candidate.full_name, 120),
                whatsapp=sanitize_phone(candidate.whatsapp),
                email=sanitize_text(candidate.email, 120),
                expertise=sanitize_text(candidate.expertise, 100),
                experience=sanitize_text(candidate.experience, 60),
                portfolio_link=sanitize_url(candidate.portfolio_link, 500),
                message=sanitize_text(candidate.message, 1000),
                status="new",
            )
        )
        db.commit()
        return SuccessResponse(message="Application received! We will review your portfolio within 48 hours.")
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not submit application right now.")


@app.post("/api/lead", response_model=SuccessResponse, tags=["Public"])
def save_lead(inquiry: Inquiry, db: Session = Depends(get_db)):
    try:
        db.add(
            Lead(
                name=sanitize_text(inquiry.name, 120),
                whatsapp=sanitize_phone(inquiry.whatsapp),
                inquiry_type=sanitize_text(inquiry.inquiry_type, 100),
                details=sanitize_text(inquiry.details, 1000),
                status="new",
            )
        )
        db.commit()
        return SuccessResponse(message="Callback request saved! We'll message you on WhatsApp shortly.")
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not save inquiry right now.")


@app.post("/api/track", tags=["Public"])
def track_visitor(data: TrackRequest, request: Request, db: Session = Depends(get_db)):
    try:
        db.add(
            Visitor(
                ip_address=get_client_ip(request),
                user_agent=sanitize_text(request.headers.get("user-agent", ""), 500),
                page_visited=sanitize_text(data.page, 200),
                referrer=sanitize_text(data.referrer, 500),
                device=sanitize_text(data.device, 50),
                browser=sanitize_text(data.browser, 50),
                os=sanitize_text(data.os, 50),
            )
        )
        db.commit()
        return {"success": True}
    except Exception:
        db.rollback()
        return {"success": False}


# ============================================
# PUBLIC API — Dynamic Services & Pricing
# ============================================
@app.get("/api/services", tags=["Public"])
def get_services(db: Session = Depends(get_db)):
    services = db.query(ServiceConfig).order_by(ServiceConfig.display_order, ServiceConfig.id).all()
    return {
        "services": [
            {
                "id": s.id,
                "service_key": s.service_key,
                "service_name": s.service_name,
                "description": s.description,
                "icon": s.icon,
                "is_active": s.is_active,
                "is_permanent": int(s.is_permanent or 0),
                "display_order": int(s.display_order or 0),
            }
            for s in services
        ]
    }


@app.get("/api/pricing", tags=["Public"])
def get_pricing(
    service_key: Optional[str] = None,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
):
    query = db.query(PricingPackage)
    if not include_inactive:
        query = query.filter(PricingPackage.is_active == 1)
    if service_key:
        query = query.filter(PricingPackage.service_key == sanitize_key(service_key))
    packages = query.order_by(PricingPackage.service_key, PricingPackage.display_order, PricingPackage.id).all()
    return {
        "packages": [
            {
                "id": p.id,
                "service_key": p.service_key,
                "package_name": p.package_name,
                "price": p.price,
                "currency": p.currency,
                "description": p.description,
                "features": p.features,
                "is_popular": int(p.is_popular or 0),
                "is_active": int(p.is_active or 0),
                "display_order": int(p.display_order or 0),
            }
            for p in packages
        ]
    }


# ============================================
# ADMIN — HTML Panel & Authentication
# ============================================
@app.get("/admin", response_class=HTMLResponse, tags=["Admin"])
def admin_panel():
    if not ADMIN_TEMPLATE_PATH.exists():
        return HTMLResponse("<h1>Admin panel template not found</h1>", status_code=404)
    return ADMIN_TEMPLATE_PATH.read_text(encoding="utf-8")


@app.post("/api/admin/login", tags=["Admin"])
def admin_login(payload: AdminLoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    locked_for = login_guard.check_locked(ip)
    if locked_for > 0:
        log_audit(db, "login_locked", f"lockout {locked_for}s", ip, "blocked")
        raise HTTPException(
            status_code=429,
            detail=f"Too many failed logins. Locked for {locked_for // 60 + 1} minute(s).",
            headers={"Retry-After": str(locked_for)},
        )

    if not verify_admin_password(payload.password):
        remaining = login_guard.record_failure(ip)
        log_audit(db, "login_failed", f"remaining={remaining}", ip, "failed")
        msg = (
            f"Incorrect password. {remaining} attempt(s) remaining before temporary lockout."
            if remaining > 0
            else "Account locked for 15 minutes due to repeated failed attempts."
        )
        raise HTTPException(status_code=401, detail=msg)

    login_guard.record_success(ip)
    token, expires_in = issue_admin_token(ip)
    log_audit(db, "login_success", "Bearer session issued", ip, "success")
    return {
        "success": True,
        "token": token,
        "expires_in": expires_in,
        "using_default_password": is_using_default_password(),
    }


@app.post("/api/admin/logout", tags=["Admin"])
def admin_logout(request: Request, db: Session = Depends(get_db), _admin: dict = Depends(require_admin)):
    auth = request.headers.get("authorization", "")
    token = auth[7:].strip() if auth.lower().startswith("bearer ") else request.headers.get("x-admin-token", "")
    revoke_admin_token(token)
    log_audit(db, "logout", "session revoked", get_client_ip(request), "success")
    return {"success": True, "message": "Signed out safely."}


@app.get("/api/admin/session", tags=["Admin"])
def admin_session(admin: dict = Depends(require_admin)):
    return {
        "authenticated": True,
        "exp": admin.get("exp"),
        "using_default_password": is_using_default_password(),
    }


# ============================================
# ADMIN — Dashboard Master Data
# ============================================
@app.get("/api/admin/data", tags=["Admin"])
def get_admin_data(db: Session = Depends(get_db), _admin: dict = Depends(require_admin)):
    contacts = db.query(ContactSubmission).order_by(ContactSubmission.created_at.desc()).limit(200).all()
    leads = db.query(Lead).order_by(Lead.created_at.desc()).limit(200).all()
    reviews = db.query(Review).order_by(Review.created_at.desc()).limit(200).all()
    candidates = db.query(Candidate).order_by(Candidate.created_at.desc()).limit(200).all()
    visitors = db.query(Visitor).order_by(Visitor.visited_at.desc()).limit(80).all()
    chat_logs = db.query(ChatLog).order_by(ChatLog.timestamp.desc()).limit(80).all()
    unknown_queries = db.query(UnknownQuery).order_by(UnknownQuery.created_at.desc()).limit(60).all()
    audit_logs = db.query(AdminAuditLog).order_by(AdminAuditLog.created_at.desc()).limit(50).all()
    services = db.query(ServiceConfig).order_by(ServiceConfig.display_order, ServiceConfig.id).all()
    packages = db.query(PricingPackage).order_by(PricingPackage.service_key, PricingPackage.display_order, PricingPackage.id).all()
    analytics = get_analytics_summary(db)

    failed_logins = sum(1 for a in audit_logs if a.action in ("login_failed", "login_locked"))

    return {
        "contacts": [
            {
                "id": c.id,
                "name": c.name,
                "email": c.email,
                "phone": c.phone,
                "service": c.service,
                "message": c.message,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in contacts
        ],
        "leads": [
            {
                "id": l.id,
                "name": l.name,
                "whatsapp": l.whatsapp,
                "inquiry_type": l.inquiry_type,
                "details": l.details,
                "status": l.status,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in leads
        ],
        "reviews": [
            {
                "id": r.id,
                "client_name": r.client_name,
                "rating": r.rating,
                "review_text": r.review_text,
                "whatsapp": r.whatsapp or "",
                "status": r.is_approved,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in reviews
        ],
        "candidates": [
            {
                "id": c.id,
                "name": c.full_name,
                "expertise": c.expertise,
                "whatsapp": c.whatsapp,
                "email": c.email or "",
                "experience": c.experience,
                "portfolio_link": c.portfolio_link or "",
                "message": c.message or "",
                "status": c.status,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in candidates
        ],
        "visitors": [
            {
                "id": v.id,
                "ip": v.ip_address,
                "page": v.page_visited,
                "referrer": v.referrer or "",
                "device": v.device or "Unknown",
                "browser": v.browser or "Unknown",
                "os": v.os or "Unknown",
                "time": v.visited_at.isoformat() if v.visited_at else None,
            }
            for v in visitors
        ],
        "chat_logs": [
            {
                "id": cl.id,
                "user_id": cl.user_id,
                "user_message": cl.user_message,
                "bot_response": cl.bot_response,
                "timestamp": cl.timestamp.isoformat() if cl.timestamp else None,
            }
            for cl in chat_logs
        ],
        "unknown_queries": [
            {
                "id": u.id,
                "user_id": u.user_id,
                "message": u.message,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in unknown_queries
        ],
        "audit_logs": [
            {
                "id": a.id,
                "action": a.action,
                "target": a.target,
                "ip": a.ip_address,
                "status": a.status,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in audit_logs
        ],
        "services": [
            {
                "id": s.id,
                "service_key": s.service_key,
                "service_name": s.service_name,
                "description": s.description,
                "icon": s.icon,
                "is_active": s.is_active,
                "is_permanent": int(s.is_permanent or 0),
                "display_order": int(s.display_order or 0),
            }
            for s in services
        ],
        "packages": [
            {
                "id": p.id,
                "service_key": p.service_key,
                "package_name": p.package_name,
                "price": p.price,
                "currency": p.currency,
                "description": p.description,
                "features": p.features,
                "is_popular": int(p.is_popular or 0),
                "is_active": int(p.is_active or 0),
                "display_order": int(p.display_order or 0),
            }
            for p in packages
        ],
        "analytics": analytics,
        "security_status": {
            "bearer_auth_enabled": True,
            "brute_force_guard_enabled": True,
            "active_lockouts": login_guard.active_lockouts_count(),
            "recent_failed_logins": failed_logins,
            "using_default_password": is_using_default_password(),
            "debug_docs_exposed": DEBUG_MODE,
            "cors_origins_count": len(get_allowed_origins()),
        },
        "stats": {
            "total_contacts": db.query(ContactSubmission).count(),
            "total_leads": db.query(Lead).count(),
            "new_leads": db.query(Lead).filter(Lead.status == "new").count(),
            "total_reviews": db.query(Review).count(),
            "pending_reviews": db.query(Review).filter(Review.is_approved == "pending").count(),
            "approved_reviews": db.query(Review).filter(Review.is_approved == "approved").count(),
            "total_candidates": db.query(Candidate).count(),
            "total_visitors": analytics["total_visitors"],
            "unique_visitors": analytics["unique_visitors"],
            "today_visitors": analytics["today_visitors"],
            "total_chats": db.query(ChatLog).count(),
            "unknown_queries_count": db.query(UnknownQuery).count(),
            "active_services": sum(1 for s in services if s.is_active == "active"),
            "total_services": len(services),
            "total_packages": len(packages),
        },
    }


# ============================================
# ADMIN — Reviews, Leads, Contacts, Candidates Management
# ============================================
@app.post("/api/admin/reviews/{review_id}/status", tags=["Admin"])
def update_review_status(
    review_id: int,
    body: StatusUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    allowed = {"approved", "rejected", "pending"}
    if body.status not in allowed:
        raise HTTPException(status_code=400, detail=f"Status must be one of {sorted(allowed)}")
    review = db.query(Review).filter(Review.id == review_id).first()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    review.is_approved = body.status
    db.commit()
    log_audit(db, f"review_{body.status}", f"#{review_id} {review.client_name}", get_client_ip(request))
    return {"success": True, "message": f"Review marked as {body.status}."}


@app.delete("/api/admin/reviews/{review_id}", tags=["Admin"])
def delete_review(
    review_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    review = db.query(Review).filter(Review.id == review_id).first()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    name = review.client_name
    db.delete(review)
    db.commit()
    log_audit(db, "review_deleted", f"#{review_id} {name}", get_client_ip(request))
    return {"success": True, "message": "Review deleted."}


@app.patch("/api/admin/leads/{lead_id}", tags=["Admin"])
def update_lead_status(
    lead_id: int,
    body: StatusUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    allowed = {"new", "contacted", "converted", "closed"}
    if body.status not in allowed:
        raise HTTPException(status_code=400, detail=f"Status must be one of {sorted(allowed)}")
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    lead.status = body.status
    db.commit()
    log_audit(db, "lead_status", f"#{lead_id} -> {body.status}", get_client_ip(request))
    return {"success": True, "message": f"Lead updated to {body.status}."}


@app.delete("/api/admin/leads/{lead_id}", tags=["Admin"])
def delete_lead(
    lead_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    db.delete(lead)
    db.commit()
    log_audit(db, "lead_deleted", f"#{lead_id}", get_client_ip(request))
    return {"success": True, "message": "Lead deleted."}


@app.delete("/api/admin/contacts/{contact_id}", tags=["Admin"])
def delete_contact(
    contact_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    contact = db.query(ContactSubmission).filter(ContactSubmission.id == contact_id).first()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    db.delete(contact)
    db.commit()
    log_audit(db, "contact_deleted", f"#{contact_id}", get_client_ip(request))
    return {"success": True, "message": "Contact deleted."}


@app.patch("/api/admin/candidates/{candidate_id}", tags=["Admin"])
def update_candidate_status(
    candidate_id: int,
    body: StatusUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    allowed = {"new", "shortlisted", "hired", "rejected"}
    if body.status not in allowed:
        raise HTTPException(status_code=400, detail=f"Status must be one of {sorted(allowed)}")
    cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")
    cand.status = body.status
    db.commit()
    log_audit(db, "candidate_status", f"#{candidate_id} -> {body.status}", get_client_ip(request))
    return {"success": True, "message": f"Candidate marked {body.status}."}


@app.delete("/api/admin/candidates/{candidate_id}", tags=["Admin"])
def delete_candidate(
    candidate_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")
    db.delete(cand)
    db.commit()
    log_audit(db, "candidate_deleted", f"#{candidate_id}", get_client_ip(request))
    return {"success": True, "message": "Candidate removed."}


@app.delete("/api/admin/unknown-queries/{query_id}", tags=["Admin"])
def delete_unknown_query(
    query_id: int,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    q = db.query(UnknownQuery).filter(UnknownQuery.id == query_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Query not found")
    db.delete(q)
    db.commit()
    return {"success": True, "message": "Unknown query dismissed."}


# ============================================
# ADMIN — Service & Pricing Management
# ============================================
@app.post("/api/admin/service/toggle", tags=["Admin"])
def toggle_service(
    data: ServiceToggleRequest,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    key = sanitize_key(data.service_key)
    service = db.query(ServiceConfig).filter(ServiceConfig.service_key == key).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    service.is_active = "active" if service.is_active != "active" else "coming_soon"
    db.commit()
    log_audit(db, "service_toggled", f"{key} -> {service.is_active}", get_client_ip(request))
    return {"success": True, "new_status": service.is_active, "service": service.service_name}


@app.post("/api/admin/service/add", tags=["Admin"])
def add_service(
    data: ServiceAddRequest,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    key = sanitize_key(data.service_key)
    if not key:
        raise HTTPException(status_code=400, detail="Invalid service key.")
    if db.query(ServiceConfig).filter(ServiceConfig.service_key == key).first():
        raise HTTPException(status_code=400, detail="Service key already exists.")
    status = "active" if data.is_active == "active" else "coming_soon"
    svc = ServiceConfig(
        service_key=key,
        service_name=sanitize_text(data.service_name, 100),
        description=sanitize_text(data.description, 500),
        icon=sanitize_text(data.icon, 40) or "fa-solid fa-sparkles",
        is_active=status,
        is_permanent=0,
        display_order=data.display_order,
    )
    db.add(svc)
    db.commit()
    log_audit(db, "service_added", f"{key} ({svc.service_name})", get_client_ip(request))
    return {"success": True, "message": "Service added!", "id": svc.id}


@app.put("/api/admin/service/{service_key}", tags=["Admin"])
def update_service(
    service_key: str,
    data: ServiceUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    key = sanitize_key(service_key)
    svc = db.query(ServiceConfig).filter(ServiceConfig.service_key == key).first()
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")
    if data.service_name is not None:
        svc.service_name = sanitize_text(data.service_name, 100)
    if data.description is not None:
        svc.description = sanitize_text(data.description, 500)
    if data.icon is not None:
        svc.icon = sanitize_text(data.icon, 40)
    if data.is_active in ("active", "coming_soon"):
        svc.is_active = data.is_active
    if data.display_order is not None:
        svc.display_order = data.display_order
    db.commit()
    log_audit(db, "service_updated", key, get_client_ip(request))
    return {"success": True, "message": "Service updated!"}


@app.delete("/api/admin/service/{service_key}", tags=["Admin"])
def delete_service(
    service_key: str,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    key = sanitize_key(service_key)
    svc = db.query(ServiceConfig).filter(ServiceConfig.service_key == key).first()
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")
    if int(svc.is_permanent or 0) == 1:
        raise HTTPException(status_code=403, detail="Permanent core services cannot be deleted — toggle to Coming Soon instead.")
    db.delete(svc)
    db.commit()
    log_audit(db, "service_deleted", key, get_client_ip(request))
    return {"success": True, "message": "Service deleted!"}


@app.post("/api/admin/pricing/add", tags=["Admin"])
def add_pricing(
    data: PricingAddRequest,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    pkg = PricingPackage(
        service_key=sanitize_key(data.service_key),
        package_name=sanitize_text(data.package_name, 100),
        price=data.price,
        currency=sanitize_text(data.currency, 15) or "PKR",
        description=sanitize_text(data.description, 500),
        features=_normalize_features(data.features),
        is_popular=int(data.is_popular),
        is_active=1,
        display_order=data.display_order,
    )
    db.add(pkg)
    db.commit()
    log_audit(db, "pricing_added", f"{pkg.service_key}:{pkg.package_name} ({pkg.price})", get_client_ip(request))
    return {"success": True, "message": "Pricing package added!", "id": pkg.id}


@app.put("/api/admin/pricing/{package_id}", tags=["Admin"])
def update_pricing(
    package_id: int,
    data: PricingUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    pkg = db.query(PricingPackage).filter(PricingPackage.id == package_id).first()
    if not pkg:
        raise HTTPException(status_code=404, detail="Package not found")
    if data.service_key is not None:
        pkg.service_key = sanitize_key(data.service_key)
    if data.package_name is not None:
        pkg.package_name = sanitize_text(data.package_name, 100)
    if data.price is not None:
        pkg.price = data.price
    if data.currency is not None:
        pkg.currency = sanitize_text(data.currency, 15)
    if data.description is not None:
        pkg.description = sanitize_text(data.description, 500)
    if data.features is not None:
        pkg.features = _normalize_features(data.features)
    if data.is_popular is not None:
        pkg.is_popular = int(data.is_popular)
    if data.is_active is not None:
        pkg.is_active = int(data.is_active)
    if data.display_order is not None:
        pkg.display_order = data.display_order
    db.commit()
    log_audit(db, "pricing_updated", f"#{package_id} {pkg.package_name}", get_client_ip(request))
    return {"success": True, "message": "Package updated!"}


@app.delete("/api/admin/pricing/{package_id}", tags=["Admin"])
def delete_pricing(
    package_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    pkg = db.query(PricingPackage).filter(PricingPackage.id == package_id).first()
    if not pkg:
        raise HTTPException(status_code=404, detail="Package not found")
    name = pkg.package_name
    db.delete(pkg)
    db.commit()
    log_audit(db, "pricing_deleted", f"#{package_id} {name}", get_client_ip(request))
    return {"success": True, "message": "Package deleted!"}


# ============================================
# ADMIN — Safe CSV Export (Formula Injection Protected)
# ============================================
def _csv_safe(val) -> str:
    s = "" if val is None else str(val)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


@app.get("/api/admin/export/{table}", tags=["Admin"])
def export_csv(
    table: str,
    request: Request,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    output = io.StringIO()
    writer = csv.writer(output)

    if table == "contacts":
        writer.writerow(["ID", "Name", "Email", "Phone", "Service", "Message", "Created At"])
        for c in db.query(ContactSubmission).order_by(ContactSubmission.created_at.desc()).all():
            writer.writerow([c.id, _csv_safe(c.name), _csv_safe(c.email), _csv_safe(c.phone), _csv_safe(c.service), _csv_safe(c.message), c.created_at])
    elif table == "leads":
        writer.writerow(["ID", "Name", "WhatsApp", "Inquiry Type", "Details", "Status", "Created At"])
        for l in db.query(Lead).order_by(Lead.created_at.desc()).all():
            writer.writerow([l.id, _csv_safe(l.name), _csv_safe(l.whatsapp), _csv_safe(l.inquiry_type), _csv_safe(l.details), _csv_safe(l.status), l.created_at])
    elif table == "candidates":
        writer.writerow(["ID", "Name", "Expertise", "WhatsApp", "Email", "Experience", "Portfolio", "Status", "Created At"])
        for c in db.query(Candidate).order_by(Candidate.created_at.desc()).all():
            writer.writerow([c.id, _csv_safe(c.full_name), _csv_safe(c.expertise), _csv_safe(c.whatsapp), _csv_safe(c.email), _csv_safe(c.experience), _csv_safe(c.portfolio_link), _csv_safe(c.status), c.created_at])
    elif table == "reviews":
        writer.writerow(["ID", "Client", "Rating", "Review", "Status", "Created At"])
        for r in db.query(Review).order_by(Review.created_at.desc()).all():
            writer.writerow([r.id, _csv_safe(r.client_name), r.rating, _csv_safe(r.review_text), _csv_safe(r.is_approved), r.created_at])
    else:
        raise HTTPException(status_code=400, detail="Unknown export table.")

    log_audit(db, "csv_export", table, get_client_ip(request))
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="mtechify_{table}.csv"'},
    )


# ============================================
# STATIC FILES — Frontend Mount
# ============================================
if FRONTEND_DIR.exists():
    app.mount("/frontend", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8001, reload=True)
