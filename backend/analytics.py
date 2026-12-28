# MTechify/backend/analytics.py
# ============================================
# MTechify Labs — Analytics Module
# Visitor tracking & dashboard analytics
# ============================================

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, Column, String, Integer, DateTime, Index
from sqlalchemy.orm import Session

from database import SessionLocal, Base, engine, Visitor, utc_now


class PageView(Base):
    """Track individual page views with session & time spent."""
    __tablename__ = "page_views"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(100), nullable=True)
    page_url = Column(String(500), nullable=True)
    time_spent = Column(Integer, default=0)
    viewed_at = Column(DateTime, default=utc_now, nullable=False)

    __table_args__ = (
        Index("ix_pageviews_session", "session_id"),
        Index("ix_pageviews_time", "viewed_at"),
    )


PageView.__table__.create(bind=engine, checkfirst=True)


def get_analytics_summary(db: Session) -> dict:
    """Compute compact analytics summary using an existing DB session."""
    try:
        now = utc_now()
        today = now.date()
        week_ago = now - timedelta(days=7)
        month_ago = now - timedelta(days=30)

        total_visitors = db.query(Visitor).count()
        unique_visitors = db.query(Visitor.ip_address).distinct().count()
        today_visitors = db.query(Visitor).filter(func.date(Visitor.visited_at) == today).count()
        week_visitors = db.query(Visitor).filter(Visitor.visited_at >= week_ago).count()
        month_visitors = db.query(Visitor).filter(Visitor.visited_at >= month_ago).count()

        devices = [
            {"name": (d[0] or "Unknown").capitalize(), "count": d[1]}
            for d in db.query(Visitor.device, func.count(Visitor.id)).group_by(Visitor.device).all()
        ]
        browsers = [
            {"name": b[0] or "Unknown", "count": b[1]}
            for b in db.query(Visitor.browser, func.count(Visitor.id)).group_by(Visitor.browser).all()
        ]
        daily = [
            {"date": str(row[0]), "count": row[1]}
            for row in (
                db.query(func.date(Visitor.visited_at), func.count(Visitor.id))
                .filter(Visitor.visited_at >= week_ago)
                .group_by(func.date(Visitor.visited_at))
                .order_by(func.date(Visitor.visited_at))
                .all()
            )
        ]

        return {
            "total_visitors": total_visitors,
            "unique_visitors": unique_visitors,
            "today_visitors": today_visitors,
            "week_visitors": week_visitors,
            "month_visitors": month_visitors,
            "devices": devices,
            "browsers": browsers,
            "daily_visitors": daily,
        }
    except Exception:
        return {
            "total_visitors": 0,
            "unique_visitors": 0,
            "today_visitors": 0,
            "week_visitors": 0,
            "month_visitors": 0,
            "devices": [],
            "browsers": [],
            "daily_visitors": [],
        }


def cleanup_old_visitors(days: int = 90) -> int:
    """Delete visitor records older than N days."""
    db = SessionLocal()
    try:
        cutoff = utc_now() - timedelta(days=days)
        deleted = db.query(Visitor).filter(Visitor.visited_at < cutoff).delete()
        db.commit()
        return deleted
    except Exception:
        db.rollback()
        return 0
    finally:
        db.close()
