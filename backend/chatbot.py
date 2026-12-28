# MTechify/backend/chatbot.py
# ============================================
# MTechify Labs — Smart Context-Aware Chatbot Engine (MT Assistant v3)
# • Word-boundary & phrase scoring (fixes "hi" inside "chahiye"/"this"/"graphics" bug!)
# • Full English + Roman Urdu + Typo tolerance
# • Live DB-driven services & pricing (always synced with Admin Panel)
# • Multi-turn topic memory & lead capture trigger
# • Optional Gemini API enhancement if GEMINI_API_KEY is configured
# ============================================

from __future__ import annotations

import json
import os
import re
from difflib import SequenceMatcher
from typing import Optional
from urllib.parse import quote

from sqlalchemy.orm import Session

from database import ServiceConfig, PricingPackage

WHATSAPP_NUMBER = "923103888922"
WHATSAPP_DISPLAY = "+92 310 3888922"
AGENCY_EMAIL = "hello.mtechifylabs@gmail.com"


def _wa_link(prefill: str) -> str:
    return f"https://wa.me/{WHATSAPP_NUMBER}?text={quote(prefill)}"


# Common Roman Urdu & typo normalization map
NORMALIZE_MAP = {
    "chahie": "chahiye",
    "chahye": "chahiye",
    "chaiye": "chahiye",
    "chaye": "chahiye",
    "krna": "karna",
    "krni": "karni",
    "krwani": "karwani",
    "krwana": "karwana",
    "banwana": "banwana",
    "bnwana": "banwana",
    "bnwani": "banwani",
    "kitnay": "kitne",
    "kitny": "kitne",
    "ketne": "kitne",
    "qemat": "price",
    "qeemat": "price",
    "kimat": "price",
    "kharcha": "price",
    "paisay": "price",
    "paise": "price",
    "pese": "price",
    "vedio": "video",
    "vidio": "video",
    "vdo": "video",
    "reels": "reel",
    "editting": "editing",
    "websit": "website",
    "webiste": "website",
    "wbsite": "website",
    "ecomerce": "ecommerce",
    "ecom": "ecommerce",
    "watsp": "whatsapp",
    "watsapp": "whatsapp",
    "whatsap": "whatsapp",
    "logoo": "logo",
    "bannar": "banner",
    "pstr": "poster",
    "shukrya": "shukriya",
    "thnx": "thanks",
    "thx": "thanks",
    "sallam": "salam",
    "asslam": "assalam",
    "asalam": "assalam",
    "aoa": "assalam",
    "dukan": "shop",
    "dukaan": "shop",
    "medical": "pharmacy",
    "dawai": "pharmacy",
    "dawa": "pharmacy",
    "store": "shop",
    "prcing": "pricing",
    "pckg": "package",
    "packge": "package",
    "pkgs": "package",
    "smm": "social_media",
    "fb": "facebook",
    "insta": "instagram",
    "ig": "instagram",
    "ads": "meta_ads",
    "ad": "meta_ads",
    "chalwana": "marketing",
    "chalana": "marketing",
    "boost": "meta_ads",
}


def _tokenize(text: str) -> tuple[str, list[str]]:
    clean = re.sub(r"[^a-z0-9\s\+\-]", " ", text.lower())
    raw_tokens = [t for t in clean.split() if t]
    norm_tokens = [NORMALIZE_MAP.get(t, t) for t in raw_tokens]
    return " ".join(norm_tokens), norm_tokens


def _token_fuzzy_match(token: str, keyword: str) -> bool:
    if token == keyword:
        return True
    if len(token) >= 4 and len(keyword) >= 4:
        return SequenceMatcher(None, token, keyword).ratio() >= 0.82
    return False


