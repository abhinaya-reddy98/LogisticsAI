from datetime import date, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Shipment, User
from ..schemas import STATUSES, ShipmentOut

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


class Counts(BaseModel):
    total: int
    delivered: int
    in_transit: int      # in_transit + out_for_delivery
    delayed: int
    at_risk: int         # active, not already delayed, predicted medium/high risk
    pending: int


class Named(BaseModel):
    name: str
    value: int


class CarrierRow(BaseModel):
    carrier: str
    total: int
    delayed: int
    at_risk: int


class DayRow(BaseModel):
    date: date
    count: int


class DashboardOut(BaseModel):
    counts: Counts
    status_breakdown: list[Named]
    risk_breakdown: list[Named]
    carriers: list[CarrierRow]
    upcoming_deliveries: list[DayRow]
    attention: list[ShipmentOut]
    recent: list[ShipmentOut]


@router.get("/summary", response_model=DashboardOut)
def summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    mine = Shipment.user_id == user.id
    by_status = dict(db.execute(
        select(Shipment.status, func.count()).where(mine).group_by(Shipment.status)).all())
    active = Shipment.status != "delivered"
    risky = Shipment.risk_level.in_(("medium", "high"))
    at_risk = db.scalar(select(func.count()).where(mine, active, Shipment.status != "delayed", risky)) or 0
    counts = Counts(
        total=sum(by_status.values()), delivered=by_status.get("delivered", 0),
        in_transit=by_status.get("in_transit", 0) + by_status.get("out_for_delivery", 0),
        delayed=by_status.get("delayed", 0), at_risk=at_risk, pending=by_status.get("pending", 0))

    risk_rows = dict(db.execute(select(Shipment.risk_level, func.count())
                                .where(mine, active).group_by(Shipment.risk_level)).all())
    carriers = [
        CarrierRow(carrier=c, total=t, delayed=d or 0, at_risk=r or 0)
        for c, t, d, r in db.execute(
            select(Shipment.carrier, func.count(),
                   func.sum(func.if_(Shipment.status == "delayed", 1, 0)),
                   func.sum(func.if_((Shipment.status != "delayed") & active & risky, 1, 0)))
            .where(mine).group_by(Shipment.carrier).order_by(func.count().desc()).limit(8))
    ]
    today = date.today()
    upcoming = dict(db.execute(
        select(Shipment.estimated_delivery, func.count())
        .where(mine, active, Shipment.estimated_delivery >= today,
               Shipment.estimated_delivery <= today + timedelta(days=13))
        .group_by(Shipment.estimated_delivery)).all())
    attention = db.scalars(
        select(Shipment).where(mine, active, (Shipment.status == "delayed") | risky)
        .order_by(Shipment.risk_level.asc(), Shipment.estimated_delivery.asc()).limit(5)).all()
    attention.sort(key=lambda s: (s.status != "delayed", s.risk_level != "high", s.estimated_delivery))
    recent = db.scalars(select(Shipment).where(mine).order_by(Shipment.updated_at.desc(),
                                                              Shipment.id.desc()).limit(6)).all()
    return DashboardOut(
        counts=counts,
        status_breakdown=[Named(name=s, value=by_status.get(s, 0)) for s in STATUSES],
        risk_breakdown=[Named(name=l, value=risk_rows.get(l, 0)) for l in ("low", "medium", "high")],
        carriers=carriers,
        upcoming_deliveries=[DayRow(date=today + timedelta(days=i),
                                    count=upcoming.get(today + timedelta(days=i), 0))
                             for i in range(14)],
        attention=attention, recent=recent)
