"""SQLAlchemy models: users 1-* shipments 1-* tracking_events / ai_analyses."""
from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    """Naive UTC timestamp (stored as UTC, serialised with a trailing Z)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    hashed_password: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    shipments: Mapped[list["Shipment"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", passive_deletes=True
    )


class Shipment(Base):
    __tablename__ = "shipments"
    __table_args__ = (
        Index("ix_shipments_user_status", "user_id", "status"),
        Index("ix_shipments_user_eta", "user_id", "estimated_delivery"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    tracking_id: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    cargo_description: Mapped[str] = mapped_column(String(255))
    carrier: Mapped[str] = mapped_column(String(100))
    origin: Mapped[str] = mapped_column(String(150))
    destination: Mapped[str] = mapped_column(String(150))
    current_location: Mapped[str] = mapped_column(String(150))
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    ship_date: Mapped[date] = mapped_column(Date)
    estimated_delivery: Mapped[date] = mapped_column(Date)
    # Carrier-confirmed status: pending | in_transit | out_for_delivery | delivered | delayed
    status: Mapped[str] = mapped_column(String(20), default="pending")
    progress_percent: Mapped[int] = mapped_column(Integer, default=0)
    # Risk is a PREDICTION, never a carrier status. risk_source: rules | gemini
    risk_level: Mapped[str] = mapped_column(String(10), default="low")
    risk_source: Mapped[str] = mapped_column(String(10), default="rules")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    owner: Mapped[User] = relationship(back_populates="shipments")
    events: Mapped[list["TrackingEvent"]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan", passive_deletes=True,
        order_by="TrackingEvent.event_time.desc(), TrackingEvent.id.desc()",
    )
    analyses: Mapped[list["AIAnalysis"]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan", passive_deletes=True,
        order_by="AIAnalysis.created_at.desc(), AIAnalysis.id.desc()",
    )


class TrackingEvent(Base):
    __tablename__ = "tracking_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_id: Mapped[int] = mapped_column(
        ForeignKey("shipments.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(20))
    location: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(String(500))
    event_time: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    shipment: Mapped[Shipment] = relationship(back_populates="events")


class AIAnalysis(Base):
    __tablename__ = "ai_analyses"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_id: Mapped[int] = mapped_column(
        ForeignKey("shipments.id", ondelete="CASCADE"), index=True
    )
    source: Mapped[str] = mapped_column(String(20))  # gemini | fallback_rules
    model: Mapped[str] = mapped_column(String(60))
    risk_level: Mapped[str] = mapped_column(String(10))
    risk_score: Mapped[int] = mapped_column(Integer)
    predicted_delay_days: Mapped[int] = mapped_column(Integer, default=0)
    confidence: Mapped[str] = mapped_column(String(10), default="medium")
    summary: Mapped[str] = mapped_column(Text)
    risk_factors: Mapped[list] = mapped_column(JSON)
    recommendations: Mapped[list] = mapped_column(JSON)
    fallback_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    shipment: Mapped[Shipment] = relationship(back_populates="analyses")
