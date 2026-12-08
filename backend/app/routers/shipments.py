import math
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import case, or_, select, func
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user
from ..models import AIAnalysis, Shipment, TrackingEvent, User, utcnow
from ..schemas import (
    AnalysisOut, EventOut, ShipmentCreate, ShipmentDetailOut, ShipmentOut, ShipmentPage,
    ShipmentUpdate, StatusUpdate, STATUSES,
)
from ..seed import new_tracking_id
from ..services.ai_service import analyze_and_store
from ..services.risk import compute_rules_risk

router = APIRouter(prefix="/api/shipments", tags=["Shipments"])

DEFAULT_PROGRESS = {"pending": 0, "in_transit": 30, "out_for_delivery": 90,
                    "delivered": 100, "delayed": 50}
_RISK_ORDER = case((Shipment.risk_level == "high", 3), (Shipment.risk_level == "medium", 2), else_=1)
SORTS = {
    "created_at": Shipment.created_at, "estimated_delivery": Shipment.estimated_delivery,
    "tracking_id": Shipment.tracking_id, "status": Shipment.status,
    "progress": Shipment.progress_percent, "carrier": Shipment.carrier, "risk": _RISK_ORDER,
}


def _get_owned(db: Session, user: User, shipment_id: int) -> Shipment:
    s = db.scalar(select(Shipment).options(selectinload(Shipment.events))
                  .where(Shipment.id == shipment_id, Shipment.user_id == user.id))
    if not s:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shipment not found.")
    return s


def _refresh_rules_risk(s: Shipment) -> None:
    r = compute_rules_risk(s.status, s.ship_date, s.estimated_delivery, s.progress_percent)
    s.risk_level, s.risk_source = r.level, "rules"


def _add_event(s: Shipment, status_: str, location: str, description: str) -> None:
    s.events.insert(0, TrackingEvent(status=status_, location=location,
                                     description=description, event_time=utcnow()))


def _detail(s: Shipment) -> ShipmentDetailOut:
    out = ShipmentDetailOut.model_validate(s)
    out.latest_analysis = AnalysisOut.model_validate(s.analyses[0]) if s.analyses else None
    return out


