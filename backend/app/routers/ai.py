from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Shipment, User
from ..schemas import AIStatus, AnalysisOut, ScanResult
from ..services.ai_service import analyze_and_store

router = APIRouter(prefix="/api/ai", tags=["AI"])


@router.get("/status", response_model=AIStatus, summary="Is a Gemini API key configured?")
def ai_status(_: User = Depends(get_current_user)):
    return AIStatus(gemini_configured=settings.gemini_configured, model=settings.GEMINI_MODEL)


@router.post("/scan", response_model=ScanResult,
             summary="Analyze the most at-risk active shipments in one go")
def scan(limit: int = Query(5, ge=1, le=10), db: Session = Depends(get_db),
         user: User = Depends(get_current_user)):
    risk_rank = {"high": 0, "medium": 1, "low": 2}
    active = db.scalars(select(Shipment).options(selectinload(Shipment.events))
                        .where(Shipment.user_id == user.id, Shipment.status != "delivered")).all()
    active.sort(key=lambda s: (s.status != "delayed", risk_rank.get(s.risk_level, 2), s.estimated_delivery))
    results, allow = [], True
    for s in active[:limit]:
        analysis, fatal = analyze_and_store(db, s, allow_gemini=allow)
        if fatal:
            allow = False
        results.append(analysis)
    gem = sum(1 for a in results if a.source == "gemini")
    note = None
    if results and gem < len(results):
        note = (results[-1].fallback_reason or "Some analyses used the rule-based fallback.")
    return ScanResult(analyzed=len(results), gemini_count=gem, fallback_count=len(results) - gem,
                      note=note, results=results)
