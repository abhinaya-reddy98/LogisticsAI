"""Deterministic, explainable rule-based risk scoring.

Used (1) to give every shipment a baseline risk, and (2) as the fallback
analysis when Gemini is unavailable. This is a PREDICTION, never a carrier status.
"""
from dataclasses import dataclass, field
from datetime import date


@dataclass
class RiskResult:
    level: str = "low"
    score: int = 0
    days_to_eta: int = 0
    expected_progress: int = 0
    progress_gap: int = 0
    predicted_delay_days: int = 0
    flags: list[str] = field(default_factory=list)
    factors: list[dict] = field(default_factory=list)


def level_from_score(score: int) -> str:
    return "high" if score >= 65 else "medium" if score >= 35 else "low"


def compute_rules_risk(status: str, ship_date: date, eta: date, progress: int,
                       today: date | None = None) -> RiskResult:
    today = today or date.today()
    days_left = (eta - today).days
    total_days = max((eta - ship_date).days, 1)
    elapsed_days = max((today - ship_date).days, 0)
    expected = round(min(elapsed_days / total_days, 1.0) * 100)
    res = RiskResult(days_to_eta=days_left, expected_progress=expected,
                     progress_gap=expected - progress)
    if status == "delivered":
        return res

    score, delay = 5, 0
    f = res.factors

    if status == "delayed":
        score += 45
        delay = max(delay, 2)
        res.flags.append("carrier_delay")
        f.append({"factor": "Carrier-reported delay", "severity": "high",
                  "detail": "The carrier-confirmed status for this shipment is 'delayed'."})
    if days_left < 0:
        score += 40
        delay = max(delay, -days_left)
        res.flags.append("overdue")
        f.append({"factor": "Past estimated delivery date", "severity": "high",
                  "detail": f"The ETA passed {-days_left} day(s) ago and the shipment is not delivered."})
    gap = res.progress_gap
    if gap >= 40:
        score += 35
        res.flags.append("behind_schedule")
        f.append({"factor": "Far behind expected progress", "severity": "high",
                  "detail": f"Progress is {progress}% but about {expected}% is expected by now."})
    elif gap >= 20:
        score += 20
        res.flags.append("behind_schedule")
        f.append({"factor": "Behind expected progress", "severity": "medium",
                  "detail": f"Progress is {progress}% versus roughly {expected}% expected by now."})
    if status == "pending" and 0 <= days_left <= 3:
        score += 25
        res.flags.append("not_dispatched")
        f.append({"factor": "Not yet dispatched, ETA is close", "severity": "medium",
                  "detail": f"Still pending with only {days_left} day(s) until the ETA."})
    elif status != "pending" and 0 <= days_left <= 2 and progress < 80:
        score += 25
        res.flags.append("eta_imminent")
        f.append({"factor": "ETA imminent but progress low", "severity": "medium",
                  "detail": f"ETA is in {days_left} day(s) but progress is only {progress}%."})

    # projected delay from the current pace (simple linear projection)
    if status in ("in_transit", "out_for_delivery", "delayed") and progress >= 5 and elapsed_days > 0:
        projected_total = elapsed_days * 100 / progress
        delay = max(delay, round(projected_total - total_days))
    res.predicted_delay_days = max(0, min(delay, 60))
    res.score = min(score, 100)
    res.level = level_from_score(res.score)
    return res