@router.get("", response_model=ShipmentPage, summary="List shipments (search, filter, sort, paginate)")
def list_shipments(
    search: str | None = Query(None, max_length=100),
    status_: str | None = Query(None, alias="status"),
    risk: Literal["low", "medium", "high"] | None = None,
    carrier: str | None = Query(None, max_length=100),
    sort_by: str = "created_at",
    order: Literal["asc", "desc"] = "desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    if status_ and status_ not in STATUSES:
        raise HTTPException(422, f"status must be one of {', '.join(STATUSES)}")
    if sort_by not in SORTS:
        raise HTTPException(422, f"sort_by must be one of {', '.join(SORTS)}")
    q = select(Shipment).where(Shipment.user_id == user.id)
    if search and search.strip():
        like = "%" + search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        q = q.where(or_(*[c.ilike(like, escape="\\") for c in (
            Shipment.tracking_id, Shipment.origin, Shipment.destination, Shipment.carrier,
            Shipment.cargo_description, Shipment.current_location)]))
    if status_:
        q = q.where(Shipment.status == status_)
    if risk:
        q = q.where(Shipment.risk_level == risk, Shipment.status != "delivered")
    if carrier:
        q = q.where(Shipment.carrier == carrier)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    col = SORTS[sort_by]
    q = q.order_by(col.asc() if order == "asc" else col.desc(), Shipment.id.desc())
    items = db.scalars(q.offset((page - 1) * page_size).limit(page_size)).all()
    return ShipmentPage(items=items, total=total, page=page, page_size=page_size,
                        pages=max(1, math.ceil(total / page_size)))


@router.get("/carriers", response_model=list[str], summary="Distinct carriers (for filter dropdown)")
def carriers(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(select(Shipment.carrier).where(Shipment.user_id == user.id)
                      .distinct().order_by(Shipment.carrier)).all()


@router.get("/by-tracking/{tracking_id}", response_model=ShipmentDetailOut,
            summary="Look up a shipment by its tracking ID")
def by_tracking(tracking_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = db.scalar(select(Shipment).options(selectinload(Shipment.events), selectinload(Shipment.analyses))
                  .where(Shipment.tracking_id == tracking_id.strip().upper(), Shipment.user_id == user.id))
    if not s:
        raise HTTPException(404, "No shipment found with that tracking ID.")
    return _detail(s)


@router.post("", response_model=ShipmentDetailOut, status_code=status.HTTP_201_CREATED)
def create_shipment(body: ShipmentCreate, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    today = date.today()
    ship_date = body.ship_date or min(today, body.estimated_delivery)
    progress = body.progress_percent if body.progress_percent is not None else DEFAULT_PROGRESS[body.status]
    if body.status == "delivered":
        progress = 100
    location = body.current_location or (body.destination if body.status == "delivered" else body.origin)
    s = Shipment(
        user_id=user.id, tracking_id=new_tracking_id(db), cargo_description=body.cargo_description,
        carrier=body.carrier, origin=body.origin, destination=body.destination,
        current_location=location, weight_kg=body.weight_kg, ship_date=ship_date,
        estimated_delivery=body.estimated_delivery, status=body.status, progress_percent=progress,
    )
    _refresh_rules_risk(s)
    s.events = [TrackingEvent(status=body.status, location=location, event_time=utcnow(),
                              description="Shipment created in LogisticsAI")]
    db.add(s)
    db.commit()
    return _detail(_get_owned(db, user, s.id))


@router.get("/{shipment_id}", response_model=ShipmentDetailOut)
def get_shipment(shipment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = db.scalar(select(Shipment).options(selectinload(Shipment.events), selectinload(Shipment.analyses))
                  .where(Shipment.id == shipment_id, Shipment.user_id == user.id))
    if not s:
        raise HTTPException(404, "Shipment not found.")
    return _detail(s)


@router.put("/{shipment_id}", response_model=ShipmentDetailOut,
            summary="Update shipment fields (partial update: send only what changes)")
def update_shipment(shipment_id: int, body: ShipmentUpdate, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    s = _get_owned(db, user, shipment_id)
    data = body.model_dump(exclude_unset=True)
    old_status, old_loc = s.status, s.current_location
    for k, v in data.items():
        setattr(s, k, v)
    if s.estimated_delivery < s.ship_date:
        raise HTTPException(422, "estimated_delivery cannot be before ship_date.")
    if s.status == "delivered":
        s.progress_percent = 100
    elif "status" in data and "progress_percent" not in data and data["status"] != old_status:
        s.progress_percent = max(s.progress_percent, DEFAULT_PROGRESS[s.status]) \
            if s.status in ("in_transit", "out_for_delivery") else s.progress_percent
    changed = [n for n, a, b in (("status", old_status, s.status), ("location", old_loc, s.current_location))
               if a != b]
    if changed:
        _add_event(s, s.status, s.current_location, "Shipment details updated (" + ", ".join(changed) + ")")
    if {"status", "estimated_delivery", "ship_date", "progress_percent"} & data.keys():
        _refresh_rules_risk(s)
    db.commit()
    return _detail(_get_owned(db, user, s.id))


@router.post("/{shipment_id}/status", response_model=ShipmentDetailOut,
             summary="Record a carrier status update (adds a tracking event)")
def update_status(shipment_id: int, body: StatusUpdate, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    s = _get_owned(db, user, shipment_id)
    s.status = body.status
    if body.location:
        s.current_location = body.location
    if body.status == "delivered":
        s.progress_percent = 100
        if not body.location:
            s.current_location = s.destination
    elif body.progress_percent is not None:
        s.progress_percent = body.progress_percent
    elif body.status == "pending":
        s.progress_percent = 0
    elif body.status == "out_for_delivery":
        s.progress_percent = max(s.progress_percent, 90)
    labels = {"pending": "Status set to pending", "in_transit": "Shipment in transit",
              "out_for_delivery": "Out for delivery", "delivered": "Delivered to consignee",
              "delayed": "Shipment delayed"}
    _add_event(s, body.status, s.current_location, body.description or labels[body.status])
    _refresh_rules_risk(s)  # data changed -> earlier AI prediction is stale
    db.commit()
    return _detail(_get_owned(db, user, s.id))


@router.get("/{shipment_id}/events", response_model=list[EventOut])
def list_events(shipment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _get_owned(db, user, shipment_id).events


@router.delete("/{shipment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_shipment(shipment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.delete(_get_owned(db, user, shipment_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{shipment_id}/analyze", response_model=AnalysisOut,
             summary="Run AI disruption analysis (Gemini, with rule-based fallback)")
def analyze(shipment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = _get_owned(db, user, shipment_id)
    if s.status == "delivered":
        raise HTTPException(400, "Delivered shipments do not need disruption analysis.")
    analysis, _ = analyze_and_store(db, s)
    return analysis


@router.get("/{shipment_id}/analyses", response_model=list[AnalysisOut],
            summary="AI analysis history for a shipment (newest first)")
def analyses(shipment_id: int, limit: int = Query(10, ge=1, le=50), db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    _get_owned(db, user, shipment_id)
    return db.scalars(select(AIAnalysis).where(AIAnalysis.shipment_id == shipment_id)
                      .order_by(AIAnalysis.created_at.desc(), AIAnalysis.id.desc()).limit(limit)).all()
