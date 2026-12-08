"""Pydantic request/response schemas with validation."""
import re
from datetime import date, datetime, timezone
from typing import Annotated, Literal

from pydantic import (
    BaseModel, ConfigDict, EmailStr, Field, PlainSerializer, field_validator, model_validator,
)

STATUSES = ("pending", "in_transit", "out_for_delivery", "delivered", "delayed")
ShipmentStatus = Literal["pending", "in_transit", "out_for_delivery", "delivered", "delayed"]
RiskLevel = Literal["low", "medium", "high"]

UTCDatetime = Annotated[
    datetime,
    PlainSerializer(
        lambda d: d.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z"),
        return_type=str,
    ),
]


# ---------------------------------------------------------------- auth
class UserCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        if len(v.encode()) > 72:
            raise ValueError("Password is too long (max 72 bytes).")
        if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            raise ValueError("Password must contain at least one letter and one number.")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ------------------------------------------------------------ shipments
class ShipmentBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    cargo_description: str = Field(min_length=2, max_length=255)
    carrier: str = Field(min_length=2, max_length=100)
    origin: str = Field(min_length=2, max_length=150)
    destination: str = Field(min_length=2, max_length=150)
    current_location: str | None = Field(default=None, max_length=150)
    weight_kg: float | None = Field(default=None, gt=0, le=1_000_000)
    ship_date: date | None = None
    estimated_delivery: date
    status: ShipmentStatus = "pending"
    progress_percent: int | None = Field(default=None, ge=0, le=100)

    @field_validator("current_location")
    @classmethod
    def blank_to_none(cls, v):
        return v or None


class ShipmentCreate(ShipmentBase):
    @model_validator(mode="after")
    def check_dates(self):
        if self.ship_date and self.estimated_delivery < self.ship_date:
            raise ValueError("estimated_delivery cannot be before ship_date.")
        return self


class ShipmentUpdate(BaseModel):
    """Partial update: send only the fields you want to change."""
    model_config = ConfigDict(str_strip_whitespace=True)
    cargo_description: str | None = Field(default=None, min_length=2, max_length=255)
    carrier: str | None = Field(default=None, min_length=2, max_length=100)
    origin: str | None = Field(default=None, min_length=2, max_length=150)
    destination: str | None = Field(default=None, min_length=2, max_length=150)
    current_location: str | None = Field(default=None, min_length=2, max_length=150)
    weight_kg: float | None = Field(default=None, gt=0, le=1_000_000)
    ship_date: date | None = None
    estimated_delivery: date | None = None
    status: ShipmentStatus | None = None
    progress_percent: int | None = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def no_null_required(self):
        for f in ("cargo_description", "carrier", "origin", "destination", "current_location",
                  "ship_date", "estimated_delivery", "status", "progress_percent"):
            if f in self.model_fields_set and getattr(self, f) is None:
                raise ValueError(f"{f} cannot be null.")
        return self


class StatusUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    status: ShipmentStatus
    location: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=500)
    progress_percent: int | None = Field(default=None, ge=0, le=100)


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
    location: str
    description: str
    event_time: UTCDatetime


class ShipmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    tracking_id: str
    cargo_description: str
    carrier: str
    origin: str
    destination: str
    current_location: str
    weight_kg: float | None
    ship_date: date
    estimated_delivery: date
    status: str                 # carrier-confirmed
    progress_percent: int
    risk_level: str             # AI / rules PREDICTION
    risk_source: str
    created_at: UTCDatetime
    updated_at: UTCDatetime


class AIFactor(BaseModel):
    factor: str
    severity: RiskLevel
    detail: str


class AIRecommendation(BaseModel):
    action: str
    priority: RiskLevel
    rationale: str


class AnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    shipment_id: int
    source: str
    model: str
    risk_level: RiskLevel
    risk_score: int
    predicted_delay_days: int
    confidence: str
    summary: str
    risk_factors: list[AIFactor]
    recommendations: list[AIRecommendation]
    fallback_reason: str | None
    created_at: UTCDatetime
    is_prediction: bool = True


class ShipmentDetailOut(ShipmentOut):
    events: list[EventOut]
    latest_analysis: AnalysisOut | None = None


class ShipmentPage(BaseModel):
    items: list[ShipmentOut]
    total: int
    page: int
    page_size: int
    pages: int


class ScanResult(BaseModel):
    analyzed: int
    gemini_count: int
    fallback_count: int
    note: str | None = None
    results: list[AnalysisOut]


class AIStatus(BaseModel):
    gemini_configured: bool
    model: str
