# MTechify/backend/models.py
# ============================================
# MTechify Labs — Pydantic v2 Request / Response Schemas
# ============================================

from __future__ import annotations

import re
from typing import Any, Optional
from pydantic import BaseModel, Field, field_validator


class ContactForm(BaseModel):
    """Contact form submission schema."""
    name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., max_length=120)
    phone: str = Field(..., min_length=7, max_length=24)
    service: str = Field(..., min_length=2, max_length=100)
    message: str = Field(..., min_length=5, max_length=1200)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Please enter your full name (at least 2 characters).")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", cleaned):
            raise ValueError("Please enter a valid email address.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        digits = re.sub(r"[^0-9]", "", v)
        if len(digits) < 10:
            raise ValueError("Please enter a valid WhatsApp / phone number (10+ digits).")
        return v.strip()

    @field_validator("service")
    @classmethod
    def validate_service(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Please select a service.")
        return v.strip()

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 5:
            raise ValueError("Please share a few details about your project.")
        return cleaned


class ChatMessage(BaseModel):
    """Chatbot message schema with optional multi-turn context."""
    user_id: str = Field(default="website", max_length=100)
    message: str = Field(..., min_length=1, max_length=600)
    last_topic: Optional[str] = Field(default=None, max_length=60)
    history: list[dict[str, str]] = Field(default_factory=list, max_length=12)

    @field_validator("message")
    @classmethod
    def message_not_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        return cleaned


class ChatResponse(BaseModel):
    """Rich chatbot response schema."""
    response: str
    success: bool = True
    intent: str = "general"
    topic: Optional[str] = None
    confidence: float = 1.0
    quick_replies: list[str] = Field(default_factory=list)
    cta: Optional[dict[str, str]] = None
    show_lead_form: bool = False


class Inquiry(BaseModel):
    """Lead / callback inquiry schema (from Chatbot or Quick Quote)."""
    name: str = Field(..., min_length=2, max_length=100)
    whatsapp: str = Field(..., min_length=7, max_length=24)
    inquiry_type: str = Field(..., min_length=2, max_length=100)
    details: str = Field(..., min_length=2, max_length=1000)

    @field_validator("whatsapp")
    @classmethod
    def validate_whatsapp(cls, v: str) -> str:
        digits = re.sub(r"[^0-9]", "", v)
        if len(digits) < 10:
            raise ValueError("Please enter a valid WhatsApp number.")
        return v.strip()


class ReviewRequest(BaseModel):
    client_name: str = Field(..., min_length=2, max_length=100)
    rating: int = Field(..., ge=1, le=5)
    review_text: str = Field(..., min_length=8, max_length=1000)
    whatsapp: str = Field(default="", max_length=24)


class CandidateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    whatsapp: str = Field(..., min_length=7, max_length=24)
    email: str = Field(default="", max_length=120)
    expertise: str = Field(..., min_length=2, max_length=100)
    experience: str = Field(..., min_length=1, max_length=60)
    portfolio_link: str = Field(default="", max_length=500)
    message: str = Field(default="", max_length=1000)


class TrackRequest(BaseModel):
    page: str = Field(default="/", max_length=200)
    referrer: str = Field(default="", max_length=500)
    device: str = Field(default="desktop", max_length=50)
    browser: str = Field(default="Unknown", max_length=50)
    os: str = Field(default="Unknown", max_length=50)


class AdminLoginRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=200)


class ServiceToggleRequest(BaseModel):
    service_key: str = Field(..., min_length=2, max_length=50)


class ServiceAddRequest(BaseModel):
    service_key: str = Field(..., min_length=2, max_length=50)
    service_name: str = Field(..., min_length=2, max_length=100)
    description: str = Field(default="", max_length=500)
    icon: str = Field(default="fa-solid fa-sparkles", max_length=40)
    is_active: str = Field(default="coming_soon")
    display_order: int = Field(default=99, ge=0, le=999)


class ServiceUpdateRequest(BaseModel):
    service_name: Optional[str] = Field(default=None, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)
    icon: Optional[str] = Field(default=None, max_length=40)
    is_active: Optional[str] = Field(default=None)
    display_order: Optional[int] = Field(default=None, ge=0, le=999)


class PricingAddRequest(BaseModel):
    service_key: str = Field(..., min_length=2, max_length=50)
    package_name: str = Field(..., min_length=2, max_length=100)
    price: int = Field(..., ge=0, le=10000000)
    currency: str = Field(default="PKR", max_length=15)
    description: str = Field(default="", max_length=500)
    features: Any = Field(default="[]")  # accepts JSON string or list[str]
    is_popular: int = Field(default=0, ge=0, le=1)
    display_order: int = Field(default=99, ge=0, le=999)


class PricingUpdateRequest(BaseModel):
    service_key: Optional[str] = Field(default=None, max_length=50)
    package_name: Optional[str] = Field(default=None, max_length=100)
    price: Optional[int] = Field(default=None, ge=0, le=10000000)
    currency: Optional[str] = Field(default=None, max_length=15)
    description: Optional[str] = Field(default=None, max_length=500)
    features: Any = Field(default=None)
    is_popular: Optional[int] = Field(default=None, ge=0, le=1)
    is_active: Optional[int] = Field(default=None, ge=0, le=1)
    display_order: Optional[int] = Field(default=None, ge=0, le=999)


class StatusUpdateRequest(BaseModel):
    status: str = Field(..., min_length=2, max_length=30)


class SuccessResponse(BaseModel):
    success: bool = True
    message: str