# Intent catalog: (phrases_weight_3, exact_tokens_weight_2, weak_tokens_weight_1)
INTENT_RULES: dict[str, dict] = {
    "greeting": {
        "phrases": ["assalam o alaikum", "assalam u alaikum", "good morning", "good evening", "good afternoon", "kese ho", "kaise ho", "kya haal", "how are you"],
        "strong": ["hello", "hi", "hey", "salam", "assalam", "walaikum", "greetings"],
        "weak": [],
    },
    "graphic_design": {
        "phrases": ["logo design", "brand identity", "business card", "visiting card", "social media post", "flyer design", "poster design", "banner design", "graphic design", "company profile", "letterhead"],
        "strong": ["logo", "branding", "graphic", "graphics", "banner", "poster", "flyer", "pamphlet", "brochure", "card", "letterhead", "thumbnail"],
        "weak": ["brand", "design", "designer"],
    },
    "video_editing": {
        "phrases": ["video editing", "video edit", "reel edit", "reels editing", "short video", "promo video", "ad video", "youtube video", "tiktok edit", "product video", "motion graphics"],
        "strong": ["video", "reel", "editing", "editor", "tiktok", "shorts", "youtube", "capcut", "premiere", "showreel", "promo", "commercial"],
        "weak": ["edit", "clip", "footage"],
    },
    "social_media": {
        "phrases": ["social media", "meta ads", "facebook ads", "instagram ads", "page manage", "page management", "page growth", "digital marketing", "content calendar", "monthly management", "lead generation"],
        "strong": ["social_media", "meta_ads", "marketing", "facebook", "instagram", "campaign", "followers", "reach", "engagement", "retainer"],
        "weak": ["page", "manage", "post", "posts", "grow", "leads"],
    },
    "web_development": {
        "phrases": ["web development", "business website", "landing page", "online store", "ecommerce website", "web app", "website design", "portfolio site", "website banwana", "website banwani"],
        "strong": ["website", "ecommerce", "landing", "shopify", "wordpress", "domain", "hosting", "frontend", "backend", "webapp"],
        "weak": ["web", "site", "online"],
    },
    "erp_software": {
        "phrases": ["erp software", "crm software", "pos software", "business software", "inventory software", "billing software", "stock management", "point of sale", "customer management", "retail software", "shop software"],
        "strong": ["erp", "crm", "pos", "inventory", "billing", "invoicing", "accounting", "ledger", "software", "udhaar"],
        "weak": ["stock", "shop", "retail", "wholesale", "counter", "branch"],
    },
    "ai_automation": {
        "phrases": ["ai automation", "ai chatbot", "ai agent", "whatsapp bot", "workflow automation", "lead bot"],
        "strong": ["automation", "chatbot", "agent", "agents", "workflow", "bot"],
        "weak": ["ai", "automate"],
    },
    "pricing": {
        "phrases": ["how much", "kitne ka", "kitna charge", "price list", "rate card", "pricing packages", "monthly fee", "kya rate", "rates kya"],
        "strong": ["price", "pricing", "cost", "rate", "rates", "charges", "fee", "fees", "package", "packages", "budget", "pkr", "rs", "kitne", "kitna", "quote", "quotation"],
        "weak": ["cheap", "affordable", "discount", "offer"],
    },
    "order_quote": {
        "phrases": ["want to order", "place an order", "book now", "get quote", "custom quote", "order karna", "order karni", "start project", "call back", "callback", "talk to human", "speak to founder"],
        "strong": ["order", "book", "hire", "callback", "demo", "trial", "consultation"],
        "weak": ["start", "chahiye", "need", "want"],
    },
    "portfolio": {
        "phrases": ["previous work", "past work", "sample dikhao", "samples dikha", "work samples", "client work", "show portfolio", "recent projects"],
        "strong": ["portfolio", "sample", "samples", "examples", "showcase", "projects", "clients", "proof"],
        "weak": ["work", "dikhao", "show"],
    },
    "delivery": {
        "phrases": ["delivery time", "how long", "how fast", "same day", "kitna time", "kitne din", "kab milega", "turnaround time"],
        "strong": ["delivery", "timeline", "turnaround", "urgent", "fast", "jaldi", "hours", "days", "deadline"],
        "weak": ["time", "when", "kab"],
    },
    "payment": {
        "phrases": ["payment method", "how to pay", "advance payment", "bank transfer", "cash on delivery", "pay kaise"],
        "strong": ["payment", "payments", "easypaisa", "jazzcash", "bank", "raast", "advance", "ibft", "transfer", "pay"],
        "weak": ["cash", "card", "account"],
    },
    "guarantee": {
        "phrases": ["money back", "not satisfied", "free revision", "kitni revision"],
        "strong": ["guarantee", "refund", "revision", "revisions", "satisfied", "satisfaction", "trust", "scam", "legit", "real"],
        "weak": ["change", "changes", "modify"],
    },
    "contact": {
        "phrases": ["contact info", "phone number", "whatsapp number", "office address", "office hours", "kahan hai", "where are you"],
        "strong": ["contact", "whatsapp", "phone", "number", "email", "address", "location", "hyderabad", "karachi", "lahore", "hours", "timing", "call"],
        "weak": ["reach", "office", "city"],
    },
    "about": {
        "phrases": ["about mtechify", "who are you", "who is founder", "about company", "kya karte ho", "what services"],
        "strong": ["about", "founder", "mubashir", "mtechify", "agency", "company", "services", "mission", "vision", "team"],
        "weak": ["who", "what"],
    },
    "careers": {
        "phrases": ["work with you", "join team", "job opening", "remote job", "hiring"],
        "strong": ["career", "careers", "job", "jobs", "apply", "internship", "vacancy", "freelancer", "hiring"],
        "weak": ["join"],
    },
    "review": {
        "phrases": ["leave a review", "submit review", "give feedback", "rate experience"],
        "strong": ["review", "reviews", "feedback", "rating", "testimonial", "testimonials"],
        "weak": [],
    },
    "goodbye": {
        "phrases": ["thank you", "allah hafiz", "khuda hafiz", "see you", "ok bye", "bohat shukriya"],
        "strong": ["bye", "goodbye", "thanks", "shukriya", "jazakallah", "allahhafiz", "tata"],
        "weak": ["ok", "okay", "great", "awesome", "nice"],
    },
}

