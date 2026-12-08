"""Demo data. Dates are relative to 'today' so the demo always looks current."""
import logging
import random
import string
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Shipment, TrackingEvent, User
from .security import hash_password
from .services.risk import compute_rules_risk

log = logging.getLogger("logisticsai.seed")

DEMO_EMAIL = "demo@logisticsai.com"
DEMO_PASSWORD = "Demo@12345"

# (cargo, carrier, origin, destination, current_location, status,
#  ship_offset, eta_offset, progress, weight_kg, delay_reason)
SAMPLE = [
    ("Consumer electronics components", "Maersk", "Shanghai, CN", "Los Angeles, US",
     "North Pacific Ocean", "in_transit", -12, 6, 62, 8400, None),
    ("Temperature-controlled pharmaceuticals", "DHL Express", "Mumbai, IN", "Frankfurt, DE",
     "Istanbul Air Hub, TR", "in_transit", -2, 1, 85, 420, None),
    ("Automotive spare parts", "FedEx Freight", "Chennai, IN", "Hamburg, DE",
     "Port Said, EG", "delayed", -20, -2, 70, 12600, "Port congestion at the Suez Canal approach"),
    ("Cotton textiles", "MSC", "Mumbai, IN", "Rotterdam, NL",
     "Arabian Sea", "in_transit", -15, 3, 55, 18200, None),
    ("CNC machinery", "Kuehne+Nagel", "Hyderabad, IN", "Dubai, AE",
     "Dubai, AE", "delivered", -10, -3, 100, 5300, None),
    ("Consumer goods pallets", "UPS", "Singapore, SG", "Sydney, AU",
     "Sydney, AU", "delivered", -9, -2, 100, 2100, None),
    ("Medical devices", "DHL Express", "Bengaluru, IN", "London, GB",
     "Bengaluru Cargo Terminal, IN", "in_transit", -3, 2, 40, 310, None),
    ("Fresh produce (reefer)", "Maersk", "Mombasa, KE", "Rotterdam, NL",
     "Mombasa, KE", "pending", 0, 14, 0, 9600, None),
    ("Office furniture", "CMA CGM", "Ho Chi Minh City, VN", "Savannah, US",
     "Pacific Ocean", "in_transit", -18, 12, 48, 14500, None),
    ("Industrial adhesives", "Hapag-Lloyd", "Houston, US", "Santos, BR",
     "Santos, BR", "delayed", -14, -1, 85, 7800, "Customs documentation hold at destination port"),
    ("Smartphones", "Blue Dart", "Delhi, IN", "Hyderabad, IN",
     "Hyderabad Delivery Hub, IN", "out_for_delivery", -3, 0, 95, 180, None),
    ("Solar panels", "DB Schenker", "Chennai, IN", "Cape Town, ZA",
     "Indian Ocean", "in_transit", -9, 10, 35, 11200, None),
    ("Printed books", "Aramex", "Dubai, AE", "Mumbai, IN",
     "Mumbai, IN", "delivered", -8, -2, 100, 960, None),
    ("Electric bicycles", "FedEx Freight", "Hamburg, DE", "Toronto, CA",
     "Hamburg, DE", "pending", 1, 9, 0, 3400, None),
]


def new_tracking_id(db: Session) -> str:
    """Unique ID like LAI-7KQ29XMD4 (collision-checked)."""
    alphabet = string.ascii_uppercase.replace("O", "").replace("I", "") + "23456789"
    for _ in range(20):
        tid = "LAI-" + "".join(random.choices(alphabet, k=9))
        if not db.scalar(select(Shipment.id).where(Shipment.tracking_id == tid)):
            return tid
    raise RuntimeError("Could not generate a unique tracking ID")


def _at(d: date, hour: int) -> datetime:
    return datetime.combine(d, time(hour, 0))


def _events(status, ship_date, today, origin, current, delay_reason, destination):
    ev = [("pending", origin, "Shipment created and booking confirmed by the carrier",
           _at(ship_date, 8))]
    if status == "pending":
        return ev
    ev.append(("in_transit", origin, "Picked up and departed origin facility",
               _at(ship_date + timedelta(days=1), 10)))
    mid = ship_date + (today - ship_date) // 2
    if status in ("in_transit", "out_for_delivery", "delayed") and current != origin and mid > ship_date:
        ev.append(("in_transit", current, "Scan: shipment in transit, on schedule", _at(mid, 14)))
    if status == "delayed":
        ev.append(("delayed", current, f"Delay reported: {delay_reason}", _at(today - timedelta(days=1), 9)))
    if status == "out_for_delivery":
        ev.append(("out_for_delivery", current, "Out for delivery with local courier", _at(today, 7)))
    if status == "delivered":
        ev.append(("delivered", destination, "Delivered and signed for by consignee",
                   _at(today - timedelta(days=2), 15)))
    return ev


def seed_demo_data(db: Session) -> None:
    if db.scalar(select(User.id).limit(1)) is not None:
        return  # only seed an empty database
    user = User(email=DEMO_EMAIL, full_name="Demo Operator", hashed_password=hash_password(DEMO_PASSWORD))
    db.add(user)
    db.flush()
    today = date.today()
    for (cargo, carrier, origin, dest, current, status, so, eo, prog, wt, reason) in SAMPLE:
        ship_date, eta = today + timedelta(days=so), today + timedelta(days=eo)
        risk = compute_rules_risk(status, ship_date, eta, prog, today)
        s = Shipment(
            user_id=user.id, tracking_id=new_tracking_id(db), cargo_description=cargo,
            carrier=carrier, origin=origin, destination=dest, current_location=current,
            weight_kg=wt, ship_date=ship_date, estimated_delivery=eta, status=status,
            progress_percent=prog, risk_level=risk.level, risk_source="rules",
            created_at=_at(ship_date, 8),
        )
        s.events = [
            TrackingEvent(status=st, location=loc, description=desc, event_time=t)
            for st, loc, desc, t in _events(status, ship_date, today, origin, current, reason, dest)
        ]
        db.add(s)
        db.flush()
    db.commit()
    log.info("Seeded demo user %s with %d shipments", DEMO_EMAIL, len(SAMPLE))