SERVICE_TOPICS = {
    "graphic_design",
    "video_editing",
    "social_media",
    "web_development",
    "erp_software",
    "ai_automation",
}


def _score_intents(norm_text: str, tokens: list[str]) -> dict[str, float]:
    scores: dict[str, float] = {}
    for intent, rules in INTENT_RULES.items():
        score = 0.0
        for phrase in rules["phrases"]:
            if phrase in norm_text:
                score += 4.0
        for kw in rules["strong"]:
            if any(_token_fuzzy_match(tok, kw) for tok in tokens):
                score += 2.5
        for kw in rules["weak"]:
            if kw in tokens:
                score += 0.8
        if score > 0:
            scores[intent] = score
    return scores


def _load_catalog(db: Session) -> tuple[dict[str, ServiceConfig], dict[str, list[PricingPackage]]]:
    services = {
        s.service_key: s
        for s in db.query(ServiceConfig).order_by(ServiceConfig.display_order).all()
    }
    pkg_map: dict[str, list[PricingPackage]] = {}
    pkgs = (
        db.query(PricingPackage)
        .filter(PricingPackage.is_active == 1)
        .order_by(PricingPackage.service_key, PricingPackage.display_order)
        .all()
    )
    for p in pkgs:
        pkg_map.setdefault(p.service_key, []).append(p)
    return services, pkg_map


def _format_packages(pkgs: list[PricingPackage], suffix: str = "") -> str:
    if not pkgs:
        return "• Custom pricing tailored to your exact scope."
    lines = []
    for p in pkgs:
        star = " 🔥" if p.is_popular else ""
        price_str = f"{p.currency} {p.price:,}{suffix}" if p.price > 0 else "Custom Quote"
        desc = f" — {p.description}" if p.description else ""
        lines.append(f"• {p.package_name}{star}: {price_str}{desc}")
    return "\n".join(lines)


def _service_status_badge(svc: Optional[ServiceConfig]) -> str:
    if not svc:
        return ""
    return "🟢 Active Now" if svc.is_active == "active" else "🟡 Launching Soon (Early-Bird Priority Open)"


def _try_gemini_fallback(user_message: str, services: dict, pkg_map: dict) -> Optional[str]:
    """Optional Gemini API enhancement ONLY if GEMINI_API_KEY is configured in environment."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        import urllib.request
        catalog_lines = []
        for key, svc in services.items():
            status = "Active" if svc.is_active == "active" else "Coming Soon"
            pkgs = ", ".join(f"{p.package_name}: {p.currency} {p.price:,}" for p in pkg_map.get(key, []))
            catalog_lines.append(f"- {svc.service_name} ({status}): {svc.description} | Packages: {pkgs or 'Custom Quote'}")
        system_prompt = (
            "You are MT Assistant, the helpful sales & support assistant for MTechify Labs (founded by Mubashir Shaikh, "
            "Hyderabad, Sindh, Pakistan). WhatsApp: +92 310 3888922, Email: hello.mtechifylabs@gmail.com. "
            "Reply warmly in concise English or Roman Urdu matching the user's language (max 90 words). "
            "Only state verified services & prices from this live catalog:\n" + "\n".join(catalog_lines)
        )
        body = json.dumps({
            "contents": [{"parts": [{"text": f"{system_prompt}\n\nUser: {user_message}"}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 220},
        }).encode("utf-8")
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            return text if text else None
    except Exception:
        return None


def generate_chat_reply(
    message: str,
    db: Session,
    last_topic: Optional[str] = None,
) -> dict:
    """Generate a smart, live-DB-backed, context-aware chatbot response."""
    norm_text, tokens = _tokenize(message)
    scores = _score_intents(norm_text, tokens)
    services, pkg_map = _load_catalog(db)

    # Identify if any specific service was mentioned
    service_scores = {k: v for k, v in scores.items() if k in SERVICE_TOPICS}
    mentioned_service = max(service_scores, key=service_scores.get) if service_scores else None
    active_topic = mentioned_service or (last_topic if last_topic in SERVICE_TOPICS else None)

    # Suppress greeting if user also asked a real question (e.g., "Salam, logo price?")
    non_greeting = {k: v for k, v in scores.items() if k not in ("greeting", "goodbye")}
    if non_greeting:
        top_intent = max(non_greeting, key=non_greeting.get)
        confidence = min(1.0, non_greeting[top_intent] / 5.0)
    elif scores:
        top_intent = max(scores, key=scores.get)
        confidence = min(1.0, scores[top_intent] / 4.0)
    else:
        top_intent = "unknown"
        confidence = 0.0

    # --- 1. GREETING ---
    if top_intent == "greeting":
        active_names = [s.service_name for s in services.values() if s.is_active == "active"]
        active_line = ", ".join(active_names) if active_names else "Graphic Design, Video Editing & Social Media Marketing"
        return {
            "response": (
                "Assalam o Alaikum! 👋 Welcome to MTechify Labs.\n\n"
                f"Our active services right now: {active_line} — with Web Development & ERP, CRM & POS Business Software launching soon.\n\n"
                "Aap English ya Roman Urdu dono mein pooch sakte hain — kis service ke baare mein jaanna chahenge?"
            ),
            "intent": "greeting",
            "topic": active_topic,
            "confidence": confidence,
            "quick_replies": ["Graphic Design Pricing", "Video Editing Reels", "Social Media Marketing", "ERP / CRM / POS Software"],
            "cta": None,
            "show_lead_form": False,
        }

    # --- 2. SPECIFIC SERVICE + PRICING OR OVERVIEW ---
    if mentioned_service and (top_intent == mentioned_service or top_intent in ("pricing", "order_quote")):
        return _build_service_reply(mentioned_service, top_intent, services, pkg_map, confidence)

    # --- 3. PRICING (Context-aware if user already asked about a service!) ---
    if top_intent == "pricing":
        if active_topic:
            return _build_service_reply(active_topic, "pricing", services, pkg_map, confidence)

        gd = _format_packages(pkg_map.get("graphic_design", []))
        ve = _format_packages(pkg_map.get("video_editing", []))
        sm = _format_packages(pkg_map.get("social_media", []), suffix="/mo")
        wd_pkgs = pkg_map.get("web_development", [])
        wd_min = min((p.price for p in wd_pkgs if p.price > 0), default=7000)
        return {
            "response": (
                "💰 MTechify Labs — Live Pricing Overview:\n\n"
                f"🎨 Graphic Design:\n{gd}\n\n"
                f"🎬 Video Editing:\n{ve}\n\n"
                f"📱 Social Media Marketing (Ad spend separate):\n{sm}\n\n"
                f"🌐 Web Development: Starting PKR {wd_min:,}\n"
                "📊 ERP, CRM & POS Business Software: Custom PKR Plans (Free Demo)\n\n"
                "Kis service ki full details ya custom quote chahiye?"
            ),
            "intent": "pricing",
            "topic": None,
            "confidence": confidence,
            "quick_replies": ["Order Graphic Design", "Video Editing Packs", "Social Media Retainers", "Request Callback"],
            "cta": {"label": "Get Custom Quote on WhatsApp", "url": _wa_link("Assalam o Alaikum MTechify Labs! I'd like a custom quote.")},
            "show_lead_form": False,
        }

    # --- 4. ORDER / QUOTE / CALLBACK ---
    if top_intent == "order_quote":
        topic_label = services[active_topic].service_name if active_topic and active_topic in services else "Digital Services"
        return {
            "response": (
                f"🚀 Awesome! Let's get your {topic_label} project started.\n\n"
                "Aap 2 aasaan tarikon se order / free consultation book kar sakte hain:\n"
                "1️⃣ Neeche apna Name & WhatsApp submit karein — hum 1 ghante mein khud call/message karenge.\n"
                f"2️⃣ Ya direct WhatsApp karein: {WHATSAPP_DISPLAY}"
            ),
            "intent": "order_quote",
            "topic": active_topic,
            "confidence": confidence,
            "quick_replies": ["Payment Methods", "Delivery Timeline", "See Portfolio"],
            "cta": {"label": f"Order {topic_label} on WhatsApp", "url": _wa_link(f"Assalam o Alaikum MTechify Labs! I want to order {topic_label}.")},
            "show_lead_form": True,
        }

    # --- 5. PORTFOLIO / SAMPLES ---
    if top_intent == "portfolio":
        return {
            "response": (
                "🏆 Real Delivered Client Work:\n\n"
                "• Signature Stone (Karachi) — Full Brand Identity (Logo, Business Card & Letterhead)\n"
                "• Silk Petroleum (Karachi) — Premium 3D Industrial Logo\n"
                "• Moaz Enterprises (Karachi) — Modern Corporate Brand Identity\n\n"
                "Upar Portfolio section mein live work dekh sakte hain, ya video reels & full samples WhatsApp par mangwa lein!"
            ),
            "intent": "portfolio",
            "topic": active_topic,
            "confidence": confidence,
            "quick_replies": ["Graphic Design Pricing", "Video Editing Reels", "Request Callback"],
            "cta": {"label": "Request Full Samples on WhatsApp", "url": _wa_link("Assalam o Alaikum! Please share your latest portfolio & reel samples.")},
            "show_lead_form": False,
        }

    # --- 6. DELIVERY TIMELINE ---
    if top_intent == "delivery":
        return {
            "response": (
                "⚡ Delivery Timelines:\n\n"
                "• Logo & Branding: 6–8 hours (Same-day delivery!)\n"
                "• Short-Form Reel / Ad Video: 24 hours\n"
                "• 5-Video Reels Bundle: 3–5 days\n"
                "• Social Media Monthly Setup: Live within 48 hours\n"
                "• Landing Page / Business Website: 2–5 days\n"
                "• ERP, CRM & POS Software Setup: Tailored onboarding & staff training\n\n"
                "Urgent deadline hai? WhatsApp par priority delivery available hai!"
            ),
            "intent": "delivery",
            "topic": active_topic,
            "confidence": confidence,
            "quick_replies": ["Pricing Details", "Payment Methods", "Order Now"],
            "cta": {"label": "Discuss Urgent Delivery", "url": _wa_link("Hi MTechify Labs! I need urgent delivery for my project.")},
            "show_lead_form": False,
        }

    # --- 7. PAYMENT METHODS ---
    if top_intent == "payment":
        return {
            "response": (
                "💳 Payment Methods & Terms:\n\n"
                "• JazzCash · EasyPaisa · Bank Transfer (IBFT / Raast) · Cash (Hyderabad)\n\n"
                "📌 Payment Structure:\n"
                "• Logo Design: 50% advance or pay upon draft approval\n"
                "• Video Bundles & Websites: 50% advance, 50% on final delivery\n"
                "• Social Media Monthly Retainers: Monthly advance (Meta ad budget stays separate on client account)\n"
                "• ERP, CRM & POS Software: Free consultation & live demo before onboarding!"
            ),
            "intent": "payment",
            "topic": active_topic,
            "confidence": confidence,
            "quick_replies": ["Satisfaction Guarantee", "Pricing Details", "Order Now"],
            "cta": None,
            "show_lead_form": False,
        }

    # --- 8. GUARANTEE / REVISIONS ---
    if top_intent == "guarantee":
        return {
            "response": (
                "🛡️ 100% Satisfaction & Quality Guarantee:\n\n"
                "• Free revisions included in every package (unlimited on Premium branding)\n"
                "• Clear upfront pricing — zero hidden charges\n"
                "• Money-back guarantee if you are still not satisfied after revisions\n"
                "• Direct founder accountability — Mubashir Shaikh (Hyderabad, Sindh)"
            ),
            "intent": "guarantee",
            "topic": active_topic,
            "confidence": confidence,
            "quick_replies": ["See Portfolio", "Pricing Details", "Order Now"],
            "cta": None,
            "show_lead_form": False,
        }

    # --- 9. CONTACT / LOCATION / HOURS ---
    if top_intent == "contact":
        return {
            "response": (
                "📞 Contact MTechify Labs:\n\n"
                f"• WhatsApp Business: {WHATSAPP_DISPLAY}\n"
                f"• Email: {AGENCY_EMAIL}\n"
                "• Founder & CEO: Mubashir Shaikh\n"
                "• Base: Hyderabad, Sindh — Serving Karachi, Lahore, Islamabad & All Pakistan Online\n"
                "• Hours: Mon – Sat, 10:00 AM – 8:00 PM (Reply within 1 hour)"
            ),
            "intent": "contact",
            "topic": active_topic,
            "confidence": confidence,
            "quick_replies": ["Request Callback", "Pricing Details", "See Portfolio"],
            "cta": {"label": "Chat on WhatsApp Now", "url": _wa_link("Assalam o Alaikum MTechify Labs! I'd like to discuss a project.")},
            "show_lead_form": True,
        }

    # --- 10. ABOUT / SERVICES LIST ---
    if top_intent == "about":
        svc_lines = []
        for s in services.values():
            badge = "🟢 Active" if s.is_active == "active" else "🟡 Coming Soon"
            svc_lines.append(f"• {s.service_name} ({badge})")
        return {
            "response": (
                "🏢 About MTechify Labs — Design, Develop & Deliver\n\n"
                "Founded by Mubashir Shaikh in Hyderabad, Sindh, we help Pakistani SMEs grow with agency-grade digital "
                "services & software at 40–80% lower rates than traditional agencies.\n\n"
                "Our Services:\n" + "\n".join(svc_lines)
            ),
            "intent": "about",
            "topic": active_topic,
            "confidence": confidence,
            "quick_replies": ["Graphic Design Pricing", "Video Editing Reels", "Social Media Marketing", "ERP / CRM / POS Software"],
            "cta": None,
            "show_lead_form": False,
        }

    # --- 11. CAREERS ---
    if top_intent == "careers":
        return {
            "response": (
                "💼 Join MTechify Labs (Remote Across Pakistan):\n\n"
                "We're welcoming talented Graphic Designers, Video Editors (Reels/Premiere/CapCut), "
                "Social Media Marketers, Web Developers & Sales Executives on project-based / growth roles.\n\n"
                "Scroll down to the 'Work With Us' section and submit your portfolio link!"
            ),
            "intent": "careers",
            "topic": None,
            "confidence": confidence,
            "quick_replies": ["About MTechify Labs", "Contact Info"],
            "cta": None,
            "show_lead_form": False,
        }

    # --- 12. REVIEW ---
    if top_intent == "review":
        return {
            "response": (
                "⭐ We'd love your honest feedback!\n\n"
                "Scroll to the 'Rate Your Experience' section on this page to leave a star rating & review. "
                "Once approved, your review goes live to help other Pakistani businesses trust MTechify Labs."
            ),
            "intent": "review",
            "topic": None,
            "confidence": confidence,
            "quick_replies": ["See Portfolio", "Contact Info"],
            "cta": None,
            "show_lead_form": False,
        }

    # --- 13. GOODBYE / THANKS ---
    if top_intent == "goodbye":
        return {
            "response": (
                "Shukriya! 😊 Thank you for visiting MTechify Labs.\n"
                f"Whenever you're ready to grow your brand, WhatsApp us anytime at {WHATSAPP_DISPLAY}. Allah Hafiz!"
            ),
            "intent": "goodbye",
            "topic": active_topic,
            "confidence": confidence,
            "quick_replies": ["Pricing Details", "Order Now"],
            "cta": None,
            "show_lead_form": False,
        }

    # --- 14. FALLBACK (Try optional Gemini, else intelligent guided fallback) ---
    ai_reply = _try_gemini_fallback(message, services, pkg_map)
    if ai_reply:
        return {
            "response": ai_reply,
            "intent": "ai_fallback",
            "topic": active_topic,
            "confidence": 0.75,
            "quick_replies": ["Pricing Details", "Request Callback", "Contact Info"],
            "cta": {"label": "Chat on WhatsApp", "url": _wa_link(f"Hi MTechify Labs! Quick question: {message[:120]}")},
            "show_lead_form": False,
        }

    return {
        "response": (
            "Maaf kijiye, main aapka exact sawal samajh nahi paya — lekin main foran madad kar sakta hoon! 😊\n\n"
            "Neeche kisi topic par click karein, ya apna WhatsApp number share karein taake hamari team khud aapse rabta kare:"
        ),
        "intent": "unknown",
        "topic": active_topic,
        "confidence": 0.0,
        "quick_replies": ["Graphic Design Pricing", "Video Editing Reels", "Social Media Marketing", "ERP / CRM / POS Software", "Request Callback"],
        "cta": {"label": "Ask Directly on WhatsApp", "url": _wa_link(f"Assalam o Alaikum MTechify Labs! {message[:120]}")},
        "show_lead_form": True,
    }


def _build_service_reply(
    service_key: str,
    intent: str,
    services: dict[str, ServiceConfig],
    pkg_map: dict[str, list[PricingPackage]],
    confidence: float,
) -> dict:
    svc = services.get(service_key)
    pkgs = pkg_map.get(service_key, [])
    badge = _service_status_badge(svc)

    if service_key == "graphic_design":
        body = (
            f"🎨 Graphic Design & Branding ({badge})\n\n"
            f"{_format_packages(pkgs)}\n\n"
            "✓ Same-day delivery (6–8 hrs) · PNG + PDF + Vector\n"
            "✓ Free revisions · 100% Satisfaction Guarantee\n\n"
            "Pro Tip: Starter Branding (PKR 1,200) includes Logo + Business Card + Letterhead — best value!"
        )
        return {
            "response": body,
            "intent": f"{service_key}_{intent}",
            "topic": service_key,
            "confidence": confidence,
            "quick_replies": ["Order Graphic Design", "See Portfolio", "Delivery Timeline", "Payment Methods"],
            "cta": {"label": "Order Design on WhatsApp", "url": _wa_link("Assalam o Alaikum! I want to order Graphic Design / Branding.")},
            "show_lead_form": intent == "order_quote",
        }

    if service_key == "video_editing":
        body = (
            f"🎬 Video Editing & Short-Form Reels ({badge})\n\n"
            f"{_format_packages(pkgs)}\n\n"
            "✓ High-retention Reels, TikToks, YouTube Shorts & Meta Ad Videos\n"
            "✓ Dynamic Urdu/English captions, SFX, color grading & hooks\n"
            "✓ 24-hour delivery on single reels · Up to 2 free revisions"
        )
        return {
            "response": body,
            "intent": f"{service_key}_{intent}",
            "topic": service_key,
            "confidence": confidence,
            "quick_replies": ["Order Video Editing", "Social Media Marketing", "Delivery Timeline", "Request Callback"],
            "cta": {"label": "Book Video Editing on WhatsApp", "url": _wa_link("Assalam o Alaikum! I need Video Editing / Reels services.")},
            "show_lead_form": intent == "order_quote",
        }

    if service_key == "social_media":
        body = (
            f"📱 Social Media Marketing & Meta Ads ({badge})\n\n"
            f"{_format_packages(pkgs, suffix='/mo')}\n\n"
            "✓ Complete Posts + Reels + Captions + Meta Ads Setup & Lead Optimization\n"
            "✓ Monthly performance reports & competitor strategy\n"
            "ℹ️ Note: Meta Ads budget is separate (paid directly from client ad account)."
        )
        return {
            "response": body,
            "intent": f"{service_key}_{intent}",
            "topic": service_key,
            "confidence": confidence,
            "quick_replies": ["Order Social Media Marketing", "Video Editing Reels", "Request Callback", "Payment Methods"],
            "cta": {"label": "Start Social Media Growth", "url": _wa_link("Assalam o Alaikum! I'm interested in Social Media Marketing & Meta Ads.")},
            "show_lead_form": intent == "order_quote",
        }

    if service_key == "web_development":
        body = (
            f"🌐 Web Development ({badge})\n\n"
            f"{_format_packages(pkgs)}\n\n"
            "✓ Mobile-responsive, SEO-ready, WhatsApp-integrated modern websites\n"
            "✓ Fast turnaround (2–7 days) with optional monthly maintenance\n\n"
            "Early-bird launch slots are open — leave your WhatsApp for a free scope estimate!"
        )
        return {
            "response": body,
            "intent": f"{service_key}_{intent}",
            "topic": service_key,
            "confidence": confidence,
            "quick_replies": ["Request Callback", "Delivery Timeline", "Payment Methods"],
            "cta": {"label": "Get Website Quote on WhatsApp", "url": _wa_link("Assalam o Alaikum! I'm interested in Web Development.")},
            "show_lead_form": True,
        }

    if service_key == "erp_software":
        body = (
            f"📊 ERP, CRM & POS Business Software by MTechify Labs ({badge})\n\n"
            "Complete business management software tailored for Pakistani retail, wholesale & SMEs:\n"
            "• Fast POS Billing, Barcode & Thermal Receipt Printing (works offline too)\n"
            "• Real-Time Inventory & Stock Control with Low-Stock & Supplier Alerts\n"
            "• Customer CRM, Credit / Udhaar Ledger & Order History\n"
            "• Full Accounts, Daily Closing, Expense & Profit/Loss Reports\n"
            "• Multi-Counter & Multi-Branch Scalability with Cloud Backups\n\n"
            f"{_format_packages(pkgs, suffix='/mo')}\n\n"
            "Book a free consultation & live demo tailored to your business!"
        )
        return {
            "response": body,
            "intent": f"{service_key}_{intent}",
            "topic": service_key,
            "confidence": confidence,
            "quick_replies": ["Request Callback", "Contact Info", "Payment Methods"],
            "cta": {"label": "Book Free Software Consultation", "url": _wa_link("Assalam o Alaikum! I want a free consultation for ERP, CRM & POS business software.")},
            "show_lead_form": True,
        }

    # Generic fallback for AI Automation or custom added services
    name = svc.service_name if svc else service_key.replace("_", " ").title()
    desc = svc.description if svc and svc.description else "Tailored digital solutions built for your business."
    return {
        "response": f"✨ {name} ({badge})\n\n{desc}\n\n{_format_packages(pkgs)}\n\nShare your requirements for a custom quote!",
        "intent": f"{service_key}_{intent}",
        "topic": service_key,
        "confidence": confidence,
        "quick_replies": ["Request Callback", "Pricing Details", "Contact Info"],
        "cta": {"label": f"Inquire About {name}", "url": _wa_link(f"Assalam o Alaikum! I want details about {name}.")},
        "show_lead_form": True,
    }
